#!/bin/sh
# Build qnoc-msm8992.ko (interconnect/qnoc-msm8992.c: MSM8992 interconnect providers for memory clock scaling)
# against linux-aarch64 7.3.8-2. It uses the kernel's built-in icc-rpm (qnoc_probe), so it needs icc-rpm.h from
# the 7.3.8 source (fetch-kernel-src.sh) for the exact structure layout; everything else comes from the headers.
set -eu
L=/mnt/c/Users/USER/Desktop/LumiaLinux
K=/tmp/lumia-ksrc/linux-7.3.8
S=/tmp/lumia-qnoc
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
SYMV=$B/Module.symvers
[ -f $K/drivers/interconnect/qcom/icc-rpm.h ] || { echo "missing $K/drivers/interconnect/qcom/icc-rpm.h: run fetch-kernel-src.sh" >&2; exit 1; }
rm -rf $S && mkdir -p $S
cp $K/drivers/interconnect/qcom/icc-rpm.h $S/
tr -d '\r' < $L/interconnect/qnoc-msm8992.c > $S/qnoc-msm8992.c
tr -d '\r' < "$L/interconnect/lumia,msm8992-icc.h" > "$S/lumia,msm8992-icc.h"
cd $S
printf 'obj-m := qnoc-msm8992.o\nccflags-y := -I$(src)\n' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | tail -20
ls -l qnoc-msm8992.ko
echo "--- modinfo"; modinfo qnoc-msm8992.ko | grep -E '^(vermagic|alias|depends|license|name|parm)'
echo "--- undefined symbols"
missing=0
for s in $(aarch64-linux-gnu-nm -u qnoc-msm8992.ko | awk '{print $2}'); do
    if ! grep -q -P "\t$s\t" $SYMV; then echo "  UNRESOLVED: $s"; missing=1; fi
done
[ $missing = 0 ] && echo "  all $(aarch64-linux-gnu-nm -u qnoc-msm8992.ko | wc -l) undefined symbols resolve"
[ $missing = 0 ] || exit 1
cp qnoc-msm8992.ko $L/out/qnoc-msm8992.ko
echo "copied to out/qnoc-msm8992.ko"
