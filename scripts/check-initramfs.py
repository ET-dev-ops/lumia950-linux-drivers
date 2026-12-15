"""List a gzip'd newc initramfs and check that /init and every ELF's NEEDED libraries are present."""
import gzip
import struct
import sys

blob = gzip.open(sys.argv[1]).read()
pos, entries = 0, {}
while True:
    assert blob[pos:pos + 6] == b'070701', f'bad magic at {pos}'
    f = [int(blob[pos + 6 + i * 8:pos + 14 + i * 8], 16) for i in range(13)]
    mode, size, namesize, rmaj, rmin = f[1], f[6], f[11], f[9], f[10]
    name = blob[pos + 110:pos + 110 + namesize - 1].decode()
    pos = (pos + 110 + namesize + 3) & ~3
    data = blob[pos:pos + size]
    pos = (pos + size + 3) & ~3
    if name == 'TRAILER!!!':
        break
    entries[name] = (mode, data, (rmaj, rmin))


def needed(elf):
    if elf[:4] != b'\x7fELF':
        return []
    shoff, = struct.unpack_from('<Q', elf, 0x28)
    shentsize, shnum = struct.unpack_from('<HH', elf, 0x3A)
    secs = [struct.unpack_from('<IIQQQQIIQQ', elf, shoff + i * shentsize) for i in range(shnum)]
    dyn = next((s for s in secs if s[1] == 6), None)
    if not dyn:
        return []
    strtab = secs[dyn[6]]
    out = []
    for i in range(0, dyn[5], 16):
        tag, val = struct.unpack_from('<qQ', elf, dyn[4] + i)
        if tag == 1:
            s = strtab[4] + val
            out.append(elf[s:elf.index(b'\0', s)].decode())
    return out


def resolve(name):
    seen = 0
    while name in entries and (entries[name][0] & 0o170000) == 0o120000 and seen < 10:
        target = entries[name][1].decode()
        name = target.lstrip('/') if target.startswith('/') else '/'.join(name.split('/')[:-1] + [target])
        seen += 1
    return name


problems = []
init = entries.get('init')
print('init:', oct(init[0]) if init else 'MISSING', init[1][:20] if init else '')
print('dev/console:', entries.get('dev/console', (0, 0, None))[2])
for name, (mode, data, _) in sorted(entries.items()):
    if (mode & 0o170000) == 0o100000 and data[:4] == b'\x7fELF':
        for lib in needed(data):
            if resolve('usr/lib/' + lib) not in entries:
                problems.append(f'{name}: missing {lib}')
for b in ['bash', 'mount', 'findfs', 'switch_root', 'tar', 'chroot', 'sed', 'date', 'sleep', 'cp', 'rm', 'cat', 'mkdir', 'sync']:
    if 'usr/bin/' + b not in entries:
        problems.append(f'missing usr/bin/{b}')
for link in ('bin', 'lib', 'sbin'):
    print(link, '->', entries[link][1].decode() if link in entries else 'MISSING')
print(f'{len(entries)} entries;', 'PROBLEMS: ' + '; '.join(problems) if problems else 'all ELF dependencies satisfied')
