#!/bin/sh
# Build lumia-usbc-pinclk.ko (usb/lumia-usbc-pinclk.c: the UC120 answer test with SPI10's gpio53/54 on Windows'
# function 2 and, with clk_on=1, PM8994's DIV_CLK_3 switched on if it is off; everything put back) against
# linux-aarch64 7.3.8-2 and check it: vermagic, every undefined symbol resolves against Module.symvers, and the source
# has exactly the writes it should:
#  - one writel, in tlmm_cfg_set: gpio53/54's CFG only, only the function bits (and gpio54's pull bits) may change,
#    function 2 or the value found; called only with the fixed expressions listed below;
#  - one regmap_write, in clkdiv3_en_set: DIV_CLK_3's EN_CTL only (0x5d46), the value found or it with bit 7 set;
#  - two spi_write_then_read: uc120_read (refuses 0x00, 0x10, 0x11, > 0x1f) and uc120_write (write_regs[] only,
#    called with the init values or the restore value);
#  - no GPIO request or set call, no pinctrl, DT, bind, clock-framework or power call; the only state-changing
#    symbols are __ioremap_prot, iounmap, regmap_write and spi_write_then_read.
# The headers come from the cached, signature-checked package in /root/lumia-cache (no download).
set -eu
export LC_ALL=C
S=/tmp/lumia-usbcpinclk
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
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-usbc-pinclk.c > $S/lumia-usbc-pinclk.c
cd $S
F=lumia-usbc-pinclk.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
has() { grep -q -x -F -- "$1" $F || fail "line changed or missing: $1"; }
T="$(printf '\t')"
# Source checks first (before building).
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_prepare[a-z_]*|clk_enable|clk_disable[a-z_]*|clk_set_[a-z_]*|clk_get[a-z_]*|devm_clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*)\b' $F |
    grep -v -E '\bregmap_read\(pm8994, |gpiod_get_(raw_value|direction)' |
    grep -v -F -e "${T}writel(v, tlmm_cfg + TLMM_CFG(line));" -e "${T}ret = regmap_write(pm8994, CLKDIV3_EN_CTL, v);" \
        -e "#include <linux/regmap.h>"; then
    fail "write, request, transfer or other state change in the source beyond the allowed ones"
fi
# The TLMM write.
[ "$(grep -c 'writel' $F)" = 1 ] || fail "writel must appear exactly once (tlmm_cfg_set)"
has "${T}writel(v, tlmm_cfg + TLMM_CFG(line));"
has "${T}if ((line != MOSI_LINE && line != MISO_LINE) || ((v ^ orig) & ~(FUNC_MASK | PULL_MASK)) ||"
has "${T}    (line == MOSI_LINE && ((v ^ orig) & PULL_MASK)) || (v != orig && ((v >> 2) & 0xf) != WIN_FUNC)) {"
has "#define MOSI_LINE 53"
has "#define MISO_LINE 54"
has "#define FUNC_MASK 0x3cu${T}${T}${T}${T}/* CFG bits 5:2 */"
has "#define PULL_MASK 0x3u${T}${T}${T}${T}/* CFG bits 1:0 */"
has "#define PULL_UP 0x3u"
has "#define WIN_FUNC 2${T}${T}${T}${T}/* blsp_spi10 on gpio53-56 in Windows' PEP */"
got=$(grep -F 'tlmm_cfg_set(' $F | sed "s/^[$T ]*//" | sort)
want=$(printf '%s\n' \
    'clk_back = !clkdiv3_en_set(clkdiv3_en_orig);' \
    'pins_back = !tlmm_cfg_set(MOSI_LINE, mosi_orig) && pull_back;' \
    'pull_back = !tlmm_cfg_set(MISO_LINE, miso_orig);' \
    'ret = ret ?: tlmm_cfg_set(MISO_LINE, (miso_orig & ~FUNC_MASK) | (WIN_FUNC << 2));' \
    'ret = tlmm_cfg_set(MISO_LINE, (miso_orig & ~(FUNC_MASK | PULL_MASK)) | (WIN_FUNC << 2) | PULL_UP);' \
    'ret = tlmm_cfg_set(MOSI_LINE, (mosi_orig & ~FUNC_MASK) | (WIN_FUNC << 2));' \
    'static int tlmm_cfg_set(unsigned int line, u32 v)' | grep -F 'tlmm_cfg_set(' | sort)
