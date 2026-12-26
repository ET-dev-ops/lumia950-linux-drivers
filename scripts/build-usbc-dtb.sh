#!/bin/bash
# Build out/dtbs/talkman-usbc.dtb: the default DTB (out/dtbs/talkman-cpufreq.dtb) with SPI10 set up as on Windows
# (usb/talkman-usbc-spi10.dtso: gpio53/54 on function 2 "pci_e0", gpio55/56 on blsp_spi10) and without "dmas" /
# "dma-names" on spi@f9966000 (fdtput -d), so spi-qup binds the UC120's bus at boot in PIO mode.
# Checks the decompiled difference against the base exactly: only those lines may go and come.
set -eu
export LC_ALL=C
L=/mnt/c/Users/USER/Desktop/LumiaLinux
W=/tmp/lumia-usbcdtb; rm -rf $W; mkdir -p $W
BASE=$L/out/dtbs/talkman-cpufreq.dtb
OUTDTB=$L/out/dtbs/talkman-usbc.dtb
SPI=/soc@0/spi@f9966000
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
echo "base: $(sha256sum $BASE | cut -c1-16) $BASE"
tr -d '\r' < $L/usb/talkman-usbc-spi10.dtso > $W/in.dtso
dtc -I dts -O dtb -o $W/spi10.dtbo $W/in.dtso
fdtoverlay -i $BASE -o $W/ovl.dtb $W/spi10.dtbo
cp $W/ovl.dtb $W/new.dtb
fdtput -d $W/new.dtb $SPI dmas
fdtput -d $W/new.dtb $SPI dma-names
# Readback of the changed nodes.
[ "$(fdtget -t s $W/new.dtb /soc@0/pinctrl@fd510000/blsp2-spi10-default-state/data-pins function)" = pci_e0 ] ||
    fail "data-pins function"
[ "$(fdtget -t s $W/new.dtb /soc@0/pinctrl@fd510000/blsp2-spi10-default-state/data-pins pins)" = "gpio53 gpio54" ] ||
    fail "data-pins pins"
[ "$(fdtget -t s $W/new.dtb /soc@0/pinctrl@fd510000/blsp2-spi10-default-state/default-pins pins)" = "gpio55 gpio56" ] ||
    fail "default-pins pins"
[ "$(fdtget -t s $W/new.dtb /soc@0/pinctrl@fd510000/blsp2-spi10-default-state/default-pins function)" = blsp_spi10 ] ||
    fail "default-pins function"
! fdtget $W/new.dtb $SPI dmas >/dev/null 2>&1 || fail "dmas still there"
! fdtget $W/new.dtb $SPI dma-names >/dev/null 2>&1 || fail "dma-names still there"
[ "$(fdtget -t s $W/new.dtb $SPI/ice5lp2k@0 compatible)" = lattice,ice40-fpga-mgr ] || fail "UC120 node changed"
# The whole difference, decompiled and sorted.
dtc -I dtb -O dts -s -q $BASE -o $W/base.dts
dtc -I dtb -O dts -s -q $W/new.dtb -o $W/new.dts
diff $W/base.dts $W/new.dts > $W/diff.txt || true
cat $W/diff.txt
got_rm=$(grep '^<' $W/diff.txt | sed 's/^<[[:space:]]*//' | sort | tr '\n' '|')
got_add=$(grep '^>' $W/diff.txt | sed 's/^>[[:space:]]*//' | grep -v '^$' | sort | tr '\n' '|')
want_rm=$(printf '%s\n' 'dma-names = "tx", "rx";' 'dmas = <0x36 0x12 0x36 0x13>;' 'pins = "gpio53", "gpio54", "gpio55";' | sort | tr '\n' '|')
want_add=$(printf '%s\n' 'pins = "gpio55", "gpio56";' 'data-pins {' 'pins = "gpio53", "gpio54";' 'function = "pci_e0";' \
    'drive-strength = <0x0a>;' 'bias-pull-down;' '};' | sort | tr '\n' '|')
[ "$got_rm" = "$want_rm" ] || fail "removed lines differ: $got_rm"
[ "$got_add" = "$want_add" ] || fail "added lines differ: $got_add"
# The removed dmas must be spi@f9966000's (the only node using <0x36 0x12 0x36 0x13>).
[ "$(grep -c 'dmas = <0x36 0x12 0x36 0x13>;' $W/base.dts)" = 1 ] || fail "the BAM channels 0x12/0x13 are used elsewhere"
dtc -I dtb -O dtb -o /dev/null $W/new.dtb 2>&1 | grep -v -E 'Warning \((avoid_unnecessary_addr_size|unique_unit_address|reg_format|avoid_default_addr_size|simple_bus_reg|unit_address_vs_reg|graph_)' || true
cp $W/new.dtb $OUTDTB
ls -l $BASE $OUTDTB
echo "talkman-usbc.dtb: $(sha256sum $OUTDTB | cut -c1-16)"
echo "checks: passed"
