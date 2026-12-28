"""music_lib: the logic of lumia-music without Qt (extras/apps/music; our own code): the songs under ~/Music with
their tags (read by ffprobe, kept in a cache by file time and size), albums and artists, sorting, the play queue
with shuffle and repeat (off, all, one), the user's playlists, Recent plays and the equalizer's mpv filter."""

import json
import os
import random
import re
import subprocess

AUDIO_EXTS = ('.mp3', '.flac', '.ogg', '.oga', '.opus', '.m4a', '.aac', '.wav', '.wma', '.mka', '.ape', '.wv')
COVER_NAMES = ('cover', 'folder', 'front', 'album', 'albumart')
UNKNOWN_ARTIST = 'Unknown artist'
UNKNOWN_ALBUM = 'Unknown album'


def ffprobe_tags(path, timeout=20):
    """{'title', 'artist', 'album', 'albumartist', 'track', 'disc', 'year', 'genre', 'duration', 'art'} of a file,
    from `ffprobe -print_format json -show_format -show_streams`; None if it isn't audio ffprobe can read."""
    try:
        out = subprocess.run(['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', '-show_streams',
                              path], capture_output=True, timeout=timeout, check=False).stdout
        return parse_probe(json.loads(out.decode('utf-8', 'replace') or '{}'))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def parse_probe(j):
    streams = j.get('streams') or []
    if not any(s.get('codec_type') == 'audio' for s in streams):
        return None
    tags = {}
    for src in [j.get('format', {}).get('tags') or {}] + [s.get('tags') or {} for s in streams
                                                         if s.get('codec_type') == 'audio']:
        for k, v in src.items():
            tags.setdefault(k.lower(), v)

    def num(v):
        m = re.match(r'\s*(\d+)', str(v or ''))
        return int(m.group(1)) if m else 0

    try:
        dur = float(j.get('format', {}).get('duration') or 0)
    except ValueError:
        dur = 0.0
    year = num(tags.get('date') or tags.get('year') or tags.get('originaldate'))
    return {'title': (tags.get('title') or '').strip(), 'artist': (tags.get('artist') or '').strip(),
            'album': (tags.get('album') or '').strip(),
            'albumartist': (tags.get('album_artist') or tags.get('albumartist') or '').strip(),
            'track': num(tags.get('track') or tags.get('tracknumber')), 'disc': num(tags.get('disc')),
            'year': year if 1000 < year < 3000 else 0, 'genre': (tags.get('genre') or '').strip(),
            'duration': dur,
            'art': any(s.get('disposition', {}).get('attached_pic') for s in streams)}


def song_from(path, tags):
    name = os.path.splitext(os.path.basename(path))[0]
    t = dict(tags or {})
    title = t.get('title') or re.sub(r'^\d+[\s._-]+', '', name) or name
    artist = t.get('artist') or UNKNOWN_ARTIST
    return {'path': path, 'title': title, 'artist': artist, 'album': t.get('album') or UNKNOWN_ALBUM,
            'albumartist': t.get('albumartist') or artist, 'track': t.get('track', 0), 'disc': t.get('disc', 0),
            'year': t.get('year', 0), 'genre': t.get('genre', ''), 'duration': t.get('duration', 0.0),
            'art': bool(t.get('art'))}


def find_files(roots):
    out = []
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = sorted(d for d in dn if not d.startswith('.'))
            for f in sorted(fn):
                if f.lower().endswith(AUDIO_EXTS) and not f.startswith('.'):
                    out.append(os.path.join(dp, f))
    return out


def scan(roots, cache, probe=ffprobe_tags, added=None):
    """The songs under ROOTS. CACHE {path: {'mtime', 'size', 'tags', 'added'}} is reused and updated (files that
    are gone leave it); PROBE(path) reads a new or changed file's tags."""
    songs, seen = [], set()
    for path in find_files(roots):
        try:
            st = os.stat(path)
        except OSError:
            continue
        seen.add(path)
        c = cache.get(path)
        if not c or c.get('mtime') != st.st_mtime or c.get('size') != st.st_size:
            c = {'mtime': st.st_mtime, 'size': st.st_size, 'tags': probe(path),
                 'added': (c or {}).get('added') or added or st.st_mtime}
            cache[path] = c
        if c['tags'] is None and not path.lower().endswith(AUDIO_EXTS):
            continue
        s = song_from(path, c['tags'])
        s['added'] = c.get('added', st.st_mtime)
        songs.append(s)
    for p in [p for p in cache if p not in seen]:
        del cache[p]
    return songs


