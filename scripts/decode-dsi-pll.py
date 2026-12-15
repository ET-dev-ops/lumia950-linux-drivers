"""Decode the DSI0 20nm PLL (and DSI0 controller basics) from D:\\linux\\logs\\dsi-dump.txt.

Formulas follow the vendor MSM8994 driver (mdss-dsi-20nm-pll-util.c / mdss-dsi-pll-20nm.c):
  vco    = 2 * 19.2 MHz * (dec_start + div_frac_start / 2^20)
  byte   = (vco, or vco / ndiv / 2 when POST_DIVIDER_CONTROL bit 5 'indirect' is set) / 4 / 2
  pixel  = vco / (HR_OCLK3_DIVIDER + 1) / 2
Registers are 8 bits wide at a 4-byte stride from the PLL base (0xfd998300).
"""
import re, sys

path = sys.argv[1] if len(sys.argv) > 1 else r'D:\linux\logs\dsi-dump-8992.txt'
words = {}
for line in open(path, encoding='ascii', errors='replace'):
    m = re.match(r'(0x[0-9a-f]{8}): ((?:[0-9a-f]{8} ?){4})', line.strip())
    if m:
        a = int(m.group(1), 16)
        for i, v in enumerate(m.group(2).split()):
            words[a + 4 * i] = int(v, 16)

def r(addr):
    return words.get(addr, 0)

for idx, dsi in enumerate((0xfd994000, 0xfd996000)):  # MSM8992
    pll = dsi + 0x300
    reg = lambda off: r(pll + off) & 0xff
    dec = ((reg(0x10c) & 1) << 7) | (reg(0xac) & 0x7f)
    frac = ((reg(0x108) & 0x3f) << 14) | ((reg(0x104) & 0x7f) << 7) | (reg(0x100) & 0x7f)
    vco = 2 * 19.2e6 * (dec + frac / 2**20)
    pdc = reg(0x140)
    ndiv = pdc & 0xf
    indirect = bool(pdc & 0x20)
    hr3 = reg(0x148) + 1
    mux = vco / ndiv / 2 if indirect and ndiv else vco
    byte = mux / 8
    pixel = vco / hr3 / 2
    print(f'DSI{idx}: HW_VERSION={r(dsi):08x} CTRL={r(dsi + 4):08x}')
    print(f'  PLL dec_start={dec} frac={frac:#x} -> VCO {vco / 1e6:.3f} MHz')
    print(f'  POST_DIVIDER_CONTROL={pdc:#04x} (ndiv={ndiv}, {"indirect" if indirect else "direct"}) '
          f'HR_OCLK3 div={hr3}')
    if dec:
        bitclk = byte * 8
        print(f'  byte {byte / 1e6:.3f} MHz  pixel {pixel / 1e6:.3f} MHz  -> lane bit rate {bitclk / 1e6:.1f} Mbps')
        print(f'  for the overlay: TALKMAN_PCLK_HZ={round(byte * 4 / 3)} '
              f'(pixel implied by byte at 24 bpp / 4 lanes; PLL pixel output {round(pixel)})')
        print(f'  panel module: clock_khz={round(byte * 4 / 3 * 2 / 1000)}')
    else:
        print('  PLL not programmed (dec_start = 0)')
