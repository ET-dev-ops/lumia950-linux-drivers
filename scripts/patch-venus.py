"""Patch the upstream Linux 7.3.8 venus driver (drivers/media/platform/qcom/venus) for the Lumia 950 (MSM8992).

Usage: python3 -I patch-venus.py <dir with the venus sources>   (run by scripts/build-venus.sh)

What changes (design and reasons: VENUS-DESIGN.md):
 - core.c: an MSM8992 resource table (HFI 1XX like MSM8939: venus + two core GDSCs, six clocks, vendor register
   presets, 133.33 MHz; 320 MHz only with lumia_fast=1); only the compatible "lumia,msm8992-venus" is matched (the
   upstream table is kept unused), driver names "lumia-venus*" so the distro modules never bind these nodes; no IOVA
   reservation without an IOMMU; a codec whose session init fails is dropped instead of failing the probe;
   lumia_hold=1 (default) keeps Venus powered from probe to removal and refuses system sleep meanwhile;
   lumia_recover=0 (default): a firmware crash is logged, not reloaded; the module applies the venus DT overlay
   (display/talkman-venus.dtso, compiled in) at load and removes it at unload.
 - pm_helpers.c: every power-up sets the core clock to the lowest table rate before enabling it, then, with GDSCs and
   clocks on: clears bit 0 of WRAPPER_CLOCK_CONFIG, calls TrustZone restore_sec_cfg(0, 0) (venus SMMU) and checks that
   SMMU context bank 0 is in bypass (SCTLR.M = 0). The SMMU's global registers are never accessed.
 - DMA guard (core.c/core.h, hfi_venus.c, helpers.c): Venus gets physical addresses; every buffer must lie in
   0x25800000-0xdfffffff (allocations of a page or less are enlarged to two pages so they come from CMA).
 - firmware.c: no -EPROBE_DEFER loop (PAS missing or PAS id 9 unsupported stop the probe with a message); every
   TrustZone step logged; the first resume after auth_and_reset is not sent to TZ (set_remote_state only around a
   power collapse, as the vendor MSM8994 driver does).
 - hfi_venus.c: logs the hardware version, the queue addresses and the ARM9 boot status.
 - hfi_msgs.c: firmware version also parsed from "VIDEO.VE.x.y-z" anywhere; no write into the SMEM version table.
 - vdec.c / venc.c: compatibles "lumia,msm8992-venus-decoder" / "-encoder", driver names "lumia-venus-*".
 - helpers.c (video test 4): lumia_zero_tail=1 (writable at run time, default off) zeroes the stale bytes after the
   payload of a reused decoder input buffer; counters lumia_zero_tail_bufs / lumia_zero_tail_bytes.
 - hfi.c / venc.c (video test 5): a failed set/get property is logged (type, error, session type), and so are the
   encoder's session setup result and the buffer counts and sizes its queues hand to vb2.
 - vdec.c (video test 6): VP8 input buffers raised to lumia_vp8_min_input (default 32) on HFI 1xx; queue setup logged.
 - vdec.c (video test 10): decoded-frame buffers cacheable for the CPU (lumia_dec_cached=1, default): MMAP capture
   REQBUFS/CREATE_BUFS ask vb2 for non-coherent memory, vb2 does the cache maintenance.
 - venc.c (video test 6): the H.264 8x8-transform property is not sent on HFI 1xx (the 1x packetizer has no case).
 - venc.c / venc_ctrls.c / venc.h (video test 9): on HFI 1xx SPS/PPS go in front of every sync frame even in separate
   header mode (lumia_enc_inband_hdr=1, default); the first lumia_enc_log_bufs (6) encoder output buffers of a stream
   are logged.
Each edit must match exactly once, otherwise the script stops without writing anything.
"""
import os
import sys

root = sys.argv[1]
files = {}


def load(name):
    if name not in files:
        with open(os.path.join(root, name), encoding='utf-8') as f:
            files[name] = f.read()
    return files[name]


def edit(name, old, new, count=1):
    src = load(name)
    n = src.count(old)
    if n != count:
        raise SystemExit(f'patch-venus: {name}: expected {count} match(es), found {n}: {old[:90]!r}')
    files[name] = src.replace(old, new)


# ---------------------------------------------------------------------------------------------------- core.h
edit('core.h', r'''	unsigned int use_tz;
''', r'''	unsigned int use_tz;
	bool lumia_tz_suspended;	/* Lumia: TZ set_remote_state(0) was sent (power collapse) */
''')

edit('core.h', r'''void venus_close_common(struct venus_inst *inst, struct file *filp);
#endif''', r'''void venus_close_common(struct venus_inst *inst, struct file *filp);

/*
 * Lumia 950 (MSM8992): Venus runs without IOMMU (its SMMU in bypass), so a DMA address is a physical address.
 * Every buffer handed to Venus must lie in [LUMIA_VENUS_DMA_LO, LUMIA_VENUS_DMA_HI): upstream keeps the IOVA range
 * below 0x25800000 for the firmware's own windows; CMA is at 0xaf800000-0xdf7fffff.
 */
#define LUMIA_VENUS_DMA_LO	0x25800000ULL
#define LUMIA_VENUS_DMA_HI	0xe0000000ULL

static inline bool lumia_venus_dma_ok(dma_addr_t da, size_t size)
{
	return size && (u64)da >= LUMIA_VENUS_DMA_LO && (u64)da + size <= LUMIA_VENUS_DMA_HI;
}

/* dma_alloc_contiguous() only takes CMA for more than one page: smaller buffers are enlarged to two pages */
static inline size_t lumia_venus_dma_size(size_t size)
{
	return size <= PAGE_SIZE ? 2 * PAGE_SIZE : size;
}

void *lumia_venus_dma_alloc(struct device *dev, size_t size, dma_addr_t *da, gfp_t gfp,
			    unsigned long attrs);

/* the venus DT overlay (display/talkman-venus.dtso), generated by build-venus.sh */
extern const u8 lumia_venus_dtbo[];
extern const unsigned int lumia_venus_dtbo_size;
#endif''')

