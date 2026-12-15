#!/bin/bash
# Compile display/talkman-gpu.dtso and apply it to out/dtbs/talkman-display.dtb.
# Output: out/dtbs/talkman-gpu.dtb. Prints the decompiled difference against the display DTB.
set -eu
L=/mnt/c/Users/USER/Desktop/LumiaLinux
K=/tmp/lumia-ksrc/linux-7.3.8
W=/tmp/lumia-gpudtb; rm -rf $W; mkdir -p $W
BASE=$L/out/dtbs/talkman-display.dtb
tr -d '\r' < $L/display/talkman-gpu.dtso > $W/in.dtso
cpp -nostdinc -undef -x assembler-with-cpp -P -I $K/include $W/in.dtso > $W/pp.dtso
dtc -@ -I dts -O dtb -o $W/gpu.dtbo $W/pp.dtso 2>&1 | grep -v -E 'avoid_unnecessary_addr_size|unique_unit_address' || true
fdtoverlay -i $BASE -o $L/out/dtbs/talkman-gpu.dtb $W/gpu.dtbo
dtc -I dtb -O dts -s $BASE -o $W/base.dts 2>/dev/null
dtc -I dtb -O dts -s $L/out/dtbs/talkman-gpu.dtb -o $W/new.dts 2>/dev/null
ls -l $BASE $L/out/dtbs/talkman-gpu.dtb
echo "--- lines removed from the display DTB (expect none):"
diff $W/base.dts $W/new.dts | grep '^<' || echo "(none)"
echo "--- added:"
diff $W/base.dts $W/new.dts | grep '^>'
