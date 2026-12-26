#!/bin/sh
# Build lumia-usbc-spi.ko (usb/lumia-usbc-spi.c: bind the UC120's SPI controller without the BAM DMA that never
# probes) against linux-aarch64 7.3.8-2 and check it like the USB-C probe: vermagic, every undefined symbol resolves
# against the kernel's Module.symvers, and the source has no register write, GPIO request or set call, pinctrl change,
# MMIO mapping or SPI transfer. Its only state changes are of_remove_property() and device_attach(); the check lists
# them and fails if any other appears.
set -eu
S=/tmp/lumia-usbcspi
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbc-spi.c > $S/lumia-usbc-spi.c
cd $S
echo 'obj-m := lumia-usbc-spi.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
modinfo lumia-usbc-spi.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbc-spi.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-usbc-spi.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbc-spi.ko | awk '{print $2}' | tr '\n' ' ')"
if grep -n -E '\b(writel|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|ioremap[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write[a-z_]*|spi_read[a-z_]*|spi_setup|spi_new_device|of_add_property|of_update_property|of_overlay_[a-z_]*|device_release_driver|device_reprobe|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*)\b' lumia-usbc-spi.c | grep -v -E 'gpiod_get_(raw_value|direction)'; then
    echo "WRITE, REQUEST, MAPPING, TRANSFER OR OTHER STATE CHANGE IN THE SOURCE" >&2; exit 1
fi
# The undefined symbols that change state must be exactly these two.
changes=$(aarch64-linux-gnu-nm -u lumia-usbc-spi.ko | awk '{print $2}' | grep -v -x -E '_printk|__fentry__|of_find_node_opts_by_path|of_find_node_by_path|of_device_is_compatible|of_device_is_available|of_find_device_by_node|of_parse_phandle_with_args|__of_parse_phandle_with_args|of_node_put|put_device|of_find_property|of_find_compatible_node|gpio_device_find_by_fwnode|gpio_device_get_chip|gpio_device_put|gpiochip_line_is_valid|gpio_device_get_desc|gpiod_get_direction|gpiod_get_raw_value|device_for_each_child|of_fwnode_ops|alt_cb_patch_nops|memset|__stack_chk_fail|__stack_chk_guard' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
[ "$changes" = "device_attach of_remove_property " ] || { echo "UNEXPECTED CALLS (expected exactly device_attach and of_remove_property)" >&2; exit 1; }
cp lumia-usbc-spi.ko $OUT/
ls -l $OUT/lumia-usbc-spi.ko
sha256sum $OUT/lumia-usbc-spi.ko | cut -c1-16
