#!/usr/bin/env python3
"""Read a Windows Phone / Windows 10 Mobile FFU without flashing or mounting it.

Reads only. The FFU is opened read-only; outputs go where you point them. Every command but vhd also takes a VHDX
(a disk an FFU was applied to, such as one DISM made; dynamic, without a parent) in place of the FFU.

  python ffu.py info   FFU                     headers, manifest summary, GPT
  python ffu.py vhd    FFU OUT.vhd             dynamic VHD of the whole image (new disk/partition GUIDs)
  python ffu.py ls     FFU PART [PATH]         list a directory of an NTFS partition (MainOS, Data)
  python ffu.py find   FFU PART REGEX          every path matching REGEX (case-insensitive)
  python ffu.py get    FFU PART PATH... -o DIR copy files (or whole directories) out, keeping their paths
  python ffu.py tree   FFU PART OUT.txt        every path with size (a full listing)

FFU layout (Microsoft's documented format, v1 store): security header + catalog + hash table, padded to the
chunk size; image header + manifest, padded; store header + write descriptors, padded; then the blocks in
descriptor order. Each write descriptor names where its blocks go: from the disk's start (method 0) or end
(method 2). Blocks never written read as zeros.
"""
import argparse
import os
import re
import struct
import sys
import uuid
import zlib

SECTOR = 512


class FFU:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        f = self.f
        cb, sig, chunk_kb, alg, cat, hashes = struct.unpack('<I12sIIII', f.read(32))
        if sig != b'SignedImage ':
            raise ValueError('not an FFU (security header signature %r)' % sig)
        self.chunk = chunk_kb * 1024
        off = self._pad(cb + cat + hashes)
        f.seek(off)
        cb2, sig2, manlen, _ = struct.unpack('<I12sII', f.read(24))
        if sig2 != b'ImageFlash  ':
            raise ValueError('image header signature %r' % sig2)
        self.manifest = f.read(manlen).decode('ascii', 'replace')
        off = self._pad(off + cb2 + manlen)
        f.seek(off)
        sh = f.read(248)
        self.store_major = struct.unpack('<H', sh[4:6])[0]
        if self.store_major != 1:
            raise ValueError('store header v%d: only v1 is handled' % self.store_major)
        self.platform = sh[12:204].rstrip(b'\0').decode('ascii', 'replace')
        (self.block_size, wd_count, wd_len, vd_count, vd_len,
         _ii, _ic, _fi, _fc, _xi, _xc) = struct.unpack('<11I', sh[204:248])
        f.seek(off + 248 + vd_len)
        wd = f.read(wd_len)
        data = self._pad(off + 248 + vd_len + wd_len)
        m = re.search(r'MinSectorCount\s*=\s*(\d+)', self.manifest)
        self.disk_size = int(m.group(1)) * SECTOR if m else None
        # map: disk block number -> file offset of its 128 KB block
        self.map = {}
        self.end_locs = []          # (blocks from the end, file offset) until the disk size is known
        p = 0
        foff = data
        for _ in range(wd_count):
            nloc, nblk = struct.unpack_from('<II', wd, p)
            p += 8
            locs = []
            for _ in range(nloc):
                method, idx = struct.unpack_from('<II', wd, p)
                p += 8
                locs.append((method, idx))
            for b in range(nblk):
                for method, idx in locs:
                    if method == 0:
                        self.map[idx + b] = foff
                    elif method == 2:
                        self.end_locs.append((idx + b, foff))
                    else:
                        raise ValueError('disk access method %d' % method)
                foff += self.block_size
        self.data_end = foff
        if self.disk_size is None:
            raise ValueError('no MinSectorCount in the manifest')
        nblocks = self.disk_size // self.block_size
        for idx, fo in self.end_locs:
            self.map[nblocks - 1 - idx] = fo

    def _pad(self, x):
        return (x + self.chunk - 1) // self.chunk * self.chunk

    def read(self, offset, length):
        """Read bytes of the flashed disk (zeros where the FFU writes nothing)."""
        out = bytearray()
        bs = self.block_size
        while length > 0:
            blk, inner = divmod(offset, bs)
            n = min(length, bs - inner)
            fo = self.map.get(blk)
            if fo is None:
                out += bytes(n)
            else:
                self.f.seek(fo + inner)
                out += self.f.read(n)
            offset += n
            length -= n
        return bytes(out)


