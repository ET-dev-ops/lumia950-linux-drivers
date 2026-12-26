#!/bin/sh
# Build lumia-usbc-init.ko (usb/lumia-usbc-init.c: the UC120 answer test: MISO pull-up for the reads, then Windows'
# D0 init writes to registers 4, 5, 0x0D and a read-back, both undone) against linux-aarch64 7.3.8-2 and check it:
# vermagic, every undefined symbol resolves against Module.symvers, and the source has exactly the writes it should:
# one writel (gpio54's CFG, only its pull bits may change, to pull-up or back to the value found), SPI writes only to
# the registers in write_regs[] with the fixed init values or the restore values, no GPIO request or set call, no
# pinctrl, DT, bind, clock or power call; the only state-changing symbols are spi_write_then_read and the one-page
# TLMM CFG mapping (__ioremap_prot, iounmap). The headers come from the cached, signature-checked package in
# /root/lumia-cache (unpacked again when WSL has cleared /tmp; no download).
set -eu
export LC_ALL=C
S=/tmp/lumia-usbcinit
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
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbc-init.c > $S/lumia-usbc-init.c
cd $S
F=lumia-usbc-init.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
# Source checks first (before building).
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*)\b' $F |
    grep -v -E 'gpiod_get_(raw_value|direction)' | grep -v -F '	writel(v, tlmm_cfg + TLMM_CFG(MISO_LINE));'; then
    fail "write, request, transfer or other state change in the source beyond the allowed ones"
fi
[ "$(grep -c 'writel' $F)" = 1 ] || fail "writel must appear exactly once (gpio54's CFG in miso_cfg_set)"
grep -q -x -F '	writel(v, tlmm_cfg + TLMM_CFG(MISO_LINE));' $F || fail "the writel line changed"
grep -q -x -F '	if ((v ^ miso_orig) & ~PULL_MASK) {' $F || fail "the MISO CFG guard changed"
grep -q -x -F '#define MISO_LINE 54' $F || fail "MISO_LINE changed"
grep -q -x -F '#define PULL_MASK 0x3u				/* CFG bits 1:0 */' $F || fail "PULL_MASK changed"
grep -q -x -F '#define PULL_UP 0x3u' $F || fail "PULL_UP changed"
[ "$(grep -o 'miso_cfg_set([^)]*)' $F | sort -u | tr '\n' ' ')" = "miso_cfg_set(miso_orig) miso_cfg_set(pullup) miso_cfg_set(u32 v) " ] ||
    fail "miso_cfg_set is called with something other than pullup or miso_orig"
grep -q -x -F '	pullup = (miso_orig & ~PULL_MASK) | PULL_UP;' $F || fail "the pull-up value changed"
[ "$(grep -c 'spi_write_then_read(' $F)" = 2 ] || fail "spi_write_then_read must appear exactly twice (uc120_read, uc120_write)"
grep -q -x -F '	ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));' $F || fail "the read transfer changed"
grep -q -x -F '	ret = spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);' $F || fail "the write transfer changed"
grep -q -x -F '	u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };' $F || fail "the read command byte changed"
grep -q -x -F '	if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO || (cmd & 1)) {' $F ||
    fail "the read guard changed"
grep -q -x -F '#define UC120_CMD 0x00				/* command / TX length: writing it sends; never touched */' $F || fail "UC120_CMD changed"
grep -q -x -F '#define UC120_TX_FIFO 0x10' $F || fail "UC120_TX_FIFO changed"
grep -q -x -F '#define UC120_RX_FIFO 0x11			/* reading it pops data */' $F || fail "UC120_RX_FIFO changed"
grep -q -x -F 'static const u8 read_regs[] = { 0x01, 0x02, 0x04, 0x05, 0x07, 0x0d };' $F || fail "the read list changed"
grep -q -x -F 'static const u8 write_regs[] = { 0x04, 0x05, 0x0d };' $F || fail "the write list changed"
grep -q -x -F 'static const u8 init_vals[] = { 0x06, 0x88, 0x02 };' $F || fail "the init values changed"
grep -q -x -F '	if (idx >= ARRAY_SIZE(write_regs)) {' $F || fail "the write guard changed"
grep -q -x -F '	tx[0] = (write_regs[idx] << 3) | 1;' $F || fail "the write command byte changed"
[ "$(grep -o 'uc120_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_write(spi, i, init_vals[i]) uc120_write(spi, i, v) uc120_write(struct spi_device *spi, unsigned int idx, u8 val) " ] ||
    fail "uc120_write is called with something other than the init values or the restore value"
grep -q -x -F '		u8 v = real ? up[r] : 0x00;' $F || fail "the restore value changed"
[ "$(grep -c 'ioremap(' $F)" = 1 ] || fail "ioremap must appear once"
echo "source checks: passed"
echo 'obj-m := lumia-usbc-init.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-usbc-init.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-usbc-init.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbc-init.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-usbc-init.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbc-init.ko | awk '{print $2}' | tr '\n' ' ')"
changes=$(aarch64-linux-gnu-nm -u lumia-usbc-init.ko | awk '{print $2}' | grep -v -x -E '_printk|__fentry__|of_find_node_opts_by_path|of_find_compatible_node|of_address_to_resource|of_node_put|put_device|gpio_device_find_by_fwnode|gpio_device_get_chip|gpio_device_put|gpiochip_line_is_valid|gpio_device_get_desc|gpiod_get_raw_value|of_fwnode_ops|bus_find_device|device_match_of_node|spi_bus_type|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|memset|__stack_chk_fail|__stack_chk_guard|snprintf|msleep|__udelay|__const_udelay' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
[ "$changes" = "__ioremap_prot iounmap spi_write_then_read " ] || { echo "UNEXPECTED CALLS (expected exactly __ioremap_prot, iounmap, spi_write_then_read)" >&2; exit 1; }
cp lumia-usbc-init.ko $OUT/
ls -l $OUT/lumia-usbc-init.ko
sha256sum $OUT/lumia-usbc-init.ko | cut -c1-16
