#!/usr/bin/env python3
"""Reads the keyboard layouts of the Windows 10 Mobile touch keyboard out of FingerKB.dll (read-only).

FingerKB.dll (MainOS\\Windows\\System32, ARM Thumb-2 PE, image base 0x10000000) keeps its layouts as data in .text:

  layout directory   u32 {14, 3529, 0} at NAMES - 12, then 3528 pointers to UTF-16 names such as "en-US.Default",
                     "en-US.DefaultSymbol1", "en-US.EmailSymbol2" (one per page of each input scope)
  layout descriptor  6 x u32 {name, 0, 0, flags, keys, key count}; found by the pointer to its name; keys points to
                     an array of key count pointers to key records
  key record         16 x u16: [0] lower label id, [1] upper label id, [4] [5] repeat or output, [7] flags << 8 |
                     Windows virtual key (0x1ff: character only; 0x108 backspace, 0x10d enter, 0x510 shift,
                     0xb20 space, 0x300 page key), [8] geometry slot, [9] key kind (0x0400 letter, 0x0202 function,
                     0x0106 &123, 0x0205 punctuation, 0x0200 space), [15] alternates entry + 1 (0: none)
  label pool         NUL-terminated UTF-16 strings; a label id is a u16 index: string at POOL + 2 * id
  alternates         ALTS: {pointer, count} per entry; each alternate is 5 x u16 {lower id, upper id, 3 more}
  geometry           GEOM: 5 floats per slot {left, right, top, bottom, 0}, fractions of the keyboard's area

Labels in the private-use area are glyphs of Microsoft's PHONESYMBOLS.TTF (not ours to copy): U+E752 shift,
U+E750 backspace, U+E751 enter, U+E76E emoji, U+E760 / U+E761 symbol page.

This tool prints what it reads; it ships nothing. The layouts it prints are plain facts (which character sits where,
which accents a long press offers); lumia-osk carries its own copy of the en-US pages, written by hand from them.

Usage:
  fingerkb.py list DLL [REGEX]       layout names (e.g. "^en-US\\.Default")
  fingerkb.py show DLL NAME...       keys of each layout: geometry, labels, virtual key, kind, alternates
  fingerkb.py json DLL NAME...       the same as JSON
"""
import json
import re
import struct
import sys

NAMES = 62180      # file offset of the first name pointer
POOL = 169544      # file offset of label id 0
ALTS = 194744      # file offset of alternates entry 0
NALTS = 1246
GEOM = 44568       # file offset of geometry slot 0

PUA = {0xe752: 'SHIFT', 0xe750: 'BACKSPACE', 0xe751: 'ENTER', 0xe76e: 'EMOJI', 0xe760: 'PAGE<', 0xe761: 'PAGE>'}


class PE:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.b = b = f.read()
        pe = struct.unpack_from('<I', b, 0x3c)[0]
        if b[pe:pe + 4] != b'PE\0\0':
            raise ValueError('not a PE file')
        nsec = struct.unpack_from('<H', b, pe + 6)[0]
        optsz = struct.unpack_from('<H', b, pe + 20)[0]
        opt = pe + 24
        self.base = struct.unpack_from('<I', b, opt + 28)[0]
        self.secs = []
        for i in range(nsec):
            name, vs, va, rs, ro = struct.unpack_from('<8sIIII', b, opt + optsz + 40 * i)
            self.secs.append((va, max(vs, rs), ro, rs))

    def off(self, va):
        rva = va - self.base
        for sva, size, ro, rs in self.secs:
            if sva <= rva < sva + size and rva - sva < rs:
                return rva - sva + ro
        return None

    def va(self, off):
        for sva, size, ro, rs in self.secs:
            if ro <= off < ro + rs:
                return off - ro + sva + self.base
        return None

    def u16z(self, off):
        e = off
        while self.b[e:e + 2] != b'\0\0':
            e += 2
        return self.b[off:e].decode('utf-16-le', 'replace')

    def u32(self, off, n=1):
        v = struct.unpack_from('<%dI' % n, self.b, off)
        return v if n > 1 else v[0]