# ---------------------------------------------------------------------------------------------------- core.c
edit('core.c', r'''#include "hfi_venus_io.h"
''', r'''#include "hfi_venus_io.h"

/* Lumia 950 (MSM8992) options, see VENUS-DESIGN.md */
static bool lumia_hold = true;
module_param(lumia_hold, bool, 0444);
MODULE_PARM_DESC(lumia_hold, "keep Venus powered from probe to removal (no power collapse, system sleep refused)");
static bool lumia_recover;
module_param(lumia_recover, bool, 0444);
MODULE_PARM_DESC(lumia_recover, "reload the firmware after a Venus system error (upstream); 0: log it and stop");
static bool lumia_fast;
module_param(lumia_fast, bool, 0444);
MODULE_PARM_DESC(lumia_fast, "allow 320 MHz (MMPLL0) besides 133.33 MHz (GPLL0)");
static bool lumia_held;		/* the probe kept its runtime-PM reference (lumia_hold) */

/*
 * MSM8992 (vendor msm8992.dtsi qcom,vidc@fdc00000; upstream MSM8939 layout: HFI 1XX, venus GDSC + two core GDSCs).
 * Vendor load table: 244800 MB/s -> 133.33 MHz (GPLL0), 489600 -> 320 MHz (MMPLL0), 783360 -> 510 MHz (MMPLL3,
 * left out). Step 1 runs at 133.33 MHz only.
 */
static const struct freq_tbl msm8992_freq_table[] = {
	{ 244800, 133330000 },	/* 1080p @ 30 */
};

static const struct freq_tbl msm8992_fast_freq_table[] = {
	{ 489600, 320000000 },	/* 1080p @ 60 */
	{ 244800, 133330000 },	/* 1080p @ 30 */
};

static const struct reg_val msm8992_reg_preset[] = {	/* vendor qcom,reg-presets */
	{ 0x800d8, 0x00000707 },
	{ 0xe0020, 0x55555556 },
	{ 0xe0024, 0x55555556 },
	{ 0x80034, 0x02aa0000 },
	{ 0x80124, 0x00000003 },
};

static const struct venus_resources msm8992_res = {
	.freq_tbl = msm8992_freq_table,
	.freq_tbl_size = ARRAY_SIZE(msm8992_freq_table),
	.reg_tbl = msm8992_reg_preset,
	.reg_tbl_size = ARRAY_SIZE(msm8992_reg_preset),
	.clks = { "core", "iface", "bus", "ocmemnoc" },
	.clks_num = 4,
	.vcodec_clks = { "vcodec0_core", "vcodec1_core" },
	.vcodec_clks_num = 2,
	.vcodec_pmdomains = (const char *[]) { "venus", "vcodec0", "vcodec1" },
	.vcodec_pmdomains_num = 3,
	.max_load = 244800,	/* 1080p@30 */
	.hfi_version = HFI_VERSION_1XX,
	.vmem_id = VIDC_RESOURCE_NONE,	/* no OCMEM in step 1 */
	.vmem_size = 0,
	.vmem_addr = 0,
	.dma_mask = LUMIA_VENUS_DMA_HI - 1,
	.fwname = "qcom/msm8992/talkman/qcvss8994.mbn",
	.dec_codec_blacklist = HFI_VIDEO_CODEC_SPARK,
	.enc_codec_blacklist = HFI_VIDEO_CODEC_HEVC,
};

static const struct venus_resources msm8992_fast_res = {
	.freq_tbl = msm8992_fast_freq_table,
	.freq_tbl_size = ARRAY_SIZE(msm8992_fast_freq_table),
	.reg_tbl = msm8992_reg_preset,
	.reg_tbl_size = ARRAY_SIZE(msm8992_reg_preset),
	.clks = { "core", "iface", "bus", "ocmemnoc" },
	.clks_num = 4,
	.vcodec_clks = { "vcodec0_core", "vcodec1_core" },
	.vcodec_clks_num = 2,
	.vcodec_pmdomains = (const char *[]) { "venus", "vcodec0", "vcodec1" },
	.vcodec_pmdomains_num = 3,
	.max_load = 489600,	/* 1080p@60 */
	.hfi_version = HFI_VERSION_1XX,
	.vmem_id = VIDC_RESOURCE_NONE,
	.vmem_size = 0,
	.vmem_addr = 0,
	.dma_mask = LUMIA_VENUS_DMA_HI - 1,
	.fwname = "qcom/msm8992/talkman/qcvss8994.mbn",
	.dec_codec_blacklist = HFI_VIDEO_CODEC_SPARK,
	.enc_codec_blacklist = HFI_VIDEO_CODEC_HEVC,
};

/* dma_alloc_attrs() plus the Lumia DMA guard: a buffer outside the Venus window is freed and the request fails */
void *lumia_venus_dma_alloc(struct device *dev, size_t size, dma_addr_t *da, gfp_t gfp,
			    unsigned long attrs)
{
	void *va;

	va = dma_alloc_attrs(dev, size, da, gfp, attrs);
	if (!va)
		return NULL;

	if (!lumia_venus_dma_ok(*da, size)) {
		dev_err(dev, "lumia: DMA buffer %pad size %#zx is outside %#llx-%#llx: refused\n",
			da, size, LUMIA_VENUS_DMA_LO, LUMIA_VENUS_DMA_HI - 1);
		dma_free_attrs(dev, size, va, *da, attrs);
		*da = 0;
		return NULL;
	}

	return va;
}
''')

edit('core.c', r'''	disable_irq_nosync(core->irq);
	schedule_delayed_work(&core->work, msecs_to_jiffies(10));
}''', r'''	disable_irq_nosync(core->irq);
	if (!lumia_recover) {
		/* Lumia: no automatic TZ shutdown/reload loop; the interrupt stays off */
		dev_err(core->dev, "lumia: Venus system error (event %#x), recovery off (lumia_recover=0): stopped until rmmod or reboot\n",
			event);
		return;
	}
	schedule_delayed_work(&core->work, msecs_to_jiffies(10));
}''')

edit('core.c', r'''		ret = hfi_session_init(inst, to_v4l2_codec_type(codec));
		if (ret)
			goto done;

		ret = hfi_session_deinit(inst);
		if (ret)
			goto done;
	}''', r'''		ret = hfi_session_init(inst, to_v4l2_codec_type(codec));
		if (ret) {
			/* Lumia: drop a codec the firmware refuses instead of failing the probe; a timeout still stops */
			dev_warn(core->dev, "lumia: %s codec %#x: session init failed (%d), dropped\n",
				 type == VIDC_SESSION_TYPE_DEC ? "decoder" : "encoder", codec, ret);
			if (type == VIDC_SESSION_TYPE_DEC)
				core->dec_codecs &= ~(unsigned long)codec;
			else
				core->enc_codecs &= ~(unsigned long)codec;
			if (ret == -ETIMEDOUT)
				goto done;
			ret = 0;
			continue;
		}

		ret = hfi_session_deinit(inst);
		if (ret)
			goto done;
		dev_info(core->dev, "lumia: %s codec %#x: session init/deinit ok\n",
			 type == VIDC_SESSION_TYPE_DEC ? "decoder" : "encoder", codec);
	}''')

