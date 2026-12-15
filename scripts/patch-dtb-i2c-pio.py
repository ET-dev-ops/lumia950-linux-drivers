"""Copy a DTB, removing 'dmas'/'dma-names' from the BLSP I2C (QUP) nodes so i2c-qup uses PIO.

Why: on the Lumia 950 the BLSP BAM DMA controllers fail to probe (-EINVAL: with a bam_clk the driver
reads BAM_REVISION from hardware, which reads 0 here), and i2c-qup then defers forever waiting for its
DMA channels, so no I2C device (touchscreen included) ever probes. Without 'dmas' it uses PIO.
Usage: patch-dtb-i2c-pio.py <in.dtb> <out.dtb>. The input is never modified.
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
data = open(src, 'rb').read()
(magic, totalsize, off_struct, off_strings, off_rsv, version, last_comp, boot_cpu,
 size_strings, size_struct) = struct.unpack('>10I', data[:40])
assert magic == 0xd00dfeed and version >= 17, 'unexpected DTB'
assert off_rsv < off_struct and off_struct + size_struct <= off_strings, 'unexpected block order'
assert off_strings + size_strings <= totalsize


def name_at(off):
    s = off_strings + off
    return data[s:data.index(b'\0', s)].decode()


REMOVE = {'dmas', 'dma-names'}
# Property value replacements: (node path, property) -> new value.
# The part at 0x68 ACKs but its MPU-6500 WHO_AM_I (0x75) reads 0x00; 0x68 + a zero 0x75 fits a Bosch BMI160.
REPLACE = {('/soc@0/i2c@f9927000/accelerometer@68', 'compatible'): b'bosch,bmi160\0'}
replaced = []
out, path, removed, other_dma_users = bytearray(), [], [], []
pos = off_struct
while True:
    tok = struct.unpack('>I', data[pos:pos + 4])[0]
    if tok == 1:  # BEGIN_NODE
        end = data.index(b'\0', pos + 4)
        nxt = (end + 4) & ~3
        path.append(data[pos + 4:end].decode())
        out += data[pos:nxt]
        pos = nxt
    elif tok == 2:  # END_NODE
        path.pop()
        out += data[pos:pos + 4]
        pos += 4
    elif tok == 3:  # PROP
        ln, nameoff = struct.unpack('>II', data[pos + 4:pos + 12])
        nxt = (pos + 12 + ln + 3) & ~3
        pname = name_at(nameoff)
        node = path[-1] if path else ''
        is_qup_i2c = len(path) == 3 and path[1] == 'soc@0' and node.startswith('i2c@')
        full = '/'.join(path)
        if pname in REMOVE and is_qup_i2c:
            removed.append(full + ':' + pname)
        elif (full, pname) in REPLACE:
            new = REPLACE[(full, pname)]
            out += struct.pack('>III', 3, len(new), nameoff) + new + b'\0' * ((4 - len(new) % 4) % 4)
            replaced.append(f'{full}:{pname} = {new!r}')
        else:
            if pname == 'dmas':
                other_dma_users.append('/'.join(path))
            out += data[pos:nxt]
        pos = nxt
    elif tok == 4:  # NOP
        out += data[pos:pos + 4]
        pos += 4
    elif tok == 9:  # END
        out += data[pos:pos + 4]
        pos += 4
        break
    else:
        raise SystemExit(f'bad token {tok} at {pos}')

assert pos - off_struct <= size_struct
new_size_struct = len(out)
strings = data[off_strings:off_strings + size_strings]
head = bytearray(data[:off_struct])
new_off_strings = off_struct + new_size_struct
new_total = new_off_strings + size_strings
struct.pack_into('>I', head, 4, new_total)
struct.pack_into('>I', head, 12, new_off_strings)
struct.pack_into('>I', head, 36, new_size_struct)
blob = bytes(head) + bytes(out) + strings
assert len(blob) == new_total
open(dst, 'wb').write(blob)

print(f'removed {len(removed)} properties:')
for r in removed:
    print('  ', r)
print('replaced:', replaced or 'none')
assert len(replaced) == len(REPLACE), 'a replacement target was not found'
print('other nodes still using dmas (unchanged):', other_dma_users or 'none')
print(f'{src}: {len(data)} bytes -> {dst}: {len(blob)} bytes')
