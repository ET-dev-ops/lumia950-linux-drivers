"""Write a newc cpio archive of a directory to stdout (all entries owned by root), plus /dev/console."""
import os
import stat
import sys

root = sys.argv[1]
out = sys.stdout.buffer
ino = [1]


def pad(n):
    out.write(b'\0' * ((4 - n % 4) % 4))


def entry(name, mode, data=b'', nlink=1, rdev=(0, 0), mtime=0):
    nb = name.encode() + b'\0'
    fields = [ino[0], mode, 0, 0, nlink, mtime, len(data), 0, 0, rdev[0], rdev[1], len(nb), 0]
    ino[0] += 1
    hdr = b'070701' + b''.join(b'%08X' % f for f in fields)
    out.write(hdr + nb); pad(len(hdr) + len(nb))
    out.write(data); pad(len(data))


names = []
for dirpath, dirnames, filenames in os.walk(root):
    dirnames.sort()
    rel = os.path.relpath(dirpath, root)
    if rel != '.':
        names.append(rel)
    for f in sorted(filenames):
        names.append(os.path.normpath(os.path.join(rel, f)))
    for d in dirnames:
        p = os.path.join(dirpath, d)
        if os.path.islink(p):
            names.append(os.path.normpath(os.path.join(rel, d)))

seen = set()
for name in names:
    if name in seen:
        continue
    seen.add(name)
    p = os.path.join(root, name)
    st = os.lstat(p)
    m = st.st_mode
    if stat.S_ISLNK(m):
        entry(name, m, os.readlink(p).encode(), mtime=int(st.st_mtime))
    elif stat.S_ISDIR(m):
        entry(name, m, nlink=2, mtime=int(st.st_mtime))
    elif stat.S_ISREG(m):
        entry(name, m, open(p, 'rb').read(), mtime=int(st.st_mtime))

entry('dev/console', stat.S_IFCHR | 0o600, rdev=(5, 1))
entry('TRAILER!!!', 0)
pad(0)
