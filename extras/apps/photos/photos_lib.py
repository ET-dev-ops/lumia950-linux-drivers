"""photos_lib: the logic of lumia-photos without Qt (extras/apps/photos; our own code): finding the pictures and
videos, their capture dates (EXIF DateTimeOriginal, else the file's time), grouping them by month as the Collection
does, the folders as albums, and moving a picture to the desktop's wastebasket (the freedesktop.org Trash), so a
delete can be undone from Dolphin."""

import datetime
import os
import struct
import urllib.parse

PICTURE_EXTS = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.heic', '.tif', '.tiff')
VIDEO_EXTS = ('.mp4', '.m4v', '.mov', '.mkv', '.webm', '.3gp', '.avi')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')


def exif_info(path):
    """(capture time as 'YYYY:MM:DD HH:MM:SS' or None, orientation 1-8 or None) of a JPEG's EXIF."""
    e = exif(path)
    return e.get('when'), e.get('orientation')


def exif_app1(f):
    """The EXIF block (TIFF data) of an open JPEG and its offset in the file, or (None, 0)."""
    if f.read(2) != b'\xff\xd8':
        return None, 0
    while True:
        m = f.read(4)
        if len(m) < 4 or m[0] != 0xFF:
            return None, 0
        marker, size = m[1], struct.unpack('>H', m[2:4])[0]
        if marker in (0xDA, 0xD9):
            return None, 0
        at = f.tell()
        data = f.read(size - 2)
        if marker == 0xE1 and data[:6] == b'Exif\x00\x00':
            return data[6:], at + 6


def exif(path):
    """{'when', 'orientation', 'make', 'model', 'orientation_at' (the file offset of its value)} of a JPEG."""
    try:
        with open(path, 'rb') as f:
            t, base = exif_app1(f)
        if t is None:
            return {}
        out = parse_tiff(t, full=True)
        if out.get('orientation_at') is not None:
            out['orientation_at'] += base
        return out
    except (OSError, struct.error, ValueError):
        return {}


# Turning a picture a quarter clockwise, as its EXIF orientation (the mirrored ones turn the other way round).
TURN_RIGHT = {1: 6, 6: 3, 3: 8, 8: 1, 2: 5, 5: 4, 4: 7, 7: 2}
TURN_LEFT = {v: k for k, v in TURN_RIGHT.items()}


def turn_jpeg(path, right=True):
    """Turn a JPEG a quarter without touching its picture: its EXIF orientation is changed where it is (2 bytes).
    False if it has none (the caller turns the pixels instead)."""
    e = exif(path)
    at, o = e.get('orientation_at'), e.get('orientation')
    if at is None or o not in TURN_RIGHT:
        return False
    new = (TURN_RIGHT if right else TURN_LEFT)[o]
    with open(path, 'r+b') as f:
        f.seek(at)
        f.write(struct.pack(e['endian'] + 'H', new))
    return True


def justify(aspects, width, row_h, gutter):
    """Pictures in rows of about ROW_H high that fill WIDTH exactly, GUTTER apart (the Collection's justified
    rows); the last row keeps ROW_H. ASPECTS: width/height of each. [(height, [(index, width)])]."""
    rows, cur, total = [], [], 0.0
    for i, a in enumerate(aspects):
        a = min(4.0, max(0.25, a or 1.0))
        cur.append((i, a))
        total += a
        if total * row_h + gutter * (len(cur) - 1) >= width:
            h = (width - gutter * (len(cur) - 1)) / total
            rows.append((h, [(k, aa * h) for k, aa in cur]))
            cur, total = [], 0.0
    if cur:
        rows.append((row_h, [(k, aa * row_h) for k, aa in cur]))
    return rows


def parse_tiff(t, full=False):
    if t[:2] == b'II':
        e = '<'
    elif t[:2] == b'MM':
        e = '>'
    else:
        return {} if full else (None, None)
    where = {}

    def ifd(off):
        out = {}
        if off + 2 > len(t):
            return out
        n = struct.unpack(e + 'H', t[off:off + 2])[0]
        for i in range(n):
            p = off + 2 + i * 12
            if p + 12 > len(t):
                break
            tag, typ, count = struct.unpack(e + 'HHI', t[p:p + 8])
            raw = t[p + 8:p + 12]
            where[tag] = p + 8
            if typ == 2:                                    # ASCII
                if count > 4:
                    vo = struct.unpack(e + 'I', raw)[0]
                    raw = t[vo:vo + count]
                out[tag] = raw[:count].split(b'\x00')[0].decode('ascii', 'replace')
            elif typ == 3:                                  # SHORT
                out[tag] = struct.unpack(e + 'H', raw[:2])[0]
            elif typ == 4:                                  # LONG
                out[tag] = struct.unpack(e + 'I', raw)[0]
        return out

    ifd0 = ifd(struct.unpack(e + 'I', t[4:8])[0])
    when = None
    if 0x8769 in ifd0:
        sub = ifd(ifd0[0x8769])
        when = sub.get(0x9003) or sub.get(0x9004)
    when = when or ifd0.get(0x0132)
    if when and (len(when) < 19 or not when[:4].isdigit() or when.startswith('0000')):
        when = None
    if not full:
        return when, ifd0.get(0x0112)
    return {'when': when, 'orientation': ifd0.get(0x0112), 'make': (ifd0.get(0x010F) or '').strip(),
            'model': (ifd0.get(0x0110) or '').strip(), 'endian': e,
            'orientation_at': where.get(0x0112) if 0x0112 in ifd0 else None}


