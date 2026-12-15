"""Copy a DTB and add /chosen/framebuffer@400000 (simple-framebuffer) for the Lumia 950 panel.

The WOA UEFI leaves the panel scanning out a 24bpp 1440x2560 buffer at 0x400000
(the 0xC00000-byte cont-splash region already reserved in the DT), so simplefb can
keep using it after ExitBootServices. Usage: add-simplefb.py IN.dtb OUT.dtb
"""
import struct
import sys

FB_BASE, WIDTH, HEIGHT, BPP = 0x400000, 1440, 2560, 3
STRIDE = WIDTH * BPP
FB_SIZE = STRIDE * HEIGHT
RESERVED_SIZE = 0xC00000


class Node:
    def __init__(self, name):
        self.name, self.props, self.children = name, [], []

    def child(self, name):
        return next((c for c in self.children if c.name == name), None)

    def set(self, key, value):
        self.props = [(k, v) for k, v in self.props if k != key] + [(key, value)]


def parse(blob):
    magic, total, off_struct, off_strings, off_rsv, version, last_comp, boot_cpu, size_strings, size_struct = \
        struct.unpack('>10I', blob[:40])
    assert magic == 0xD00DFEED and version >= 16
    strings = blob[off_strings:off_strings + size_strings]

    rsv, pos = [], off_rsv
    while True:
        addr, size = struct.unpack('>QQ', blob[pos:pos + 16]); pos += 16
        if addr == 0 and size == 0:
            break
        rsv.append((addr, size))

    stack, root, pos = [], None, off_struct
    while True:
        tok = struct.unpack('>I', blob[pos:pos + 4])[0]; pos += 4
        if tok == 1:
            end = blob.index(b'\0', pos)
            node = Node(blob[pos:end].decode())
            pos = (end + 4) & ~3
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
        elif tok == 2:
            stack.pop()
        elif tok == 3:
            length, nameoff = struct.unpack('>II', blob[pos:pos + 8]); pos += 8
            name = strings[nameoff:strings.index(b'\0', nameoff)].decode()
            stack[-1].props.append((name, blob[pos:pos + length]))
            pos = (pos + length + 3) & ~3
        elif tok == 4:
            continue
        elif tok == 9:
            break
        else:
            raise ValueError(f'bad token {tok:#x} at {pos - 4:#x}')
    return root, rsv, boot_cpu


def serialize(root, rsv, boot_cpu):
    strtab, stroff = bytearray(), {}

    def name_off(name):
        if name not in stroff:
            stroff[name] = len(strtab)
            strtab.extend(name.encode() + b'\0')
        return stroff[name]

    body = bytearray()

    def pad():
        while len(body) % 4:
            body.append(0)

    def emit(node):
        body.extend(struct.pack('>I', 1)); body.extend(node.name.encode() + b'\0'); pad()
        for key, value in node.props:
            body.extend(struct.pack('>III', 3, len(value), name_off(key))); body.extend(value); pad()
        for c in node.children:
            emit(c)
        body.extend(struct.pack('>I', 2))

    emit(root)
    body.extend(struct.pack('>I', 9))

    rsvblk = b''.join(struct.pack('>QQ', a, s) for a, s in rsv) + struct.pack('>QQ', 0, 0)
    off_rsv = 40
    off_struct = off_rsv + len(rsvblk)
    off_strings = off_struct + len(body)
    total = off_strings + len(strtab)
    header = struct.pack('>10I', 0xD00DFEED, total, off_struct, off_strings, off_rsv, 17, 16, boot_cpu,
                         len(strtab), len(body))
    return header + rsvblk + bytes(body) + bytes(strtab)


def u32(*vals):
    return b''.join(struct.pack('>I', v) for v in vals)


def main(src, dst):
    blob = open(src, 'rb').read()
    root, rsv, boot_cpu = parse(blob)

    reserved = root.child('reserved-memory')
    region = reserved and reserved.child(f'memory@{FB_BASE:x}')
    if region is None:
        sys.exit('reserved-memory/memory@400000 not found; refusing to add a framebuffer over unreserved RAM')
    reg = dict(region.props).get('reg', b'')
    if len(reg) != 16 or struct.unpack('>QQ', reg) != (FB_BASE, RESERVED_SIZE):
        sys.exit(f'unexpected cont-splash reg {reg.hex()}; refusing')
    assert FB_SIZE <= RESERVED_SIZE

    chosen = root.child('chosen')
    if chosen is None:
        chosen = Node('chosen'); root.children.append(chosen)
    if chosen.child(f'framebuffer@{FB_BASE:x}'):
        sys.exit('framebuffer node already present')
    chosen.set('#address-cells', u32(2))
    chosen.set('#size-cells', u32(2))
    chosen.set('ranges', b'')

    fb = Node(f'framebuffer@{FB_BASE:x}')
    fb.props = [
        ('compatible', b'simple-framebuffer\0'),
        ('reg', u32(0, FB_BASE, 0, FB_SIZE)),
        ('width', u32(WIDTH)),
        ('height', u32(HEIGHT)),
        ('stride', u32(STRIDE)),
        ('format', b'r8g8b8\0'),
        ('status', b'okay\0'),
    ]
    chosen.children.insert(0, fb)

    out = serialize(root, rsv, boot_cpu)
    # Round-trip check: reparse and confirm the node is there with the same values.
    r2, rsv2, _ = parse(out)
    fb2 = r2.child('chosen').child(f'framebuffer@{FB_BASE:x}')
    assert rsv2 == rsv and dict(fb2.props) == dict(fb.props)
    open(dst, 'wb').write(out)
    print(f'wrote {dst}: {len(blob)} -> {len(out)} bytes; fb {WIDTH}x{HEIGHT} r8g8b8 stride {STRIDE} '
          f'at {FB_BASE:#x} size {FB_SIZE:#x} (reserved {RESERVED_SIZE:#x})')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
