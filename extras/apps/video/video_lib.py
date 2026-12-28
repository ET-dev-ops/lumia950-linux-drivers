"""video_lib: the logic of lumia-video without Qt (extras/apps/video; our own code): the videos in the watched
folders with their length and size (read by ffprobe, kept in a cache by file time and size), the folder view
("All folders" and its breadcrumb) and "All videos", sorting (Date added, A to Z, Most recent), the place to
resume a video, thumbnails' names and times, removable storage, and the wastebasket."""

import datetime
import hashlib
import json
import os
import re
import subprocess
import urllib.parse

# Movies & TV's own file types (its AppxManifest's file type association)
VIDEO_EXTS = ('.3g2', '.3gp', '.3gp2', '.3gpp', '.asf', '.avi', '.divx', '.m1v', '.m2ts', '.m2t', '.m2v', '.m4v',
              '.mkv', '.mod', '.mov', '.mp2v', '.mp4', '.mp4v', '.mpe', '.mpeg', '.mpg', '.mpv2', '.mts', '.tod',
              '.ts', '.tts', '.webm', '.wm', '.wmv', '.xvid')
SORTS = ('added', 'az', 'recent')               # Date added, A to Z, Most recent
RESUME_MIN = 10.0                               # a place under 10 s, or in the last 10 s, starts from the top


def ffprobe_info(path, timeout=30):
    """{'duration', 'width', 'height', 'rotation', 'title', 'audio', 'subs', 'codec'} of a file, from
    `ffprobe -print_format json -show_format -show_streams`; None if it has no video ffprobe can read."""
    try:
        out = subprocess.run(['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', '-show_streams',
                              path], capture_output=True, timeout=timeout, check=False).stdout
        return parse_probe(json.loads(out.decode('utf-8', 'replace') or '{}'))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def parse_probe(j):
    streams = j.get('streams') or []
    video = [s for s in streams if s.get('codec_type') == 'video'
             and not (s.get('disposition') or {}).get('attached_pic')]
    if not video:
        return None
    v = video[0]
    fmt = j.get('format') or {}
    try:
        dur = float(fmt.get('duration') or v.get('duration') or 0)
    except ValueError:
        dur = 0.0
    rot = 0
    try:
        rot = int(float((v.get('tags') or {}).get('rotate') or 0))
    except ValueError:
        rot = 0
    for sd in v.get('side_data_list') or []:
        if 'rotation' in sd:
            try:
                rot = int(float(sd['rotation']))
            except (TypeError, ValueError):
                pass
    w, h = int(v.get('width') or 0), int(v.get('height') or 0)
    if rot % 180:
        w, h = h, w
    tags = {k.lower(): str(val) for k, val in (fmt.get('tags') or {}).items()}
    return {'duration': max(0.0, dur), 'width': w, 'height': h, 'rotation': rot % 360,
            'title': tags.get('title', '').strip(), 'codec': v.get('codec_name') or '',
            'audio': sum(1 for s in streams if s.get('codec_type') == 'audio'),
            'subs': sum(1 for s in streams if s.get('codec_type') == 'subtitle')}


def is_video(name):
    return name.lower().endswith(VIDEO_EXTS) and not name.startswith('.')


def find_files(roots):
    out, seen = [], set()
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = sorted(d for d in dn if not d.startswith('.'))
            for f in sorted(fn):
                p = os.path.join(dp, f)
                if is_video(f) and p not in seen:
                    seen.add(p)
                    out.append(p)
    return out


def title_of(path, info):
    t = (info or {}).get('title') or ''
    return t or os.path.splitext(os.path.basename(path))[0]


def root_of(path, roots):
    best = ''
    for r in roots:
        r = r.rstrip('/')
        if (path == r or path.startswith(r + '/')) and len(r) > len(best):
            best = r
    return best


