#!/usr/bin/env python3
# Lumia patches to the upstream OCMEM driver (drivers/soc/qcom/ocmem.c, Linux 7.3.8) for MSM8992.
# Usage: patch-ocmem.py path/to/ocmem.c   (edits it in place; each edit must match exactly once)
#
# 1. Register stride. Upstream puts the per-region power registers one byte apart: PSGSC_CTL(i) = 0x3c + i. The
#    vendor driver (bullhead ocmem_core.c, PSCGC_CTL_IDX(x) = x * 4) puts them 4 bytes apart. Region 1 and up is
#    then an unaligned 32-bit write to device memory: an alignment fault on arm64 (arm32 emulates it, so MSM8974
#    never showed it). The distro module has the same bug (update_ocmem: add w3, w2, #0x3c, w2 += 1).
# 2. MSM8992 layout, compatible "qcom,msm8992-ocmem": 4 regions of 2 x 128 KiB (vendor DT: 4 regions, 16 macros
#    of 64 KiB; 1 MiB at 0xfec00000). The stock probe already reports "4 ports, 3 regions, 16 macros, interleaved"
#    on every boot (MSM8974's 3 regions).
# 3. MSM8992 guards: no allocation unless the regions add up to the "mem" resource (1 MiB) with 16 macros, and
#    unless TrustZone's OCMEM lock is available (SCM service 0x0f command 1, registered in the Lumia TZ image). The
#    OCMEM MPUs belong to TrustZone there, so the driver's non-TZ path (REGION_MODE_CTL, GFX_MPU_START/END
#    writes) is never used.
# 4. Logging: HW version and profile, the lock's availability, the region power registers before and after the
#    allocation, and the lock result.
import sys

path = sys.argv[1]
src = open(path, encoding='utf-8').read()


def edit(old, new):
    global src
    n = src.count(old)
    if n != 1:
        raise SystemExit(f'patch-ocmem: expected 1 match, found {n}: {old[:70]!r}')
    src = src.replace(old, new)


edit('#define OCMEM_REG_PSGSC_CTL(i0)\t\t\t(0x0000003c + 0x1*(i0))\n',
     '/* Lumia: 4 bytes apart, as in the vendor driver (upstream had 0x1*(i0): unaligned writes on arm64) */\n'
     '#define OCMEM_REG_PSGSC_CTL(i0)\t\t\t(0x0000003c + 0x4*(i0))\n')

edit('struct ocmem_config {\n\tuint8_t num_regions;\n\tunsigned long macro_size;\n};\n',
     'struct ocmem_config {\n\tuint8_t num_regions;\n\tunsigned long macro_size;\n'
     '\tbool lumia_checks;\t/* Lumia: MSM8992 layout and TrustZone-lock checks */\n};\n')

edit('\tunsigned long active_allocations;\n};\n',
     '\tunsigned long active_allocations;\n'
     '\tbool lumia_unusable;\t/* Lumia: a check failed at probe, never allocate */\n};\n')


def psgsc(var):
    return (f'ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(0)), ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(1)),\n'
            f'\t\t\t ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(2)), ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(3))')


edit('\tif (size < OCMEM_MIN_ALLOC || !IS_ALIGNED(size, OCMEM_MIN_ALIGN))\n\t\treturn ERR_PTR(-EINVAL);\n',
     '\tif (size < OCMEM_MIN_ALLOC || !IS_ALIGNED(size, OCMEM_MIN_ALIGN))\n\t\treturn ERR_PTR(-EINVAL);\n'
     '\n\tif (ocmem->lumia_unusable) {\t/* Lumia */\n'
     '\t\tdev_err(ocmem->dev, "Lumia: OCMEM checks failed at probe: no allocation\\n");\n'
     '\t\treturn ERR_PTR(-ENODEV);\n\t}\n')

