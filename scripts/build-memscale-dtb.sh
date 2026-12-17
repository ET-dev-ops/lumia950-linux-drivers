#!/bin/bash
# Compile display/talkman-memscale.dtso (memory clock scaling: interconnect providers, GPU and MDSS bandwidth)
# and apply it to out/dtbs/talkman-gpu.dtb, then display/talkman-cpubw.dtso (step 2: the CPU path's OPP table)
# on top of that. Outputs: out/dtbs/talkman-memscale.dtb, out/dtbs/talkman-cpubw.dtb. Prints the decompiled
# differences (nothing may be removed).
set -eu
L=/mnt/c/Users/USER/Desktop/LumiaLinux
W=/tmp/lumia-memdtb; rm -rf $W; mkdir -p $W
BASE=$L/out/dtbs/talkman-gpu.dtb
OUTDTB=$L/out/dtbs/talkman-memscale.dtb
tr -d '\r' < $L/display/talkman-memscale.dtso > $W/in.dtso
tr -d '\r' < "$L/interconnect/lumia,msm8992-icc.h" > "$W/lumia,msm8992-icc.h"
cpp -nostdinc -undef -x assembler-with-cpp -P -I $W $W/in.dtso > $W/pp.dtso
dtc -@ -I dts -O dtb -o $W/mem.dtbo $W/pp.dtso 2>&1 | grep -v -E 'avoid_unnecessary_addr_size|unique_unit_address' || true
fdtoverlay -i $BASE -o $OUTDTB $W/mem.dtbo
dtc -I dtb -O dts -s $BASE -o $W/base.dts 2>/dev/null
dtc -I dtb -O dts -s $OUTDTB -o $W/new.dts 2>/dev/null
ls -l $BASE $OUTDTB
echo "--- lines removed from the GPU DTB (expect none):"
diff $W/base.dts $W/new.dts | grep '^<' || echo "(none)"
echo "--- added:"
diff $W/base.dts $W/new.dts | grep '^>'
# Step 2: the CPU path's OPP table, on top of talkman-memscale.dtb
CPUDTB=$L/out/dtbs/talkman-cpubw.dtb
tr -d '\r' < $L/display/talkman-cpubw.dtso > $W/cpu.dtso
dtc -@ -I dts -O dtb -o $W/cpu.dtbo $W/cpu.dtso 2>&1 | grep -v -E 'avoid_unnecessary_addr_size|unique_unit_address' || true
fdtoverlay -i $OUTDTB -o $CPUDTB $W/cpu.dtbo
dtc -I dtb -O dts -s $CPUDTB -o $W/cpu.dts 2>/dev/null
ls -l $CPUDTB
echo "--- lines removed from the memscale DTB (expect none):"
diff $W/new.dts $W/cpu.dts | grep '^<' || echo "(none)"
echo "--- added:"
diff $W/new.dts $W/cpu.dts | grep '^>'