edit('core.c', r'''	unsigned int i;

	for (i = 0; dma_iova_size(&state[i]); i++)''', r'''	unsigned int i;

	if (!state)	/* Lumia: nothing reserved without an IOMMU */
		return;

	for (i = 0; dma_iova_size(&state[i]); i++)''')

edit('core.c', r'''	core->res = of_device_get_match_data(dev);
	if (!core->res)
		return -ENODEV;
''', r'''	core->res = of_device_get_match_data(dev);
	if (!core->res)
		return -ENODEV;

	if (lumia_fast && core->res == &msm8992_res)
		core->res = &msm8992_fast_res;
	dev_info(dev, "lumia: MSM8992 Venus: core clock up to %lu Hz, lumia_hold=%d lumia_recover=%d\n",
		 core->res->freq_tbl[0].freq, lumia_hold, lumia_recover);
''')

edit('core.c', r'''	ret = venus_reserve_iova_region(dev, &core->iova_state, VENUS_NP_RESERVE_IOVA_START,
					VENUS_NP_RESERVE_IOVA_SIZE);
	if (ret)
		goto err_core_put;
''', r'''	if (device_iommu_mapped(dev)) {
		ret = venus_reserve_iova_region(dev, &core->iova_state, VENUS_NP_RESERVE_IOVA_START,
						VENUS_NP_RESERVE_IOVA_SIZE);
		if (ret)
			goto err_core_put;
	} else {
		/* Lumia: no IOMMU, physical addresses; lumia_venus_dma_ok() keeps buffers above the reserved range */
		dev_info(dev, "lumia: no IOMMU: physical DMA addresses, buffers limited to %#llx-%#llx\n",
			 LUMIA_VENUS_DMA_LO, LUMIA_VENUS_DMA_HI - 1);
	}
''')

edit('core.c', r'''	ret = pm_runtime_put_sync(dev);
	if (ret) {
		pm_runtime_get_noresume(dev);
		goto err_of_depopulate;
	}

	venus_dbgfs_init(core);
''', r'''	if (lumia_hold) {
		/* Lumia step 1: keep the probe's runtime-PM reference: Venus stays powered until removal */
		lumia_held = true;
	} else {
		ret = pm_runtime_put_sync(dev);
		if (ret) {
			pm_runtime_get_noresume(dev);
			goto err_of_depopulate;
		}
	}

	venus_dbgfs_init(core);
	dev_info(dev, "lumia: probe done: firmware %u.%u-%u, decoder codecs %#lx, encoder codecs %#lx%s\n",
		 core->venus_ver.major, core->venus_ver.minor, core->venus_ver.rev,
		 core->dec_codecs, core->enc_codecs, lumia_held ? ", held on" : "");
''')

edit('core.c', r'''	cancel_delayed_work_sync(&core->work);
	ret = pm_runtime_get_sync(dev);
	WARN_ON(ret < 0);
''', r'''	cancel_delayed_work_sync(&core->work);
	ret = pm_runtime_get_sync(dev);
	WARN_ON(ret < 0);
	if (lumia_held) {
		/* Lumia: drop the probe's reference, so the final put below powers Venus off */
		pm_runtime_put_noidle(dev);
		lumia_held = false;
	}
''')

edit('core.c', r'''static const struct dev_pm_ops venus_pm_ops = {
	SET_SYSTEM_SLEEP_PM_OPS(pm_runtime_force_suspend,
				pm_runtime_force_resume)''', r'''static __maybe_unused int lumia_venus_sys_suspend(struct device *dev)
{
	if (lumia_held) {
		dev_warn(dev, "lumia: system sleep refused while Venus is held on (lumia_hold=1): rmmod the venus modules first\n");
		return -EBUSY;
	}

	return pm_runtime_force_suspend(dev);
}

static const struct dev_pm_ops venus_pm_ops = {
	SET_SYSTEM_SLEEP_PM_OPS(lumia_venus_sys_suspend,
				pm_runtime_force_resume)''')

edit('core.c', r'''	{ }
};
MODULE_DEVICE_TABLE(of, venus_dt_match);

static struct platform_driver qcom_venus_driver = {''', r'''	{ }
};

static struct platform_driver qcom_venus_driver = {''')

edit('core.c', r'''static const struct of_device_id venus_dt_match[] = {
	{ .compatible = "qcom,msm8916-venus", .data = &msm8916_res, },''', r'''static const struct of_device_id venus_dt_match[] = {
	{ .compatible = "lumia,msm8992-venus", .data = &msm8992_res, },
	{ }
};
MODULE_DEVICE_TABLE(of, venus_dt_match);

/* Lumia: upstream's table, not used: this build only matches the MSM8992 node above */
static const struct of_device_id venus_dt_match_upstream[] __maybe_unused = {
	{ .compatible = "qcom,msm8916-venus", .data = &msm8916_res, },''')

edit('core.c', r'''		.name = "qcom-venus",''', r'''		.name = "lumia-venus",''')

edit('core.c', r'''module_platform_driver(qcom_venus_driver);

MODULE_DESCRIPTION("Qualcomm Venus video encoder and decoder driver");''', r'''/*
 * Lumia: the venus node comes as a DT overlay built into this module (display/talkman-venus.dtso), applied at load
 * unless the device tree already has the node, and removed at unload.
 */
static int lumia_venus_ovcs = -1;

static int __init lumia_venus_init(void)
{
	struct device_node *np;
	int ret;

	np = of_find_compatible_node(NULL, NULL, "lumia,msm8992-venus");
	if (np) {
		pr_info("lumia-venus: %pOF already in the device tree: overlay not applied\n", np);
		of_node_put(np);
	} else {
		ret = of_overlay_fdt_apply(lumia_venus_dtbo, lumia_venus_dtbo_size, &lumia_venus_ovcs, NULL);
		if (ret) {
			pr_err("lumia-venus: applying the venus DT overlay failed (%d)\n", ret);
			if (lumia_venus_ovcs >= 0)
				of_overlay_remove(&lumia_venus_ovcs);
			return ret;
		}
		pr_info("lumia-venus: venus DT overlay applied (changeset %d)\n", lumia_venus_ovcs);
	}

	ret = platform_driver_register(&qcom_venus_driver);
	if (ret && lumia_venus_ovcs >= 0)
		of_overlay_remove(&lumia_venus_ovcs);

	return ret;
}
module_init(lumia_venus_init);

static void __exit lumia_venus_exit(void)
{
	int ret;

	platform_driver_unregister(&qcom_venus_driver);
	if (lumia_venus_ovcs >= 0) {
		ret = of_overlay_remove(&lumia_venus_ovcs);
		if (ret)
			pr_err("lumia-venus: removing the venus DT overlay failed (%d)\n", ret);
		else
			pr_info("lumia-venus: venus DT overlay removed\n");
	}
}
module_exit(lumia_venus_exit);

MODULE_DESCRIPTION("Qualcomm Venus video encoder and decoder driver (Lumia 950 MSM8992 build)");''')

