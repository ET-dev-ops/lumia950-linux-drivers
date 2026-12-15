#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; cd $K || exit 1
D=arch/arm64/boot/dts/qcom
echo "== mmcc node"; sed -n '1040,1100p' $D/msm8994.dtsi
echo "== msm8992.dtsi"; sed -n '1,60p' $D/msm8992.dtsi
echo "== dsi_cfg 8994 regulators"; sed -n '78,100p' drivers/gpu/drm/msm/dsi/dsi_cfg.c
echo "== mdp5 of_match"; grep -n -B2 -A12 'mdp5_dt_match\[\]' drivers/gpu/drm/msm/disp/mdp5/mdp5_kms.c
echo "== mdss of_match"; grep -n -A20 'mdss_dt_match\[\]' drivers/gpu/drm/msm/msm_mdss.c | head -30
echo "== dsi phy 20nm compat"; grep -rn '"qcom,dsi-phy-20nm"' drivers/gpu/drm/msm/dsi/phy/
echo "== dsi ctrl compat"; grep -n -A10 'dt_match\[\]' drivers/gpu/drm/msm/dsi/dsi.c
echo "== dsi phy regulators 20nm"; grep -n -B3 -A12 'dsi_phy_20nm_cfgs' drivers/gpu/drm/msm/dsi/phy/dsi_phy_20nm.c | head -40
echo "== a4xx catalog"; sed -n '1,80p' drivers/gpu/drm/msm/adreno/a4xx_catalog.c
