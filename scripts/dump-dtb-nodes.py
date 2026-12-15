"""Print every property of DTB nodes whose path contains any of the given substrings (read-only)."""
import struct
import sys

data = open(sys.argv[1], 'rb').read()
magic, totalsize, off_struct, off_strings = struct.unpack('>IIII', data[:16])
assert magic == 0xd00dfeed, 'not a DTB'


def string_at(off):
    end = data.index(b'\0', off_strings + off)
    return data[off_strings + off:end].decode()


def fmt(v):
    if v and all(32 <= c < 127 or c == 0 for c in v) and v.endswith(b'\0') and v[0] != 0:
        return '"' + '", "'.join(s.decode() for s in v.rstrip(b'\0').split(b'\0')) + '"'
    if len(v) % 4 == 0:
        return '<' + ' '.join(f'0x{x:x}' for x in struct.unpack(f'>{len(v) // 4}I', v)) + '>'
    return v.hex()


pos, path, nodes = off_struct, [], []
while True:
    tok = struct.unpack('>I', data[pos:pos + 4])[0]
    pos += 4
    if tok == 1:
        end = data.index(b'\0', pos)
        path.append(data[pos:end].decode())
        pos = (end + 4) & ~3
        nodes.append(['/'.join(path) or '/', {}])
    elif tok == 2:
        path.pop()
    elif tok == 3:
        ln, nameoff = struct.unpack('>II', data[pos:pos + 8])
        pos += 8
        cur = '/'.join(path) or '/'
        node = next(n for n in reversed(nodes) if n[0] == cur)
        node[1][string_at(nameoff)] = data[pos:pos + ln]
        pos = (pos + ln + 3) & ~3
    elif tok == 4:
        continue
    elif tok == 9:
        break

phandles = {struct.unpack('>I', pr['phandle'])[0]: p for p, pr in nodes if 'phandle' in pr}
for p, pr in nodes:
    if any(k in p for k in sys.argv[2:]):
        print(p)
        for k, v in pr.items():
            print(f'    {k} = {fmt(v)}')
if '--phandles' in sys.argv:
    for h in sorted(phandles):
        print(hex(h), phandles[h])
