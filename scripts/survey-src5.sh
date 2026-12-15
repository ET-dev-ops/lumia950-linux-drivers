#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; cd $K/drivers/gpu/drm/msm || exit 1
echo "== vram / no-iommu paths"; grep -rn -i -E 'vram|no iommu|without iommu|use_mmu|memory protection' --include=*.c . | head -30
echo "== 8994 lumia octagon: regulators used by display (l2 l12 l14 l28, lab/ibb)"
D=$K/arch/arm64/boot/dts/qcom
grep -n -E 'pm8994_l(2|12|14|28)|vreg_l(2|12|14|28)|lab|ibb|regulator-name' $D/msm8994-msft-lumia-octagon.dtsi | head -40
echo "== talkman dts"; cat $D/msm8992-msft-lumia-octagon-talkman.dts | head -60
echo "== pmi8994 lab/ibb/wled"; grep -n -E 'lab|ibb|wled' $D/pmi8994.dtsi
echo "== 20nm phy binding"; ls $K/Documentation/devicetree/bindings/display/msm/ | grep -i phy; ls $K/Documentation/devicetree/bindings/phy 2>/dev/null | grep -i dsi