[ "$got" = "$want" ] || { echo "$got"; fail "tlmm_cfg_set call sites changed"; }
# The PMIC write.
[ "$(grep -c 'regmap_write' $F)" = 1 ] || fail "regmap_write must appear exactly once (clkdiv3_en_set)"
has "${T}ret = regmap_write(pm8994, CLKDIV3_EN_CTL, v);"
has "${T}if (v != clkdiv3_en_orig && v != (clkdiv3_en_orig | CLKDIV_EN)) {"
has "#define CLKDIV_BASE(n) (0x5b00 + 0x100 * ((n) - 1))"
has "#define CLKDIV3_EN_CTL (CLKDIV_BASE(3) + 0x46)"
has "#define CLKDIV_EN BIT(7)"
got=$(grep -F 'clkdiv3_en_set(' $F | sed "s/^[$T ]*//" | sort)
want=$(printf '%s\n' \
    'clk_back = !clkdiv3_en_set(clkdiv3_en_orig);' \
    'ret = clkdiv3_en_set(clkdiv3_en_orig | CLKDIV_EN);' \
    'static int clkdiv3_en_set(unsigned int v)' | sort)
[ "$got" = "$want" ] || { echo "$got"; fail "clkdiv3_en_set call sites changed"; }
has "${T}if (clk_on && clk_ok == 1 && !(clkdiv3_en_orig & CLKDIV_EN)) {"
[ "$(grep -c 'regmap_update_bits\|regmap_bulk\|regmap_raw\|regmap_multi' $F)" = 0 ] || fail "other regmap writers"
# The UC120 transfers.
[ "$(grep -c 'spi_write_then_read(' $F)" = 2 ] || fail "spi_write_then_read must appear exactly twice (uc120_read, uc120_write)"
has "${T}ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));"
has "${T}ret = spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);"
has "${T}u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };"
has "${T}if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO || (cmd & 1)) {"
has "#define UC120_CMD 0x00${T}${T}${T}${T}/* command / TX length: writing it sends; never touched */"
has "#define UC120_TX_FIFO 0x10"
has "#define UC120_RX_FIFO 0x11${T}${T}${T}/* reading it pops data */"
has "static const u8 read_regs[] = { 0x01, 0x02, 0x04, 0x05, 0x07, 0x0d };"
has "static const u8 write_regs[] = { 0x04, 0x05, 0x0d };"
has "static const u8 init_vals[] = { 0x06, 0x88, 0x02 };"
has "${T}if (idx >= ARRAY_SIZE(write_regs)) {"
has "${T}tx[0] = (write_regs[idx] << 3) | 1;"
[ "$(grep -o 'uc120_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_write(spi, i, init_vals[i]) uc120_write(spi, i, v) uc120_write(struct spi_device *spi, unsigned int idx, u8 val) " ] ||
    fail "uc120_write is called with something other than the init values or the restore value"
has "${T}${T}u8 v = real ? pre[r] : 0x00;"
[ "$(grep -c 'ioremap(' $F)" = 1 ] || fail "ioremap must appear once"
echo "source checks: passed"
echo 'obj-m := lumia-usbc-pinclk.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-usbc-pinclk.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-usbc-pinclk.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-usbc-pinclk.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-usbc-pinclk.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-usbc-pinclk.ko | awk '{print $2}' | tr '\n' ' ')"
changes=$(aarch64-linux-gnu-nm -u lumia-usbc-pinclk.ko | awk '{print $2}' | grep -v -x -E '_printk|__fentry__|of_find_node_opts_by_path|of_find_compatible_node|of_address_to_resource|of_node_put|of_get_parent|of_property_read_variable_u32_array|of_property_read_u32_index|of_device_is_compatible|of_find_device_by_node|dev_get_regmap|regmap_read|put_device|gpio_device_find_by_fwnode|gpio_device_get_chip|gpio_device_put|gpiochip_line_is_valid|gpio_device_get_desc|gpiod_get_raw_value|of_fwnode_ops|bus_find_device|device_match_of_node|spi_bus_type|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|memset|__stack_chk_fail|__stack_chk_guard|snprintf|msleep|__udelay|__const_udelay|param_ops_bool' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
[ "$changes" = "__ioremap_prot iounmap regmap_write spi_write_then_read " ] || { echo "UNEXPECTED CALLS (expected exactly __ioremap_prot, iounmap, regmap_write, spi_write_then_read)" >&2; exit 1; }
cp lumia-usbc-pinclk.ko $OUT/
ls -l $OUT/lumia-usbc-pinclk.ko
sha256sum $OUT/lumia-usbc-pinclk.ko | cut -c1-16
