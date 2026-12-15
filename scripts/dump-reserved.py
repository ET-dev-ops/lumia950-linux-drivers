"""Print reserved-memory regions, /memory and /chosen of a DTB (read-only)."""
import importlib.util
import struct
import sys

spec = importlib.util.spec_from_file_location('fb', __file__.replace('dump-reserved.py', 'add-simplefb.py'))
fb = importlib.util.module_from_spec(spec); spec.loader.exec_module(fb)

root, rsv, _ = fb.parse(open(sys.argv[1], 'rb').read())
print('memreserve:', [(hex(a), hex(s)) for a, s in rsv])
rm = root.child('reserved-memory')
print('reserved-memory props:', {k: v.hex() for k, v in rm.props})
for c in rm.children:
    p = dict(c.props)
    r = p.get('reg', b'')
    regs = [(hex(struct.unpack('>Q', r[i:i + 8])[0]), hex(struct.unpack('>Q', r[i + 8:i + 16])[0]))
            for i in range(0, len(r), 16)]
    flags = 'no-map' if 'no-map' in p else ''
    comp = p.get('compatible', b'').decode(errors='replace')
    print(f'{c.name:28} reg={regs} {flags} {comp}')
mem = next(c for c in root.children if c.name.startswith('memory@'))
print('memory:', dict(mem.props).get('reg', b'').hex())
print('chosen:', {k: v for k, v in root.child('chosen').props})