# 6. The SiP owner. qcom_scm_ocmem_lock() and qcom_scm_ocmem_unlock() (7.3.8 vmlinux: the qcom_scm_desc is
#    memset and .owner, at desc+0x60, is never set; qcom_scm_restore_sec_cfg() stores 2 there) send function id
#    0x00000f01/0x00000f02 on SMC-convention firmware: owner 0, "ARM architecture". The Lumia TZ dispatcher
#    (0x06d07890) looks the id up masked with 0x3f00ffff, finds nothing and answers -1, which Linux reports as
#    -EIO: GMEM tests 1 and 2. qcom_scm_ocmem_lock_available() builds the queried id with the SiP owner itself, so
#    it said "available". MSM8974 uses the legacy convention, where the owner does not exist, so upstream never
#    saw this. lumia_ocmem_scm() makes the call qcom_scm would make with the owner set, the way qcom_scm-smc.c
#    does it: SMC32 standard call 0x02000f0N, a1 = arginfo (n value arguments = n), a2.. = arguments, the QCOM a6
#    quirk, retried while TZ answers "interrupted" (1) or "busy" (-12). TZ's dispatcher answers status 0 when the
#    handler returned >= 0, else -2 with the handler's own error in a1 (lock handler 0x06d21358: -16 arguments,
#    -1 APU setup, -2 region mode, -18 overlap, -15 table full, -3 MPU setup).
edit('static void update_ocmem(struct ocmem *ocmem)\n',
     '/* Lumia: the SiP OCMEM call qcom_scm_ocmem_lock()/_unlock() should make (their .owner is 0); see patch-ocmem.py */\n'
     '#define LUMIA_SCM_INTERRUPTED\t1\n'
     '#define LUMIA_SCM_V2_EBUSY\t(-12)\n\n'
     'static int lumia_ocmem_scm(u32 cmd, u32 nargs, u32 a, u32 b, u32 c, u32 d, int *result)\n'
     '{\n'
     '\tconst unsigned long fid = ARM_SMCCC_CALL_VAL(ARM_SMCCC_STD_CALL, ARM_SMCCC_SMC_32,\n'
     '\t\t\t\t\t\t ARM_SMCCC_OWNER_SIP, (0x0f << 8) | cmd);\n'
     '\tstruct arm_smccc_quirk quirk = { .id = ARM_SMCCC_QUIRK_QCOM_A6 };\n'
     '\tstruct arm_smccc_res res;\n'
     '\tint busy = 0;\n\n'
     '\tdo {\n'
     '\t\tunsigned long a0 = fid;\n\n'
     '\t\tquirk.state.a6 = 0;\n'
     '\t\tdo {\n'
     '\t\t\tarm_smccc_smc_quirk(a0, nargs, a, b, c, d, quirk.state.a6, 0, &res, &quirk);\n'
     '\t\t\tif ((int)res.a0 == LUMIA_SCM_INTERRUPTED)\n'
     '\t\t\t\ta0 = res.a0;\n'
     '\t\t} while ((int)res.a0 == LUMIA_SCM_INTERRUPTED);\n'
     '\t\tif ((int)res.a0 != LUMIA_SCM_V2_EBUSY)\n'
     '\t\t\tbreak;\n'
     '\t\tmsleep(30);\n'
     '\t} while (++busy < 20);\n\n'
     '\t*result = (int)res.a1;\n'
     '\treturn (int)res.a0;\n'
     '}\n\n'
     'static void update_ocmem(struct ocmem *ocmem)\n')

edit('#include <linux/firmware/qcom/qcom_scm.h>\n',
     '#include <linux/firmware/qcom/qcom_scm.h>\n'
     '#include <linux/arm-smccc.h>\t/* Lumia */\n'
     '#include <linux/delay.h>\t/* Lumia */\n')

edit('\t\tret = qcom_scm_ocmem_lock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t  buf->offset, buf->len, WIDE_MODE);\n',
     '\t\tif (ocmem->config->lumia_checks) {\t/* Lumia: the SiP call (qcom_scm_ocmem_lock sends owner 0) */\n'
     '\t\t\tint tz = 0;\n\n'
     '\t\t\tret = lumia_ocmem_scm(1, 4, QCOM_SCM_OCMEM_GRAPHICS_ID, buf->offset, buf->len,\n'
     '\t\t\t\t\t      WIDE_MODE, &tz);\n'
     '\t\t\tdev_info(ocmem->dev, "Lumia: graphics %luK at offset 0x%lx: TrustZone SiP lock status %d, "\n'
     '\t\t\t\t "handler %d; region power 0x%04x 0x%04x 0x%04x 0x%04x\\n", buf->len / 1024,\n'
     '\t\t\t\t buf->offset, ret, tz, ' + psgsc('') + ');\n'
     '\t\t\tif (ret || tz)\n'
     '\t\t\t\tret = -EIO;\n'
     '\t\t} else {\n'
     '\t\t\tret = qcom_scm_ocmem_lock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t\t  buf->offset, buf->len, WIDE_MODE);\n'
     '\t\t}\n')

