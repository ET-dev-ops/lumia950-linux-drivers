"""Extract the embedded kernel config (CONFIG_IKCONFIG) from an arm64 Image and grep options."""
import re
import sys
import zlib

img = open(sys.argv[1], 'rb').read()
start = img.find(b'IKCFG_ST')
if start < 0:
    sys.exit('no IKCFG_ST marker: config not embedded (CONFIG_IKCONFIG not set)')
end = img.find(b'IKCFG_ED', start)
cfg = zlib.decompress(img[start + 8:end], 16 + zlib.MAX_WBITS).decode()
open(sys.argv[2], 'w').write(cfg)
pat = re.compile(r'^(# )?CONFIG_(' + '|'.join(sys.argv[3:]) + r')[ =].*$', re.M)
for m in pat.finditer(cfg):
    print(m.group())
