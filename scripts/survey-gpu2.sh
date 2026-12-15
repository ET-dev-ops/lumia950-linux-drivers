#!/bin/bash
# Read-only: GPU clocks/GDSCs in mmcc-msm8994, rpmpd domains, pmi8994 regulators, IOMMU driver config.
K=/tmp/lumia-ksrc/linux-7.3.8
echo "== mmcc-msm8994 GPU clocks and GDSCs"
f=$(find $K /mnt/c/Users/USER/Desktop/LumiaLinux/kernel -name 'mmcc-msm8994.c' 2>/dev/null | head -1); echo "src: $f"
grep -n -E '\[(GPU|OXILI|FD_|OCMEM)[A-Z0-9_]*\]|static struct gdsc [a-z_]+ =|\.name = "(gpu|oxili|ocmem)' $f | head -40
echo "== dt-bindings ids"
h=$(find $K /mnt/c/Users/USER/Desktop/LumiaLinux/kernel -path '*dt-bindings/clock/qcom,mmcc-msm8994.h' 2>/dev/null | head -1); echo "hdr: $h"
grep -n -E 'GPU|OXILI|OCMEM|GDSC' $h | head -30
echo "== rpmpd msm8994"
grep -rn -A12 'msm8994_rpmpds\[\]' $K/drivers/pmdomain/qcom/rpmpd.c 2>/dev/null | head -16
echo "== DTB: power-controller, pmi8994 rpm regulators, ocmem, gcc gpu clocks"
D=/tmp/talkman-display.dts
grep -n -A6 'power-controller {' $D | head -10
sed -n '/regulators-1 {/,/^\t\t\t\t};/p' $D | grep -n -E '^\s+[a-z0-9]+ \{|regulator-name|min-micro|max-micro' | head -20
grep -n -B2 -A14 'msm8974-ocmem' $D | head -24
echo "== kernel config: IOMMU / ocmem / rpmpd"
c=$(find /mnt/c/Users/USER/Desktop/LumiaLinux/kernel /tmp/lumia-hdr -maxdepth 3 -name 'config*' -o -maxdepth 3 -name '.config' 2>/dev/null | head -3); echo "configs: $c"
for x in $c; do grep -E '^CONFIG_(QCOM_IOMMU|ARM_SMMU|QCOM_OCMEM|QCOM_RPMPD|MSM_MMCC_8994|INTERCONNECT_QCOM_MSM8994|INTERCONNECT_QCOM|DRM_MSM_GPU|QCOM_SCM)[A-Z0-9_]*=' $x; done | sort -u