class VHDX:
    """A dynamic VHDX (Microsoft's open VHDX specification v1.0), read-only: the file identifier, the current of the
    two headers, the region table (BAT, metadata), the block size and virtual size, and the BAT. A block whose BAT
    entry is not "fully present" reads as zeros. A log that still needs replaying, or a parent, is refused."""
    BAT = uuid.UUID('2dc27766-f623-4200-9d64-115e9bfd4a08')
    META = uuid.UUID('8b7ca206-4790-4b9a-b8fe-575f050f886e')
    FILE_PARAMS = uuid.UUID('caa16737-fa36-4d43-b3b6-33f0aa44e76b')
    DISK_SIZE = uuid.UUID('2fa54224-cd1b-4876-b211-5dbed83bf4b8')
    LOGICAL_SECTOR = uuid.UUID('8141bf1d-a96f-4709-ba47-f233a8faab5f')

    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        f = self.f
        if f.read(8) != b'vhdxfile':
            raise ValueError('not a VHDX')
        heads = []
        for off in (64 * 1024, 128 * 1024):
            f.seek(off)
            h = f.read(4096)
            if h[:4] == b'head':
                heads.append(h)
        if not heads:
            raise ValueError('VHDX: no valid header')
        h = max(heads, key=lambda x: struct.unpack_from('<Q', x, 8)[0])
        if uuid.UUID(bytes_le=h[48:64]).int:
            raise ValueError('VHDX: its log needs replaying (open it once in Windows first); not read')
        f.seek(192 * 1024)
        rt = f.read(64 * 1024)
        if rt[:4] != b'regi':
            raise ValueError('VHDX: no region table')
        regions = {}
        for i in range(struct.unpack_from('<I', rt, 8)[0]):
            e = rt[16 + 32 * i:48 + 32 * i]
            regions[uuid.UUID(bytes_le=e[:16])] = struct.unpack_from('<QI', e, 16)
        moff, mlen = regions[self.META]
        f.seek(moff)
        meta = f.read(mlen)
        if meta[:8] != b'metadata':
            raise ValueError('VHDX: no metadata table')
        items = {}
        for i in range(struct.unpack_from('<H', meta, 10)[0]):
            e = meta[32 + 32 * i:64 + 32 * i]
            o, n = struct.unpack_from('<II', e, 16)
            items[uuid.UUID(bytes_le=e[:16])] = meta[o:o + n]
        self.block_size, flags = struct.unpack('<II', items[self.FILE_PARAMS][:8])
        if flags & 2:
            raise ValueError('VHDX: a differencing disk (it has a parent); not read')
        self.disk_size = struct.unpack('<Q', items[self.DISK_SIZE][:8])[0]
        sector = struct.unpack('<I', items[self.LOGICAL_SECTOR][:4])[0]
        self.chunk_ratio = (1 << 23) * sector // self.block_size
        boff, blen = regions[self.BAT]
        f.seek(boff)
        self.bat = f.read(blen)
        self.platform = 'VHDX (%d MiB blocks)' % (self.block_size >> 20)

    def read(self, offset, length):
        """Read bytes of the virtual disk (zeros where no block is stored)."""
        out = bytearray()
        bs = self.block_size
        while length > 0:
            blk, inner = divmod(offset, bs)
            n = min(length, bs - inner)
            i = blk + blk // self.chunk_ratio           # a sector bitmap entry follows each chunk's blocks
            e = struct.unpack_from('<Q', self.bat, 8 * i)[0] if 8 * i + 8 <= len(self.bat) else 0
            if e & 7 == 6:                              # PAYLOAD_BLOCK_FULLY_PRESENT
                self.f.seek((e >> 20) * 1024 * 1024 + inner)
                out += self.f.read(n)
            else:
                out += bytes(n)
            offset += n
            length -= n
        return bytes(out)


