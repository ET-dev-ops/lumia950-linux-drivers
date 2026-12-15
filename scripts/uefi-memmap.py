"""Find the Lumia950XLPkg memory-map table and framebuffer PCDs inside UEFI.elf (read-only).

Memory-map entries are {char *Name; UINT64 Base; UINT64 Length; ...}; the name pointers are
virtual addresses, so we locate name strings, map them through the ELF load segments, then
scan for 8-byte pointers to them followed by plausible base/length pairs.
"""
import re
import struct
import sys

data = open(sys.argv[1], 'rb').read()
assert data[:4] == b'\x7fELF' and data[4] == 2, 'expect ELF64'
e_phoff, = struct.unpack_from('<Q', data, 0x20)
e_phentsize, e_phnum = struct.unpack_from('<HH', data, 0x36)
segs = []
for i in range(e_phnum):
    p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
        struct.unpack_from('<IIQQQQQQ', data, e_phoff + i * e_phentsize)
    if p_type == 1:
        segs.append((p_offset, p_vaddr, p_filesz))
print('LOAD segments:', [(hex(o), hex(v), hex(s)) for o, v, s in segs])


def off2va(off):
    for o, v, s in segs:
        if o <= off < o + s:
            return v + off - o


def va2off(va):
    for o, v, s in segs:
        if v <= va < v + s:
            return o + va - v


names = {}
for m in re.finditer(rb'[A-Za-z][A-Za-z0-9 _\-/()]{3,40}\x00', data):
    names[off2va(m.start())] = m.group()[:-1].decode()

found = []
for off in range(0, len(data) - 24, 8):
    ptr, base, length = struct.unpack_from('<QQQ', data, off)
    if ptr in names and length and length < 0x100000000 and base < 0x200000000 and base % 0x1000 == 0 and length % 0x1000 == 0:
        found.append((off, names[ptr], base, length))
print(f'{len(found)} memory-map-like entries')
for off, name, base, length in found:
    print(f'  @{off:#08x} {name:32} base={base:#011x} len={length:#010x} end={base + length:#011x}')

for kw in (b'Display', b'Frame', b'frame', b'MipiFrame', b'Splash'):
    for m in re.finditer(kw, data):
        s = data[m.start():data.index(b'\0', m.start())][:60]
        print('string:', hex(m.start()), s)
