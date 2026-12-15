#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; M=$K/drivers/gpu/drm/msm; cd $M || exit 1
echo "== dsi_host clk init"; sed -n '200,360p' dsi/dsi_host.c | grep -n -E 'msm_clk_get|devm_clk_get|if \(|cfg_hnd|major|minor|return' | head -50
echo "== dual dsi props"; grep -rn -E '"qcom,[a-z-]*dsi[a-z-]*"' dsi/*.c | head
echo "== mdp5 port mapping"; grep -n -B3 -A20 'static int mdp5_init_interface\|of_graph_get_remote_node\|get_dsi_id_from_intf' disp/mdp5/mdp5_kms.c | grep -E 'of_graph|intf->num|port|case' | head -20
echo "== mdp5 clocks"; grep -n -E 'get_clk\(|msm_clk_get|devm_clk_get' disp/mdp5/mdp5_kms.c | head
echo "== mdss clocks/regs"; grep -n -E 'devm_clk_bulk_get|reg-names|"mdss|"vbif|platform_get_resource_byname|msm_ioremap' msm_mdss.c | head
echo "== phy probe clocks/props"; sed -n '613,720p' dsi/phy/dsi_phy.c | grep -n -E 'clk|of_|regulator|reg|name' | head -30
echo "== 20nm phy enable"; sed -n '1,130p' dsi/phy/dsi_phy_20nm.c | grep -n -E 'write|reset|PLL|static' | head -40
echo "== msm8994 dsi version"; grep -n -E 'V1_3|8994' dsi/dsi_cfg.c dsi/dsi_cfg.h | head
D=$K/arch/arm64/boot/dts/qcom
echo "== display regulators in octagon dtsi"; for r in l2 l12 l14 l28; do grep -n -A8 "vreg_${r}a_[0-9p]*: ${r} {" $D/msm8994-msft-lumia-octagon.dtsi; done
echo "== pmi8994 regulators-1 (s2?)"; sed -n '825,860p' $D/msm8994-msft-lumia-octagon.dtsi
echo "== tlmm mdp_vsync"; grep -n -i 'mdp_vsync\|vsync' $K/drivers/pinctrl/qcom/pinctrl-msm8994.c 2>/dev/null | head -5
