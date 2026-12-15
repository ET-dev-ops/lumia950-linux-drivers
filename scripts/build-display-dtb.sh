#!/bin/bash
# Compile display/talkman-display.dtso and apply it to the working DTB (I2C-PIO + BMI160 patch).
# Output: out/dtbs/talkman-display.dtb. Prints the decompiled difference against the base DTB.
set -eu
L=/mnt/c/Users/USER/Desktop/LumiaLinux
K=/tmp/lumia-ksrc/linux-7.3.8
W=/tmp/lumia-dtb; rm -rf $W; mkdir -p $W
BASE=$L/out/dtbs/talkman-i2c-pio.dtb
PCLK=${1:-138312500}
tr -d '\r' < $L/display/talkman-display.dtso > $W/in.dtso
cpp -nostdinc -undef -x assembler-with-cpp -P -I $K/include -DTALKMAN_PCLK_HZ=$PCLK $W/in.dtso > $W/pp.dtso
dtc -@ -I dts -O dtb -o $W/display.dtbo $W/pp.dtso 2>&1 | grep -v -E 'avoid_unnecessary_addr_size|unique_unit_address' || true
fdtoverlay -i $BASE -o $L/out/dtbs/talkman-display.dtb $W/display.dtbo
dtc -I dtb -O dts -s $BASE -o $W/base.dts 2>/dev/null
dtc -I dtb -O dts -s $L/out/dtbs/talkman-display.dtb -o $W/new.dts 2>/dev/null
echo "pixel clock per link: $PCLK Hz"
ls -l $BASE $L/out/dtbs/talkman-display.dtb
echo "--- lines removed from base (should be only mmcc clocks and __symbols__/__fixups__ bookkeeping):"
diff $W/base.dts $W/new.dts | grep '^<' || echo "(none)"
echo "--- added lines: $(diff $W/base.dts $W/new.dts | grep -c '^>')"
grep -n -A3 'clock-controller@fd8c0000 {' $W/new.dts | head -5
grep -n -E 'clocks = <0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x[0-9a-f]+ 0x00 0x00 0x00>' $W/new.dts | head -3