def sort_key(text):
    """A to Z, as the phone sorts names: case and a leading "The " left out."""
    t = (text or '').strip().lower()
    return re.sub(r'^the\s+', '', t)


def letter(text):
    k = sort_key(text)
    return k[:1].upper() if k[:1].isalpha() else '#'


def albums(songs):
    """[{'key', 'title', 'artist', 'year', 'songs' (in disc and track order), 'cover' (a song path with art, or
    None), 'duration'}], A to Z."""
    out = {}
    for s in songs:
        key = (s['album'].lower(), s['albumartist'].lower())
        a = out.setdefault(key, {'key': '%s\x1f%s' % key, 'title': s['album'], 'artist': s['albumartist'],
                                 'year': 0, 'songs': [], 'duration': 0.0, 'added': 0})
        a['songs'].append(s)
        a['year'] = max(a['year'], s['year'])
        a['duration'] += s['duration']
        a['added'] = max(a['added'], s.get('added', 0))
    for a in out.values():
        a['songs'].sort(key=lambda s: (s['disc'], s['track'], sort_key(s['title'])))
        a['cover'] = next((s['path'] for s in a['songs'] if s['art']), a['songs'][0]['path'])
    return sorted(out.values(), key=lambda a: (sort_key(a['title']), sort_key(a['artist'])))


def artists(songs):
    """[{'name', 'songs', 'albums'}], A to Z."""
    out = {}
    for s in songs:
        a = out.setdefault(s['artist'].lower(), {'name': s['artist'], 'songs': [], 'albums': set()})
        a['songs'].append(s)
        a['albums'].add(s['album'])
    for a in out.values():
        a['albums'] = len(a['albums'])
        a['songs'].sort(key=lambda s: (sort_key(s['album']), s['disc'], s['track']))
    return sorted(out.values(), key=lambda a: sort_key(a['name']))


def sorted_songs(songs, by='az'):
    if by == 'added':
        return sorted(songs, key=lambda s: (-s.get('added', 0), sort_key(s['title'])))
    if by == 'artist':
        return sorted(songs, key=lambda s: (sort_key(s['artist']), sort_key(s['album']), s['disc'], s['track']))
    if by == 'album':
        return sorted(songs, key=lambda s: (sort_key(s['album']), s['disc'], s['track']))
    return sorted(songs, key=lambda s: (sort_key(s['title']), sort_key(s['artist'])))


def time_text(sec):
    sec = int(max(0, sec or 0) + 0.5)
    h, rest = divmod(sec, 3600)
    m, s = divmod(rest, 60)
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


def matches(song, text):
    t = text.strip().lower()
    return not t or any(t in (song.get(k) or '').lower() for k in ('title', 'artist', 'album'))