def taken(path, mtime):
    """When the picture was taken, as a POSIX time: EXIF, else the file's time."""
    if path.lower().endswith(('.jpg', '.jpeg')):
        when, _ = exif_info(path)
        if when:
            try:
                return datetime.datetime.strptime(when[:19], '%Y:%m:%d %H:%M:%S').timestamp()
            except ValueError:
                pass
    return mtime


def scan(roots, cache=None, dims=None):
    """Every picture and video under ROOTS (hidden folders and the wastebasket left out), newest first:
    [{'path', 'name', 'folder', 'time', 'size', 'video', 'w', 'h'}]. CACHE: {path: [mtime, size, time, w, h]}
    reused and updated; DIMS(path): a picture's (width, height) as shown (turned as its EXIF says), or None."""
    cache = cache if cache is not None else {}
    out, seen = [], set()
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = sorted(d for d in dn if not d.startswith('.'))
            for f in fn:
                low = f.lower()
                video = low.endswith(VIDEO_EXTS)
                if not (video or low.endswith(PICTURE_EXTS)) or f.startswith('.'):
                    continue
                path = os.path.join(dp, f)
                real = os.path.realpath(path)
                if real in seen:
                    continue
                seen.add(real)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                c = cache.get(path)
                if not (c and len(c) == 5 and c[0] == st.st_mtime and c[1] == st.st_size):
                    t = st.st_mtime if video else taken(path, st.st_mtime)
                    wh = (dims(path) if dims and not video else None) or ((16, 9) if video else (4, 3))
                    c = cache[path] = [st.st_mtime, st.st_size, t, wh[0], wh[1]]
                out.append({'path': path, 'name': f, 'folder': dp, 'time': c[2], 'size': st.st_size, 'video': video,
                            'w': c[3], 'h': c[4]})
    for p in [p for p in cache if p not in {x['path'] for x in out}]:
        del cache[p]
    out.sort(key=lambda x: (-x['time'], x['name']))
    return out


def month_title(t):
    d = datetime.datetime.fromtimestamp(t)
    return '%s %d' % (MONTHS[d.month - 1], d.year)


def by_month(items):
    """[(title like "December 2026", [items])] in the items' order (newest first)."""
    groups = []
    for it in items:
        title = month_title(it['time'])
        if not groups or groups[-1][0] != title:
            groups.append((title, []))
        groups[-1][1].append(it)
    return groups


def folders(items, home):
    """The folders that hold pictures, as albums: [{'path', 'name', 'count', 'cover', 'time'}], newest first."""
    out = {}
    for it in items:
        f = out.setdefault(it['folder'], {'path': it['folder'], 'count': 0, 'cover': it['path'], 'time': it['time']})
        f['count'] += 1
    for f in out.values():
        rel = os.path.relpath(f['path'], home)
        f['name'] = os.path.basename(f['path']) if not rel.startswith('..') else f['path']
        if f['name'] in ('', '.'):
            f['name'] = 'Home'
    return sorted(out.values(), key=lambda f: (-f['time'], f['name'].lower()))


