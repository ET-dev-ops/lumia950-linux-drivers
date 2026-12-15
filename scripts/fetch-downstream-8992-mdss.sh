#!/bin/bash
# Read-only reference: vendor MSM8992 MDSS / DSI / PLL device tree (LineageOS bullhead = MSM8992).
cd /tmp/lumia-downstream || exit 1
R=https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0/arch/arm/boot/dts/qcom
for f in msm8992-mdss.dtsi msm8992-mdss-pll.dtsi; do
    curl -fsSL --max-time 60 -o bh_$f "$R/$f" && echo "got $f ($(wc -l < bh_$f) lines)"
done
grep -n -E 'qcom,mdss_(mdp|dsi)@|qcom,mdss_dsi_pll@|reg = |reg-names|interrupts|cell-index|compatible|qcom,mdss-(intf|ctl|pingpong|mixer-intf)-off' bh_msm8992-mdss.dtsi bh_msm8992-mdss-pll.dtsi | head -60
K=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
echo "== mdp5 revision table"; grep -n -E '\.revision = ' $K/disp/mdp5/mdp5_cfg.c