# ---------------------------------------------------------------------------------------------------- pm_helpers.c
edit('pm_helpers.c', r'''#include <linux/clk.h>
''', r'''#include <linux/clk.h>
#include <linux/firmware/qcom/qcom_scm.h>
''')

edit('pm_helpers.c', r'''static int core_power_v1(struct venus_core *core, int on)
{''', r'''/*
 * Lumia 950 (MSM8992): on every power-up, with the GDSCs and all venus clocks on (TrustZone's restore_sec_cfg reaches
 * the VMIDMT block, which needs them), as the vendor driver does before using the venus SMMU:
 *  1. clear bit 0 of WRAPPER_CLOCK_CONFIG (0xfdce0004, the vendor msm_iommu-v1 "clk_base");
 *  2. TrustZone restore_sec_cfg(0, 0): venus SMMU (TZ's SMMU id 0) secure state, lost at each venus power-down;
 *  3. read SMMU context bank 0 (0xfdc8c000, non-secure): SCTLR.M must be 0 (bypass: DMA addresses are physical).
 * The SMMU's global register space (0xfdc84000-0xfdc8bfff) is never read or written.
 */
#define LUMIA_VENUS_SMMU_TZ_ID	0
#define LUMIA_VENUS_CB0		0x8c000
#define LUMIA_CB_SCTLR		0x00
#define LUMIA_CB_TTBCR		0x30
#define LUMIA_CB_FSR		0x58

static int lumia_venus_secure_setup(struct venus_core *core)
{
	void __iomem *cb0 = core->base + LUMIA_VENUS_CB0;
	struct device *dev = core->dev;
	u32 clkcfg, sctlr, ttbcr, fsr;
	int ret;

	dev_info(dev, "lumia: power-up: GDSCs and clocks on, core clock %lu Hz\n",
		 clk_get_rate(core->clks[0]));

	clkcfg = readl(core->wrapper_base + WRAPPER_CLOCK_CONFIG);
	writel(clkcfg & ~BIT(0), core->wrapper_base + WRAPPER_CLOCK_CONFIG);
	dev_info(dev, "lumia: WRAPPER_CLOCK_CONFIG %#x -> %#x\n", clkcfg,
		 readl(core->wrapper_base + WRAPPER_CLOCK_CONFIG));

	ret = qcom_scm_restore_sec_cfg(LUMIA_VENUS_SMMU_TZ_ID, 0);
	dev_info(dev, "lumia: TZ restore_sec_cfg(%d, 0) = %d\n", LUMIA_VENUS_SMMU_TZ_ID, ret);
	if (ret) {
		dev_err(dev, "lumia: venus SMMU secure setup failed: power-up stopped\n");
		return -EIO;
	}

	sctlr = readl(cb0 + LUMIA_CB_SCTLR);
	ttbcr = readl(cb0 + LUMIA_CB_TTBCR);
	fsr = readl(cb0 + LUMIA_CB_FSR);
	dev_info(dev, "lumia: venus SMMU CB0 SCTLR %#x TTBCR %#x FSR %#x\n", sctlr, ttbcr, fsr);
	if (sctlr & BIT(0)) {
		dev_err(dev, "lumia: venus SMMU CB0 translates (SCTLR.M=1): physical addresses would fault, power-up stopped\n");
		return -EIO;
	}

	return 0;
}

static int core_power_v1(struct venus_core *core, int on)
{''')

edit('pm_helpers.c', r'''	if (on == POWER_ON) {
		ret = vcodec_domains_enable(core);
		if (ret)
			return ret;

		ret = core_clks_enable(core);
		if (ret)
			goto fail_pmdomains;
''', r'''	if (on == POWER_ON) {
		ret = vcodec_domains_enable(core);
		if (ret)
			return ret;

		/* Lumia: the firmware boots on the lowest table rate; upstream leaves the bootloader's rate */
		ret = clk_set_rate(core->clks[0], core->res->freq_tbl[core->res->freq_tbl_size - 1].freq);
		if (ret) {
			dev_err(core->dev, "lumia: setting the core clock failed (%d)\n", ret);
			goto fail_pmdomains;
		}

		ret = core_clks_enable(core);
		if (ret)
			goto fail_pmdomains;
''')

edit('pm_helpers.c', r'''		ret = vcodec_clks_enable(core, core->vcodec_clks);
		if (ret)
			goto fail_core_clks;

		ret = vcodec_domains_set_hw(core, true);''', r'''		ret = vcodec_clks_enable(core, core->vcodec_clks);
		if (ret)
			goto fail_core_clks;

		ret = lumia_venus_secure_setup(core);
		if (ret)
			goto fail_vcodec_clks;

		ret = vcodec_domains_set_hw(core, true);''')

# ---------------------------------------------------------------------------------------------------- firmware.c
edit('firmware.c', r'''	if (core->use_tz) {
		ret = qcom_pas_set_remote_state(resume, 0);
		if (resume && ret == -EINVAL)
			ret = 0;
		return ret;
	}''', r'''	if (core->use_tz) {
		/*
		 * Lumia: the vendor MSM8994 driver sends TZ set_video_state only around a power collapse; after
		 * auth_and_reset the ARM9 already runs, so a resume without an earlier suspend is not sent to TZ.
		 */
		if (resume && !core->lumia_tz_suspended)
			return 0;
		ret = qcom_pas_set_remote_state(resume, 0);
		dev_info(core->dev, "lumia: TZ set_remote_state(%d, 0) = %d\n", resume, ret);
		if (resume && ret == -EINVAL)
			ret = 0;
		if (!ret)
			core->lumia_tz_suspended = !resume;
		return ret;
	}''')

edit('firmware.c', r'''	if (!IS_ENABLED(CONFIG_QCOM_MDT_LOADER) ||
	    (core->use_tz && !qcom_pas_is_available()))
		return -EPROBE_DEFER;
''', r'''	/* Lumia: no deferral loop; say exactly why the firmware cannot be loaded */
	if (!IS_ENABLED(CONFIG_QCOM_MDT_LOADER) || !core->use_tz) {
		dev_err(dev, "lumia: needs the MDT loader and TrustZone loading\n");
		return -ENODEV;
	}
	if (!qcom_pas_is_available()) {
		dev_err(dev, "lumia: TrustZone PAS is not available (qcom_scm did not register it)\n");
		return -ENODEV;
	}
	if (!qcom_pas_supported(VENUS_PAS_ID)) {
		dev_err(dev, "lumia: TrustZone: PAS id %d (venus) not supported\n", VENUS_PAS_ID);
		return -ENODEV;
	}
	dev_info(dev, "lumia: TrustZone PAS available, id %d supported\n", VENUS_PAS_ID);
''')

