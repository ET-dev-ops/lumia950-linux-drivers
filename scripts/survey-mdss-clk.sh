#!/bin/bash
# Read-only: mmcc-msm8994 mdss branch clocks, and qcom_iommu runtime-PM/clock handling.
f=/tmp/lumia-ksrc/linux-7.3.8/drivers/clk/qcom/mmcc-msm8994.c
for c in mdss_ahb_clk mdss_axi_clk mmss_misc_ahb_clk mdss_mdp_clk; do
  n=$(grep -n "^static struct clk_branch $c = {" $f | cut -d: -f1); echo "== $c (line $n)"; sed -n "${n},$((n+18))p" $f
done
echo "== gdsc mdss"; grep -n -A12 'static struct gdsc mdss_gdsc' $f
i=/tmp/lumia-ksrc/linux-7.3.8/drivers/iommu/arm/arm-smmu/qcom_iommu.c
echo "== qcom_iommu pm/clk"; grep -n -E 'pm_runtime|clk_bulk|autosuspend' $i