class Queue:
    """The songs to play (paths), where we are, shuffle (a play order kept until shuffle changes) and repeat
    ('off', 'all', 'one')."""

    def __init__(self, rng=None):
        self.items = []
        self.order = []
        self.pos = -1
        self.shuffle = False
        self.repeat = 'off'
        self.rng = rng or random.Random()

    def set(self, items, start=0, shuffle=None):
        self.items = list(items)
        if shuffle is not None:
            self.shuffle = shuffle
        self._order(start)

    def _order(self, start):
        n = len(self.items)
        self.order = list(range(n))
        if self.shuffle and n:
            rest = [i for i in self.order if i != start]
            self.rng.shuffle(rest)
            self.order = ([start] if 0 <= start < n else []) + rest
            self.pos = 0 if n else -1
        else:
            self.pos = start if 0 <= start < n else (0 if n else -1)

    def current(self):
        return self.items[self.order[self.pos]] if 0 <= self.pos < len(self.order) else None

    def index(self):
        """The current song's place in ITEMS."""
        return self.order[self.pos] if 0 <= self.pos < len(self.order) else -1

    def set_shuffle(self, on):
        cur = self.index()
        self.shuffle = on
        self._order(cur if cur >= 0 else 0)

    def next(self, auto=False):
        """The next song: AUTO (the last one ended) keeps repeat one on the same song; None at the end."""
        if not self.order:
            return None
        if auto and self.repeat == 'one':
            return self.current()
        if self.pos + 1 < len(self.order):
            self.pos += 1
        elif self.repeat in ('all', 'one'):
            self.pos = 0
        else:
            return None
        return self.current()

    def prev(self):
        if not self.order:
            return None
        if self.pos > 0:
            self.pos -= 1
        elif self.repeat in ('all', 'one'):
            self.pos = len(self.order) - 1
        return self.current()

    def jump(self, index):
        """Play ITEMS[index] next (a tap in the Now playing list)."""
        if index in self.order:
            self.pos = self.order.index(index)
        return self.current()

    def upcoming(self):
        return [self.items[i] for i in self.order[self.pos:]] if self.pos >= 0 else []

    def state(self):
        return {'items': self.items, 'order': self.order, 'pos': self.pos, 'shuffle': self.shuffle,
                'repeat': self.repeat}

    def restore(self, st):
        try:
            items, order, pos = list(st['items']), list(st['order']), int(st['pos'])
        except (KeyError, TypeError, ValueError):
            return
        if sorted(order) == list(range(len(items))) and -1 <= pos < max(1, len(items)):
            self.items, self.order, self.pos = items, order, pos
            self.shuffle = bool(st.get('shuffle'))
            self.repeat = st.get('repeat') if st.get('repeat') in ('off', 'all', 'one') else 'off'

    def add(self, paths):
        """Add to Now playing: at the end."""
        base = len(self.items)
        self.items.extend(paths)
        self.order.extend(range(base, base + len(paths)))
        if self.pos < 0 and self.order:
            self.pos = 0

    def insert_next(self, paths):
        """Play next: after the song that plays."""
        base = len(self.items)
        self.items.extend(paths)
        self.order[self.pos + 1:self.pos + 1] = list(range(base, base + len(paths)))
        if self.pos < 0 and self.order:
            self.pos = 0

    def remove(self, k):
        """Take out the song at play-order place K. True if it was the one that plays: the next one is current then
        (none after the last song, unless repeat starts the list again)."""
        if not 0 <= k < len(self.order):
            return False
        was = k == self.pos
        gone = self.order.pop(k)
        del self.items[gone]
        self.order = [i - (i > gone) for i in self.order]
        if k < self.pos:
            self.pos -= 1
        elif was and self.pos >= len(self.order):
            self.pos = 0 if self.order and self.repeat != 'off' else -1
        return was

    def clear(self):
        self.items, self.order, self.pos = [], [], -1


def unique_name(name, taken):
    """NAME, or "NAME 2", "NAME 3"... if a playlist has it (case left out)."""
    low = {t.lower() for t in taken}
    if name.lower() not in low:
        return name
    n = 2
    while ('%s %d' % (name, n)).lower() in low:
        n += 1
    return '%s %d' % (name, n)


