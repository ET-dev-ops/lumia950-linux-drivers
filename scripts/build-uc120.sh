#!/bin/sh
# Build lumia-uc120.ko (usb/lumia-uc120.c: the UC120 USB-C port driver, core part: attach/detach, orientation and the
# partner's current for the Type-C class; USBC-DESIGN.md "Driver core design") against linux-aarch64 7.3.8-2 and check
# it: vermagic, every undefined symbol resolves against Module.symvers, the only UC120 writes are the two in uc120_write
# (the VBUS bit and the interrupt-status clear, run on the phone by lumia-uc120; guard and call sites checked line
# by line), the reads refuse 0x00, 0x10, 0x11, 0x12-0x1B, no other register write (no writel: TLMM is only read), no
# GPIO request, direction or set call, no pinctrl, DT, regmap or power-supply write, and the state-changing symbols are
# exactly the expected set (SPI transfer, TLMM CFG page map, the IRQ request on TLMM 95, the Type-C class, the power
# supply notifier, the SPI driver registration). The headers come from the cached package in /root/lumia-cache.
set -eu
export LC_ALL=C
S=/tmp/lumia-uc120build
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
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-uc120.c > $S/lumia-uc120.c
cd $S
F=lumia-uc120.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
has() { grep -q -x -F -- "$1" $F || fail "line changed or missing: $1"; }
T="$(printf '\t')"
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*|power_supply_set_[a-z_]*|power_supply_changed|power_supply_register)\b' $F |
    grep -v -E 'gpiod_get_raw_value|gpiod_to_irq'; then
    fail "write, request, transfer or other state change in the source"
fi
[ "$(grep -c 'spi_write_then_read(' $F)" = 2 ] || fail "spi_write_then_read must appear twice (uc120_read, uc120_write)"
has "${T}ret = spi_write_then_read(uc->spi, &cmd, 1, rx, sizeof(rx));"
has "${T}return spi_write_then_read(uc->spi, tx, sizeof(tx), &dummy, 0);"
has "${T}if (!((reg == UC120_CTRL_B && (val ^ was) == VBUS_BIT) || (reg == UC120_INT_STATUS && val && val == was)))"
has "${T}tx[0] = (reg << 3) | 1;"
has "#define UC120_INT_STATUS 0x02${T}${T}${T}/* interrupt status: write 1 to clear */"
has "#define UC120_CTRL_B 0x05${T}${T}${T}/* bit 6: VBUS present, written by the host */"
has "#define VBUS_BIT BIT(6)"
has "${T}${T}u8 want = v ^ VBUS_BIT;"
[ "$(grep -o 'uc120_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_write(struct uc120 *uc, u8 reg, u8 val, u8 was) uc120_write(uc, UC120_CTRL_B, want, v) uc120_write(uc, UC120_INT_STATUS, st, st) " ] ||
    fail "uc120_write is called with something other than the VBUS write and the clear"
[ "$(grep -c 'readl(' $F)" = 2 ] || fail "readl must appear twice (the SPI pins, TLMM 95)"
grep -q -E '\bwritel|iowrite|regmap_|gpiod_set|gpiod_direction|gpiod_get\(|devm_gpiod|gpio_request|pinctrl_' $F && fail "a write or GPIO request in the source"
has "${T}if (TLMM_FUNC(cfg95) != 0 || (cfg95 & TLMM_OE)) {"
has "${T}ret = request_threaded_irq(irq, NULL, uc120_irq, IRQF_TRIGGER_FALLING | IRQF_ONESHOT, \"lumia-uc120\", uc);"
grep -q 'of_match_table' $F && fail "an of_match_table would bind by itself"
has "${T}u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };"
has "${T}if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO ||"
has "${T}    (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST) || (cmd & 1))"
has "#define UC120_CMD 0x00${T}${T}${T}${T}/* command / TX length: writing it sends */"
has "#define UC120_TX_FIFO 0x10"
has "#define UC120_RX_FIFO 0x11${T}${T}${T}/* reading it pops data */"
has "#define UC120_CAL_FIRST 0x12${T}${T}${T}/* 0x12-0x1B: calibration (Windows only writes them) */"
has "#define UC120_CAL_LAST 0x1b"
has "${T}static const u8 regs[] = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0d };"
[ "$(grep -o 'uc120_read([^)]*)' $F | sort -u | tr '\n' ' ')" = "uc120_read(struct uc120 *uc, u8 reg, u8 *val) uc120_read(uc, UC120_CC_STATUS, &cc) uc120_read(uc, UC120_CTRL_B, &back) uc120_read(uc, UC120_CTRL_B, &v) uc120_read(uc, UC120_INT_STATUS, &back) uc120_read(uc, UC120_INT_STATUS, &st) uc120_read(uc, regs[i], &v[i]) " ] ||
    fail "uc120_read is called with something other than the register list"
[ "$(grep -c 'ioremap(' $F)" = 1 ] || fail "ioremap must appear once"
echo "source checks: passed"
echo 'obj-m := lumia-uc120.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-uc120.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-uc120.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-uc120.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}' | tr '\n' ' ')"
changes=$(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}' | grep -v -x -E '_printk|_dev_info|__fentry__|of_find_node_opts_by_path|of_find_compatible_node|of_address_to_resource|of_node_put|of_fwnode_ops|gpio_device_find_by_fwnode|gpio_device_put|gpio_device_get_desc|gpiod_to_irq|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|__stack_chk_fail|__stack_chk_guard|power_supply_get_by_name|power_supply_get_property|power_supply_put|devm_kmalloc|__mutex_init|mutex_init_generic|timer_init_key|mutex_lock|mutex_unlock|dev_err_probe|init_timer_key|delayed_work_timer_fn|queue_work_on|queue_delayed_work_on|cancel_work_sync|cancel_delayed_work_sync|system_wq|system_percpu_wq|msecs_to_jiffies|__msecs_to_jiffies|kmalloc_caches|kmalloc_trace_noprof|__kmalloc_cache_noprof|memset|kfree' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
want="__ioremap_prot __spi_register_driver driver_unregister free_irq iounmap power_supply_reg_notifier power_supply_unreg_notifier request_threaded_irq spi_write_then_read typec_register_partner typec_register_port typec_set_data_role typec_set_orientation typec_set_pwr_opmode typec_set_pwr_role typec_unregister_partner typec_unregister_port "
[ "$changes" = "$want" ] || { echo "UNEXPECTED CALLS (expected exactly: $want)" >&2; exit 1; }
cp lumia-uc120.ko $OUT/
ls -l $OUT/lumia-uc120.ko
sha256sum $OUT/lumia-uc120.ko | cut -c1-16
