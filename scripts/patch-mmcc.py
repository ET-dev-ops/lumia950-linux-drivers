"""Patch mmcc-msm8994.c (copy in the build dir) so probe does not reconfigure a PLL the bootloader left running.

Upstream probe calls clk_alpha_pll_configure() on MMPLL0/1/3/5 with a config whose l/alpha/config_ctl are 0;
that writes L=0 into MMPLL0 while it clocks the display controller. The patched probe skips any PLL whose
MODE register shows LOCK_DET (bit 31).
It also marks MDSS_AHB/MDSS_AXI/MMSS_MISC_AHB critical and MDSS_GDSC always-on (see test 22 below), and starts
VENUS_CORE0/1_GDSC in software mode (HW_CTRL_TRIGGER, video test 1), and registers vcodec0_clk_src, which
upstream leaves out of the clocks array (video test 3).
"""
import sys

path = sys.argv[1]
src = open(path).read()
old = """	clk_alpha_pll_configure(&mmpll0_early, regmap, &mmpll_p_config);
	clk_alpha_pll_configure(&mmpll1_early, regmap, &mmpll_p_config);
	clk_alpha_pll_configure(&mmpll3_early, regmap, &mmpll_p_config);
	clk_alpha_pll_configure(&mmpll5_early, regmap, &mmpll_p_config);
"""
new = """	lumia_configure_if_unlocked(&pdev->dev, &mmpll0_early, regmap, "mmpll0");
	lumia_configure_if_unlocked(&pdev->dev, &mmpll1_early, regmap, "mmpll1");
	lumia_configure_if_unlocked(&pdev->dev, &mmpll3_early, regmap, "mmpll3");
	lumia_configure_if_unlocked(&pdev->dev, &mmpll5_early, regmap, "mmpll5");
"""
helper = """
/* Lumia: leave PLLs the bootloader left locked alone (they clock the running display). */
static void lumia_configure_if_unlocked(struct device *dev, struct clk_alpha_pll *pll,
					struct regmap *regmap, const char *name)
{
	u32 mode = 0;

	regmap_read(regmap, pll->offset, &mode);
	if (mode & BIT(31)) {
		dev_info(dev, "%s locked by bootloader (mode %08x): not reconfigured\\n", name, mode);
		return;
	}
	clk_alpha_pll_configure(pll, regmap, &mmpll_p_config);
}

static int mmcc_msm8994_probe(struct platform_device *pdev)
"""
assert src.count(old) == 1, "configure block not found"
assert src.count("static int mmcc_msm8994_probe(struct platform_device *pdev)\n") == 1
src = src.replace(old, new)
src = src.replace("\nstatic int mmcc_msm8994_probe(struct platform_device *pdev)\n", helper, 1)

# Test 22: keep the display's bus/register clocks and power domain on for good. In test 21 the bootloader
# pipeline froze ~50 ms after this driver probed, and before msm loaded MDSS_AHB/MDSS_AXI read CLK_OFF:
# a consumer (the MDP IOMMU's runtime-PM get/put) gated them while the MDP had AXI fetches in flight,
# which leaves the MDP bus master hung even after msm turns the clocks back on.
# Test 23: the same for the MDP core, vsync and DSI link clocks. Test 22 kept the bootloader pipeline alive
# until msm probed, then msm's mdss/DPU/DSI runtime-PM get/put cycles at probe (19.57-19.65 s) gated
# MDSS_MDP etc. mid-fetch and the console froze at 19.69 s; msm's own frames then stalled after a partial fetch.
for name in ("mdss_ahb_clk", "mdss_axi_clk", "mmss_misc_ahb_clk",
             "mdss_mdp_clk", "mdss_vsync_clk", "mdss_byte0_clk", "mdss_byte1_clk",
             "mdss_pclk0_clk", "mdss_pclk1_clk", "mdss_esc0_clk", "mdss_esc1_clk"):
    i = src.index('.name = "%s",' % name)
    j = src.index(".flags = CLK_SET_RATE_PARENT,", i)
    assert j - i < 200, name
    src = src[:j] + ".flags = CLK_SET_RATE_PARENT | CLK_IS_CRITICAL," + src[j + len(".flags = CLK_SET_RATE_PARENT,"):]