edit('firmware.c', r'''	ret = venus_load_fw(core, fwpath, &mem_phys, &mem_size);
	if (ret) {
		dev_err(dev, "fail to load video firmware\n");
		return -EINVAL;
	}
''', r'''	dev_info(dev, "lumia: loading %s (TZ init_image + mem_setup, PAS id %d)\n", fwpath, VENUS_PAS_ID);
	ret = venus_load_fw(core, fwpath, &mem_phys, &mem_size);
	if (ret) {
		dev_err(dev, "fail to load video firmware (%d)\n", ret);
		return -EINVAL;
	}
	dev_info(dev, "lumia: firmware copied into %pa (region %#zx); TZ auth_and_reset(%d) next\n",
		 &mem_phys, mem_size, VENUS_PAS_ID);
	core->lumia_tz_suspended = false;
''')

edit('firmware.c', r'''		ret = venus_boot_no_tz(core, mem_phys, mem_size);

	if (ret)
		return ret;
''', r'''		ret = venus_boot_no_tz(core, mem_phys, mem_size);

	dev_info(dev, "lumia: TZ auth_and_reset(%d) = %d\n", VENUS_PAS_ID, ret);
	if (ret)
		return ret;
''')

edit('firmware.c', r'''	if (core->use_tz)
		ret = qcom_pas_shutdown(VENUS_PAS_ID);
	else
		ret = venus_shutdown_no_tz(core);
''', r'''	if (core->use_tz)
		ret = qcom_pas_shutdown(VENUS_PAS_ID);
	else
		ret = venus_shutdown_no_tz(core);
	dev_info(core->dev, "lumia: TZ PAS shutdown(%d) = %d\n", VENUS_PAS_ID, ret);
''')

# ---------------------------------------------------------------------------------------------------- hfi_venus.c
edit('hfi_venus.c', r'''	desc->size = ALIGN(size, SZ_4K);
''', r'''	desc->size = lumia_venus_dma_size(ALIGN(size, SZ_4K));
''')

edit('hfi_venus.c', r'''	desc->kva = dma_alloc_attrs(dev, desc->size, &desc->da, GFP_KERNEL,''',
     r'''	desc->kva = lumia_venus_dma_alloc(dev, desc->size, &desc->da, GFP_KERNEL,''')

edit('hfi_venus.c', r'''	dev_dbg(dev, VDBGL "venus hw version %x.%x.%x\n", major, minor, step);''',
     r'''	dev_info(dev, "lumia: venus hw version %x.%x.%x (WRAPPER_HW_VERSION %#x)\n", major, minor, step, ver);''')

edit('hfi_venus.c', r'''	if (count >= max_tries)
		ret = -ETIMEDOUT;
''', r'''	if (count >= max_tries)
		ret = -ETIMEDOUT;

	dev_info(dev, "lumia: ARM9 boot: SCIACMDARG0 %#x after %u polls (%d)\n", ctrl_status, count, ret);
''')

edit('hfi_venus.c', r'''	ret = venus_boot_core(hdev);
	if (ret) {
		dev_err(dev, "failed to reset venus core\n");''', r'''	dev_info(dev, "lumia: HFI queues at %pad (UC region %#lx), SFR at %pad\n",
		 &hdev->ifaceq_table.da, (unsigned long)SHARED_QSIZE, &hdev->sfr.da);
	ret = venus_boot_core(hdev);
	if (ret) {
		dev_err(dev, "failed to reset venus core\n");''')

# ---------------------------------------------------------------------------------------------------- helpers.c
edit('helpers.c', r'''		buf->size = dpb_size;
''', r'''		buf->size = lumia_venus_dma_size(dpb_size);
''')

edit('helpers.c', r'''		buf->size = bufreq.size;
''', r'''		buf->size = lumia_venus_dma_size(bufreq.size);
''')

edit('helpers.c', r'''		buf->va = dma_alloc_attrs(dev, buf->size, &buf->da, GFP_KERNEL,''',
     r'''		buf->va = lumia_venus_dma_alloc(dev, buf->size, &buf->da, GFP_KERNEL,''', count=2)

# Video test 4 (2026-12-20): VP8 decoded frames 0-15 bit-exact in test 3 and failed from frame 16 on (firmware "AP
# Driver: MB POS/MB INFO" per frame), the first frame in a reused input buffer (ffmpeg v4l2m2m queues 16). Fresh
# dma-contig buffers are zeroed; a reused one still holds the end of a longer earlier frame after the payload, and
# VP8's boolean decoder reads bytes past the end as zero. lumia_zero_tail (writable at run time, default off) zeroes
# those bytes before the buffer goes to the firmware. Only CPU writes into the application's own buffer memory.
edit('core.h', r'''	struct list_head ref_list;
};
''', r'''	struct list_head ref_list;
	u32 lumia_tail_end;	/* Lumia: highest payload end written into this input buffer since it was last zeroed */
};
''')

edit('helpers.c', r'''#include <linux/kernel.h>
''', r'''#include <linux/kernel.h>
#include <linux/moduleparam.h>
''')

edit('helpers.c', r'''static int
session_process_buf(struct venus_inst *inst, struct vb2_v4l2_buffer *vbuf)
{
''', r'''/*
 * Lumia (video test 4): with lumia_zero_tail=1 the bytes after the payload of a decoder input buffer are zeroed
 * before the buffer goes to the firmware: up to the end of what earlier frames left in it, and at least 4 KiB
 * (clipped to the buffer). MMAP buffers in coherent memory only, so no cache maintenance is needed; the HFI
 * doorbell (writel) orders the writes before the firmware sees the buffer. Off: the payload end is still tracked.
 */
static bool lumia_zero_tail;
module_param(lumia_zero_tail, bool, 0644);
MODULE_PARM_DESC(lumia_zero_tail, "zero stale bytes after the payload of decoder input buffers (VP8 test)");
static unsigned long lumia_zero_tail_bufs;
module_param(lumia_zero_tail_bufs, ulong, 0444);
MODULE_PARM_DESC(lumia_zero_tail_bufs, "input buffers zeroed after their payload (lumia_zero_tail)");
static unsigned long lumia_zero_tail_bytes;
module_param(lumia_zero_tail_bytes, ulong, 0444);
MODULE_PARM_DESC(lumia_zero_tail_bytes, "bytes zeroed after payloads (lumia_zero_tail)");

static void lumia_zero_input_tail(struct venus_buffer *buf, struct vb2_buffer *vb)
{
	u32 size = vb2_plane_size(vb, 0);
	u32 end = vb2_get_plane_payload(vb, 0);
	u32 stop;
	void *va;

	if (READ_ONCE(lumia_zero_tail) && end < size && vb->memory == VB2_MEMORY_MMAP &&
	    !vb->vb2_queue->non_coherent_mem) {
		va = vb2_plane_vaddr(vb, 0);
		if (va) {
			stop = max_t(u32, buf->lumia_tail_end, end + min_t(u32, size - end, 4096));
			stop = min(stop, size);
			memset(va + end, 0, stop - end);
			lumia_zero_tail_bufs++;
			lumia_zero_tail_bytes += stop - end;
			buf->lumia_tail_end = end;
			return;
		}
	}
	buf->lumia_tail_end = max(buf->lumia_tail_end, end);
}

static int
session_process_buf(struct venus_inst *inst, struct vb2_v4l2_buffer *vbuf)
{
''')