edit('\t\tret = qcom_scm_ocmem_unlock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t    buf->offset, buf->len);\n',
     '\t\tif (ocmem->config->lumia_checks) {\t/* Lumia: the SiP call (qcom_scm_ocmem_unlock sends owner 0) */\n'
     '\t\t\tint tz = 0;\n\n'
     '\t\t\tret = lumia_ocmem_scm(2, 3, QCOM_SCM_OCMEM_GRAPHICS_ID, buf->offset, buf->len, 0, &tz);\n'
     '\t\t\tdev_info(ocmem->dev, "Lumia: graphics unlock: TrustZone SiP status %d, handler %d\\n", ret, tz);\n'
     '\t\t\tif (ret || tz)\n'
     '\t\t\t\tret = -EIO;\n'
     '\t\t} else {\n'
     '\t\t\tret = qcom_scm_ocmem_unlock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t\t    buf->offset, buf->len);\n'
     '\t\t}\n')

edit('\tdev_info(dev, "%u ports, %u regions, %u macros, %sinterleaved\\n",\n',
     '\tif (ocmem->config->lumia_checks)\t/* Lumia */\n'
     '\t\tdev_info(dev, "Lumia: OCMEM hardware %lu.%lu.%lu, profile 0x%08lx, TrustZone lock %savailable, "\n'
     '\t\t\t "region power 0x%04x 0x%04x 0x%04x 0x%04x\\n",\n'
     '\t\t\t OCMEM_HW_VERSION_MAJOR(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)),\n'
     '\t\t\t OCMEM_HW_VERSION_MINOR(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)),\n'
     '\t\t\t OCMEM_HW_VERSION_STEP(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)), reg,\n'
     '\t\t\t qcom_scm_ocmem_lock_available() ? "" : "not ",\n'
     '\t\t\t ' + psgsc('') + ');\n'
     '\tdev_info(dev, "%u ports, %u regions, %u macros, %sinterleaved\\n",\n')

edit('\tplatform_set_drvdata(pdev, ocmem);\n\n\treturn 0;\n',
     '\t/* Lumia: MSM8992 checks; on failure the device stays bound (msm needs it) but never allocates */\n'
     '\tif (ocmem->config->lumia_checks) {\n'
     '\t\tunsigned long total = 0;\n\n'
     '\t\tfor (i = 0; i < ocmem->config->num_regions; i++)\n'
     '\t\t\ttotal += ocmem->regions[i].region_size;\n'
     '\t\tif (total != resource_size(ocmem->memory) || ocmem->num_macros != 16) {\n'
     '\t\t\tdev_err(dev, "Lumia: unexpected layout: regions add up to %luK, OCMEM is %lluK, %u macros (16 expected)\\n",\n'
     '\t\t\t\ttotal / 1024, (unsigned long long)resource_size(ocmem->memory) / 1024, ocmem->num_macros);\n'
     '\t\t\tocmem->lumia_unusable = true;\n'
     '\t\t} else if (!qcom_scm_ocmem_lock_available()) {\n'
     '\t\t\tdev_err(dev, "Lumia: no TrustZone OCMEM lock: the MPUs belong to TrustZone, no allocation\\n");\n'
     '\t\t\tocmem->lumia_unusable = true;\n'
     '\t\t} else {\n'
     '\t\t\tdev_info(dev, "Lumia: %u regions of %luK = %luK: layout as expected\\n",\n'
     '\t\t\t\t ocmem->config->num_regions, ocmem->regions[0].region_size / 1024, total / 1024);\n'
     '\t\t}\n'
     '\t}\n\n'
     '\tplatform_set_drvdata(pdev, ocmem);\n\n\treturn 0;\n')

