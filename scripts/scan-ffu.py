"""Read-only scan of a file for byte patterns (streamed, overlapping chunks). Prints offsets of each hit."""
import sys

path = sys.argv[1]
pats = [p.encode() for p in sys.argv[2:]]
CH = 64 << 20
ov = max(len(p) for p in pats)
hits = {p: [] for p in pats}
with open(path, 'rb') as f:
    base, prev = 0, b''
    while True:
        buf = f.read(CH)
        if not buf:
            break
        data = prev + buf
        start = base - len(prev)
        for p in pats:
            i = data.find(p)
            while i >= 0:
                off = start + i
                if not hits[p] or hits[p][-1] != off:
                    hits[p].append(off)
                i = data.find(p, i + 1)
        prev = data[-ov:]
        base += len(buf)
for p, offs in hits.items():
    print(p.decode(), len(offs), [hex(o) for o in offs[:12]])
