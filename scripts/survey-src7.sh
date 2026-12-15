#!/bin/bash
# Read-only survey of the 7.3.8 msm driver: MDP5 rev table, UBWC use, DSI PLL source selection.
K=/tmp/lumia-ksrc/linux-7.3.8
M=$K/drivers/gpu/drm/msm
echo "== root compatible of the test DTB"
dtc -I dtb -O dts /mnt/c/Users/USER/Desktop/LumiaLinux/out/dtbs/talkman-display.dtb 2>/dev/null | grep -m2 -E '^\s*(compatible|model)'
echo "== mdp5_cfg_init revision handling"
grep -n -A30 '^struct mdp5_cfg_handler \*mdp5_cfg_init' $M/disp/mdp5/mdp5_cfg.c | grep -n -E 'major|minor|revision|cfg_handlers|DRM_DEV_ERROR|goto' | head
echo "== msm8x94_config"
awk '/^static const struct mdp5_cfg_hw msm8x94_config/,/^};/' $M/disp/mdp5/mdp5_cfg.c
echo "== UBWC in msm_mdss.c"
grep -n -B4 -A6 -E 'ubwc_config_get_data|UBWC config' $M/msm_mdss.c | head -60
echo "== msm_mdss probe: compatible table"
grep -n -A30 'static const struct of_device_id mdss_dt_match' $M/msm_mdss.c | head -40
echo "== kms vm init"
grep -rn -B3 -A25 'no IOMMU, bailing' $M | head -50
echo "== dsi host set_src_pll"
grep -n -A40 '^int msm_dsi_host_set_src_pll' $M/dsi/dsi_host.c
echo "== phy get clk provider"
grep -n -A20 '^int msm_dsi_phy_get_clk_provider' $M/dsi/phy/dsi_phy.c
echo "== 20nm phy cfg"
grep -n -A25 'msm_dsi_phy_cfg dsi_phy_20nm_cfgs' $M/dsi/phy/dsi_phy_20nm.c
echo "== phy probe pll_init branch"
grep -n -B3 -A20 'pll_init' $M/dsi/phy/dsi_phy.c | head -50