def open_image(path):
    """An FFU or a VHDX, by its first bytes."""
    with open(path, 'rb') as f:
        head = f.read(16)
    return VHDX(path) if head[:8] == b'vhdxfile' else FFU(path)


def gpt_parts(read):
    hdr = read(SECTOR, SECTOR)
    if hdr[:8] != b'EFI PART':
        raise ValueError('no GPT header at LBA 1')
    (rev, hsize, hcrc, _r, cur, alt, first, last) = struct.unpack_from('<IIIIQQQQ', hdr, 8)
    disk_guid = uuid.UUID(bytes_le=hdr[56:72])
    ent_lba, nent, esize, ecrc = struct.unpack_from('<QIII', hdr, 72)
    ents = read(ent_lba * SECTOR, nent * esize)
    parts = []
    for i in range(nent):
        e = ents[i * esize:(i + 1) * esize]
        if e[:16] == bytes(16):
            continue
        name = e[56:128].decode('utf-16-le').rstrip('\0')
        s, t = struct.unpack_from('<QQ', e, 32)
        parts.append(dict(i=i, name=name, type=uuid.UUID(bytes_le=e[:16]), guid=uuid.UUID(bytes_le=e[16:32]),
                          first=s, last=t, attrs=struct.unpack_from('<Q', e, 48)[0]))
    return dict(disk_guid=disk_guid, cur=cur, alt=alt, first=first, last=last, ent_lba=ent_lba, nent=nent,
                esize=esize), parts


def find_part(ffu, name):
    _, parts = gpt_parts(ffu.read)
    for p in parts:
        if p['name'].lower() == name.lower():
            return p
    raise SystemExit('no partition %r (have: %s)' % (name, ', '.join(p['name'] for p in parts)))


# ---------------------------------------------------------------- NTFS (read-only, enough for file extraction)

