#!/usr/bin/env python3
"""Read a Windows app's resources.pri (format mrm_pri2), without running anything.

A PRI file holds an app's strings and, for C++ and .NET Native apps, its compiled XAML (XBF), keyed by names such as
/Resources/AppBarButton_Favorites/Label or /Files/Views/MainPage.xbf. Each name has one or more candidates, one per
language, scale or contrast.

Layout, as read here (found by reading the Lumia 950's apps; field names are ours):
  file header      "mrm_pri2", total size, table-of-contents offset, first section offset, section count
  TOC entry        16-byte section name, flags, qualifier, offset (from the first section), length
  each section     32-byte header (name again, length), body, then 0xDEF5FADE and the length
  [mrm_decn_info]  decisions -> qualifier sets -> qualifiers (language, scale, target size, ...)
  [mrm_hschemaex]  the name tree: scopes and items; 12-byte records (parent, path length, first letter, name
                   length, flags: 0x10 scope, 0x20 ASCII name, name offset, item index), then the name text
  [mrm_res_map2_]  per item: a decision and its first candidate; 8-byte candidates (kind 1: value type, data item
                   section and index; kind 0: value type, length and offset into the map's own data)
  [mrm_dataitem]   the values: string entries (u16 offset, length) and blob entries (u32 offset, length)
Value types: 0 UTF-16 string, 1 UTF-16 path, 2 embedded data, 3 ASCII string, 4 UTF-8 string, 5 ASCII path,
6 UTF-8 path.

Usage:
  pri.py list    PRI [REGEX]         every name and its values (strings in full, files by size), names matching REGEX
  pri.py strings PRI [REGEX]         only names under /Resources or */Resources/, "name = value" (first candidate)
  pri.py extract PRI OUTDIR [REGEX]  write each embedded file (XBF and the like) under OUTDIR by its name
"""

import os
import re
import struct
import sys


