#!/bin/sh
# Build the Wi-Fi modules (wifi/, WIFI-DESIGN.md) against linux-aarch64 7.3.8-2 (headers unpacked by
# scripts/fetch-headers.sh into /tmp/lumia-hdr), check them like the CPU probe (vermagic, every undefined symbol
# exported by the kernel, no MMIO or regmap write accessor in any source), and put them in out/wifi with SHA256SUMS:
#   lumia-pcieprobe.ko  step 1: read-only probe of PCIe0 and the QCA6174 (lumia-pcie-probe loads it per part).
#   lumia-wifi-pcie.ko  step 2: read-only checks, then the ECAM host node added at run time (lumia-wifi-test).
# Run in WSL as root.
set -eu
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux
S=/tmp/lumia-wifi
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=$SRC/out/wifi
SYMV=$B/Module.symvers
MODS="lumia-pcieprobe lumia-wifi-pcie"
rm -rf $S && mkdir -p $S $OUT
for f in lumia-pcie0.h lumia-pcieprobe.c lumia-wifi-pcie.c; do
    tr -d '\r' < $SRC/wifi/$f > $S/$f
done
cd $S
# Read-only check first: no MMIO or regmap write accessor in any source (the step 2 module changes only the device
# tree; the PCI core's own enumeration does the config writes).
if grep -n -E '\b(writel|writeq|writew|writeb|writel_relaxed|iowrite[0-9]*|__raw_write[bwlq]|regmap_write|regmap_update_bits|regmap_set_bits|regmap_clear_bits)\b' \
        lumia-pcie0.h lumia-pcieprobe.c lumia-wifi-pcie.c; then
    echo "WRITE ACCESSOR IN THE SOURCE" >&2
    exit 1
fi
echo "no write accessors in the sources"
echo 'obj-m := lumia-pcieprobe.o lumia-wifi-pcie.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 |
    grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -n 30 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
for m in $MODS; do
    [ -f $m.ko ] || { echo "$m.ko not built" >&2; exit 1; }
    echo "$m: $(modinfo $m.ko | grep -E '^vermagic' | tr -s ' ')"
    missing=0
    for s in $(aarch64-linux-gnu-nm -u $m.ko | awk '{print $2}'); do
        grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
    done
    [ $missing = 0 ] || exit 1
    echo "  all $(aarch64-linux-gnu-nm -u $m.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u $m.ko | awk '{print $2}' | tr '\n' ' ')"
done
echo "kernel's own vermagic: $(modinfo $SRC/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/net/wireless/ath/ath10k/ath10k_pci.ko* 2>/dev/null | grep -E '^vermagic' | tr -s ' ')"
for m in $MODS; do cp $m.ko $OUT/; done
(cd $OUT && sha256sum lumia-pcieprobe.ko lumia-wifi-pcie.ko > SHA256SUMS)
ls -l $OUT
cat $OUT/SHA256SUMS