class Playlists:
    """The user's playlists (Groove 10.18's "Playlists" in the pane), kept in a dict (a JsonStore's data):
    {'lists': [{'id', 'name', 'songs': [paths], 'created', 'changed'}], 'next': the next id}."""

    def __init__(self, data):
        self.data = data
        if not isinstance(data.get('lists'), list):
            data['lists'] = []
        data['lists'] = [p for p in data['lists'] if isinstance(p, dict) and p.get('id') and
                         isinstance(p.get('songs'), list)]
        data.setdefault('next', 1)

    def all(self):
        return sorted(self.data['lists'], key=lambda p: (sort_key(p.get('name')), p['id']))

    def get(self, pid):
        return next((p for p in self.data['lists'] if p['id'] == pid), None)

    def create(self, name, songs=(), now=0):
        name = unique_name((name or '').strip() or 'New playlist', [p.get('name', '') for p in self.data['lists']])
        pid = 'p%d' % self.data['next']
        self.data['next'] += 1
        self.data['lists'].append({'id': pid, 'name': name, 'songs': list(songs), 'created': now, 'changed': now})
        return pid

    def rename(self, pid, name, now=0):
        p = self.get(pid)
        name = (name or '').strip()
        if not p or not name or name == p['name']:
            return False
        p['name'] = unique_name(name, [q['name'] for q in self.data['lists'] if q is not p])
        p['changed'] = now
        return True

    def delete(self, pid):
        n = len(self.data['lists'])
        self.data['lists'] = [p for p in self.data['lists'] if p['id'] != pid]
        return len(self.data['lists']) != n

    def dupes(self, pid, paths):
        p = self.get(pid)
        return [x for x in paths if p and x in p['songs']]

    def add(self, pid, paths, dupes=True, now=0):
        """Add PATHS at the end; DUPES False leaves out the songs already in it. The number added."""
        p = self.get(pid)
        if not p:
            return 0
        new = [x for x in paths if dupes or x not in p['songs']]
        p['songs'].extend(new)
        p['changed'] = now
        return len(new)

    def remove(self, pid, k, now=0):
        p = self.get(pid)
        if not p or not 0 <= k < len(p['songs']):
            return False
        del p['songs'][k]
        p['changed'] = now
        return True


class Recent:
    """Recent plays (Groove 10.18): the albums, artists and playlists played, newest first, in a dict (a JsonStore's
    data): {'items': [{'kind': 'album'|'artist'|'playlist', 'key', 'time'}]}, at most MAX."""
    MAX = 40

    def __init__(self, data):
        self.data = data
        if not isinstance(data.get('items'), list):
            data['items'] = []
        data['items'] = [i for i in data['items'] if isinstance(i, dict) and
                         i.get('kind') in ('album', 'artist', 'playlist') and i.get('key')]

    def items(self):
        return list(self.data['items'])

    def add(self, kind, key, now=0):
        items = [i for i in self.data['items'] if (i['kind'], i['key']) != (kind, key)]
        self.data['items'] = ([{'kind': kind, 'key': key, 'time': now}] + items)[:self.MAX]

    def remove(self, kind, key):
        n = len(self.data['items'])
        self.data['items'] = [i for i in self.data['items'] if (i['kind'], i['key']) != (kind, key)]
        return len(self.data['items']) != n


# The equalizer (Groove 10.18's: five bands LOW, MID LOW, MID, MID HIGH, HIGH, -6 to +6 dB, and presets). The band
# centres and the presets' gains are ours (Groove works them out in its code); mpv applies them with ffmpeg's
# equalizer filter, two octaves wide.
EQ_BANDS = (80, 300, 1000, 3500, 10000)
EQ_RANGE = 6
EQ_PRESETS = [('flat', 'Flat', (0, 0, 0, 0, 0)), ('treble', 'Treble boost', (0, 0, 1, 3, 5)),
              ('bass', 'Bass boost', (5, 3, 1, 0, 0)), ('headphones', 'Headphones', (3, 1, 0, 1, 3)),
              ('laptop', 'Laptop', (2, 1, 0, 1, 2)), ('portable', 'Portable speakers', (3, 2, 0, 2, 3)),
              ('stereo', 'Home stereo', (2, 1, 0, 1, 2)), ('tv', 'TV', (0, 0, 2, 3, 1)),
              ('car', 'Car', (4, 2, 0, 1, 3)), ('custom', 'Custom', None)]


def eq_gains(preset, custom):
    """The five gains of PRESET ('custom': CUSTOM), each in -EQ_RANGE..EQ_RANGE, in half dB."""
    gains = next((g for k, _n, g in EQ_PRESETS if k == preset and g), None) or custom or (0,) * 5
    out = []
    for i in range(5):
        try:
            v = float(gains[i])
        except (IndexError, TypeError, ValueError):
            v = 0.0
        out.append(round(max(-EQ_RANGE, min(EQ_RANGE, v)) * 2) / 2)
    return out


