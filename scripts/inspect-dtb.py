"""Minimal FDT reader: prints node paths with compatible/status, filtered to boot-relevant nodes."""
import struct, sys

data = open(sys.argv[1], 'rb').read()
magic, totalsize, off_struct, off_strings = struct.unpack('>IIII', data[:16])
assert magic == 0xd00dfeed, 'not a DTB'

def string_at(off):
    end = data.index(b'\0', off_strings + off)
    return data[off_strings + off:end].decode()

pos, path, nodes = off_struct, [], []
props = {}
while True:
    tok = struct.unpack('>I', data[pos:pos + 4])[0]; pos += 4
    if tok == 1:
        end = data.index(b'\0', pos); name = data[pos:end].decode()
        pos = (end + 4) & ~3
        path.append(name); props = {}
        nodes.append(('/'.join(path) or '/', props))
    elif tok == 2:
        path.pop()
        props = nodes[-1][1] if nodes else {}
    elif tok == 3:
        ln, nameoff = struct.unpack('>II', data[pos:pos + 8]); pos += 8
        val = data[pos:pos + ln]; pos = (pos + ln + 3) & ~3
        nodes[-1][1][string_at(nameoff)] = val
    elif tok == 4:
        continue
    elif tok == 9:
        break

keys = ('framebuffer', 'mmc', 'sdhc', 'usb', 'touch', 'rmi', 'i2c', 'chosen', 'memory', 'reserved', 'gpio-keys', 'pwrkey', 'display', 'panel', 'mdss', 'gpu', 'wifi', 'pcie', 'bcm')
for p, pr in nodes:
    lp = p.lower()
    if any(k in lp for k in keys):
        comp = pr.get('compatible', b'').replace(b'\0', b' ').decode(errors='replace').strip()
        status = pr.get('status', b'').rstrip(b'\0').decode(errors='replace')
        extra = ''
        if 'framebuffer' in lp:
            for k in ('width', 'height', 'stride'):
                if k in pr: extra += f' {k}={struct.unpack(">I", pr[k][:4])[0]}'
            if 'reg' in pr: extra += ' reg=' + pr['reg'].hex()
        print(f'{p} | {comp} | status={status or "(default okay)"}{extra}')
