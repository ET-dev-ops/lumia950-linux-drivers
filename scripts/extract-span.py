"""Read-only: write bytes [start, start+length) of a file to an output file, and print printable text."""
import sys

src, start, length, out = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0), sys.argv[4]
with open(src, 'rb') as f:
    f.seek(start)
    data = f.read(length)
open(out, 'wb').write(data)
print(f'{len(data)} bytes from {start:#x} -> {out}')