# 5. The vendor allocation order (bullhead ocmem_sched.c process_allocate): restore_sec_cfg(5, 0), the TrustZone
#    lock, and only then the macros on. Upstream powers the macros first and never repeats restore_sec_cfg. GMEM
#    test 1 (2026-12-15) got lock = -EIO (TZ status -1). In the Lumia TZ, restore_sec_cfg(5) and the lock's first
#    step are the same function (0x06d212c0: if the MMSS_OCMEM_APU XPU is not enabled, set it up and reset TZ's
#    OCMEM lock table; -1 when that setup fails). Logging restore_sec_cfg(5) at probe and right before the lock tells
#    that step apart from the lock's later checks.
edit('\t\tret = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n\t\tif (ret) {\n',
     '\t\tret = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n'
     '\t\tif (ocmem->config->lumia_checks)\t/* Lumia */\n'
     '\t\t\tdev_info(dev, "Lumia: TrustZone restore_sec_cfg(5, 0) at probe = %d\\n", ret);\n'
     '\t\tif (ret) {\n')

edit('\tif (qcom_scm_restore_sec_cfg_available()) {\n\t\tdev_dbg(dev, "configuring scm\\n");\n',
     '\tif (ocmem->config->lumia_checks && !qcom_scm_restore_sec_cfg_available())\t/* Lumia */\n'
     '\t\tdev_info(dev, "Lumia: TrustZone restore_sec_cfg is not available\\n");\n'
     '\tif (qcom_scm_restore_sec_cfg_available()) {\n\t\tdev_dbg(dev, "configuring scm\\n");\n')

edit('\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n\n\tif (qcom_scm_ocmem_lock_available()) {\n',
     '\tif (!ocmem->config->lumia_checks) {\n'
     '\t\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n'
     '\t} else if (qcom_scm_restore_sec_cfg_available()) {\n'
     '\t\t/* Lumia: vendor order: restore_sec_cfg(5, 0), the lock, then the macros on (below) */\n'
     '\t\tint sec = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n\n'
     '\t\tdev_info(ocmem->dev, "Lumia: TrustZone restore_sec_cfg(5, 0) before the lock = %d\\n", sec);\n'
     '\t}\n\n'
     '\tif (qcom_scm_ocmem_lock_available()) {\n')

edit('\tdev_dbg(ocmem->dev, "using %ldK of OCMEM at 0x%08lx for client %d\\n",\n',
     '\tif (ocmem->config->lumia_checks) {\t/* Lumia: macros on once TrustZone has locked the range */\n'
     '\t\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n'
     '\t\tdev_info(ocmem->dev, "Lumia: graphics %luK locked, macros on: region power 0x%04x 0x%04x 0x%04x 0x%04x\\n",\n'
     '\t\t\t buf->len / 1024, ' + psgsc('') + ');\n'
     '\t}\n\n'
     '\tdev_dbg(ocmem->dev, "using %ldK of OCMEM at 0x%08lx for client %d\\n",\n')

edit('static const struct of_device_id ocmem_of_match[] = {\n',
     'static const struct ocmem_config ocmem_8992_config = {\t/* Lumia */\n'
     '\t.num_regions = 4,\n\t.macro_size = SZ_128K,\n\t.lumia_checks = true,\n};\n\n'
     'static const struct of_device_id ocmem_of_match[] = {\n'
     '\t{ .compatible = "qcom,msm8992-ocmem", .data = &ocmem_8992_config },\t/* Lumia */\n')

# 17. GPU clock test 3 (2026-12-16). The RPM sets the GPU core clock and the OCMEM GX clock as ONE clock, at the
#     higher of the two votes: clk2 id 1 = NPA /clk/oxili and clk2 id 2 = /clk/ocmem are the two resources of the
#     node /node/clk/ocmem, whose driver (RPM image 0x103020) programs one clock domain to max(oxili, ocmem).
#     On MSM8992 Linux never lowers /clk/ocmem: clk-smd-rpm lists ocmemgx only among the interconnect clocks
#     (bimc_pcnoc_snoc_cnoc_ocmem_icc_clks), sends every RPM clock its handoff value at probe (INT_MAX, raw, in
#     the active and the sleep set), and there is no MSM8992 interconnect driver to take it over. msm8992_clks has
#     no RPM_SMD_OCMEMGX_CLK entry, so this driver's "core" clock is NULL (devm_clk_get_optional, -ENOENT) and
#     its clk_set_rate(core_clk, 1000) and clk_prepare_enable() do nothing (test 3, first try: -ENODEV). So the
#     GPU has run at 600 MHz on every boot (GPU clock tests 1 and 2). Windows' DSDT votes /clk/ocmem = 1 kHz while
#     the GPU is active. ocmem.lumia_rpm_khz (write-only) sends the RPM the request clk-smd-rpm's handoff sends,
#     with another value: resource clk2 id 2, key "KHz", active and sleep set. Only 1 (Windows' vote) and
#     2147483647 (the handoff value, which puts the boot's state back) are accepted, and only when this node's
#     first clock is <&rpmcc RPM_SMD_OCMEMGX_CLK> on "qcom,rpmcc-msm8992" (the RPM handle is its parent's drvdata,
#     as clk-smd-rpm gets it).
edit('#include <linux/sizes.h>\n',
     '#include <linux/sizes.h>\n#include <linux/soc/qcom/smd-rpm.h>\t/* Lumia */\n')
