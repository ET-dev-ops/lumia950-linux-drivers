#!/bin/bash
# Read-only survey: DSI cfg/io_start matching, PLL source selection, MDP version read, UBWC lookup.
K=/tmp/lumia-ksrc/linux-7.3.8
M=$K/drivers/gpu/drm/msm
echo "== dsi_cfg.c 8994"
grep -n -B2 -A22 'msm8994_dsi_cfg = ' $M/dsi/dsi_cfg.c
grep -n -E 'V1_3|8994|io_start' $M/dsi/dsi_cfg.c $M/dsi/dsi_cfg.h | head -20
echo "== dsi host id from io_start"
grep -n -B3 -A20 'dsi_host_get_id\|static int dsi_get_id' $M/dsi/dsi_host.c | head -40
echo "== phy id from io_start"
grep -n -B3 -A15 'dsi_phy_get_id' $M/dsi/phy/dsi_phy.c | head -30
echo "== who uses the PHY clock provider"
grep -rn -E 'get_clk_provider|provided_clocks|set_src_pll|byte_clk_src|pixel_clk_src' $M/dsi/*.c | head -30
echo "== mdp hw revision read"
grep -n -B2 -A12 'static void read_mdp_hw_revision' $M/disp/mdp5/mdp5_kms.c
echo "== ubwc_config get_data"
grep -n -A20 'qcom_ubwc_config_get_data' /tmp/lumia-ksrc/extra/ubwc_config.c
echo "== mdss_phys vbif in mdp5"
grep -rn -E '"vbif_phys"|"mdss_phys"|"mdp_phys"' $M | head
