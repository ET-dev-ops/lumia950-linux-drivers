#!/bin/sh
# Build lumia-usbc-vbus.ko (usb/lumia-usbc-vbus.c: the cable watch plus Windows' two normal-use UC120 writes, the VBUS
# bit (register 5 bit 6) from the "usb" supply's online and the interrupt-status clear (register 2, write 1 to clear);
# UC120 driver plan) against linux-aarch64 7.3.8-2 and check it: vermagic, every undefined symbol resolves against
# Module.symvers, the source has no register write other than the two in uc120_write (guard and call sites checked
# line by line), no GPIO request or set call, pinctrl change, DT change, bind/unbind or power-supply write, the reads
# refuse 0x00, 0x10, 0x11, 0x12-0x1B, and the only state-changing symbols are spi_write_then_read and the one-page
# mapping of the TLMM CFG registers (__ioremap_prot, iounmap). The headers come from the cached, signature-checked
# package in /root/lumia-cache (no download).
set -eu
export LC_ALL=C
S=/tmp/lumia-usbcvbus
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
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbc-vbus.c > $S/lumia-usbc-vbus.c
cd $S
F=lumia-usbc-vbus.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
has() { grep -q -x -F -- "$1" $F || fail "line changed or missing: $1"; }
T="$(printf '\t')"
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*|power_supply_set_[a-z_]*|power_supply_changed|power_supply_register|power_supply_reg_notifier)\b' $F |
    grep -v -E 'gpiod_get_raw_value'; then
    fail "write, request, transfer or other state change in the source"
fi
[ "$(grep -c 'spi_write_then_read(' $F)" = 2 ] || fail "spi_write_then_read must appear twice (uc120_read, uc120_write)"
has "${T}ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));"
has "${T}return spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);"
has "${T}if (!((reg == UC120_CTRL_B && (val ^ was) == VBUS_BIT) || (reg == UC120_INT_STATUS && val && val == was)))"
has "${T}tx[0] = (reg << 3) | 1;"
has "#define UC120_INT_STATUS 0x02${T}${T}${T}/* interrupt status: write 1 to clear */"
has "#define UC120_CTRL_B 0x05${T}${T}${T}/* bit 6: VBUS present, written by the host */"
has "#define VBUS_BIT BIT(6)"
has "#define I_INT 1${T}${T}${T}${T}${T}/* regs[] index of register 2 */"
has "#define I_CTRLB 4${T}${T}${T}${T}/* regs[] index of register 5 */"
has "${T}${T}${T}u8 want = cur[I_CTRLB] ^ VBUS_BIT, back = 0;"
[ "$(grep -o 'uc120_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_write(UC120_CTRL_B, want, cur[I_CTRLB]) uc120_write(UC120_INT_STATUS, cur[I_INT], cur[I_INT]) uc120_write(u8 reg, u8 val, u8 was) " ] ||
    fail "uc120_write is called with something other than the VBUS write and the clear"
has "${T}u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };"
has "${T}if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO ||"
has "${T}    (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST) || (cmd & 1))"
has "#define UC120_CMD 0x00${T}${T}${T}${T}/* command / TX length: writing it sends */"
has "#define UC120_TX_FIFO 0x10"
has "#define UC120_RX_FIFO 0x11${T}${T}${T}/* reading it pops data */"
has "#define UC120_CAL_FIRST 0x12${T}${T}${T}/* 0x12-0x1B: calibration (Windows only writes them) */"
has "#define UC120_CAL_LAST 0x1b"
has "static const u8 regs[] = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0d };"
[ "$(grep -o 'uc120_read([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_read(UC120_CTRL_B, &back) uc120_read(UC120_INT_STATUS, &back) uc120_read(regs[i], &cur[i]) uc120_read(u8 reg, u8 *val) " ] ||
    fail "uc120_read is called with something other than the register list"
[ "$(grep -c 'ioremap(' $F)" = 1 ] || fail "ioremap must appear once"
echo "source checks: passed"
echo 'obj-m := lumia-usbc-vbus.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-usbc-vbus.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-usbc-vbus.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbc-vbus.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-usbc-vbus.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbc-vbus.ko | awk '{print $2}' | tr '\n' ' ')"
changes=$(aarch64-linux-gnu-nm -u lumia-usbc-vbus.ko | awk '{print $2}' | grep -v -x -E '_printk|__fentry__|of_find_node_opts_by_path|of_find_compatible_node|of_address_to_resource|of_node_put|put_device|gpio_device_find_by_fwnode|gpio_device_get_chip|gpio_device_put|gpiochip_line_is_valid|gpio_device_get_desc|gpiod_get_raw_value|of_fwnode_ops|bus_find_device|device_match_of_node|spi_bus_type|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|memset|memcpy|memcmp|__stack_chk_fail|__stack_chk_guard|scnprintf|msleep|ktime_get|kthread_create_on_node|kthread_should_stop|kthread_stop|wake_up_process|power_supply_get_by_name|power_supply_get_property|power_supply_put|param_ops_uint|param_ops_bool' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
[ "$changes" = "__ioremap_prot iounmap spi_write_then_read " ] || { echo "UNEXPECTED CALLS (expected exactly __ioremap_prot, iounmap, spi_write_then_read)" >&2; exit 1; }
cp lumia-usbc-vbus.ko $OUT/
ls -l $OUT/lumia-usbc-vbus.ko
sha256sum $OUT/lumia-usbc-vbus.ko | cut -c1-16