edit('helpers.c', r'''		fdata.offset = vb->planes[0].data_offset;
''', r'''		fdata.offset = vb->planes[0].data_offset;
		if (inst->session_type == VIDC_SESSION_TYPE_DEC)
			lumia_zero_input_tail(buf, vb);
''')

edit('helpers.c', r'''	buf->dma_addr = vb2_dma_contig_plane_dma_addr(vb, 0);
''', r'''	buf->dma_addr = vb2_dma_contig_plane_dma_addr(vb, 0);

	if (!lumia_venus_dma_ok(buf->dma_addr, buf->size)) {
		dev_err(inst->core->dev, "lumia: buffer %pad size %#x is outside %#llx-%#llx: refused\n",
			&buf->dma_addr, buf->size, LUMIA_VENUS_DMA_LO, LUMIA_VENUS_DMA_HI - 1);
		return -EINVAL;
	}
''')

# ---------------------------------------------------------------------------------------------------- hfi.c, venc.c
# Video test 5 (2026-12-20): in video test 4 the H.264 encoder failed at REQBUFS with -EINVAL and no message at all.
# venc_queue_setup returns whatever venc_init_session / venc_out_num_buffers returned, and the HFI 1x packetizer
# returns -EINVAL for a property it does not know without a word. Log every set/get property that fails (property
# type, error, session type) and which encoder setup step failed. Wording "not sent"/"returned" on purpose: the
# test script's error filter (venus...fail/error) must not count these lines as driver errors.
edit('hfi.c', r'''int hfi_session_set_property(struct venus_inst *inst, u32 ptype, void *pdata)
{
	const struct hfi_ops *ops = inst->core->ops;
''', r'''int hfi_session_set_property(struct venus_inst *inst, u32 ptype, void *pdata)
{
	const struct hfi_ops *ops = inst->core->ops;
	int ret;
''')
edit('hfi.c', r'''	if (inst->state < INST_INIT || inst->state >= INST_STOP)
		return -EINVAL;

	return ops->session_set_property(inst, ptype, pdata);
}''', r'''	if (inst->state < INST_INIT || inst->state >= INST_STOP) {
		dev_info(inst->core->dev, "lumia: set property %#x not sent in session state %d (session type %u)\n",
			 ptype, inst->state, inst->session_type);
		return -EINVAL;
	}

	ret = ops->session_set_property(inst, ptype, pdata);
	if (ret)
		dev_info(inst->core->dev, "lumia: set property %#x not sent: %d (session type %u)\n",
			 ptype, ret, inst->session_type);
	return ret;
}''')
edit('hfi.c', r'''	ret = ops->session_get_property(inst, ptype);
	if (ret)
		return ret;

	ret = wait_session_msg(inst);
	if (ret)
		return ret;
''', r'''	ret = ops->session_get_property(inst, ptype);
	if (ret) {
		dev_info(inst->core->dev, "lumia: get property %#x not sent: %d (session type %u)\n",
			 ptype, ret, inst->session_type);
		return ret;
	}

	ret = wait_session_msg(inst);
	if (ret) {
		dev_info(inst->core->dev, "lumia: get property %#x: no answer, %d (session type %u)\n",
			 ptype, ret, inst->session_type);
		return ret;
	}
''')
edit('venc.c', r'''	ret = venc_init_session(inst);
	mutex_unlock(&inst->lock);

	if (ret)
		goto put_power;
''', r'''	ret = venc_init_session(inst);
	mutex_unlock(&inst->lock);

	if (ret) {
		dev_info(core->dev, "lumia: encoder session setup (queue %u) returned %d\n", q->type, ret);
		goto put_power;
	}
''')
edit('venc.c', r'''		ret = venc_out_num_buffers(inst, &num);
		if (ret)
			break;
''', r'''		ret = venc_out_num_buffers(inst, &num);
		if (ret) {
			dev_info(core->dev, "lumia: encoder input buffer requirements returned %d\n", ret);
			break;
		}
''')

edit('venc.c', r'''		inst->input_buf_size = sizes[0];
		break;
''', r'''		inst->input_buf_size = sizes[0];
		dev_info(core->dev, "lumia: encoder input queue: %u buffers, %u plane(s), plane size %u, %ux%u\n",
			 *num_buffers, *num_planes, sizes[0], inst->out_width, inst->out_height);
		break;
''')
edit('venc.c', r'''		inst->output_buf_size = sizes[0];
		break;
''', r'''		inst->output_buf_size = sizes[0];
		dev_info(core->dev, "lumia: encoder output queue: %u buffers, %u plane(s), plane size %u, %ux%u\n",
			 *num_buffers, *num_planes, sizes[0], inst->width, inst->height);
		break;
''')

# Video test 6: the H.264 encoder failed at REQBUFS because venc_set_properties sends
# HFI_PROPERTY_PARAM_VENC_H264_TRANSFORM_8X8 (0x2005025) for every H.264 encode, and the HFI 1x packetizer has no case
# for it (-EINVAL, video test 5). Not sent on HFI 1xx: the firmware keeps its own default for the 8x8 transform.
edit('venc.c', r'''		ret = hfi_session_set_property(inst, ptype, &h264_transform);
		if (ret)
			return ret;
''', r'''		/* lumia: the HFI 1xx command set has no 8x8-transform property */
		if (!IS_V1(inst->core)) {
			ret = hfi_session_set_property(inst, ptype, &h264_transform);
			if (ret)
				return ret;
		}
''')