def scan(roots, cache, probe=ffprobe_info, now=None):
    """The videos under ROOTS. CACHE {path: {'mtime', 'size', 'info', 'added'}} is reused and updated (files that are
    gone leave it); PROBE(path) reads a new or changed file."""
    videos, seen = [], set()
    for path in find_files(roots):
        try:
            st = os.stat(path)
        except OSError:
            continue
        seen.add(path)
        c = cache.get(path)
        if not c or c.get('mtime') != st.st_mtime or c.get('size') != st.st_size:
            c = {'mtime': st.st_mtime, 'size': st.st_size, 'info': probe(path),
                 'added': (c or {}).get('added') or now or st.st_mtime}
            cache[path] = c
        info = c.get('info') or {}
        videos.append({'path': path, 'title': title_of(path, info), 'folder': os.path.dirname(path),
                       'root': root_of(path, roots), 'duration': float(info.get('duration') or 0.0),
                       'width': int(info.get('width') or 0), 'height': int(info.get('height') or 0),
                       'audio': int(info.get('audio') or 0), 'subs': int(info.get('subs') or 0),
                       'added': c.get('added') or st.st_mtime, 'mtime': st.st_mtime, 'size': st.st_size,
                       'ok': bool(c.get('info'))})
    for p in [p for p in cache if p not in seen]:
        del cache[p]
    return videos


def sort_key(text):
    t = (text or '').strip().lower()
    return re.sub(r'^the\s+', '', t)


def sorted_videos(videos, by='added', played=None):
    """Date added (newest first), A to Z, or Most recent (the last watched first, then the newest added)."""
    if by == 'az':
        return sorted(videos, key=lambda v: (sort_key(v['title']), v['path']))
    if by == 'recent':
        played = played or {}
        return sorted(videos, key=lambda v: (-(played.get(v['path']) or 0), -v['added'], sort_key(v['title'])))
    return sorted(videos, key=lambda v: (-v['added'], sort_key(v['title'])))


def time_text(sec):
    """The player's clock: 00:42, 12:05, 1:02:03 (its TimeElapsed / TimeRemaining start as '00:00')."""
    sec = int(max(0, sec or 0))
    h, rest = divmod(sec, 3600)
    m, s = divmod(rest, 60)
    return '%d:%02d:%02d' % (h, m, s) if h else '%02d:%02d' % (m, s)


def length_text(sec):
    """A tile's length: 0:42, 12:05, 1:02:03; nothing for an unknown length."""
    if not sec or sec <= 0:
        return ''
    sec = int(sec + 0.5)
    h, rest = divmod(sec, 3600)
    m, s = divmod(rest, 60)
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


def items_text(n):
    return '%d item%s' % (n, '' if n == 1 else 's')        # IDS_VIDEO_TH_FOLDER_ITEMS


def _under(path, folder):
    return path == folder or path.startswith(folder.rstrip('/') + '/')


def folder_view(videos, roots, folder, by='added', played=None):
    """What a folder shows: {'folders': [{'path', 'name', 'count', 'thumbs'}], 'videos': [...]}. FOLDER '' is "All
    folders": the first root's own subfolders and videos, and each other root as one folder. A folder is listed only
    if it has videos somewhere inside; 'count' is its items (subfolders with videos and its own videos)."""
    roots = [r.rstrip('/') for r in roots]
    vids = sorted_videos(videos, by, played)
    if folder == '':
        here = roots[:1]
        extra = [r for r in roots[1:] if any(_under(v['path'], r) for v in videos)]
    else:
        here, extra = [folder.rstrip('/')], []
    subs = {}
    own = []
    for v in vids:
        for h in here:
            if v['folder'] == h:
                own.append(v)
            elif _under(v['folder'], h):
                rel = v['folder'][len(h) + 1:].split('/')[0]
                subs.setdefault(os.path.join(h, rel), []).append(v)
    for r in extra:
        if r not in here and not any(_under(r, h) for h in here):
            subs.setdefault(r, []).extend(v for v in vids if _under(v['path'], r))
    folders = []
    for path, inside in subs.items():
        direct = {v['folder'] for v in inside}
        kids = {d[len(path) + 1:].split('/')[0] for d in direct if d != path}
        count = len(kids) + sum(1 for v in inside if v['folder'] == path)
        folders.append({'path': path, 'name': os.path.basename(path) or path, 'count': count,
                        'thumbs': [v['path'] for v in inside[:4]]})
    folders.sort(key=lambda f: sort_key(f['name']))
    return {'folders': folders, 'videos': own}


