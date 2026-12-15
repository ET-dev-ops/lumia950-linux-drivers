#!/bin/bash
# Dry-run lumia-mdss-dump against a sparse fake "/dev/mem" with a few registers set.
set -eu
T=/tmp/lumia-mdss-test; rm -rf $T; mkdir -p $T
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux/scripts/firstboot/overlay/usr/local/sbin/lumia-mdss-dump
tr -d '\r' < $SRC | sed "s|'/dev/mem'|'$T/mem'|; s/ | os.O_SYNC//" > $T/dump.py
python3 - "$T/mem" <<'EOF'
import struct, sys
f = open(sys.argv[1], 'wb'); f.truncate(0x100000000)
def w(a, v): f.seek(a); f.write(struct.pack('<I', v))
M = 0xfd8c0000
w(M + 0x2304, 0x80000000)          # mdss gdsc on
for o in (0x2308, 0x231c, 0x233c, 0x2344, 0x2314):  # ahb, mdp, byte0, esc0, pclk0 running
    w(M + o, 0x00000001)
for o in (0x2340, 0x2348, 0x403c):  # byte1, esc1, oxili ahb off
    w(M + o, 0x80000000)
w(0xfd901000, 0x10060000)          # MDP HW_VERSION
w(0xfd96b000, 1)                    # INTF1 timing engine
w(0xfd998004, 0x175)                # DSI0 CTRL
EOF
python3 $T/dump.py $T/out.txt > /dev/null
grep -E 'mdss_gdsc|mdss_ahb|DSI|GPU|INTF1|MDP top|0xfd901000|0xfd96b000|0xfd998000|done' $T/out.txt
