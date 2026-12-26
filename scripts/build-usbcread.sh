#!/bin/sh
# Build lumia-usbc-read.ko (usb/lumia-usbc-read.c: the first read-only register read from the UC120 over SPI10)
# against linux-aarch64 7.3.8-2 and check it: vermagic, every undefined symbol resolves against Module.symvers, the
# source has no register write, GPIO request or set call, pinctrl change, DT change, bind/unbind or SPI call other than
# spi_write_then_read, and the only state-changing symbols are the transfer (spi_write_then_read) and the one-page
# mapping of the TLMM CFG registers (__ioremap_prot, iounmap). The headers come from the cached, signature-checked
# package in /root/lumia-cache (unpacked again when WSL has cleared /tmp; no download).
set -eu
S=/tmp/lumia-usbcread
H=/tmp/lumia-hdr
B=$H/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
PKG=/root/lumia-cache/linux-aarch64-headers-7.3.8-2-aarch64.pkg.tar.xz
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
if [ ! -f $SYMV ]; then
    echo "headers: unpacking $PKG"
    echo "188792d94c223954e3297b4f7b024860d9b19359fd1076f33d9d13f4b8e92dbb  $PKG" | sha256sum -c -
    rm -rf $H && mkdir -p $H && tar -xJf $PKG -C $H
fi
# Host build helpers: the package ships them compiled for aarch64 (as scripts/build-rmi-i2c.sh does).
if ! file -b $B/scripts/basic/fixdep | grep -q x86-64; then
    (cd $B && gcc -O2 -I scripts/include -o scripts/basic/fixdep scripts/basic/fixdep.c &&
        gcc -O2 -I scripts/include -o scripts/mod/modpost \
            scripts/mod/modpost.c scripts/mod/file2alias.c scripts/mod/sumversion.c scripts/mod/symsearch.c)
    file -b $B/scripts/basic/fixdep $B/scripts/mod/modpost | cut -c1-40
fi
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbc-read.c > $S/lumia-usbc-read.c
cd $S
echo 'obj-m := lumia-usbc-read.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-usbc-read.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-usbc-read.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbc-read.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-usbc-read.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbc-read.ko | awk '{print $2}' | tr '\n' ' ')"
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*)\b' lumia-usbc-read.c | grep -v -E 'gpiod_get_(raw_value|direction)'; then
    echo "WRITE, REQUEST, TRANSFER OR OTHER STATE CHANGE IN THE SOURCE" >&2; exit 1
fi
# The one transfer call, with a command byte computed from the read-only register list.
[ "$(grep -c 'spi_write_then_read(' lumia-usbc-read.c)" = 1 ] || { echo "spi_write_then_read must appear once" >&2; exit 1; }
grep -q 'static const u8 regs\[\] = { 0x01, 0x02, 0x05, 0x07 };' lumia-usbc-read.c || { echo "register list changed" >&2; exit 1; }
grep -q 'u8 cmd = regs\[i\] << 3, rx' lumia-usbc-read.c || { echo "command byte changed" >&2; exit 1; }
[ "$(grep -c 'ioremap(' lumia-usbc-read.c)" = 1 ] || { echo "ioremap must appear once" >&2; exit 1; }
changes=$(aarch64-linux-gnu-nm -u lumia-usbc-read.ko | awk '{print $2}' | grep -v -x -E '_printk|__fentry__|of_find_node_opts_by_path|of_find_compatible_node|of_address_to_resource|of_node_put|put_device|gpio_device_find_by_fwnode|gpio_device_get_chip|gpio_device_put|gpiochip_line_is_valid|gpio_device_get_desc|gpiod_get_raw_value|of_fwnode_ops|bus_find_device|device_match_of_node|spi_bus_type|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|memset|__stack_chk_fail|__stack_chk_guard' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
[ "$changes" = "__ioremap_prot iounmap spi_write_then_read " ] || { echo "UNEXPECTED CALLS (expected exactly __ioremap_prot, iounmap, spi_write_then_read)" >&2; exit 1; }
cp lumia-usbc-read.ko $OUT/
ls -l $OUT/lumia-usbc-read.ko
sha256sum $OUT/lumia-usbc-read.ko | cut -c1-16