class FingerKB:
    def __init__(self, path):
        self.pe = pe = PE(path)
        if pe.u32(NAMES - 12, 3) != (14, 3529, 0):
            raise ValueError('layout directory not at the expected offset: another FingerKB.dll build?')
        if self.label(0x123) != 'q' or self.label(0x125) != 'Q':
            raise ValueError('label pool not at the expected offset')
        self.names = []
        for i in range(3528):
            o = pe.off(pe.u32(NAMES + 4 * i))
            if o is not None:
                self.names.append(pe.u16z(o))
        self._desc = None

    def label(self, i):
        return self.pe.u16z(POOL + 2 * i)

    def descriptors(self):
        """name -> file offset of its descriptor: a u32 equal to the name's address, followed by 0, 0."""
        if self._desc is None:
            pe = self.pe
            want = {}
            for i in range(3528):
                va = pe.u32(NAMES + 4 * i)
                o = pe.off(va)
                if o is not None:
                    want[va] = pe.u16z(o)
            self._desc = {}
            b = pe.b
            for off in range(0, len(b) - 24, 4):
                v = struct.unpack_from('<I', b, off)[0]
                if v in want:
                    name, z1, z2, flags, keys, count = struct.unpack_from('<6I', b, off)
                    if z1 == 0 and z2 == 0 and 0 < count < 80 and pe.off(keys) is not None:
                        self._desc.setdefault(want[v], off)
        return self._desc

    def alternates(self, idx):
        if not 0 < idx <= NALTS:
            return []
        ptr, count = struct.unpack_from('<II', self.pe.b, ALTS + 8 * (idx - 1))
        o = self.pe.off(ptr)
        if o is None or count > 64:
            return []
        out = []
        for j in range(count):
            lo, up = struct.unpack_from('<2H', self.pe.b, o + 10 * j)
            out.append((self.label(lo), self.label(up)))
        return out

    def layout(self, name):
        off = self.descriptors().get(name)
        if off is None:
            raise KeyError('no descriptor for %s' % name)
        pe = self.pe
        _, _, _, flags, keys, count = struct.unpack_from('<6I', pe.b, off)
        ko = pe.off(keys)
        out = []
        for k in range(count):
            hw = struct.unpack_from('<16H', pe.b, pe.off(pe.u32(ko + 4 * k)))
            geom = struct.unpack_from('<4f', pe.b, GEOM + 20 * hw[8])
            out.append({
                'lower': self.label(hw[0]), 'upper': self.label(hw[1]),
                'vk': hw[7] & 0xff, 'vkflags': hw[7] >> 8, 'kind': hw[9], 'slot': hw[8],
                'left': round(geom[0], 4), 'right': round(geom[1], 4), 'top': round(geom[2], 4),
                'bottom': round(geom[3], 4),
                'alternates': self.alternates(hw[15]), 'raw': list(hw),
            })
        return {'name': name, 'flags': flags, 'keys': out}


def show_label(s):
    return ''.join(PUA.get(ord(c), c) if ord(c) >= 0xe000 else c for c in s) or "''"


def main(argv):
    if (sys.stdout.encoding or '').lower().replace('-', '') != 'utf8':
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    if len(argv) < 2 or argv[0] not in ('list', 'show', 'json'):
        print(__doc__)
        return 2
    kb = FingerKB(argv[1])
    if argv[0] == 'list':
        rx = re.compile(argv[2]) if len(argv) > 2 else None
        for n in kb.names:
            if rx is None or rx.search(n):
                print(n)
        return 0
    layouts = [kb.layout(n) for n in argv[2:]]
    if argv[0] == 'json':
        json.dump(layouts, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return 0
    for lay in layouts:
        print('%s (flags 0x%x, %d keys)' % (lay['name'], lay['flags'], len(lay['keys'])))
        for k in sorted(lay['keys'], key=lambda k: (k['top'], k['left'])):
            alts = ' '.join(show_label(a[0]) for a in k['alternates'])
            print('  x %.3f-%.3f y %.2f-%.2f  %-10s %-10s vk 0x%02x/%x kind 0x%04x%s'
                  % (k['left'], k['right'], k['top'], k['bottom'], show_label(k['lower']), show_label(k['upper']),
                     k['vk'], k['vkflags'], k['kind'], ('  long press: ' + alts) if alts else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
