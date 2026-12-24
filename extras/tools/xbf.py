#!/usr/bin/env python3
"""Read compiled XAML (XBF, version 2) from Windows 10 Mobile apps, without running anything.

An XBF file starts with a header (magic "XBF\\0", the sizes of its metadata and node stream, version 2.1, the offsets
of six tables), then the tables, then the node stream:
  strings          every name and literal, UTF-16 (a count, then length-prefixed strings, each with a 0 terminator)
  assemblies       (kind, string)
  type namespaces  (assembly, string)
  types            (flags, namespace, string)
  properties       (flags, type, string)
  xml namespaces   (string)

Usage:
  xbf.py tables FILE...          print the tables
  xbf.py strings FILE...         print only the strings
  xbf.py carve PRI OUTDIR        copy every XBF stored in a resources.pri (C++ and .NET Native apps keep their XAML
                                 there) to OUTDIR, named after the x:Class or the first page-like string inside

The node stream (the element tree and values) is not decoded here.
"""

import os
import re
import struct
import sys

MAGIC = b'XBF\x00'
HEADER = 0x84           # magic, 2 sizes, 2 version words, 6 table offsets (u64), 64-byte hash


class Xbf:
    def __init__(self, data):
        if data[:4] != MAGIC:
            raise ValueError('not an XBF file')
        self.data = data
        (self.metadata_size, self.node_size, self.major, self.minor) = struct.unpack_from('<4I', data, 4)
        offs = struct.unpack_from('<6Q', data, 20)
        base = HEADER - offs[0]                 # offsets count from the end of the first three words
        self.base = base
        p = HEADER
        n, = struct.unpack_from('<i', data, p); p += 4
        self.strings = []
        for _ in range(n):
            ln, = struct.unpack_from('<i', data, p); p += 4
            self.strings.append(data[p:p + 2 * ln].decode('utf-16-le', 'replace'))
            p += 2 * ln
            if self.major >= 2:
                p += 2                          # the terminator
        def table(off, fmt):
            q = base + off
            cnt, = struct.unpack_from('<i', data, q); q += 4
            sz = struct.calcsize(fmt)
            return [struct.unpack_from(fmt, data, q + i * sz) for i in range(cnt)]
        self.assemblies = table(offs[1], '<2i')
        self.type_namespaces = table(offs[2], '<2i')
        self.types = table(offs[3], '<3i')
        self.properties = table(offs[4], '<3i')
        self.xml_namespaces = table(offs[5], '<i')
        self.size = base + self.metadata_size + self.node_size

    def s(self, i):
        return self.strings[i] if 0 <= i < len(self.strings) else '#%d' % i

    def type_name(self, i):
        if 0 <= i < len(self.types):
            flags, ns, name = self.types[i]
            nsn = self.s(self.type_namespaces[ns][1]) if 0 <= ns < len(self.type_namespaces) else '?'
            return '%s.%s' % (nsn, self.s(name))
        return '#%d' % i

    def dump(self, out):
        out('XBF %d.%d: metadata %d bytes, nodes %d bytes' % (self.major, self.minor, self.metadata_size,
                                                             self.node_size))
        out('-- xml namespaces')
        for (i,) in self.xml_namespaces:
            out('  ' + self.s(i))
        out('-- assemblies')
        for kind, i in self.assemblies:
            out('  %d %s' % (kind, self.s(i)))
        out('-- types')
        for t in range(len(self.types)):
            out('  %3d %s (flags %#x)' % (t, self.type_name(t), self.types[t][0]))
        out('-- properties')
        for flags, t, i in self.properties:
            out('  %s.%s (flags %#x)' % (self.type_name(t).rsplit('.', 1)[-1], self.s(i), flags))
        out('-- strings')
        for i, st in enumerate(self.strings):
            out('  %4d %r' % (i, st))


def carve(pri, outdir):
    data = open(pri, 'rb').read()
    os.makedirs(outdir, exist_ok=True)
    n = 0
    for m in re.finditer(re.escape(MAGIC), data):
        try:
            x = Xbf(data[m.start():])
        except Exception:
            continue
        if x.major != 2 or not x.strings:
            continue
        blob = data[m.start():m.start() + x.size]
        name = None
        for st in x.strings:              # x:Class names look like Namespace.Page
            if re.fullmatch(r'[A-Za-z_][\w]*(\.[A-Za-z_]\w*)+', st) and not st.startswith(('Windows.', 'System.')):
                name = st
                break
        name = name or 'xbf-%08x' % m.start()
        path = os.path.join(outdir, name + '.xbf')
        k = 2
        while os.path.exists(path):
            path = os.path.join(outdir, '%s.%d.xbf' % (name, k))
            k += 1
        with open(path, 'wb') as f:
            f.write(blob)
        n += 1
        print('%8d %6d  %s' % (m.start(), len(blob), os.path.basename(path)))
    print('%d XBF files' % n)


def main(argv):
    if len(argv) < 3 or argv[1] not in ('tables', 'strings', 'carve'):
        print(__doc__)
        return 2
    if argv[1] == 'carve':
        carve(argv[2], argv[3])
        return 0
    for f in argv[2:]:
        x = Xbf(open(f, 'rb').read())
        if len(argv) > 3:
            print('=== ' + f)
        if argv[1] == 'tables':
            x.dump(print)
        else:
            for st in x.strings:
                print(st)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