def crumbs(folder, roots):
    """The breadcrumb from "All folders" to FOLDER: [{'name', 'path'}]."""
    out = [{'name': 'All folders', 'path': ''}]
    if not folder:
        return out
    roots = [r.rstrip('/') for r in roots]
    first = roots[0] if roots else ''
    base = root_of(folder, roots)
    if not base:
        return out + [{'name': os.path.basename(folder), 'path': folder}]
    if base == first:
        cur = first
        parts = folder[len(first):].strip('/').split('/')
    else:
        cur = base
        out.append({'name': os.path.basename(base), 'path': base})
        parts = folder[len(base):].strip('/').split('/')
    for p in parts:
        if not p:
            continue
        cur = os.path.join(cur, p)
        out.append({'name': p, 'path': cur})
    return out


def matches(video, text):
    t = text.strip().lower()
    return bool(t) and (t in video['title'].lower() or t in os.path.basename(video['path']).lower())


def resume_point(saved, duration):
    """Where to offer to resume: the saved place, unless it is within RESUME_MIN of either end; else 0."""
    try:
        saved = float(saved or 0)
    except (TypeError, ValueError):
        return 0.0
    if saved < RESUME_MIN:
        return 0.0
    if duration and saved > duration - RESUME_MIN:
        return 0.0
    return saved


def progress(saved, duration):
    """The watched part (0..1) for a tile's progress bar; 0 when there is nothing to resume."""
    p = resume_point(saved, duration)
    return min(1.0, p / duration) if p and duration else 0.0


def thumb_name(path, mtime, size):
    key = '%s\0%s\0%s' % (path, mtime, size)
    return hashlib.sha1(key.encode('utf-8', 'surrogateescape')).hexdigest()[:20] + '.jpg'


def thumb_time(duration):
    """Where a thumbnail is taken: a tenth in, at most 10 s; the first frame of a clip under 2 s."""
    if not duration or duration < 2:
        return 0.0
    return min(10.0, duration / 10.0)


def next_path(paths, current, repeat=False, autoplay=True):
    """What plays after CURRENT ends: itself (Repeat), the next one of the list it was started from (Autoplay), or
    None."""
    if repeat:
        return current
    if not autoplay or current not in paths:
        return None
    i = paths.index(current)
    return paths[i + 1] if i + 1 < len(paths) else None


