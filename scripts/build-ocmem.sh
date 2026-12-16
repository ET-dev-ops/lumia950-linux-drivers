#!/bin/sh
# Build ocmem.ko (On Chip Memory: the Adreno 418's GMEM) against linux-aarch64 7.3.8-2, from the upstream 7.3.8
# source (fetch-ocmem-src.sh) plus patch-ocmem.py: register stride fix, MSM8992 layout and checks. It replaces the
# distro module (same name and exports: of_get_ocmem, ocmem_allocate, ocmem_free, which msm.ko uses).
set -eu
SRC=/tmp/lumia-ocmem-src/ocmem.c
S=/tmp/lumia-ocmem
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
REF=/mnt/c/Users/USER/Desktop/LumiaLinux/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/soc/qcom/ocmem.ko

[ -f $SRC ] || { echo "missing $SRC: run fetch-ocmem-src.sh" >&2; exit 1; }
echo "91dfa20166b53f8416e0057184e8520cb8db04d54366c83deb0e97502f35bfde  $SRC" | sha256sum -c -
rm -rf $S && mkdir -p $S
cp $SRC $S/ocmem.c
python3 -I /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/patch-ocmem.py $S/ocmem.c
cd $S
printf 'obj-m := ocmem.o\n' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 modules 2>&1 | tail -15
ls -l ocmem.ko

echo "--- modinfo"; modinfo ocmem.ko | grep -E '^(vermagic|alias|depends|license|name)'
ref=$REF; [ -f $ref ] || ref=$(ls $REF.* | head -1)
case $ref in *.zst) zstd -dqf $ref -o /tmp/ref-ocmem.ko; ref=/tmp/ref-ocmem.ko;; *.xz) xz -dkc $ref > /tmp/ref-ocmem.ko; ref=/tmp/ref-ocmem.ko;; esac
echo "--- reference module: $ref"; modinfo -F vermagic $ref
echo "--- exported symbols (built vs official)"
aarch64-linux-gnu-nm ocmem.ko | grep -E ' __export_symbol_|__ksymtab_' | awk '{print $3}' | sed 's/^__ksymtab_//; s/^__export_symbol_//' | sort -u > /tmp/ocmem-exp.new
aarch64-linux-gnu-nm $ref | grep -E ' __export_symbol_|__ksymtab_' | awk '{print $3}' | sed 's/^__ksymtab_//; s/^__export_symbol_//' | sort -u > /tmp/ocmem-exp.ref
cat /tmp/ocmem-exp.new | tr '\n' ' '; echo
diff /tmp/ocmem-exp.ref /tmp/ocmem-exp.new && echo "same"
echo "--- this_module size (built vs official)"
aarch64-linux-gnu-readelf -S -W ocmem.ko | grep linkonce.this_module
aarch64-linux-gnu-readelf -S -W $ref | grep linkonce.this_module
echo "--- undefined symbols"
missing=0
for s in $(aarch64-linux-gnu-nm -u ocmem.ko | awk '{print $2}'); do
    if ! grep -q -P "\t$s\t" $SYMV; then echo "  UNRESOLVED: $s"; missing=1; fi
done
[ $missing = 0 ] && echo "  all $(aarch64-linux-gnu-nm -u ocmem.ko | wc -l) undefined symbols resolve"
echo "--- region power register stride in update_ocmem (expect a step of 4)"
aarch64-linux-gnu-objdump -d ocmem.ko | awk '/<update_ocmem>:/,/ret/' | grep -E 'add|lsl|str|0x3c' | head -12
cp ocmem.ko $OUT/ocmem.ko
