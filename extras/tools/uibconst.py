"""Decode a compiled UIX constants file (UIB, from the Windows 10 Mobile shell's *Assets*.dll resources).

Layout worked out from StartAssets1440x2560!Constants.uix (2026-12-25):
  0x00 'UIB\\x1a', version, sizes, a length-prefixed res:// path to the shared data table.
  Then u16 1, u32 ?, u32 n, u16 0, n imports of 10 bytes, then one or more constant groups, each next one right after the previous group's names:
    u32 ?, u32 variant table, u32 names, u32 resolution names (values count from here), u32 count, 3 bytes, 0x4a padding,
    a u16 type code per constant, 0x4a padding, the offset tables (u16 per constant, one table per variant).
  Variant table: u16 n, then n x (u32 name offset from the resolution names, u32 table offset).
  Type codes: 0x7a int, 0xc7 float, 0x79 inset (l,t,r,b floats), 0xc8 size (w,h), 0xea vector3, others raw.
Get the file out of the DLL with tools/peres.py (e.g. StartAssets1440x2560.dll's CONSTANTS.UIX resource).
Usage: python -I uibconst.py FILE [VARIANT]   every constant with its type and its value in each screen variant
       (ResolutionIndependent, 480x800 ... 1080x1920s20); VARIANT keeps the variants whose name contains it.
Run it with -I on extracted data (README.md).
"""
import struct, sys

SIZES = {0x7a: 4, 0xc7: 4, 0x79: 16, 0xc8: 8, 0xea: 12}


def lstring(b, o):
    ln = b[o]
    if not b[o + 1] & 0x80:
        raise ValueError('string at %#x' % o)
    return b[o + 2:o + 2 + ln].decode('latin-1'), o + 2 + ln


def group(b, h):
    _, vtab, names_at, res_at, count = struct.unpack_from('<IIIII', b, h)
    nvar = struct.unpack_from('<H', b, vtab)[0]
    variants, first = [], None
    for k in range(nvar):
        noff, toff = struct.unpack_from('<II', b, vtab + 2 + 8 * k)
        name, _ = lstring(b, res_at + noff)
        variants.append((name, struct.unpack_from('<%dH' % count, b, toff)))
        first = toff if first is None else min(first, toff)
    o = h + 23                       # 3 bytes after the count, then 0x4a padding ('J') before the types
    while b[o] == 0x4a:
        o += 1
    types = struct.unpack_from('<%dH' % count, b, o)
    names = []
    o = names_at
    for _ in range(count):
        n, o = lstring(b, o)
        names.append(n)
    return dict(res_at=res_at, types=types, names=names, variants=variants, end=o)


def groups(b):
    assert b[:4] == b'UIB\x1a', 'not UIB'
    end = 0x17 + b[0x15]                                    # res:// path of the shared data table
    n = struct.unpack_from('<I', b, end + 6)[0]             # u16 1, u32 ?, u32 n, u16 0, n x 10-byte imports
    out, h = [], end + 12 + 10 * n
    while h + 24 < len(b):
        try:
            g = group(b, h)
        except Exception:
            break
        out.append(g)
        h = g['end']
    return out


def value(b, base, off, t):
    o = base + off
    if t == 0x7a:
        return struct.unpack_from('<i', b, o)[0]
    if t == 0xc7:
        return round(struct.unpack_from('<f', b, o)[0], 3)
    if t in (0x79, 0xc8, 0xea):
        n = SIZES[t] // 4
        return tuple(round(v, 3) for v in struct.unpack_from('<%df' % n, b, o))
    return b[o:o + 8].hex()


def table(b, want=None):
    """{name: {variant: value}} for every group of the file."""
    out = {}
    for g in groups(b):
        for i, (n, t) in enumerate(zip(g['names'], g['types'])):
            out[n] = {v: value(b, g['res_at'], tab[i], t) for v, tab in g['variants'] if not want or want in v}
    return out


if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    want = sys.argv[2] if len(sys.argv) > 2 else None
    for g in groups(b):
        vs = [(v, tab) for v, tab in g['variants'] if not want or want in v]
        print('== group: %d constants, variants %s' % (len(g['names']), [v for v, _ in vs]))
        for i, (n, t) in enumerate(zip(g['names'], g['types'])):
            vals = [value(b, g['res_at'], tab[i], t) for _, tab in vs]
            print('%-52s %02x %s' % (n, t, ' | '.join(str(v) for v in vals)))
