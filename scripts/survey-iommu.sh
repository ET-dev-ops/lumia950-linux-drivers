#!/bin/bash
O=/tmp/lumia-downstream; cd $O
sed -n '16,50p;100,130p' bh_msm8992-iommu.dtsi
echo "===== GPU (kgsl) iommu"; sed -n '258,345p' bh_msm8992-iommu.dtsi
echo "===== upstream qcom_iommu.c (v7.3.8)"
mkdir -p /tmp/lumia-ksrc/extra && cd /tmp/lumia-ksrc/extra
curl -fsSL --max-time 60 -o qcom_iommu.c \
  'https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain/drivers/iommu/arm/arm-smmu/qcom_iommu.c?h=v7.3.8'
wc -l qcom_iommu.c
grep -n -E 'compatible|qcom_scm_|secure|sec_id|"iface"|"bus"|"tbu"|clk_bulk|of_property_read' qcom_iommu.c | head -40