def size_text(n):
    for unit in ('bytes', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return ('%d %s' % (n, unit)) if unit == 'bytes' else ('%.1f %s' % (n, unit))
        n /= 1024.0


def trash(path, home, now=None):
    """Move PATH to the freedesktop.org wastebasket (~/.local/share/Trash, with its .trashinfo); its new path."""
    base = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share'), 'Trash')
    files, info = os.path.join(base, 'files'), os.path.join(base, 'info')
    os.makedirs(files, exist_ok=True)
    os.makedirs(info, exist_ok=True)
    name = os.path.basename(path)
    stem, ext = os.path.splitext(name)
    n = 1
    while True:
        try:
            fd = os.open(os.path.join(info, name + '.trashinfo'), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            n += 1
            name = '%s.%d%s' % (stem, n, ext)
    when = (now or datetime.datetime.now()).strftime('%Y-%m-%dT%H:%M:%S')
    with os.fdopen(fd, 'w') as f:
        f.write('[Trash Info]\nPath=%s\nDeletionDate=%s\n' % (urllib.parse.quote(os.path.abspath(path)), when))
    dest = os.path.join(files, name)
    try:
        os.rename(path, dest)
    except OSError:
        os.remove(os.path.join(info, name + '.trashinfo'))
        raise
    return dest


def selftest(check):
    import tempfile
    # a little-endian EXIF block with DateTimeOriginal in the Exif IFD and Orientation 6
    when = b'2024:07:04 18:30:05\x00'
    ifd0 = struct.pack('<H', 2) + struct.pack('<HHI', 0x0112, 3, 1) + struct.pack('<HH', 6, 0) + \
        struct.pack('<HHII', 0x8769, 4, 1, 8 + 2 + 24 + 4) + struct.pack('<I', 0)
    exif_ifd = struct.pack('<H', 1) + struct.pack('<HHII', 0x9003, 2, 20, 8 + 2 + 24 + 4 + 18) + struct.pack('<I', 0)
    tiff = b'II*\x00' + struct.pack('<I', 8) + ifd0 + exif_ifd + when
    check('exif', parse_tiff(tiff), ('2024:07:04 18:30:05', 6))
    check('exif none', parse_tiff(b'XX'), (None, None))
    rows = justify([1.5, 1.5, 0.75, 1.0, 2.0], 300, 100, 4)
    check('justify', [(round(h, 1), [(i, round(w, 1)) for i, w in r]) for h, r in rows],
          [(98.7, [(0, 148.0), (1, 148.0)]), (77.9, [(2, 58.4), (3, 77.9), (4, 155.7)])])
    check('justify widths', [round(sum(w for _, w in r) + (len(r) - 1) * 4, 6) for _, r in rows], [300, 300])
    check('justify last row', justify([1.0], 300, 100, 4), [(100, [(0, 100.0)])])
    with tempfile.TemporaryDirectory() as home:
        pics = os.path.join(home, 'Pictures')
        cam = os.path.join(pics, 'Camera')
        os.makedirs(cam)
        os.makedirs(os.path.join(pics, '.thumbs'))
        app1 = b'Exif\x00\x00' + tiff
        jpg = b'\xff\xd8' + b'\xff\xe1' + struct.pack('>H', len(app1) + 2) + app1 + b'\xff\xda\x00\x02\xff\xd9'
        with open(os.path.join(cam, 'IMG_1.jpg'), 'wb') as f:
            f.write(jpg)
        for name, t in (('shot.png', 1700000000), ('clip.mp4', 1600000000), ('notes.txt', 1)):
            with open(os.path.join(pics, name), 'wb') as f:
                f.write(b'x')
            os.utime(os.path.join(pics, name), (t, t))
        open(os.path.join(pics, '.thumbs', 'x.png'), 'w').close()
        os.utime(os.path.join(cam, 'IMG_1.jpg'), (1800000000, 1800000000))
        check('exif from a file', exif_info(os.path.join(cam, 'IMG_1.jpg')), ('2024:07:04 18:30:05', 6))
        tmpjpg = os.path.join(home, 'turn.jpg')
        with open(tmpjpg, 'wb') as f:
            f.write(jpg)
        turned = [turn_jpeg(tmpjpg), exif_info(tmpjpg)[1], turn_jpeg(tmpjpg, right=False), exif_info(tmpjpg)[1]]
        with open(tmpjpg, 'rb') as f:
            same = f.read() == jpg
        os.remove(tmpjpg)
        check('turn', turned + [same], [True, 3, True, 6, True])
        cache = {}
        items = scan([pics], cache, lambda p: (300, 200))
        check('scan', [(i['name'], i['video']) for i in items],
              [('IMG_1.jpg', False), ('shot.png', False), ('clip.mp4', True)])
        check('taken', datetime.datetime.fromtimestamp(items[0]['time']).strftime('%Y-%m-%d %H:%M'),
              '2024-07-04 18:30')
        check('cache', (len(cache), [(i['w'], i['h']) for i in items]), (3, [(300, 200), (300, 200), (16, 9)]))
        check('months', [g[0] for g in by_month(items)],
              ['July 2024', month_title(1700000000), month_title(1600000000)])
        check('folders', [(f['name'], f['count']) for f in folders(items, home)], [('Camera', 1), ('Pictures', 2)])
        check('size', (size_text(512), size_text(2048), size_text(5 * 1024 * 1024)), ('512 bytes', '2.0 KB', '5.0 MB'))
        dest = trash(os.path.join(pics, 'shot.png'), home, datetime.datetime(2026, 12, 25, 10, 0, 0))
        with open(os.path.join(home, '.local', 'share', 'Trash', 'info', 'shot.png.trashinfo')) as f:
            info = f.read()
        check('trash', (os.path.basename(dest), os.path.exists(os.path.join(pics, 'shot.png')),
                        'DeletionDate=2026-12-25T10:00:00' in info, 'Path=' + urllib.parse.quote(pics) in info),
              ('shot.png', False, True, True))
        with open(os.path.join(pics, 'shot.png'), 'wb') as f:
            f.write(b'y')
        check('trash twice', os.path.basename(trash(os.path.join(pics, 'shot.png'), home)), 'shot.2.png')
        check('scan after', len(scan([pics], cache)), 2)