def eq_filter(gains):
    """mpv's "af" for GAINS ('' when flat): an ffmpeg equalizer per band that is not 0."""
    parts = ['equalizer=f=%d:t=o:w=2:g=%g' % (f, g) for f, g in zip(EQ_BANDS, gains) if g]
    return '@eq:lavfi=[%s]' % ','.join(parts) if parts else ''


def selftest(check):
    import tempfile
    probe = {'format': {'duration': '215.4', 'tags': {'TITLE': 'Song A', 'ARTIST': 'The Band', 'ALBUM': 'First',
                                                      'track': '3/12', 'DATE': '2019-05-01'}},
             'streams': [{'codec_type': 'audio'}, {'codec_type': 'video', 'disposition': {'attached_pic': 1}}]}
    t = parse_probe(probe)
    check('probe', (t['title'], t['artist'], t['album'], t['track'], t['year'], round(t['duration']), t['art']),
          ('Song A', 'The Band', 'First', 3, 2019, 215, True))
    check('probe no audio', parse_probe({'streams': [{'codec_type': 'video'}]}), None)
    check('untagged', (song_from('/m/07 - Blue sky.mp3', None)['title'], song_from('/m/x.mp3', None)['artist']),
          ('Blue sky', UNKNOWN_ARTIST))
    check('sort key', sorted(['the Zebras', 'Abba', 'beta'], key=sort_key), ['Abba', 'beta', 'the Zebras'])
    check('letters', [letter(x) for x in ('The Who', '2Pac', 'éclair')], ['W', '#', 'É'])
    check('time', [time_text(x) for x in (0, 59.6, 215.4, 3725)], ['0:00', '1:00', '3:35', '1:02:05'])
    with tempfile.TemporaryDirectory() as tmp:
        music = os.path.join(tmp, 'Music')
        os.makedirs(os.path.join(music, 'Band', 'First'))
        os.makedirs(os.path.join(music, '.hidden'))
        files = {'Band/First/01 One.flac': {'title': 'One', 'artist': 'The Band', 'album': 'First', 'track': 1,
                                            'duration': 100.0},
                 'Band/First/02 Two.mp3': {'title': 'Two', 'artist': 'The Band', 'album': 'First', 'track': 2,
                                           'duration': 50.0, 'art': True},
                 'loose.ogg': {}, 'notes.txt': None, '.hidden/x.mp3': {}}
        for rel in files:
            with open(os.path.join(music, rel), 'w') as f:
                f.write('x')
        calls = []

        def fake(path):
            calls.append(path)
            return files[os.path.relpath(path, music).replace(os.sep, '/')]
        cache = {}
        songs = scan([music], cache, fake)
        check('scan', sorted(s['title'] for s in songs), ['One', 'Two', 'loose'])
        scan([music], cache, fake)
        check('cache', len(calls), 3)
        al = albums(songs)
        check('albums', [(a['title'], [s['title'] for s in a['songs']], os.path.basename(a['cover']),
                          a['duration']) for a in al],
              [('First', ['One', 'Two'], '02 Two.mp3', 150.0), (UNKNOWN_ALBUM, ['loose'], 'loose.ogg', 0.0)])
        check('artists', [(a['name'], len(a['songs']), a['albums']) for a in artists(songs)],
              [('The Band', 2, 1), (UNKNOWN_ARTIST, 1, 1)])
        check('search', [s['title'] for s in songs if matches(s, 'band')], ['One', 'Two'])
        os.remove(os.path.join(music, 'loose.ogg'))
        check('gone', (len(scan([music], cache, fake)), len(cache)), (2, 2))
    q = Queue(random.Random(1))
    q.set(['a', 'b', 'c'], 1)
    check('queue', (q.current(), q.next(), q.next(), q.prev()), ('b', 'c', None, 'b'))
    q.repeat = 'all'
    q.next()
    check('repeat all', q.next(), 'a')
    q.repeat = 'one'
    check('repeat one', (q.next(auto=True), q.next()), ('a', 'b'))
    q.repeat = 'off'
    q.set_shuffle(True)
    check('shuffle keeps the song', (q.current(), sorted(q.upcoming()), len(q.upcoming())), ('b', ['a', 'b', 'c'], 3))
    q.set_shuffle(False)
    check('unshuffle', (q.current(), q.upcoming()), ('b', ['b', 'c']))
    check('jump', q.jump(0), 'a')
    q2 = Queue()
    q2.restore(json.loads(json.dumps(q.state())))
    check('restore', (q2.current(), q2.repeat), ('a', 'off'))
    q2.restore({'items': ['x'], 'order': [5], 'pos': 0})
    check('restore refuses', q2.current(), 'a')
    q3 = Queue()
    q3.set(['a', 'b', 'c'], 1)
    q3.add(['d'])
    q3.insert_next(['e'])
    check('add, play next', q3.upcoming(), ['b', 'e', 'c', 'd'])
    check('remove before', (q3.remove(0), q3.current(), q3.upcoming()), (False, 'b', ['b', 'e', 'c', 'd']))
    check('remove current', (q3.remove(0), q3.current(), q3.items), (True, 'e', ['c', 'd', 'e']))
    q3.remove(2)
    q3.pos = len(q3.order) - 1
    check('remove last current', (q3.remove(q3.pos), q3.pos, q3.items), (True, -1, ['e']))
    q3.clear()
    q3.add(['z'])
    check('add to empty', (q3.current(), q3.state()['order']), ('z', [0]))
    check('unique name', (unique_name('Mix', ['mix', 'Mix 2']), unique_name('New', [])), ('Mix 3', 'New'))
    store = {}
    pl = Playlists(store)
    a = pl.create('', ['/m/1.mp3'], now=5)
    b = pl.create('Road', now=6)
    check('playlists', [(p['id'], p['name'], p['songs']) for p in pl.all()],
          [('p1', 'New playlist', ['/m/1.mp3']), ('p2', 'Road', [])])
    check('dupes', (pl.dupes(a, ['/m/1.mp3', '/m/2.mp3']), pl.add(a, ['/m/1.mp3', '/m/2.mp3'], dupes=False)),
          (['/m/1.mp3'], 1))
    check('add dupes', (pl.add(a, ['/m/1.mp3']), pl.get(a)['songs']), (1, ['/m/1.mp3', '/m/2.mp3', '/m/1.mp3']))
    check('rename', (pl.rename(b, 'new playlist'), pl.get(b)['name']), (True, 'new playlist 2'))
    check('remove song', (pl.remove(a, 0), pl.remove(a, 9), pl.get(a)['songs']), (True, False, ['/m/2.mp3', '/m/1.mp3']))
    check('delete', (pl.delete(a), pl.delete(a), [p['id'] for p in pl.all()]), (True, False, ['p2']))
    check('ids go on', Playlists(json.loads(json.dumps(store))).create('X'), 'p3')
    rc = Recent({'items': [{'kind': 'album', 'key': 'k1'}, {'kind': 'bad', 'key': 'x'}, 'junk']})
    rc.add('artist', 'Ada', now=1)
    rc.add('album', 'k1', now=2)
    check('recent', [(i['kind'], i['key']) for i in rc.items()], [('album', 'k1'), ('artist', 'Ada')])
    for n in range(Recent.MAX + 5):
        rc.add('playlist', 'p%d' % n)
    check('recent max', (len(rc.items()), rc.items()[0]['key']), (Recent.MAX, 'p%d' % (Recent.MAX + 4)))
    check('recent remove', (rc.remove('playlist', 'p44'), rc.remove('playlist', 'p44')), (True, False))
    check('eq flat', (eq_gains('flat', None), eq_filter(eq_gains('flat', None))), ([0.0] * 5, ''))
    check('eq custom', eq_gains('custom', [9, -2.3, 'x', 1]), [6.0, -2.5, 0.0, 1.0, 0.0])
    check('eq filter', eq_filter(eq_gains('bass', None)),
          '@eq:lavfi=[equalizer=f=80:t=o:w=2:g=5,equalizer=f=300:t=o:w=2:g=3,equalizer=f=1000:t=o:w=2:g=1]')
    check('eq presets', [k for k, _n, _g in EQ_PRESETS][-1], 'custom')
