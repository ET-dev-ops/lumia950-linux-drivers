#!/bin/sh
# Build lumia-pmi8994-battery.ko (battery/lumia-pmi8994-battery.c) against linux-aarch64 7.3.8-2 and check it like the panel module.
set -eu
S=/tmp/lumia-battery
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/battery/lumia-pmi8994-battery.c > $S/lumia-pmi8994-battery.c
cd $S
echo 'obj-m := lumia-pmi8994-battery.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
modinfo lumia-pmi8994-battery.ko | grep -E '^(vermagic|alias|depends|parm)'
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-pmi8994-battery.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u lumia-pmi8994-battery.ko | wc -l) undefined symbols resolve"
aarch64-linux-gnu-readelf -n lumia-pmi8994-battery.ko | grep -i 'AArch64 feature' || true
cp lumia-pmi8994-battery.ko $OUT/
