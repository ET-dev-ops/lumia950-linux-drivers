"""Dump the inline-name memory-map table around 'Display Reserved' and search for 1440/2560 constants."""
import re
import struct
import sys

data = open(sys.argv[1], 'rb').read()
anchor = data.index(b'Display Reserved\0')

# Walk backwards/forwards in steps of the struct size to find all entries.
# Layout guess from the anchor: CHAR8 Name[32]; UINT64 Base; UINT64 Length; UINT32 x4 -> 0x40 bytes
for stride in (0x38, 0x40, 0x48):
    ok = 0
    for k in range(-40, 40):
        off = anchor + k * stride
        if off < 0 or off + stride > len(data):
            continue
        name = data[off:off + 32].split(b'\0')[0]
        if re.fullmatch(rb'[A-Za-z][A-Za-z0-9 _\-/()]{2,31}', name or b'-'):
            ok += 1
    print(f'stride {stride:#x}: {ok} plausible entries')

stride = 0x38
start = anchor
while start - stride >= 0 and re.fullmatch(rb'[A-Za-z][A-Za-z0-9 _\-/()]{2,31}', data[start - stride:start - stride + 32].split(b'\0')[0] or b'-'):
    start -= stride
off = start
print(f'\ntable starts at {start:#x} (stride {stride:#x})')
while True:
    name = data[off:off + 32].split(b'\0')[0]
    if not re.fullmatch(rb'[A-Za-z][A-Za-z0-9 _\-/()]{2,31}', name or b'-'):
        break
    base, length = struct.unpack_from('<QQ', data, off + 32)
    rest = struct.unpack_from('<4I', data, off + 48)[:2]
    print(f'  {name.decode():32} base={base:#011x} len={length:#010x} end={base + length:#011x} {rest}')
    off += stride

print('\n1440/2560 constant pairs (u32 within 16 bytes):')
for m in re.finditer(re.escape(struct.pack('<I', 1440)), data):
    win = data[m.start() - 16:m.start() + 20]
    if struct.pack('<I', 2560) in win:
        print(f'  @{m.start():#x}: {win.hex(" ", 4)}')
