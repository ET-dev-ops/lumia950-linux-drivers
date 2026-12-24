#!/usr/bin/env python3
"""Read Windows app packages (.appx, .appxbundle) taken from the phone's FFU.

An .appx is a zip file. Its entry names are URL-encoded ("%20" for a space), and it carries its own manifest
(AppxManifest.xml), a block map and a signature. An .appxbundle is a zip of .appx files: one main package with the
code and the default language, plus one per language and one per display scale, with AppxMetadata/AppxBundleManifest.xml
saying which is which.

Usage:
  appx.py list    PACKAGE                 the entries (for a bundle: its packages, with their kind)
  appx.py extract PACKAGE OUTDIR [--all]  extract; for a bundle, the main package, en-US and the largest scale into
                                          OUTDIR/<package name>/ (--all: every package of the bundle)
  appx.py manifest PACKAGE                identity, entry points, capabilities and declared extensions, as text

Nothing is run, only read. Files go only into OUTDIR. Paths in the package that would leave OUTDIR are refused.
"""

import io
import os
import re
import sys
import zipfile
import urllib.parse
import xml.etree.ElementTree as ET


def entry_path(name):
    """The file path for a zip entry name: URL-decoded, '/'-separated, never absolute or with '..'."""
    p = urllib.parse.unquote(name).replace('\\', '/')
    parts = [s for s in p.split('/') if s not in ('', '.')]
    if not parts or any(s == '..' for s in parts) or re.match(r'^[A-Za-z]:', parts[0]):
        raise ValueError('unsafe path in package: %r' % name)
    return parts


def is_bundle(z):
    return 'AppxMetadata/AppxBundleManifest.xml' in z.namelist()


def local(tag):
    return tag.rsplit('}', 1)[-1]


def bundle_packages(z):
    """[(file name, kind, resource or '', size)] from a bundle's manifest; kind is application or resource."""
    root = ET.fromstring(z.read('AppxMetadata/AppxBundleManifest.xml'))
    out = []
    for pk in root.iter():
        if local(pk.tag) != 'Package':
            continue
        res = []
        for r in pk.iter():
            if local(r.tag) == 'Resource':
                res.extend('%s=%s' % (k, v) for k, v in r.attrib.items())
        out.append((pk.get('FileName'), pk.get('Type', '?'), ' '.join(res), int(pk.get('Size', '0') or 0)))
    return out


def extract_zip(z, outdir, log):
    n = size = 0
    for i in z.infolist():
        if i.filename.endswith('/'):
            continue
        parts = entry_path(i.filename)
        dest = os.path.join(outdir, *parts)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with z.open(i) as src, open(dest, 'wb') as dst:
            while True:
                b = src.read(1 << 20)
                if not b:
                    break
                dst.write(b)
        n += 1
        size += i.file_size
    log('  %d files, %d bytes -> %s' % (n, size, outdir))


def pick_bundle(pkgs, everything):
    """The main package, the en-US language package (if any) and the largest scale."""
    if everything:
        return [p[0] for p in pkgs]
    chosen = [p[0] for p in pkgs if p[1] == 'application']
    chosen += [p[0] for p in pkgs if re.search(r'Language=en(-us)?\b', p[2], re.I)]
    scales = [(int(m.group(1)), p[0]) for p in pkgs for m in [re.search(r'Scale=(\d+)', p[2])] if m]
    if scales:
        chosen.append(max(scales)[1])
    return list(dict.fromkeys(chosen))     # the main package often is the en-US one too


def cmd_list(path):
    z = zipfile.ZipFile(path)
    if is_bundle(z):
        for fn, kind, res, size in bundle_packages(z):
            print('%-12s %10d  %-40s %s' % (kind, size, fn, res))
        return
    for i in z.infolist():
        print('%10d  %s' % (i.file_size, '/'.join(entry_path(i.filename))))


def cmd_extract(path, outdir, everything):
    z = zipfile.ZipFile(path)
    log = print
    if not is_bundle(z):
        extract_zip(z, outdir, log)
        return
    for fn in pick_bundle(bundle_packages(z), everything):
        inner = zipfile.ZipFile(io.BytesIO(z.read(fn)))
        name = os.path.splitext(os.path.basename('/'.join(entry_path(fn))))[0]
        log(fn)
        extract_zip(inner, os.path.join(outdir, name), log)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'AppxBundleManifest.xml'), 'wb') as f:
        f.write(z.read('AppxMetadata/AppxBundleManifest.xml'))


def cmd_manifest(path):
    z = zipfile.ZipFile(path)
    if is_bundle(z):
        main = [p[0] for p in bundle_packages(z) if p[1] == 'application'][0]
        z = zipfile.ZipFile(io.BytesIO(z.read(main)))
    root = ET.fromstring(z.read('AppxManifest.xml'))
    for el in root.iter():
        t = local(el.tag)
        if t in ('Identity', 'Application', 'VisualElements', 'Extension', 'Capability', 'DeviceCapability',
                 'Protocol', 'FileTypeAssociation', 'DefaultTile', 'SplashScreen', 'PackageDependency',
                 'TargetDeviceFamily', 'DisplayName', 'PublisherDisplayName', 'Category'):
            attrs = ' '.join('%s=%s' % (local(k), v) for k, v in el.attrib.items())
            text = (el.text or '').strip()
            print('%-20s %s%s' % (t, attrs, (' : ' + text) if text else ''))


def main(argv):
    if len(argv) < 3 or argv[1] not in ('list', 'extract', 'manifest'):
        print(__doc__)
        return 2
    if argv[1] == 'list':
        cmd_list(argv[2])
    elif argv[1] == 'manifest':
        cmd_manifest(argv[2])
    else:
        if len(argv) < 4:
            print(__doc__)
            return 2
        cmd_extract(argv[2], argv[3], '--all' in argv[4:])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