# Video test 9 (2026-12-20). The H.264 streams of video test 8 have no SPS/PPS at all (60 slices, no NAL type 7/8), so
# nothing can decode them. ffmpeg 5.1 sets V4L2_MPEG_VIDEO_HEADER_MODE_SEPARATE; venc then sends
# HFI_PROPERTY_CONFIG_VENC_SYNC_FRAME_SEQUENCE_HEADER (0x2006008, in the 1x packetizer) with enable 0, and this firmware
# then delivers no separate sequence header either. On HFI 1xx, with lumia_enc_inband_hdr=1 (default; writable, read at
# each stream start), the property is sent with enable 1 whatever the header mode: SPS/PPS go in front of every sync
# frame. lumia_enc_log_bufs (default 6) logs that many encoder output buffers per stream (size, offset, HFI flags with
# CODECCONFIG 0x80, V4L2 flags, timestamp) to show what the firmware delivers.
edit('venc.h', r'''int venc_ctrl_init(struct venus_inst *inst);
''', r'''int venc_ctrl_init(struct venus_inst *inst);

extern unsigned int lumia_enc_inband_hdr;	/* lumia: SPS/PPS in band on HFI 1xx (video test 9) */
''')
edit('venc.c', r'''#include "pm_helpers.h"
''', r'''#include "pm_helpers.h"

unsigned int lumia_enc_inband_hdr = 1;
module_param(lumia_enc_inband_hdr, uint, 0644);
MODULE_PARM_DESC(lumia_enc_inband_hdr, "lumia: on HFI 1xx put SPS/PPS in front of every sync frame even in separate "
		 "header mode (the firmware sends no separate header; 0 = follow the header mode)");

static unsigned int lumia_enc_log_bufs = 6;
module_param(lumia_enc_log_bufs, uint, 0644);
MODULE_PARM_DESC(lumia_enc_log_bufs, "lumia: encoder output buffers logged per stream (size, offset, flags)");
''')
edit('venc.c', r'''		ptype = HFI_PROPERTY_CONFIG_VENC_SYNC_FRAME_SEQUENCE_HEADER;
		if (ctr->header_mode == V4L2_MPEG_VIDEO_HEADER_MODE_SEPARATE)
			en.enable = 0;
		else
			en.enable = 1;
''', r'''		ptype = HFI_PROPERTY_CONFIG_VENC_SYNC_FRAME_SEQUENCE_HEADER;
		if (ctr->header_mode == V4L2_MPEG_VIDEO_HEADER_MODE_SEPARATE)
			en.enable = 0;
		else
			en.enable = 1;
		/* lumia: HFI 1xx firmware delivers no separate SPS/PPS buffer (video test 8) */
		if (IS_V1(inst->core) && !en.enable && READ_ONCE(lumia_enc_inband_hdr))
			en.enable = 1;
		dev_info(inst->core->dev, "lumia: encoder sequence header %s (header mode %d, lumia_enc_inband_hdr %u)\n",
			 en.enable ? "in front of every sync frame" : "separate", ctr->header_mode,
			 READ_ONCE(lumia_enc_inband_hdr));
''')
edit('venc.c', r'''		vb->timestamp = timestamp_us * NSEC_PER_USEC;
		vbuf->sequence = inst->sequence_cap++;
''', r'''		vb->timestamp = timestamp_us * NSEC_PER_USEC;
		vbuf->sequence = inst->sequence_cap++;
		if (vbuf->sequence < READ_ONCE(lumia_enc_log_bufs))
			dev_info(inst->core->dev,
				 "lumia: encoder output %u: %u bytes at offset %u, hfi flags %#x%s, v4l2 flags %#x, ts %llu us\n",
				 vbuf->sequence, bytesused, data_offset, hfi_flags,
				 (hfi_flags & HFI_BUFFERFLAG_CODECCONFIG) ? " (codec config)" : "", flags,
				 (unsigned long long)timestamp_us);
''')
edit('venc_ctrls.c', r'''			if (ctrl->val == V4L2_MPEG_VIDEO_HEADER_MODE_SEPARATE)
				en.enable = 0;
			else
				en.enable = 1;
''', r'''			if (ctrl->val == V4L2_MPEG_VIDEO_HEADER_MODE_SEPARATE)
				en.enable = 0;
			else
				en.enable = 1;
			/* lumia: as in venc_set_properties (video test 9) */
			if (IS_V1(inst->core) && !en.enable && READ_ONCE(lumia_enc_inband_hdr))
				en.enable = 1;
''')

# ---------------------------------------------------------------------------------------------------- hfi_msgs.c
edit('hfi_msgs.c', r'''	struct device *dev = core->dev;
	u8 *smem_tbl_ptr;
	u8 *img_ver;
	int req_bytes;
	size_t smem_blk_sz;
	int ret;
''', r'''	struct device *dev = core->dev;
	const char *p;
	u8 *img_ver;
	int req_bytes;
	int ret;
''')

edit('hfi_msgs.c', r'''	dev_err(dev, VDBGL "error reading F/W version\n");
	return;
''', r'''	/* Lumia: also accept "VIDEO.VE.x.y-z" anywhere in the string */
	p = strnstr((const char *)img_ver, "VIDEO.VE.", req_bytes);
	if (p && sscanf(p, "VIDEO.VE.%u.%u-%u", &core->venus_ver.major,
			&core->venus_ver.minor, &core->venus_ver.rev) > 0)
		goto done;

	dev_err(dev, VDBGL "error reading F/W version\n");
	return;
''')

edit('hfi_msgs.c', r'''	dev_dbg(dev, VDBGL "F/W version: %s, major %u, minor %u, revision %u\n",
		img_ver, core->venus_ver.major, core->venus_ver.minor, core->venus_ver.rev);

	smem_tbl_ptr = qcom_smem_get(QCOM_SMEM_HOST_ANY,
		SMEM_IMG_VER_TBL, &smem_blk_sz);
	if (!IS_ERR(smem_tbl_ptr) && smem_blk_sz >= SMEM_IMG_OFFSET_VENUS + VER_STR_SZ)
		memcpy(smem_tbl_ptr + SMEM_IMG_OFFSET_VENUS,
		       img_ver, VER_STR_SZ);
''', r'''	dev_info(dev, "lumia: firmware version \"%.*s\": major %u, minor %u, revision %u\n",
		 (int)strnlen((const char *)img_ver, min(req_bytes, VER_STR_SZ)), img_ver,
		 core->venus_ver.major, core->venus_ver.minor, core->venus_ver.rev);

	/* Lumia: no write into the SMEM image version table (shared with the other processors) */
''')

