#!/bin/bash
# Build ubwc_config.ko (drivers/soc/qcom/ubwc_config.c, Linux 7.3.8) with MSM8992/MSM8994 entries
# (no UBWC, like msm8974). Without them msm-mdss fails "Couldn't find UBWC config data" (-EINVAL).
set -eu
S=/tmp/lumia-ubwc
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
L=/mnt/c/Users/USER/Desktop/LumiaLinux
rm -rf $S && mkdir -p $S
cp /tmp/lumia-ksrc/extra/ubwc_config.c $S/
python3 -I - $S/ubwc_config.c <<'EOF'
import sys
p = sys.argv[1]
s = open(p).read()
old = '\t{ .compatible = "qcom,msm8996", .data = &ubwc_1_0_hbb15 },\n'
assert s.count(old) == 1, 'anchor not found'
s = s.replace(old, '\t{ .compatible = "qcom,msm8992", .data = &no_ubwc_data },\t/* Lumia */\n'
                   '\t{ .compatible = "qcom,msm8994", .data = &no_ubwc_data },\t/* Lumia */\n' + old)
open(p, 'w').write(s)
print('patched ubwc_config.c')
EOF
echo 'obj-m += ubwc_config.o' > $S/Makefile
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 modules 2>&1 \
    | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using|^  (CC|LD|GEN|MODPOST)' || true
cd $S
modinfo ubwc_config.ko | grep -E '^(vermagic|depends|name)'
REF=$(ls $L/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/soc/qcom/ubwc_config.ko*)
cp $REF /tmp/ubwc-ref.ko
aarch64-linux-gnu-readelf -S -W ubwc_config.ko | grep 'linkonce.this_module'
aarch64-linux-gnu-readelf -S -W /tmp/ubwc-ref.ko | grep 'linkonce.this_module'
for s in $(aarch64-linux-gnu-nm -u ubwc_config.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $B/Module.symvers || echo "  UNRESOLVED: $s"
done
diff <(aarch64-linux-gnu-nm ubwc_config.ko | awk '$3 ~ /^__ksymtab_/ {print $3}' | sort) \
     <(aarch64-linux-gnu-nm /tmp/ubwc-ref.ko | awk '$3 ~ /^__ksymtab_/ {print $3}' | sort) && echo "exports same"
aarch64-linux-gnu-readelf -n ubwc_config.ko | grep -c -i pac || true
strings ubwc_config.ko | grep -E '^qcom,msm899[24]$'
cp ubwc_config.ko $L/out/ubwc_config.ko
