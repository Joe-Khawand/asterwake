"""Telltale's .ttarch2 archives (Batman, The Walking Dead, Minecraft: Story Mode, The Wolf Among Us Remastered, Sam & Max on the Switch): the effect packs' shader records.
Used by shader_split.py. The layout and the record rule are nxnative's (ttarch2_shaders, seedds/nxnative, MIT: LICENSE-MIT); this one streams the pack instead of holding it.

· 'ZCTT', u32 0x10000, u32 chunk count n, n + 1 u64 chunk offsets from the block's start (the first is the header's length): each chunk a raw deflate stream of 64 KB or less.
  The whole archive is one block, or 'NCTT' holds the entries one after the other, each its own block or stored
· the archive's directory names an effect pack '*.t3fxpack'. Archives without one (textures, meshes, sound: gigabytes) are not read further
· a pack's shaders are bare records at any byte: [code area][u32 = the control section's length][control section], length +0x20, the code area's +0x704"""
import struct
import zlib

BLOCK, STORED = b'ZCTT', b'NCTT'
PACK = b'.t3fxpack'
CTL = bytes.fromhex('34127698')
CHUNK_MAX = 1 << 20     # far above the 64 KB a chunk holds: a damaged one cannot fill the memory
DIRECTORY = 1 << 20     # bytes of an archive searched for an effect pack's name
STEP = 4 << 20          # bytes decoded between two searches
KEEP = 16 << 20         # the largest code area a record may have before its control section


def offsets(d, at=0):
    """The chunk offsets of the block at `at`, None when it is none; ValueError when it is cut short"""
    if d[at:at + 8] != BLOCK + b'\0\0\1\0' or at + 12 > len(d): return None
    n = struct.unpack_from('<I', d, at + 8)[0]
    if not 0 < n < 1 << 20: return None
    if at + 12 + 8 * (n + 1) > len(d): raise ValueError('a Telltale block ends before its chunk table does')
    offs = struct.unpack_from(f'<{n + 1}Q', d, at + 12)
    if offs[0] != 12 + 8 * (n + 1) or any(a >= b for a, b in zip(offs, offs[1:])): return None
    if at + offs[-1] > len(d): raise ValueError('a Telltale block ends before its last chunk does')
    return offs


def chunks(d, at, offs):
    for a, b in zip(offs, offs[1:]):
        if b - a > CHUNK_MAX: raise ValueError('a Telltale chunk is longer than one can be')
        z = zlib.decompressobj(-15)
        out = z.decompress(d[at + a:at + b], CHUNK_MAX)
        if not z.eof: raise ValueError('a Telltale chunk does not decode to its end')
        yield out


def pieces(d, a, b):
    for i in range(a, b, STEP): yield d[i:min(i + STEP, b)]


def stored(d, blocks):
    """[(offset, its parts)] of what lies between an archive's packed blocks: entries kept as they are"""
    ends = [0] + [at + offs[-1] for at, offs in blocks]
    return [(a, pieces(d, a, b)) for a, b in zip(ends, [at for at, _ in blocks] + [len(d)]) if a < b]


def head(d, at, offs):
    out = b''
    for part in chunks(d, at, offs):
        out += part
        if len(out) >= DIRECTORY: break
    return out


def records(parts):
    """(offset, control section, code area) of each record in the bytes that parts give one after the other"""
    buf, base, at, new = bytearray(), 0, 0, 0   # base: the offset of buf[0]; at: where the search goes on

    def search():   # every record that lies whole in buf
        nonlocal at
        while (c := buf.find(CTL, at)) >= 0 and c + 0x708 <= len(buf):
            own, n = struct.unpack_from('<I', buf, c + 0x20)[0], struct.unpack_from('<I', buf, c + 0x704)[0]
            if 0x708 <= own < 0x10000 and 0 < n <= c - 4 and struct.unpack_from('<I', buf, c - 4)[0] == own:
                if c + own > len(buf): return   # its end comes with a later part
                yield base + c, bytes(buf[c:c + own]), bytes(buf[c - 4 - n:c - 4])
            at = c + 1
        if c < 0: at = max(at, len(buf) - len(CTL) + 1)

    for part in parts:
        buf += part; new += len(part)
        if new < STEP: continue
        new = 0
        yield from search()
        if (cut := at - KEEP) > 0: del buf[:cut]; base += cut; at -= cut
    yield from search()


def packs(d):
    """(offset, chunk offsets) of the blocks of an archive that names an effect pack; [] for another one"""
    if d[:4] == BLOCK:
        offs = offsets(d)
        return [(0, offs)] if offs and PACK in head(d, 0, offs) else []
    if d[:4] != STORED: return []
    named, at, out = PACK in d[:DIRECTORY], 0, []
    while (at := d.find(BLOCK + b'\0\0\1\0', at, len(d) if named or out else DIRECTORY)) >= 0:
        offs = offsets(d, at)
        if offs and not named and not out:   # the directory itself may be the first block
            if PACK not in head(d, at, offs): return []
        if offs: out.append((at, offs)); at += offs[-1]
        else: at += 4
    return out
