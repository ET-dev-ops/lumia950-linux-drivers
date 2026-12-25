"""List and copy out the resources of a Windows PE file (a DLL or EXE from the FFU), without running anything.

The Windows 10 Mobile shell keeps its compiled UIX markup and constants as resources: startmenu.dll (Start and the
app list), StartAssets1440x2560.dll (Start's sizes for each screen), ShellChrome.dll (the navigation and status
bars, the task switcher). tools/uibconst.py reads the constants.

Usage: python -I peres.py FILE.dll [OUTDIR]   lists every resource (type, name, language, size); with OUTDIR also
                                              writes each one there as TYPE_NAME_LANGUAGE.
Run it with -I on extracted data (README.md).
"""
import os
import struct
import sys


def resources(path):
    """(file bytes, [(path [type, name, language], file offset, size)]) of the PE file's resource tree."""
    with open(path, 'rb') as f:
        b = f.read()
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    if b[pe:pe + 4] != b'PE\0\0':
        raise ValueError('%s: not a PE file' % path)
    nsec = struct.unpack_from('<H', b, pe + 6)[0]
    optsz = struct.unpack_from('<H', b, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', b, opt)[0]
    datadir = opt + (96 if magic == 0x10b else 112)          # PE32 or PE32+
    rva = struct.unpack_from('<I', b, datadir + 2 * 8)[0]    # directory 2: resources
    sections = []
    for i in range(nsec):
        s = opt + optsz + 40 * i
        _name, vsize, va, rsize, roff = struct.unpack_from('<8sIIII', b, s)
        sections.append((va, max(vsize, rsize), roff))

    def offset(r):
        for va, size, roff in sections:
            if va <= r < va + size:
                return r - va + roff
        raise ValueError('RVA %#x is in no section' % r)

    out = []
    if not rva:
        return b, out
    base = offset(rva)

    def name_of(entry):
        if entry & 0x80000000:
            o = base + (entry & 0x7fffffff)
            n = struct.unpack_from('<H', b, o)[0]
            return b[o + 2:o + 2 + 2 * n].decode('utf-16-le')
        return entry

    def walk(o, path, depth):
        named, ids = struct.unpack_from('<HH', b, o + 12)
        for i in range(named + ids):
            nm, entry = struct.unpack_from('<II', b, o + 16 + 8 * i)
            if entry & 0x80000000:
                if depth < 3:
                    walk(base + (entry & 0x7fffffff), path + [name_of(nm)], depth + 1)
            else:
                drva, dsize = struct.unpack_from('<II', b, base + entry)
                out.append((path + [name_of(nm)], offset(drva), dsize))

    walk(base, [], 0)
    return b, out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    b, res = resources(argv[1])
    for p, _o, size in res:
        print('/'.join(str(x) for x in p), size)
    if len(argv) > 2:
        os.makedirs(argv[2], exist_ok=True)
        for p, o, size in res:
            name = '_'.join(str(x) for x in p).replace('/', '_').replace('\\', '_')
            with open(os.path.join(argv[2], name), 'wb') as f:
                f.write(b[o:o + size])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