def removable_roots(user, places=('/run/media', '/media')):
    """Mounted removable storage: the folders under /run/media/USER and /media/USER (or /media itself)."""
    out = []
    for base in places:
        for d in (os.path.join(base, user), base):
            try:
                names = sorted(os.listdir(d))
            except OSError:
                continue
            for n in names:
                p = os.path.join(d, n)
                if n == user and d == base:
                    continue
                if os.path.isdir(p) and os.path.ismount(p) and p not in out:
                    out.append(p)
    return out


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
    probe = {'streams': [{'codec_type': 'video', 'codec_name': 'h264', 'width': 1920, 'height': 1080,
                          'side_data_list': [{'rotation': -90}]},
                         {'codec_type': 'audio'}, {'codec_type': 'audio'}, {'codec_type': 'subtitle'}],
             'format': {'duration': '75.5', 'tags': {'TITLE': 'Beach day'}}}
    i = parse_probe(probe)
    check('probe size (rotated)', (i['width'], i['height'], i['rotation']), (1080, 1920, 270))
    check('probe tracks', (i['audio'], i['subs'], i['duration'], i['title']), (2, 1, 75.5, 'Beach day'))
    check('probe audio only', parse_probe({'streams': [{'codec_type': 'audio'}]}), None)
    check('probe cover art only', parse_probe({'streams': [{'codec_type': 'video', 'disposition':
                                                            {'attached_pic': 1}}]}), None)
    check('is video', [is_video(n) for n in ('a.MP4', 'b.mkv', '.c.mp4', 'd.jpg', 'e.WMV')],
          [True, True, False, False, True])
    check('time text', [time_text(0), time_text(42.9), time_text(725), time_text(3723)],
          ['00:00', '00:42', '12:05', '1:02:03'])
    check('length text', [length_text(0), length_text(41.6), length_text(3723)], ['', '0:42', '1:02:03'])
    check('items', [items_text(1), items_text(3)], ['1 item', '3 items'])
    check('resume', [resume_point(5, 100), resume_point(40, 100), resume_point(95, 100), resume_point(40, 0),
                     resume_point('x', 9)], [0.0, 40.0, 0.0, 40.0, 0.0])
    check('progress', [progress(50, 100), progress(3, 100)], [0.5, 0.0])
    check('thumb time', [thumb_time(1), thumb_time(30), thumb_time(600)], [0.0, 3.0, 10.0])
    check('next', [next_path(['a', 'b'], 'a'), next_path(['a', 'b'], 'b'), next_path(['a', 'b'], 'a', repeat=True),
                   next_path(['a', 'b'], 'a', autoplay=False)], ['b', None, 'a', None])
    with tempfile.TemporaryDirectory() as tmp:
        V, D = os.path.join(tmp, 'Videos'), os.path.join(tmp, 'DCIM')
        files = ['Videos/Clip.mp4', 'Videos/Holiday/Beach.mp4', 'Videos/Holiday/Sunset.mkv',
                 'Videos/Holiday/Day 2/Boat.mp4', 'Videos/notes.txt', 'Videos/.hidden/x.mp4',
                 'DCIM/Camera/VID_1.mp4', 'Empty/none.mp4']
        for k, f in enumerate(files):
            p = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w') as fh:
                fh.write('x' * (k + 1))
            os.utime(p, (1000 + k, 1000 + k))
        cache = {}
        seen = []

        def fake(p):
            seen.append(os.path.basename(p))
            return {'duration': 60.0, 'width': 640, 'height': 360, 'title': '', 'audio': 1, 'subs': 0}
        vids = scan([V, D], cache, fake)
        check('scan', sorted(os.path.basename(v['path']) for v in vids),
              ['Beach.mp4', 'Boat.mp4', 'Clip.mp4', 'Sunset.mkv', 'VID_1.mp4'])
        seen.clear()
        scan([V, D], cache, fake)
        check('scan cache', seen, [])
        os.remove(os.path.join(V, 'Clip.mp4'))
        vids = scan([V, D], cache, fake)
        check('scan gone', len(cache), 4)
        check('sort added', [v['title'] for v in sorted_videos(vids)], ['VID_1', 'Boat', 'Sunset', 'Beach'])
        check('sort az', [v['title'] for v in sorted_videos(vids, 'az')], ['Beach', 'Boat', 'Sunset', 'VID_1'])
        played = {os.path.join(V, 'Holiday', 'Sunset.mkv'): 5000}
        check('sort recent', [v['title'] for v in sorted_videos(vids, 'recent', played)][:2], ['Sunset', 'VID_1'])
        top = folder_view(vids, [V, D], '')
        check('all folders', [(f['name'], f['count']) for f in top['folders']], [('DCIM', 1), ('Holiday', 3)])
        check('all folders thumbs', len(top['folders'][1]['thumbs']), 3)
        hol = folder_view(vids, [V, D], os.path.join(V, 'Holiday'), 'az')
        check('folder', ([f['name'] for f in hol['folders']], [v['title'] for v in hol['videos']]),
              (['Day 2'], ['Beach', 'Sunset']))
        check('crumbs', [c['name'] for c in crumbs(os.path.join(V, 'Holiday', 'Day 2'), [V, D])],
              ['All folders', 'Holiday', 'Day 2'])
        check('crumbs other root', [c['name'] for c in crumbs(os.path.join(D, 'Camera'), [V, D])],
              ['All folders', 'DCIM', 'Camera'])
        check('match', [matches(vids[0], 'bea'), matches(vids[0], ' '), matches(vids[0], 'zzz')],
              [vids[0]['title'] == 'Beach', False, False])
        check('thumb name', thumb_name('/a', 1, 2) == thumb_name('/a', 1, 2) != thumb_name('/a', 1, 3), True)
        check('removable none', removable_roots('nobody', (os.path.join(tmp, 'none'),)), [])
        home = os.path.join(tmp, 'home')
        os.environ.pop('XDG_DATA_HOME', None)
        dest = trash(os.path.join(V, 'Holiday', 'Beach.mp4'), home, datetime.datetime(2026, 12, 28, 9, 0, 0))
        check('trash', (os.path.isfile(dest), os.path.exists(os.path.join(V, 'Holiday', 'Beach.mp4'))),
              (True, False))
        with open(os.path.join(home, '.local/share/Trash/info/Beach.mp4.trashinfo')) as f:
            check('trashinfo', 'DeletionDate=2026-12-28T09:00:00' in f.read(), True)
