#!/usr/bin/env python3
"""qt-names-check.py: checks that every Class.Name a PyQt5 script uses exists in the phone's PyQt5.

Usage: qt-names-check.py SCRIPT PYQT5-DIR

PYQT5-DIR is the image's site-packages/PyQt5 folder (its .pyi stubs are read, nothing is imported). For each class
SCRIPT imports from PyQt5 (from PyQt5.QtX import A, B), every A.Name in SCRIPT must be a member of A or of a class it
derives from. Exit 1, with the names, if one is not. The build runs this on lumia-osk (extras/keyboard): its self-test
runs without Qt, so a name Qt 5 lacks would only show on the phone. Test boot 3 lost the keyboard that way
(QEvent.ThemeChange is Qt 6).
"""
import glob
import os
import re
import sys


def main(argv):
    if len(argv) != 3:
        sys.stderr.write(__doc__)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        src = f.read()
    stubs = ''
    for p in sorted(glob.glob(os.path.join(argv[2], 'Qt*.pyi'))):
        with open(p, encoding='utf-8') as f:
            stubs += f.read() + '\n'
    if 'class QEvent(' not in stubs or 'class Qt(' not in stubs:
        sys.stderr.write('qt-names-check: no PyQt5 stubs in %s\n' % argv[2])
        return 2
    # top-level classes: name -> (bases, body); nested classes (enums) are indented, so they stay in their body
    classes = {}
    for m in re.finditer(r'^class (\w+)\(([^)]*)\):\n(.*?)(?=^class |\Z)', stubs, re.S | re.M):
        classes[m.group(1)] = (re.findall(r'[\w.]+', m.group(2)), m.group(3))

    def members(name, seen=()):
        if name in seen or name not in classes:
            return ''
        bases, body = classes[name]
        return body + ''.join(members(b.split('.')[-1], seen + (name,)) for b in bases)

    imported = set()
    for m in re.finditer(r'from PyQt5\.\w+ import (\([^)]*\)|[^\n]+)', src):    # one line, or (...) over lines
        names = re.sub(r'#[^\n]*', '', m.group(1)).strip('()')
        imported |= {n.strip() for n in names.split(',') if n.strip()}
    used = sorted({(c, n) for c, n in re.findall(r'\b(Q\w+|Qt)\.([A-Za-z_]\w*)', src) if c in imported})
    bodies, missing = {}, []
    for c, n in used:
        if c not in bodies:
            bodies[c] = members(c)
        if not re.search(r'\b%s\b' % re.escape(n), bodies[c]):
            missing.append('%s.%s' % (c, n))
    if missing:
        print('qt-names-check: %s uses names this PyQt5 does not have: %s' % (argv[1], ', '.join(missing)))
        return 1
    print('qt-names-check: %d Qt names in %s, all in this PyQt5' % (len(used), os.path.basename(argv[1])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
