"""music_lib: the logic of lumia-music without Qt (extras/apps/music; our own code): the songs under ~/Music with
their tags (read by ffprobe, kept in a cache by file time and size), albums and artists, sorting, and the play queue
with shuffle and repeat (off, all, one)."""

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
