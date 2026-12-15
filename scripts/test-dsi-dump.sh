#!/bin/bash
# Dry-run lumia-dsi-dump against a sparse fake "/dev/mem": checks the gate is enabled then restored.
set -eu
T=/tmp/lumia-dsi-test; rm -rf $T; mkdir -p $T
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux/scripts/firstboot/overlay/usr/local/sbin/lumia-dsi-dump
tr -d '\r' < $SRC | sed "s|'/dev/mem'|'$T/mem'|g; s/ | os.O_SYNC//g" > $T/dump.py
python3 - "$T/mem" <<'EOF'
import struct, sys
f = open(sys.argv[1], 'wb'); f.truncate(0x100000000)
def w(a, v): f.seek(a); f.write(struct.pack('<I', v))
M = 0xfd8c0000
w(M + 0x2304, 0x80000000)
for o in (0x2308, 0x233c, 0x2344, 0x2340, 0x2348): w(M + o, 1)
w(M + 0x502c, 0x00008000)       # fake: gate shows running once enabled (no CLK_OFF bit)
w(0xfd998000, 0x10030000)
EOF
python3 $T/dump.py $T/out.txt > /dev/null
grep -E 'CBCR|DSI0 ctrl|0xfd998000|done' $T/out.txt
python3 -c "import struct;f=open('$T/mem','rb');f.seek(0xfd8c502c);print('gate after run: %08x' % struct.unpack('<I',f.read(4)))"
