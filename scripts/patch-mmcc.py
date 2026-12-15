"""Patch mmcc-msm8994.c (copy in the build dir) so probe does not reconfigure a PLL the bootloader left running.

Upstream probe calls clk_alpha_pll_configure() on MMPLL0/1/3/5 with a config whose l/alpha/config_ctl are 0;
that writes L=0 into MMPLL0 while it clocks the display controller. The patched probe skips any PLL whose
MODE register shows LOCK_DET (bit 31).
It also marks MDSS_AHB/MDSS_AXI/MMSS_MISC_AHB critical and MDSS_GDSC always-on (see test 22 below).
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
open(path, 'w').write(src)
print("patched", path)
