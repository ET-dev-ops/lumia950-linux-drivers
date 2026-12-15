#!/bin/bash
cd /tmp/lumia-downstream || exit 1
for f in msm-iommu-v1.dtsi msm-iommu-v2.dtsi; do
    curl -fsSL --max-time 60 -o bh_$f "https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0/arch/arm/boot/dts/qcom/$f" && echo "got $f"
done
grep -n -A14 'kgsl_iommu: qcom,iommu' bh_msm-iommu-v*.dtsi | grep -E 'iommu@|compatible|reg |interrupts|label'
grep -n -A6 'ctx@fdb1[89a]000' bh_msm-iommu-v*.dtsi | grep -E 'ctx@|reg|interrupts|label'
grep -n -A6 'mdp_iommu: qcom,iommu' bh_msm-iommu-v*.dtsi | grep -E 'iommu@|reg '
