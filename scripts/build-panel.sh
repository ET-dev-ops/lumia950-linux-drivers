#!/bin/sh
# Build panel-lumia-talkman.ko against linux-aarch64 7.3.8-2 and check it like mmcc.
set -eu
S=/tmp/lumia-panel
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/display/panel-lumia-talkman/panel-lumia-talkman.c > $S/panel-lumia-talkman.c
cd $S
echo 'obj-m := panel-lumia-talkman.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' | tail -20
modinfo panel-lumia-talkman.ko | grep -E '^(vermagic|alias|depends|parm)'
missing=0
for s in $(aarch64-linux-gnu-nm -u panel-lumia-talkman.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u panel-lumia-talkman.ko | wc -l) undefined symbols resolve"
aarch64-linux-gnu-readelf -n panel-lumia-talkman.ko | grep -i 'AArch64 feature' || true
cp panel-lumia-talkman.ko $OUT/