edit('static int ocmem_dev_probe(struct platform_device *pdev)\n',
     'static struct ocmem *lumia_ocmem;\t/* Lumia: the MSM8992 instance, for lumia_rpm_khz */\n'
     '\n'
     'static int lumia_rpm_clk_vote(struct ocmem *ocmem, u32 type, u32 id, const char *name, unsigned long khz)\n'
     '{\n'
     '\tstruct { __le32 key, nbytes, value; } req;\n'
     '\tstruct of_phandle_args spec;\n'
     '\tstruct platform_device *rpmcc;\n'
     '\tstruct qcom_smd_rpm *rpm;\n'
     '\tint ret, ret2 = 0;\n'
     '\n'
     '\tret = of_parse_phandle_with_args(ocmem->dev->of_node, "clocks", "#clock-cells", 0, &spec);\n'
     '\tif (ret)\n'
     '\t\treturn ret;\n'
     '\tif (!of_device_is_compatible(spec.np, "qcom,rpmcc-msm8992") || spec.args_count != 1 ||\n'
     '\t    spec.args[0] != 34) {\t/* RPM_SMD_OCMEMGX_CLK */\n'
     '\t\tdev_err(ocmem->dev, "Lumia: the core clock is not RPM_SMD_OCMEMGX_CLK on qcom,rpmcc-msm8992: nothing sent\\n");\n'
     '\t\tof_node_put(spec.np);\n'
     '\t\treturn -ENODEV;\n'
     '\t}\n'
     '\trpmcc = of_find_device_by_node(spec.np);\n'
     '\tof_node_put(spec.np);\n'
     '\tif (!rpmcc)\n'
     '\t\treturn -ENODEV;\n'
     '\trpm = rpmcc->dev.parent ? dev_get_drvdata(rpmcc->dev.parent) : NULL;\n'
     '\tif (!rpm) {\n'
     '\t\tput_device(&rpmcc->dev);\n'
     '\t\treturn -ENODEV;\n'
     '\t}\n'
     '\treq.key = cpu_to_le32(QCOM_RPM_SMD_KEY_RATE);\n'
     '\treq.nbytes = cpu_to_le32(sizeof(u32));\n'
     '\treq.value = cpu_to_le32(khz);\n'
     '\tret = qcom_rpm_smd_write(rpm, QCOM_SMD_RPM_ACTIVE_STATE, type, id, &req, sizeof(req));\n'
     '\tif (!ret)\n'
     '\t\tret2 = qcom_rpm_smd_write(rpm, QCOM_SMD_RPM_SLEEP_STATE, type, id, &req, sizeof(req));\n'
     '\tput_device(&rpmcc->dev);\n'
     '\tdev_info(ocmem->dev, "Lumia: RPM %s = %lu kHz: active set %d, sleep set %d\\n", name, khz, ret, ret2);\n'
     '\treturn ret ? ret : ret2;\n'
     '}\n'
     '\n'
     'static int lumia_rpm_ocmem_vote(struct ocmem *ocmem, unsigned long khz)\n'
     '{\n'
     '\treturn lumia_rpm_clk_vote(ocmem, QCOM_SMD_RPM_MEM_CLK, 2, "/clk/ocmem (clk2 id 2)", khz);\n'
     '}\n'
     '\n'
     'static int lumia_rpm_khz_set(const char *val, const struct kernel_param *kp)\n'
     '{\n'
     '\tstruct ocmem *ocmem = READ_ONCE(lumia_ocmem);\n'
     '\tunsigned long khz;\n'
     '\tint ret;\n'
     '\n'
     '\tif (!ocmem)\n'
     '\t\treturn -ENODEV;\n'
     '\tret = kstrtoul(val, 0, &khz);\n'
     '\tif (ret)\n'
     '\t\treturn ret;\n'
     '\tif (khz != 1 && khz != INT_MAX)\n'
     '\t\treturn -EINVAL;\n'
     '\treturn lumia_rpm_ocmem_vote(ocmem, khz);\n'
     '}\n'
     '\n'
     'static const struct kernel_param_ops lumia_rpm_khz_ops = { .set = lumia_rpm_khz_set };\n'
     'module_param_cb(lumia_rpm_khz, &lumia_rpm_khz_ops, NULL, 0200);\n'
     'MODULE_PARM_DESC(lumia_rpm_khz, "Lumia: RPM /clk/ocmem vote in kHz (1, or 2147483647 = the boot value)");\n'
     '\n'
     'static int ocmem_dev_probe(struct platform_device *pdev)\n')
