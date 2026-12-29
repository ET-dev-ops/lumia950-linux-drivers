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
# The AICL writes (USBC-DESIGN.md "AICL test run"; on by default since): only in aicl_update, which returns with aicl=0,
# runs only from the poll's charger block, and turns AICL back on after every off
F=lumia-pmi8994-battery.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
grep -q -x -F 'static bool aicl = true;' $F || fail "aicl must default to on"
[ "$(grep -c 'sec_write(lb, USB_CHGPTH, CHGPTH_CFG,' $F)" = 1 ] || fail "CHGPTH_CFG is written once (aicl_update)"
[ "$(grep -c 'sec_write(lb, USB_CHGPTH, USB_AICL_CFG,' $F)" = 3 ] || fail "USB_AICL_CFG: off, on, on again (aicl_update)"
U=$(awk '/^static void aicl_update\(/,/^}/' $F)
[ "$(echo "$U" | grep -c 'sec_write(lb, USB_CHGPTH, \(CHGPTH_CFG\|USB_AICL_CFG\),')" = 4 ] ||
    fail "the CHGPTH_CFG and USB_AICL_CFG writes must all be in aicl_update"
echo "$U" | grep -q -x -F "$(printf '\t')if (!aicl)" || fail "aicl_update must return with aicl=0"
[ "$(echo "$U" | grep -A6 'USB_AICL_CFG, AICL_EN, 0);' | grep -c -e 'return;' -e 'msleep(50);' -e 'USB_AICL_CFG, AICL_EN, AICL_EN);')" = 3 ] ||
    fail "after AICL off: return only if that write failed, then 50 ms and on again"
[ "$(grep -c 'aicl_update(lb);' $F)" = 1 ] || fail "aicl_update is called once"
grep -B1 -F "$(printf '\t\t')aicl_update(lb);" $F | head -1 | grep -q -x -F "$(printf '\t\t')input_limit(lb, type);" ||
    fail "aicl_update runs right after input_limit (the poll's charger block)"
echo "source checks: passed"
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