gd_old = """		.name = "mdss_gdsc",
	},
	.pwrsts = PWRSTS_OFF_ON,
"""
assert src.count(gd_old) == 1, "mdss_gdsc block not found"
src = src.replace(gd_old, gd_old + "\t.flags = ALWAYS_ON,\n")

# Video test 1 (2026-12-20): with HW_CTRL, gdsc_enable hands VENUS_CORE0/1_GDSC to hardware control at once; with no
# Venus firmware running the hardware keeps the core collapsed and venus0_core0_vcodec_clk stays "stuck at 'off'"
# (probe -16, before any TrustZone call). The vendor MSM8992 driver (bullhead venus_hfi.c; DT qcom,support-hw-trigger
# on gdsc_venus_core0/1) enables them in software mode, turns the clocks on, loads the firmware and only then hands
# them to hardware. HW_CTRL_TRIGGER is upstream's flag for that: the GDSC starts in software mode and a consumer may
# switch it with dev_pm_genpd_set_hwmode(). Both GDSCs are off at boot, so nothing changes until Venus loads.
for name in ("venus_core0_gdsc", "venus_core1_gdsc"):
    i = src.index('.name = "%s",' % name)
    j = src.index(".flags = HW_CTRL,", i)
    assert j - i < 120 and src.index("};", i) > j, name
    src = src[:j] + ".flags = HW_CTRL_TRIGGER," + src[j + len(".flags = HW_CTRL,"):]

# Video test 3 (2026-12-20): upstream defines vcodec0_clk_src (RCG at 0x1000) but never puts it in
# mmcc_msm8994_clocks[] and the dt-bindings header has no index for it. The Venus branch clocks
# (venus0_vcodec0/core0/core1) name it as their parent, so they stay orphans: their rate reads 0 and
# clk_set_rate(133.33 MHz) on them rounds to 0 and returns 0 without touching the hardware. In video
# test 2 the core ran on whatever the RCG held from reset and decoding stalled. Register it under a
# private index past the header's highest one. Registering only reads CFG/CMD; the first write is the
# Venus driver's clk_set_rate at video load.
import os, re
hdr = os.path.join(os.path.dirname(path), "include/dt-bindings/clock/qcom,mmcc-msm8994.h")
top = max(int(n) for n in re.findall(r"^#define\s+\w+\s+(\d+)\s*$", open(hdr).read(), re.M))
assert top == 126, "dt-bindings highest index changed: %d" % top
assert "VCODEC0_CLK_SRC" not in open(hdr).read()
arr_old = """	[VENUS0_CORE2_VCODEC_CLK] = &venus0_core2_vcodec_clk.clkr,
};

static struct gdsc *mmcc_msm8994_gdscs[] = {
"""
arr_new = """	[VENUS0_CORE2_VCODEC_CLK] = &venus0_core2_vcodec_clk.clkr,
	[LUMIA_VCODEC0_CLK_SRC] = &vcodec0_clk_src.clkr,
};

static struct gdsc *mmcc_msm8994_gdscs[] = {
"""
assert src.count(arr_old) == 1, "clocks array end not found"
assert src.count("&vcodec0_clk_src.clkr,") == 0, "vcodec0_clk_src already registered"
src = src.replace(arr_old, arr_new)
decl = "static struct clk_regmap *mmcc_msm8994_clocks[] = {\n"
assert src.count(decl) == 1, "clocks array not found"
src = src.replace(decl, "/* Lumia: private index, not in dt-bindings (highest there is FD_AHB_CLK = 126). */\n"
                  "#define LUMIA_VCODEC0_CLK_SRC 127\n"
                  "static_assert(LUMIA_VCODEC0_CLK_SRC > FD_AHB_CLK && LUMIA_VCODEC0_CLK_SRC > AHB_CLK_SRC);\n\n"
                  + decl)
open(path, 'w').write(src)
print("patched", path)