edit('\tplatform_set_drvdata(pdev, ocmem);\n\n\treturn 0;\n',
     '\tplatform_set_drvdata(pdev, ocmem);\n'
     '\tif (ocmem->config->lumia_checks)\t/* Lumia: lumia_rpm_khz */\n'
     '\t\tWRITE_ONCE(lumia_ocmem, ocmem);\n\n\treturn 0;\n')

# 18. GPU frequency scaling (2026-12-16). GPU clock test 3: with /clk/ocmem = 1 kHz the GPU runs at its own
#     vote (600/490/450/367/300/180 MHz measured exactly) and the RPM sets VDD_GFX per level (945 down to
#     700 mV); with the handoff value it runs at 600 MHz whatever it votes. Windows votes 1 kHz while the OCMEM
#     device is active. So on MSM8992 the probe sends 1 kHz (#17's request) once the device is set up, unless
#     ocmem.lumia_boot_vote=0 (lumia-display passes it when D:\linux\gpumax.flag exists: the GPU then stays at
#     600 MHz, as before). A failed request is logged and changes nothing else.
edit('static int ocmem_dev_probe(struct platform_device *pdev)\n',
     'static bool lumia_boot_vote = true;\t/* Lumia #18 */\n'
     'module_param(lumia_boot_vote, bool, 0444);\n'
     'MODULE_PARM_DESC(lumia_boot_vote, "Lumia: send the RPM /clk/ocmem = 1 kHz at probe on MSM8992 (lets the GPU clock follow its own vote)");\n'
     '\n'
     'static int ocmem_dev_probe(struct platform_device *pdev)\n')
edit('\t\tWRITE_ONCE(lumia_ocmem, ocmem);\n\n\treturn 0;\n',
     '\t\tWRITE_ONCE(lumia_ocmem, ocmem);\n'
     '\tif (ocmem->config->lumia_checks) {\t/* Lumia #18 */\n'
     '\t\tif (lumia_boot_vote)\n'
     '\t\t\tlumia_rpm_ocmem_vote(ocmem, 1);\n'
     '\t\telse\n'
     '\t\t\tdev_info(dev, "Lumia: lumia_boot_vote=0: RPM /clk/ocmem left at the boot value (GPU at 600 MHz)\\n");\n'
     '\t}\n'
     '\n\treturn 0;\n')

