#!/bin/sh
# Build mmcc-msm8994.ko (MSM8994/8992 multimedia clock controller) against linux-aarch64 7.3.8-2.
# The Arch kernel has CONFIG_MSM_MMCC_8994 unset. Source: upstream 7.3.8 plus patch-mmcc.py (probe skips
# reconfiguring PLLs the bootloader left locked).
set -eu
K=/tmp/lumia-ksrc/linux-7.3.8
S=/tmp/lumia-mmcc
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
REF=/mnt/c/Users/USER/Desktop/LumiaLinux/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/clk/qcom

rm -rf $S && mkdir -p $S
cp $K/drivers/clk/qcom/mmcc-msm8994.c $K/drivers/clk/qcom/*.h $S/
# dt-bindings header may be newer than the package's copy: use the source tree's.
mkdir -p $S/include/dt-bindings/clock
cp $K/include/dt-bindings/clock/qcom,mmcc-msm8994.h $S/include/dt-bindings/clock/
python3 -I /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/patch-mmcc.py $S/mmcc-msm8994.c
cd $S
printf 'obj-m := mmcc-msm8994.o\nccflags-y := -I$(src)/include\n' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 modules 2>&1 | tail -15
ls -l mmcc-msm8994.ko

echo "--- modinfo"; modinfo mmcc-msm8994.ko | grep -E '^(vermagic|alias|depends|license)'
ref=$(ls $REF/*.ko* | head -1); echo "--- reference module: $ref"
case $ref in *.zst) zstd -dqf $ref -o /tmp/ref.ko; ref=/tmp/ref.ko;; *.xz) xz -dkc $ref > /tmp/ref.ko; ref=/tmp/ref.ko;; esac
modinfo -F vermagic $ref
echo "--- this_module size (built vs official)"
aarch64-linux-gnu-readelf -S -W mmcc-msm8994.ko | grep linkonce.this_module
aarch64-linux-gnu-readelf -S -W $ref | grep linkonce.this_module
echo "--- PAC/BTI notes"
aarch64-linux-gnu-readelf -n mmcc-msm8994.ko | grep -i -E 'AArch64 feature' || echo none
aarch64-linux-gnu-readelf -n $ref | grep -i -E 'AArch64 feature' || echo none
echo "--- undefined symbols"
missing=0
for s in $(aarch64-linux-gnu-nm -u mmcc-msm8994.ko | awk '{print $2}'); do
    if ! grep -q -P "\t$s\t" $SYMV; then echo "  UNRESOLVED: $s"; missing=1; fi
done
[ $missing = 0 ] && echo "  all $(aarch64-linux-gnu-nm -u mmcc-msm8994.ko | wc -l) undefined symbols resolve"
cp mmcc-msm8994.ko $OUT/mmcc-msm8994.ko