class NTFS:
    def __init__(self, read, offset):
        self._read = read
        self.off = offset
        bs = read(offset, 512)
        if bs[3:11] != b'NTFS    ':
            raise ValueError('no NTFS boot sector')
        self.bps = struct.unpack_from('<H', bs, 11)[0]
        self.spc = bs[13]
        self.cluster = self.bps * self.spc
        mft_lcn = struct.unpack_from('<Q', bs, 48)[0]
        c = struct.unpack_from('<b', bs, 64)[0]
        self.rec_size = c * self.cluster if c > 0 else 1 << -c
        rec0 = self._fixup(read(offset + mft_lcn * self.cluster, self.rec_size))
        attrs = self._attrs(rec0)
        data = [a for a in attrs if a['type'] == 0x80 and a['name'] == '']
        self.mft_runs = data[0]['runs']
        self.mft_size = data[0]['size']
        self.nrec = self.mft_size // self.rec_size
        self._index = None

    def read(self, off, n):
        return self._read(self.off + off, n)

    def _fixup(self, rec):
        rec = bytearray(rec)
        if rec[:4] != b'FILE':
            return None
        uo, un = struct.unpack_from('<HH', rec, 4)
        usn = rec[uo:uo + 2]
        for i in range(1, un):
            end = i * self.bps - 2 if hasattr(self, 'bps') else i * 512 - 2
            if rec[end:end + 2] != usn:
                return None
            rec[end:end + 2] = rec[uo + 2 * i:uo + 2 * i + 2]
        return bytes(rec)

    @staticmethod
    def _runs(buf):
        runs = []
        p = 0
        lcn = 0
        while p < len(buf) and buf[p]:
            h = buf[p]
            ln, lo = h & 15, h >> 4
            p += 1
            length = int.from_bytes(buf[p:p + ln], 'little')
            p += ln
            if lo:
                delta = int.from_bytes(buf[p:p + lo], 'little', signed=True)
                lcn += delta
                runs.append((lcn, length))
            else:
                runs.append((None, length))      # sparse
            p += lo
        return runs

    def _attrs(self, rec):
        out = []
        p = struct.unpack_from('<H', rec, 20)[0]
        while p + 8 <= len(rec):
            t, ln = struct.unpack_from('<II', rec, p)
            if t == 0xFFFFFFFF or ln == 0:
                break
            a = rec[p:p + ln]
            nonres = a[8]
            nlen, noff, flags, aid = struct.unpack_from('<BHHH', a, 9)
            name = a[noff:noff + 2 * nlen].decode('utf-16-le')
            d = dict(type=t, name=name, flags=flags, nonres=nonres)
            if nonres:
                svcn, evcn, roff, cu = struct.unpack_from('<QQHH', a, 16)
                alloc, size, init = struct.unpack_from('<QQQ', a, 40)
                d.update(svcn=svcn, size=size, init=init, alloc=alloc, cu=cu, runs=self._runs(a[roff:]))
            else:
                vlen, voff = struct.unpack_from('<IH', a, 16)
                d.update(value=a[voff:voff + vlen], size=vlen)
            out.append(d)
            p += ln
        return out

    def _read_runs(self, runs, size, init=None):
        out = bytearray()
        for lcn, n in runs:
            if lcn is None:
                out += bytes(n * self.cluster)
            else:
                out += self.read(lcn * self.cluster, n * self.cluster)
            if len(out) >= size:
                break
        out = out[:size]
        if init is not None and init < size:
            out[init:] = bytes(size - init)
        return bytes(out)

    def record(self, n):
        vcn_bytes = n * self.rec_size
        # locate in the MFT's runs
        pos = 0
        for lcn, cnt in self.mft_runs:
            span = cnt * self.cluster
            if vcn_bytes < pos + span:
                if lcn is None:
                    return None
                return self._fixup(self.read(lcn * self.cluster + vcn_bytes - pos, self.rec_size))
            pos += span
        return None

    def index(self):
        """Scan every MFT record once: names, parents, data attributes (extension records merged)."""
        if self._index is not None:
            return self._index
        recs = {}
        ext = []
        # read the MFT in big pieces
        mft = bytearray()
        for lcn, cnt in self.mft_runs:
            mft += self.read(lcn * self.cluster, cnt * self.cluster) if lcn is not None else bytes(cnt * self.cluster)
        for n in range(self.nrec):
            raw = mft[n * self.rec_size:(n + 1) * self.rec_size]
            if raw[:4] != b'FILE':
                continue
            rec = self._fixup(raw)
            if rec is None:
                continue
            flags = struct.unpack_from('<H', rec, 22)[0]
            if not flags & 1:
                continue
            base = struct.unpack_from('<Q', rec, 32)[0] & 0xFFFFFFFFFFFF
            attrs = self._attrs(rec)
            if base:
                ext.append((base, attrs))
                continue
            recs[n] = dict(n=n, dir=bool(flags & 2), attrs=attrs)
        for base, attrs in ext:
            if base in recs:
                recs[base]['attrs'].extend(attrs)
        for r in recs.values():
            names = []
            for a in r['attrs']:
                if a['type'] == 0x30 and not a['nonres']:
                    v = a['value']
                    parent = struct.unpack_from('<Q', v, 0)[0] & 0xFFFFFFFFFFFF
                    ns = v[65]
                    nm = v[66:66 + 2 * v[64]].decode('utf-16-le')
                    rank = {1: 0, 3: 0, 0: 1, 2: 2}.get(ns, 3)    # Win32 / Win32+DOS first, POSIX, DOS last
                    names.append((rank, parent, nm))
                if a['type'] == 0x10 and not a['nonres']:
                    r['fattr'] = struct.unpack_from('<I', a['value'], 32)[0]
            if names:
                names.sort(key=lambda x: x[0])
                # every hard link (one name per parent; a DOS 8.3 alias only when it is the only name there)
                links = []
                for rank, parent, nm in names:
                    if any(p == parent for p, _ in links) and rank == 2:
                        continue
                    if (parent, nm.lower()) not in [(p, q.lower()) for p, q in links]:
                        links.append((parent, nm))
                r['links'] = links
                r['parent'], r['name'] = links[0]
        self._index = recs
        return recs

    def path_of(self, n):
        recs = self.index()
        parts = []
        seen = set()
        while n != 5 and n in recs and n not in seen:
            seen.add(n)
            r = recs[n]
            if 'name' not in r:
                return None
            parts.append(r['name'])
            n = r['parent']
        if n != 5:
            return None
        return '/' + '/'.join(reversed(parts))

    def paths_of(self, n):
        """Every path of a record: one per hard link."""
        r = self.index()[n]
        out = []
        for parent, nm in r.get('links', []):
            pp = '' if parent == 5 else self.path_of(parent)
            if pp is not None:
                out.append(pp + '/' + nm)
        return out

    def children(self):
        """parent record -> [(child record, name)], one entry per hard link."""
        if getattr(self, '_kids', None) is None:
            kids = {}
            for n, r in self.index().items():
                if n != 5:
                    for parent, nm in r.get('links', []):
                        kids.setdefault(parent, []).append((n, nm))
            self._kids = kids
        return self._kids

    def lookup(self, path):
        kids = self.children()
        recs = self.index()
        n = 5
        for comp in [c for c in re.split(r'[\\/]', path) if c]:
            for k, nm in kids.get(n, []):
                if nm.lower() == comp.lower():
                    n = k
                    break
            else:
                return None
        return n

    def data_info(self, n, stream=''):
        """Size and how the unnamed (or named) $DATA is stored."""
        r = self.index()[n]
        parts = [a for a in r['attrs'] if a['type'] == 0x80 and a['name'] == stream]
        if not parts:
            return None
        return parts

    def file_bytes(self, n, stream=''):
        parts = self.data_info(n, stream)
        if not parts:
            return b''
        if not parts[0]['nonres']:
            return parts[0]['value']
        parts = sorted(parts, key=lambda a: a['svcn'])
        first = parts[0]
        runs = []
        for a in parts:
            runs.extend(a['runs'])
        if first['flags'] & 0x0001:          # compressed (LZNT1)
            return self._lznt1_file(runs, first['size'], first['cu'])
        if first['flags'] & 0x4000:
            raise ValueError('encrypted file')
        return self._read_runs(runs, first['size'], first['init'])

    def _lznt1_file(self, runs, size, cu):
        unit = self.cluster << cu
        ucl = 1 << cu
        # expand runs to a per-cluster list of LCNs (None = sparse)
        lcns = []
        for lcn, n in runs:
            lcns.extend([None] * n if lcn is None else range(lcn, lcn + n))
        out = bytearray()
        for u in range(0, len(lcns), ucl):
            group = lcns[u:u + ucl]
            real = [x for x in group if x is not None]
            if not real:
                out += bytes(unit)
            elif len(real) == len(group):
                out += b''.join(self.read(x * self.cluster, self.cluster) for x in group)
            else:
                comp = b''.join(self.read(x * self.cluster, self.cluster) for x in real)
                out += lznt1_decompress(comp, unit).ljust(unit, b'\0')[:unit]
            if len(out) >= size:
                break
        return bytes(out[:size])