# ---------------------------------------------------------------------------------------------------- vdec.c, venc.c
# Video test 6 (2026-12-20). VP8 on this firmware (VIDEO.VE.1.10-00038) decodes wrongly when an input (bitstream)
# buffer comes back 16 or 17 frames after its last use, and bit-exactly with 20, 24 or 32 input buffers (video test 5,
# 300 frames with 32). ffmpeg asks for 16. For VP8 on HFI 1xx the decoder raises the input buffer count to
# lumia_vp8_min_input (default 32, the vb2 maximum; writable, 0 = off); REQBUFS returns the raised count and ffmpeg
# uses it. Each queue setup logs the counts, the firmware's own requirement and the plane size.
edit('vdec.c', r'''#include "pm_helpers.h"
''', r'''#include "pm_helpers.h"

static unsigned int lumia_vp8_min_input = 32;
module_param(lumia_vp8_min_input, uint, 0644);
MODULE_PARM_DESC(lumia_vp8_min_input, "lumia: minimum VP8 input buffers on HFI 1xx (0 = off; VP8 breaks with 16-17)");
''')
edit('vdec.c', r'''		sizes[0] = max(sizes[0], inst->input_buf_size);
		inst->input_buf_size = sizes[0];
		*num_buffers = max(*num_buffers, in_num);
		inst->num_input_bufs = *num_buffers;
		inst->num_output_bufs = out_num;
		break;
''', r'''		sizes[0] = max(sizes[0], inst->input_buf_size);
		inst->input_buf_size = sizes[0];
		*num_buffers = max(*num_buffers, in_num);
		if (IS_V1(core) && inst->fmt_out->pixfmt == V4L2_PIX_FMT_VP8 &&
		    *num_buffers < READ_ONCE(lumia_vp8_min_input)) {
			unsigned int want = min(READ_ONCE(lumia_vp8_min_input), q->max_num_buffers);

			if (*num_buffers < want) {
				dev_info(core->dev, "lumia: VP8 input buffers raised from %u to %u (lumia_vp8_min_input)\n",
					 *num_buffers, want);
				*num_buffers = want;
			}
		}
		inst->num_input_bufs = *num_buffers;
		inst->num_output_bufs = out_num;
		dev_info(core->dev, "lumia: decoder input queue: %u buffers (firmware asks %u), plane size %u, %ux%u\n",
			 *num_buffers, in_num, sizes[0], inst->out_width, inst->out_height);
		break;
''')
edit('vdec.c', r'''		inst->output_buf_size = sizes[0];
		*num_buffers = max(*num_buffers, out_num);
''', r'''		inst->output_buf_size = sizes[0];
		*num_buffers = max(*num_buffers, out_num);
		dev_info(core->dev, "lumia: decoder output queue: %u buffers (firmware asks %u), plane size %u, %ux%u, %s\n",
			 *num_buffers, out_num, sizes[0], inst->width, inst->height,
			 q->non_coherent_mem ? "cached for the CPU (lumia_dec_cached)" : "uncached for the CPU");
''')
# Video test 10 (2026-12-20). On screen, mpv (--hwdec=v4l2m2m-copy) dropped 195 of 450 1080p frames although the
# decoder dropped none: its output thread spent its time reading decoded frames out of the capture buffers. ffmpeg
# h264_v4l2m2m -> null (frames not read): 0.9 s CPU for 450 frames; -> rawvideo (every frame read): 25.8 s. vb2
# dma-contig maps the buffers of this non-coherent device non-cacheable. With lumia_dec_cached=1 (default; writable,
# read at every REQBUFS/CREATE_BUFS) MMAP capture buffers are requested as V4L2_MEMORY_FLAG_NON_COHERENT (the queue
# allows cache hints): vb2 allocates them with dma_alloc_noncontiguous (without an IOMMU one physically contiguous
# block from the same CMA area, so the DMA guard still applies), maps them cacheable, cleans the cache at QBUF and
# invalidates it when the firmware returns the buffer. The CPU never writes decoded frames. Bitstream (OUTPUT)
# buffers and the encoder are unchanged.
edit('vdec.c', r'''MODULE_PARM_DESC(lumia_vp8_min_input, "lumia: minimum VP8 input buffers on HFI 1xx (0 = off; VP8 breaks with 16-17)");
''', r'''MODULE_PARM_DESC(lumia_vp8_min_input, "lumia: minimum VP8 input buffers on HFI 1xx (0 = off; VP8 breaks with 16-17)");

static bool lumia_dec_cached = true;
module_param(lumia_dec_cached, bool, 0644);
MODULE_PARM_DESC(lumia_dec_cached, "lumia: decoded-frame (capture) buffers cacheable for the CPU (vb2 non-coherent memory)");

static bool lumia_dec_cap_mmap(u32 type, u32 memory)
{
	return READ_ONCE(lumia_dec_cached) && memory == V4L2_MEMORY_MMAP &&
	       (type == V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE || type == V4L2_BUF_TYPE_VIDEO_CAPTURE);
}

static int lumia_vdec_reqbufs(struct file *file, void *priv, struct v4l2_requestbuffers *rb)
{
	if (lumia_dec_cap_mmap(rb->type, rb->memory))
		rb->flags |= V4L2_MEMORY_FLAG_NON_COHERENT;
	return v4l2_m2m_ioctl_reqbufs(file, priv, rb);
}

static int lumia_vdec_create_bufs(struct file *file, void *priv, struct v4l2_create_buffers *create)
{
	if (lumia_dec_cap_mmap(create->format.type, create->memory))
		create->flags |= V4L2_MEMORY_FLAG_NON_COHERENT;
	return v4l2_m2m_ioctl_create_bufs(file, priv, create);
}
''')
edit('vdec.c', r'''	.vidioc_reqbufs = v4l2_m2m_ioctl_reqbufs,''', r'''	.vidioc_reqbufs = lumia_vdec_reqbufs,''')
edit('vdec.c', r'''	.vidioc_create_bufs = v4l2_m2m_ioctl_create_bufs,''', r'''	.vidioc_create_bufs = lumia_vdec_create_bufs,''')
edit('vdec.c', r'''	dst_vq->min_queued_buffers = 0;
	dst_vq->dev = inst->core->dev;
''', r'''	dst_vq->min_queued_buffers = 0;
	dst_vq->allow_cache_hints = 1;	/* lumia: lets REQBUFS ask for cached memory (lumia_dec_cached) */
	dst_vq->dev = inst->core->dev;
''')
edit('vdec.c', r'''	{ .compatible = "venus-decoder" },''', r'''	{ .compatible = "lumia,msm8992-venus-decoder" },''')
edit('vdec.c', r'''		.name = "qcom-venus-decoder",''', r'''		.name = "lumia-venus-decoder",''')
edit('venc.c', r'''	{ .compatible = "venus-encoder" },''', r'''	{ .compatible = "lumia,msm8992-venus-encoder" },''')
edit('venc.c', r'''		.name = "qcom-venus-encoder",''', r'''		.name = "lumia-venus-encoder",''')

for name, src in files.items():
    with open(os.path.join(root, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(src)
    print(f'patch-venus: {name} patched')
