#!/bin/bash
# Read-only reference: vendor (LineageOS bullhead, MSM8992) IOMMU/SMMU device-tree sources.
O=/tmp/lumia-downstream; mkdir -p $O; cd $O
R=https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0/arch/arm/boot/dts/qcom
for f in msm8994-iommu.dtsi msm8992-iommu.dtsi msm-arm-smmu-8994.dtsi msm-arm-smmu-8992.dtsi msm8994-iommu-domains.dtsi msm8992-iommu-domains.dtsi; do
    curl -fsSL --max-time 60 -o bh_$f "$R/$f" && echo "got $f ($(wc -l < bh_$f) lines)" || rm -f bh_$f
done
grep -n -E 'include' LineageOS_android_kernel_lge_bullhead_msm8992.dtsi | head -30