def lznt1_decompress(buf, limit):
    out = bytearray()
    p = 0
    while p + 2 <= len(buf) and len(out) < limit:
        h = struct.unpack_from('<H', buf, p)[0]
        if h == 0:
            break
        clen = (h & 0x0FFF) + 1
        p += 2
        chunk = buf[p:p + clen]
        p += clen
        if not h & 0x8000:
            out += chunk
            continue
        start = len(out)
        q = 0
        while q < len(chunk):
            flags = chunk[q]
            q += 1
            for bit in range(8):
                if q >= len(chunk):
                    break
                if not flags & (1 << bit):
                    out.append(chunk[q])
                    q += 1
                else:
                    tok = struct.unpack_from('<H', chunk, q)[0]
                    q += 2
                    # the split between length and offset bits depends on how much of this chunk is out
                    t = len(out) - start - 1
                    sh = 12
                    while t >= 0x10:
                        t >>= 1
                        sh -= 1
                    lmask = (1 << sh) - 1
                    length = (tok & lmask) + 3
                    disp = (tok >> sh) + 1
                    for _ in range(length):
                        out.append(out[-disp])
        # each uncompressed chunk is 4096 bytes unless it is the last
        if len(out) - start < 4096 and p < len(buf) and struct.unpack_from('<H', buf, p)[0]:
            out += bytes(4096 - (len(out) - start))
    return bytes(out)


