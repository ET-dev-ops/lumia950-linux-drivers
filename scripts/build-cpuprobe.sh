#!/bin/sh
# Build lumia-cpuprobe.ko (cpufreq/lumia-cpuprobe.c, CPU frequency scaling step 0: read-only probe) against
# linux-aarch64 7.3.8-2 and check it like the battery module, plus a check that the source has no register writes.
set -eu
S=/tmp/lumia-cpuprobe
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/cpufreq/lumia-cpuprobe.c > $S/lumia-cpuprobe.c
cd $S
echo 'obj-m := lumia-cpuprobe.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
modinfo lumia-cpuprobe.ko | grep -E '^(vermagic|depends|parm)'
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-cpuprobe.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u lumia-cpuprobe.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-cpuprobe.ko | awk '{print $2}' | tr '\n' ' ')"
# Read-only check: the source has no MMIO or regmap write accessor.
if grep -n -E '\b(writel|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_write|regmap_update_bits)' lumia-cpuprobe.c; then
    echo "WRITE ACCESSOR IN THE SOURCE" >&2; exit 1
fi
echo "no write accessors in the source"
aarch64-linux-gnu-readelf -n lumia-cpuprobe.ko | grep -i 'AArch64 feature' || true
cp lumia-cpuprobe.ko $OUT/
ls -l $OUT/lumia-cpuprobe.ko
