#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8
cd $K || exit 1
D=arch/arm64/boot/dts/qcom
echo "== msm8994.dtsi: display/gpu/clock nodes"; grep -n -E "mmcc|mdss|mdp|dsi|gpu|adreno|ocmem|iommu|smmu|clock-controller@" $D/msm8994.dtsi | head -40
echo "== msm8992.dtsi"; grep -n -E "mmcc|mdss|gpu|adreno|compatible" $D/msm8992.dtsi | head
echo "== talkman dts"; grep -n -E "mdss|panel|dsi|gpu|status" $D/msm8992-msft-lumia-octagon-talkman.dts | head
echo "== mdp5 cfg"; grep -n -E "8x94|8994|8992" drivers/gpu/drm/msm/disp/mdp5/mdp5_cfg.c | head
echo "== dsi cfg"; grep -n -E "8994|8992" drivers/gpu/drm/msm/dsi/dsi_cfg.c drivers/gpu/drm/msm/dsi/phy/*.c | head
echo "== adreno a4xx"; grep -rn -E "ADRENO_CHIP_IDS\(0x0401|0x0402|0x0403|0x0405|a418|418" drivers/gpu/drm/msm/adreno/*.c | head -20
echo "== mmcc 8994 compat"; grep -n -E "compatible|8992" drivers/clk/qcom/mmcc-msm8994.c | head
echo "== mmcc Kconfig"; grep -n -A6 "MSM_MMCC_8994" drivers/clk/qcom/Kconfig