# ---------------------------------------------------------------- dynamic VHD writer

def _chs(total_sectors):
    ts = min(total_sectors, 65535 * 16 * 255)
    if ts >= 65535 * 16 * 63:
        spt, heads = 255, 16
        cth = ts // spt
    else:
        spt = 17
        cth = ts // spt
        heads = max((cth + 1023) // 1024, 4)
        if cth >= heads * 1024 or heads > 16:
            spt, heads = 31, 16
            cth = ts // spt
        if cth >= heads * 1024:
            spt, heads = 63, 16
            cth = ts // spt
    cyl = cth // heads
    return cyl, heads, spt


def _checksum(b):
    return (~sum(b)) & 0xFFFFFFFF


def vhd_footer(size, disk_type, data_offset, uid):
    cyl, heads, spt = _chs(size // SECTOR)
    f = bytearray(512)
    f[0:8] = b'conectix'
    struct.pack_into('>II', f, 8, 2, 0x00010000)
    struct.pack_into('>Q', f, 16, data_offset)
    struct.pack_into('>I', f, 24, 0)               # timestamp
    f[28:32] = b'lmia'
    struct.pack_into('>I', f, 32, 0x00010000)
    f[36:40] = b'Wi2k'
    struct.pack_into('>QQ', f, 40, size, size)
    struct.pack_into('>HBB', f, 56, cyl, heads, spt)
    struct.pack_into('>I', f, 60, disk_type)
    f[68:84] = uid
    struct.pack_into('>I', f, 64, _checksum(f))
    return bytes(f)


def write_vhd(ffu, out, new_guids=True, progress=True):
    size = ffu.disk_size
    vblock = 2 * 1024 * 1024
    nvb = (size + vblock - 1) // vblock
    # which 2 MB VHD blocks hold FFU data
    used = sorted({(b * ffu.block_size) // vblock for b in ffu.map})
    patch = {}
    if new_guids:
        patch = gpt_new_guids(ffu)
    uid = uuid.uuid4().bytes
    footer = vhd_footer(size, 3, 512, uid)
    bat_off = 512 + 1024
    bat_bytes = (nvb * 4 + 511) // 512 * 512
    hdr = bytearray(1024)
    hdr[0:8] = b'cxsparse'
    struct.pack_into('>QQIII', hdr, 8, 0xFFFFFFFFFFFFFFFF, bat_off, 0x00010000, nvb, vblock)
    struct.pack_into('>I', hdr, 36, _checksum(hdr))
    bat = bytearray(b'\xff' * bat_bytes)
    pos = bat_off + bat_bytes
    pos = (pos + 511) // 512 * 512
    bitmap = b'\xff' * 512
    with open(out, 'wb') as o:
        o.write(footer)
        o.write(hdr)
        o.write(bytes(bat))        # placeholder
        o.seek(pos)
        for k, vb in enumerate(used):
            struct.pack_into('>I', bat, vb * 4, pos // 512)
            data = bytearray(ffu.read(vb * vblock, min(vblock, size - vb * vblock)))
            for off, b in patch.items():
                if vb * vblock <= off < (vb + 1) * vblock:
                    data[off - vb * vblock:off - vb * vblock + len(b)] = b
            if len(data) < vblock:
                data += bytes(vblock - len(data))
            o.write(bitmap)
            o.write(data)
            pos += 512 + vblock
            if progress and k % 64 == 0:
                sys.stderr.write('\r%d/%d blocks' % (k + 1, len(used)))
        o.write(footer)
        o.seek(bat_off)
        o.write(bytes(bat))
    if progress:
        sys.stderr.write('\r%d/%d blocks\n' % (len(used), len(used)))
    return len(used)


def gpt_new_guids(ffu):
    """Primary and backup GPT with a new disk GUID and new partition GUIDs (CRCs redone): byte offset -> bytes.

    The image's GPT carries the same GUIDs as a phone flashed from it, and stage-payload.ps1 identifies the
    phone's MainOS by those GUIDs; a mounted copy with the same ones could be mistaken for the phone, or make
    Windows rewrite one of two colliding disks' IDs."""
    out = {}
    hdr = bytearray(ffu.read(SECTOR, SECTOR))
    hsize = struct.unpack_from('<I', hdr, 12)[0]
    alt = struct.unpack_from('<Q', hdr, 32)[0]
    ent_lba, nent, esize = struct.unpack_from('<QII', hdr, 72)
    ents = bytearray(ffu.read(ent_lba * SECTOR, nent * esize))
    disk = uuid.uuid4().bytes_le
    for i in range(nent):
        e = i * esize
        if ents[e:e + 16] != bytes(16):
            ents[e + 16:e + 32] = uuid.uuid4().bytes_le
    ecrc = zlib.crc32(ents) & 0xFFFFFFFF
    for which, lba in (('primary', 1), ('backup', alt)):
        h = bytearray(ffu.read(lba * SECTOR, SECTOR))
        if h[:8] != b'EFI PART':
            continue
        h[56:72] = disk
        struct.pack_into('<I', h, 88, ecrc)
        struct.pack_into('<I', h, 16, 0)
        struct.pack_into('<I', h, 16, zlib.crc32(h[:hsize]) & 0xFFFFFFFF)
        out[lba * SECTOR] = bytes(h)
        elba = struct.unpack_from('<Q', h, 72)[0]
        out[elba * SECTOR] = bytes(ents)
    return out


# ---------------------------------------------------------------- commands

def cmd_info(a):
    ffu = open_image(a.ffu)
    print('platform     ', ffu.platform)
    print('block size   ', ffu.block_size)
    print('disk size    ', ffu.disk_size, '(%.2f GiB)' % (ffu.disk_size / 2**30))
    if isinstance(ffu, FFU):
        print('blocks       ', len(ffu.map), '(%.2f GiB of data)' % (len(ffu.map) * ffu.block_size / 2**30))
        print('data ends at ', ffu.data_end, 'file size', os.path.getsize(a.ffu))
    g, parts = gpt_parts(ffu.read)
    print('disk GUID     {%s}  alt LBA %d  usable %d-%d' % (g['disk_guid'], g['alt'], g['first'], g['last']))
    bk = ffu.read(g['alt'] * SECTOR, 8)
    print('backup GPT   ', 'present' if bk == b'EFI PART' else 'MISSING (%r)' % bk)
    for p in parts:
        mib = (p['last'] - p['first'] + 1) * SECTOR / 2**20
        print('  %2d %-18s {%s} %10d-%-10d %9.1f MiB' % (p['i'], p['name'], p['guid'], p['first'], p['last'], mib))


def _ntfs(a):
    ffu = open_image(a.ffu)
    p = find_part(ffu, a.part)
    return NTFS(ffu.read, p['first'] * SECTOR)


def _size(fs, n):
    parts = fs.data_info(n)
    return parts[0]['size'] if parts else 0


def cmd_ls(a):
    fs = _ntfs(a)
    n = fs.lookup(a.path or '/')
    if n is None:
        raise SystemExit('not found')
    recs = fs.index()
    kids = fs.children().get(n, [])
    for k, nm in sorted(kids, key=lambda x: x[1].lower()):
        r = recs[k]
        print('%s %12d  %s' % ('d' if r['dir'] else '-', 0 if r['dir'] else _size(fs, k), nm))


def cmd_find(a):
    fs = _ntfs(a)
    rx = re.compile(a.regex, re.I)
    for n, r in fs.index().items():
        for p in fs.paths_of(n):
            if rx.search(p):
                print('%s %12d  %s' % ('d' if r['dir'] else '-', 0 if r['dir'] else _size(fs, n), p))


def cmd_tree(a):
    fs = _ntfs(a)
    with open(a.out, 'w', encoding='utf-8') as o:
        rows = []
        for n, r in fs.index().items():
            for p in fs.paths_of(n):
                rows.append((p.lower(), p, r['dir'], 0 if r['dir'] else _size(fs, n)))
        for _, p, d, s in sorted(rows):
            o.write('%s %12d  %s\n' % ('d' if d else '-', s, p))
    print(len(rows), 'paths ->', a.out)


def cmd_get(a):
    fs = _ntfs(a)
    recs = fs.index()
    kids = fs.children()
    count = 0
    total = 0

    root = os.path.abspath(os.path.join(a.o, a.part))
    if os.name == 'nt':
        root = '\\\\?\\' + root          # long paths

    def save(n, path):
        nonlocal count, total
        dest = os.path.join(root, *[c for c in path.split('/') if c])
        if recs[n]['dir']:
            os.makedirs(dest, exist_ok=True)
            for k, nm in kids.get(n, []):
                if n == 5 and nm.startswith('$'):
                    continue                    # NTFS metadata files
                save(k, path.rstrip('/') + '/' + nm)
            return
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            b = fs.file_bytes(n)
        except ValueError as e:
            print('skip %s: %s' % (path, e))
            return
        with open(dest, 'wb') as o:
            o.write(b)
        si = [x for x in recs[n]['attrs'] if x['type'] == 0x10 and not x['nonres']]
        if si:                                  # keep the modification time
            mt = struct.unpack_from('<Q', si[0]['value'], 8)[0] / 1e7 - 11644473600
            if mt > 0:
                os.utime(dest, (mt, mt))
        count += 1
        total += len(b)

    for path in a.paths:
        n = fs.lookup(path)
        if n is None:
            print('not found:', path)
            continue
        save(n, fs.path_of(n) if n != 5 else '/')
    print('%d files, %d bytes -> %s' % (count, total, os.path.join(a.o, a.part)))


def cmd_vhd(a):
    ffu = FFU(a.ffu)
    n = write_vhd(ffu, a.out, new_guids=not a.keep_guids)
    print('%s: %d MiB of data, virtual size %d bytes' % (a.out, n * 2, ffu.disk_size))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('info'); s.add_argument('ffu'); s.set_defaults(fn=cmd_info)
    s = sp.add_parser('vhd'); s.add_argument('ffu'); s.add_argument('out')
    s.add_argument('--keep-guids', action='store_true', help='keep the image GUIDs (same as a flashed phone)')
    s.set_defaults(fn=cmd_vhd)
    s = sp.add_parser('ls'); s.add_argument('ffu'); s.add_argument('part'); s.add_argument('path', nargs='?')
    s.set_defaults(fn=cmd_ls)
    s = sp.add_parser('find'); s.add_argument('ffu'); s.add_argument('part'); s.add_argument('regex')
    s.set_defaults(fn=cmd_find)
    s = sp.add_parser('tree'); s.add_argument('ffu'); s.add_argument('part'); s.add_argument('out')
    s.set_defaults(fn=cmd_tree)
    s = sp.add_parser('get'); s.add_argument('ffu'); s.add_argument('part'); s.add_argument('paths', nargs='+')
    s.add_argument('-o', required=True); s.set_defaults(fn=cmd_get)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
