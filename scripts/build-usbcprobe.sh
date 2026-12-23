#!/bin/sh
# Build lumia-usbcprobe.ko (usb/lumia-usbcprobe.c, USB plan step 3: read-only USB-C probe) against
# linux-aarch64 7.3.8-2 and check it like the CPU probe: vermagic, every undefined symbol resolves against the
# kernel's Module.symvers, and the source has no register write, GPIO request or GPIO set call.
set -eu
S=/tmp/lumia-usbcprobe
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbcprobe.c > $S/lumia-usbcprobe.c
cd $S
echo 'obj-m := lumia-usbcprobe.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
modinfo lumia-usbcprobe.ko | grep -E '^(vermagic|depends|parm)'
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbcprobe.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u lumia-usbcprobe.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbcprobe.ko | awk '{print $2}' | tr '\n' ' ')"
# Read-only check: no MMIO, regmap or GPIO write, no GPIO request or direction change, no pinctrl state change.
if grep -n -E '\b(writel|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_write|regmap_update_bits|regmap_bulk_write|regmap_set_bits|regmap_clear_bits|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_select_state|ioremap)\b' lumia-usbcprobe.c | grep -v -E 'gpiod_get_(raw_value|direction)'; then
    echo "WRITE, REQUEST OR MAPPING IN THE SOURCE" >&2; exit 1
fi
echo "no write, GPIO request, direction change or MMIO mapping in the source"
cp lumia-usbcprobe.ko $OUT/
ls -l $OUT/lumia-usbcprobe.ko
sha256sum $OUT/lumia-usbcprobe.ko | cut -c1-16