class Pri:
    def __init__(self, data):
        if data[:8] != b'mrm_pri2':
            raise ValueError('not an mrm_pri2 file')
        _, _, self.total, toc, first, nsec, _, _ = struct.unpack_from('<HHIIIHHI', data, 8)
        self.sections = []
        for i in range(nsec):
            ident, _, _, _, off, ln = struct.unpack_from('<16sHHIII', data, toc + 32 * i)
            body = data[first + off + 32:first + off + ln - 8]
            self.sections.append((ident.rstrip(b'\0 ').decode('ascii', 'replace'), body))
        self._names()
        self._decisions()
        self._map()

    def section(self, prefix):
        for i, (n, b) in enumerate(self.sections):
            if n.startswith(prefix):
                return i, b
        raise ValueError('no %s section' % prefix)

    def _names(self):
        _, b = self.section('[mrm_hschema')
        un, nl = struct.unpack_from('<HH', b, 2)
        p = 32 + 12 + 2 * un + 2 * nl
        p = (p + 3) & ~3
        _, _, n, nscopes, nitems, unicode_len, _, _ = struct.unpack_from('<HHIIIIII', b, p)
        p += 28
        recs = [struct.unpack_from('<HHHBBHH', b, p + 12 * i) for i in range(n)]
        p += 12 * n + 8 * nscopes + 2 * nitems
        uni, asc = b[p:p + 2 * unicode_len], b[p + 2 * unicode_len:]

        def name(r):
            flags = r[4]
            off = r[5] | ((flags & 0xf) << 16)
            if flags & 0x20:
                return asc[off:asc.index(b'\0', off)].decode('latin1')
            s = e = 2 * off
            while uni[e:e + 2] not in (b'\0\0', b''):
                e += 2
            return uni[s:e].decode('utf-16-le')

        full = {}
        self.items = {}
        for i, r in enumerate(recs):
            full[i] = '' if i == 0 else full[r[0]] + '/' + name(r)
            if not r[4] & 0x10:
                self.items[r[6]] = full[i]

    def _decisions(self):
        """decision -> (first, count) into the index table -> qualifier sets -> (first, count) -> qualifiers ->
        distinct qualifiers (12 bytes: ?, type, ?, ?, u32 offset of the value in the text, in characters).
        Qualifier type 0 is the language."""
        _, b = self.section('[mrm_decn_info]')
        nd, nq, nqs, ndec, nidx, dlen = struct.unpack_from('<6H', b, 0)
        p = 12
        self.decisions = [struct.unpack_from('<HH', b, p + 4 * i) for i in range(ndec)]
        p += 4 * ndec
        qsets = [struct.unpack_from('<HH', b, p + 4 * i) for i in range(nqs)]
        p += 4 * nqs
        quals = [struct.unpack_from('<4H', b, p + 8 * i)[0] for i in range(nq)]
        p += 8 * nq
        distinct = [struct.unpack_from('<4HI', b, p + 12 * i) for i in range(nd)]
        p += 12 * nd
        idx = struct.unpack_from('<%dH' % nidx, b, p)
        p += 2 * nidx
        text = b[p:p + 2 * dlen].decode('utf-16-le', 'replace')

        def value(off):
            e = text.find('\0', off)
            return text[off:e if e >= 0 else len(text)]

        self.qualifier_sets = []        # per qualifier set: {type: value}
        for first, count in qsets:
            qs = {}
            for k in range(count):
                dq = distinct[quals[idx[first + k]]]
                qs[dq[1]] = value(dq[4])
            self.qualifier_sets.append(qs)
        self.decision_sets = [[idx[first + j] for j in range(count)] for first, count in self.decisions]

    def _map(self):
        _, m = self.section('[mrm_res_map')
        envlen, _, _, hreflen, _, nvt, ni2g, ngroups, ninfos, ncands, dlen, ltlen = struct.unpack_from('<8H4I', m, 0)
        p = 32 + envlen + hreflen
        self.value_types = [struct.unpack_from('<II', m, p + 8 * i)[1] for i in range(nvt)]
        p += 8 * nvt
        i2g = [struct.unpack_from('<HH', m, p + 4 * i) for i in range(ni2g)]
        p += 4 * ni2g
        groups = [struct.unpack_from('<HH', m, p + 4 * i) for i in range(ngroups)]
        p += 4 * ngroups
        infos = [struct.unpack_from('<HH', m, p + 4 * i) for i in range(ninfos)]
        p += 4 * ninfos
        if ltlen:           # the same three tables again with 32-bit fields, for candidate numbers over 65535
            n1, n2, n3 = struct.unpack_from('<3I', m, p)
            q = p + 12
            i2g += [struct.unpack_from('<II', m, q + 8 * i) for i in range(n1)]
            q += 8 * n1
            groups += [struct.unpack_from('<II', m, q + 8 * i) for i in range(n2)]
            q += 8 * n2
            infos += [struct.unpack_from('<II', m, q + 8 * i) for i in range(n3)]
        p += ltlen
        cands = [m[p + 8 * i:p + 8 * i + 8] for i in range(ncands)]
        p += 8 * ncands
        own = m[p:p + dlen]
        self.values = {}
        for first, g in i2g:
            size, first_info = groups[g] if g < len(groups) else (1, g - len(groups))
            for k in range(size):
                dec, first_cand = infos[first_info + k]
                vals = []
                for j, qs in enumerate(self.decision_sets[dec]):
                    c = cands[first_cand + j]
                    if c[0] == 1:
                        t, _, idx, sec = struct.unpack_from('<BHHH', c, 1)
                        raw = self.data_item(sec, idx)
                    else:
                        t, ln, off = struct.unpack_from('<BHI', c, 1)
                        raw = own[off:off + ln]
                    vals.append((self.value_types[t], raw, self.qualifier_sets[qs]))
                self.values[first + k] = vals

    @staticmethod
    def pick(vals, lang='EN-US'):
        """The candidate for LANG, else one with no language, else the first."""
        for v in vals:
            if v[2].get(0, '').upper() == lang:
                return v
        for v in vals:
            if 0 not in v[2]:
                return v
        return vals[0] if vals else None

    def data_item(self, sec, idx):
        b = self.sections[sec][1]
        _, ns, nb, _ = struct.unpack_from('<IHHI', b, 0)
        if idx < ns:
            off, ln = struct.unpack_from('<HH', b, 12 + 4 * idx)
        else:
            off, ln = struct.unpack_from('<II', b, 12 + 4 * ns + 8 * (idx - ns))
        base = 12 + 4 * ns + 8 * nb
        return b[base + off:base + off + ln]

    @staticmethod
    def text(vt, raw):
        if vt in (0, 1):
            return raw.decode('utf-16-le', 'replace').rstrip('\0')
        if vt in (3, 5):
            return raw.decode('cp1252', 'replace').rstrip('\0')
        if vt in (4, 6):
            return raw.decode('utf-8', 'replace').rstrip('\0')
        return None

    def entries(self, regex=None):
        r = re.compile(regex, re.I) if regex else None
        for item in sorted(self.items, key=lambda i: self.items[i].lower()):
            name = self.items[item]
            if r and not r.search(name):
                continue
            yield name, self.values.get(item, [])


def show(vt, raw):
    t = Pri.text(vt, raw)
    if t is not None:
        return repr(t)
    return '<%d bytes%s>' % (len(raw), ', XBF' if raw[:4] == b'XBF\0' else '')


def main(argv):
    if len(argv) < 3 or argv[1] not in ('list', 'strings', 'extract'):
        print(__doc__)
        return 2
    pri = Pri(open(argv[2], 'rb').read())
    if argv[1] == 'list':
        for name, vals in pri.entries(argv[3] if len(argv) > 3 else None):
            print('%s = %s' % (name, ' | '.join('[%s] %s' % (','.join('%d:%s' % kv for kv in sorted(q.items())),
                                                               show(vt, raw)) for vt, raw, q in vals)))
    elif argv[1] == 'strings':
        for name, vals in pri.entries(argv[3] if len(argv) > 3 else None):
            if not re.search(r'(^|/)Resources/', name, re.I) or not vals:
                continue
            t = Pri.text(*Pri.pick(vals)[:2])
            if t is not None:
                print('%s = %s' % (name, t.replace('\n', '\\n')))
    else:
        out = argv[3]
        n = 0
        for name, vals in pri.entries(argv[4] if len(argv) > 4 else None):
            for vt, raw, _ in [Pri.pick(vals)] if vals else []:
                if vt != 2:
                    continue
                parts = [s for s in name.split('/') if s and s not in ('.', '..')]
                dest = os.path.join(out, *parts)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, 'wb') as f:
                    f.write(raw)
                n += 1
                print('%7d  %s' % (len(raw), '/'.join(parts)))
        print('%d files' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
