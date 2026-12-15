#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; cd $K || exit 1
mkdir -p /mnt/c/Users/USER/Desktop/LumiaLinux/firmware/qcom
cp /tmp/lumia-fw/a420_p*.fw /mnt/c/Users/USER/Desktop/LumiaLinux/firmware/qcom/
B=Documentation/devicetree/bindings/display/msm
ls $B
echo "== mdss example"; sed -n '/^examples/,$p' $B/qcom,mdss.yaml | head -120
echo "== 20nm phy example"; sed -n '/^examples/,$p' $B/dsi-phy-20nm.yaml
echo "== dsi clocks for 8994"; grep -n -B2 -A25 'msm8994' $B/dsi-controller-main.yaml | head -60
echo "== gpu example a4xx"; grep -n -A40 'examples' $B/gpu.yaml | head -60
echo "== 8994 dtsi: smmu/iommu/rpm regulators/interconnect"; grep -n -E 'iommu|smmu|interconnect|pm8994_l(2|12|14|28)|lab|ibb|pmi8994' arch/arm64/boot/dts/qcom/msm8994.dtsi arch/arm64/boot/dts/qcom/msm8994-msft-lumia-octagon.dtsi | head -40