# 19. Bus clock test (2026-12-16, after GPU power management). clk-smd-rpm's handoff also leaves every other RPM
#     clock at INT_MAX (active and sleep set), and nothing lowers them: no MSM8992 interconnect provider, no
#     consumers. RPM image: clk1 id 0/1/2/3 = NPA /clk/pnoc, /clk/snoc, /clk/cnoc, /clk/mmnoc_ahb; clk2 id 0 =
#     /clk/bimc; "ipa" id 0 = /clk/ipa; "ce" id 0/1 = /clk/ce1, /clk/ce2 (resource setup at 0x10247a). Its clock
#     tables (DAL props 0x198590: gcc_sys_noc_axi_clk, gcc_cfg_noc_ahb_clk, gcc_periph_noc_ahb_clk,
#     mmss_mmssnoc_ahb_clk, gcc_ipa_clk, gcc_ce1/2_clk; the DDR plan at 0x191748) give the levels below, so the
#     handoff puts SNOC at 240 MHz, the top CX corner. ocmem.lumia_rpm_bus (write-only) takes "NAME KHZ" and sends
#     #17's request (key "KHz", active and sleep set) to that resource. Only the RPM's own levels and 2147483647
#     (the handoff value) are accepted: never 0 (a bus clock off). Same RPM handle check as #17.
edit('static int ocmem_dev_probe(struct platform_device *pdev)\n',
     'static const struct lumia_rpm_bus {\t/* Lumia #19 */\n'
     '\tconst char *name, *res;\n'
     '\tu32 type, id;\n'
     '\tu32 khz[10];\t/* the RPM\'s levels, 0-terminated */\n'
     '} lumia_rpm_buses[] = {\n'
     '\t{ "pnoc", "/clk/pnoc (clk1 id 0)", QCOM_SMD_RPM_BUS_CLK, 0, { 19200, 37500, 50000, 75000, 100000 } },\n'
     '\t{ "snoc", "/clk/snoc (clk1 id 1)", QCOM_SMD_RPM_BUS_CLK, 1,\n'
     '\t  { 19200, 50000, 100000, 150000, 171430, 200000, 240000 } },\n'
     '\t{ "cnoc", "/clk/cnoc (clk1 id 2)", QCOM_SMD_RPM_BUS_CLK, 2, { 19200, 37500, 75000 } },\n'
     '\t{ "mmnoc_ahb", "/clk/mmnoc_ahb (clk1 id 3)", QCOM_SMD_RPM_BUS_CLK, 3, { 19200, 40000, 60000, 80000 } },\n'
     '\t{ "bimc", "/clk/bimc (clk2 id 0)", QCOM_SMD_RPM_MEM_CLK, 0,\n'
     '\t  { 100000, 150000, 200000, 300000, 460800, 547200, 691200, 777600, 931200 } },\n'
     '\t{ "ipa", "/clk/ipa (ipa id 0)", QCOM_SMD_RPM_IPA_CLK, 0, { 19200, 37500, 75000, 150000 } },\n'
     '\t{ "ce1", "/clk/ce1 (ce id 0)", QCOM_SMD_RPM_CE_CLK, 0, { 19200, 42860, 85710, 171430 } },\n'
     '\t{ "ce2", "/clk/ce2 (ce id 1)", QCOM_SMD_RPM_CE_CLK, 1, { 19200, 42860, 85710, 171430 } },\n'
     '};\n'
     '\n'
     'static int lumia_rpm_bus_set(const char *val, const struct kernel_param *kp)\n'
     '{\n'
     '\tstruct ocmem *ocmem = READ_ONCE(lumia_ocmem);\n'
     '\tconst struct lumia_rpm_bus *b;\n'
     '\tchar name[16];\n'
     '\tunsigned long khz;\n'
     '\tint i, j;\n'
     '\n'
     '\tif (!ocmem)\n'
     '\t\treturn -ENODEV;\n'
     '\tif (sscanf(val, "%15s %lu", name, &khz) != 2)\n'
     '\t\treturn -EINVAL;\n'
     '\tfor (i = 0; i < ARRAY_SIZE(lumia_rpm_buses); i++) {\n'
     '\t\tb = &lumia_rpm_buses[i];\n'
     '\t\tif (strcmp(name, b->name))\n'
     '\t\t\tcontinue;\n'
     '\t\tfor (j = 0; j < ARRAY_SIZE(b->khz) && b->khz[j]; j++)\n'
     '\t\t\tif (khz == b->khz[j])\n'
     '\t\t\t\tbreak;\n'
     '\t\tif (khz != INT_MAX && (j == ARRAY_SIZE(b->khz) || !b->khz[j]))\n'
     '\t\t\treturn -EINVAL;\n'
     '\t\treturn lumia_rpm_clk_vote(ocmem, b->type, b->id, b->res, khz);\n'
     '\t}\n'
     '\treturn -EINVAL;\n'
     '}\n'
     '\n'
     'static const struct kernel_param_ops lumia_rpm_bus_ops = { .set = lumia_rpm_bus_set };\n'
     'module_param_cb(lumia_rpm_bus, &lumia_rpm_bus_ops, NULL, 0200);\n'
     'MODULE_PARM_DESC(lumia_rpm_bus, "Lumia: \\"NAME KHZ\\": RPM vote for pnoc, snoc, cnoc, mmnoc_ahb, bimc, ipa, ce1 or ce2 (its levels, or 2147483647 = the boot value)");\n'
     '\n'
     'static int ocmem_dev_probe(struct platform_device *pdev)\n')

open(path, 'w', encoding='utf-8').write(src)
print('patch-ocmem: 22 edits applied')
