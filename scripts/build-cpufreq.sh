#!/bin/sh
# CPU frequency scaling step 1: build clk-cpu-msm8992.ko (cpufreq/clk-cpu-msm8992.c) against linux-aarch64 7.3.8-2
# and check it like the battery module, then compile cpufreq/talkman-cpufreq.dtso and apply it to
# out/dtbs/talkman-memscale.dtb -> out/dtbs/talkman-cpufreq.dtb, printing the decompiled differences (nothing may be
# removed).
set -eu
L=/mnt/c/Users/USER/Desktop/LumiaLinux
S=/tmp/lumia-cpuclk
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
SYMV=$B/Module.symvers
rm -rf $S && mkdir -p $S
tr -d '\r' < $L/cpufreq/clk-cpu-msm8992.c > $S/clk-cpu-msm8992.c
cd $S
echo 'obj-m := clk-cpu-msm8992.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f clk-cpu-msm8992.ko ] || { echo "no module built" >&2; exit 1; }
modinfo clk-cpu-msm8992.ko | grep -E '^(vermagic|alias|depends)'
missing=0
for s in $(aarch64-linux-gnu-nm -u clk-cpu-msm8992.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u clk-cpu-msm8992.ko | wc -l) undefined symbols resolve"
cp clk-cpu-msm8992.ko $L/out/

W=/tmp/lumia-cpufreq-dtb; rm -rf $W; mkdir -p $W
BASE=$L/out/dtbs/talkman-memscale.dtb
OUTDTB=$L/out/dtbs/talkman-cpufreq.dtb
tr -d '\r' < $L/cpufreq/talkman-cpufreq.dtso > $W/in.dtso
# Compiled alone, the overlay's clock node has no parent #address-cells (dtc assumes 2 and warns about reg); in
# the result it sits under /soc@0 (1 and 1), and the final DTB is checked below.
dtc -@ -I dts -O dtb -o $W/cpufreq.dtbo $W/in.dtso 2>&1 | grep -v -E 'avoid_unnecessary_addr_size|unique_unit_address|reg_format|Failed prerequisite|avoid_default_addr_size' || true
fdtoverlay -i $BASE -o $OUTDTB $W/cpufreq.dtbo
dtc -I dtb -O dts -s $BASE -o $W/base.dts 2>/dev/null
dtc -I dtb -O dts -s $OUTDTB -o $W/new.dts 2>/dev/null
ls -l $BASE $OUTDTB
echo "--- warnings in the final DTB about the new nodes (expect none):"
dtc -I dtb -O dts $OUTDTB -o /dev/null 2>&1 | grep -E 'f9015000|opp-table-cluster|cpu@' || echo "(none)"
echo "--- lines removed from the memscale DTB (expect none):"
diff $W/base.dts $W/new.dts | grep '^<' || echo "(none)"
echo "--- added:"
diff $W/base.dts $W/new.dts | grep '^>'
