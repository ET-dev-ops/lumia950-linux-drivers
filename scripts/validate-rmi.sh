#!/bin/sh
# Compare the built rmi_i2c.ko against the official rmi_core.ko from the same kernel package.
set -eu
NEW=/tmp/lumia-src/rmi_i2c.ko
REF=/mnt/c/Users/USER/Desktop/LumiaLinux/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/input/rmi4/rmi_core.ko
SYMV=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build/Module.symvers
echo "--- modinfo (built)";    modinfo $NEW | grep -E '^(vermagic|alias|depends|license|name|description)'
echo "--- vermagic (official)"; modinfo -F vermagic $REF
echo "--- ELF header";         file -b $NEW
echo "--- GNU property notes (built vs official)"
aarch64-linux-gnu-readelf -n $NEW | grep -A2 -i 'property' | grep -i -E 'feature|AArch64' || echo "(none)"
aarch64-linux-gnu-readelf -n $REF | grep -A2 -i 'property' | grep -i -E 'feature|AArch64' || echo "(none)"
echo "--- this_module section size (built vs official)"
aarch64-linux-gnu-readelf -S -W $NEW | grep -E 'gnu.linkonce.this_module'
aarch64-linux-gnu-readelf -S -W $REF | grep -E 'gnu.linkonce.this_module'
echo "--- undefined symbols must come from vmlinux or rmi_core"
missing=0
for s in $(aarch64-linux-gnu-nm -u $NEW | awk '{print $2}'); do
    if ! grep -q -P "\t$s\t" $SYMV; then echo "  UNRESOLVED: $s"; missing=1; fi
done
[ $missing = 0 ] && echo "  all $(aarch64-linux-gnu-nm -u $NEW | wc -l) undefined symbols are exported by the kernel or rmi_core"
