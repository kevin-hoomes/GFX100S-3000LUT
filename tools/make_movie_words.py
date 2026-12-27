#!/usr/bin/env python3
"""Write the movie table words from 2.13. make_movie_words.py RAM_OR_DAT OUT_DIR

rates: 4:3 at 23.98, 24 and 25p. Requests 94, 93 and 92 get what request 91 got live.
hfr75: 1920 x 1080 at 75p. Request 111 reads the fast 3 x 6 sensor mode (slot 15) through the window
       stock FHD uses, 3882 x 1092 from line 1181. Same picture size, so nothing after the sensor changes.
size:  the one 4:3 word that 2880 x 2160 needs and 3840 x 2880 does not: the encoder width, 3840 to 2880.
full:  3840 x 2880. Keep 16 local pictures and the encoder reference extension.
       Split the ends of the eight one-second buffers into four output and four RAW slots.
raw:   low address words that differ between stock, small 4:3 and full 4:3.
"""
import hashlib
from pathlib import Path
import struct
import sys

RAM_SHA = "b685e74c7771103ca8365206935a4975b501ef1a506de01e575ecdcc82872d48"
INDEX, TIMING, SLOTS, ISP, GEOM = 0x0283ee98, 0x0283d778, 0x028dfc4c, 0x0274bbb4, 0x0275b60c
OUT_DIR, OUT_LIST, OUT_BASE, WIDTH = 0x027354b0, 0x02726160, 0x2e6c5000, 0x0175a638
RAW_LIST, RAW_ROWS, CHUNK_ROWS = 0x027445b8, 0x02725320, 0x02724ae0
RAW_BYTES, CHUNK_BYTES, KEEP = 0x1f72000, 0x8147000, 0x61c0000
FREE_ROW, S15 = 0x33, 15                 # No request uses timing row 0x33. It already names slot 15


def movi(r, v):
    assert v < 256
    return 0xe3a00000 | r << 12 | v


class Words:
    def __init__(self, ram):
        self.ram, self.image, self.note = ram, {}, {}

    def put(self, a, data, note):
        for i, x in enumerate(data):
            self.image[a+i] = x
            self.note[(a+i) & ~3] = note

    def u32(self, a, note, *v):
        self.put(a, struct.pack("<%dI" % len(v), *v), note)

    def code(self, a, old, new, note):
        assert struct.unpack_from("<I", self.ram, a)[0] == old, hex(a)
        self.u32(a, note, new)

    def out(self, last=()):
        rows = []
        for a in sorted({k & ~3 for k in self.image}):
            old = self.ram[a:a+4]
            new = bytes(self.image.get(a+i, old[i]) for i in range(4))
            if old != new:
                rows.append((a, *struct.unpack("<2I", old+new), self.note[a]))
        return sorted(rows, key=lambda w: (w[0] in last, w[0]))


def rates(ram):
    w = Words(ram)
    for r in (92, 93, 94):
        assert ram[ISP+12*r:][:12] == ram[ISP+12*91:][:12] and ram[INDEX+4*r:][:4] == ram[INDEX+4*91:][:4]
        w.put(ISP+12*r, bytes((0x14, 0x0f)), "ISP record %d" % r)
        w.u32(INDEX+4*r, "sensor mode, request %d" % r, 0x84020028)
    return w.out([INDEX+4*r for r in (92, 93, 94)])


def hfr75(ram):
    w = Words(ram)
    rows, stock = 1092, struct.unpack_from("<29H", ram, GEOM+58*7)
    g = list(struct.unpack_from("<29H", ram, GEOM+58*10))
    cut = g[17]-rows
    for i in (1, 5, 9, 13, 17):
        g[i] -= cut
    assert g[14] == stock[14] and g[16:18] == list(stock[16:18])        # Same picture
    assert g[15]-g[3] == stock[15]-stock[3] and g[5] == stock[5]        # Same place in the frame
    w.put(GEOM+58*7, struct.pack("<29H", *g), "sensor geometry 7")
    assert ram[ISP+12*111:][:2] == bytes((7, 0x12)) and ram[ISP+12*208] == 10
    w.put(ISP+12*111, bytes((10,)), "ISP record 111")
    # 72 MHz / 798 clocks / 1202 lines = 75.06, 0.08% fast. Stock rounds down to even lines the same way, and its
    # 59.94 is 0.07% fast. Slot 15 full field needs 46 lines more than it reads, this has 110.
    w.u32(TIMING+28*FREE_ROW, "timing row 0x33", 1202, 1202, 798, 800, 1202, 75062, 76)
    s12, s15 = ([struct.unpack_from("<2I", ram, SLOTS+2040*s+8*i) for i in range(4, 9)] for s in (12, S15))
    assert [x[0] for x in s12] == [x[0] for x in s15] == [5, 6, 7, 8, 9]
    assert s12[1][1] | s12[2][1] << 8 == 1181 and s12[3][1] | s12[4][1] << 8 == rows
    for i, (_, v) in zip(range(4, 9), s12):
        w.u32(SLOTS+2040*S15+8*i+4, "slot 15 window <- slot 12", v)
    # Rate 59.94 answers 75/1 to the sensor, exposure and AF. The recorder counts 75 frames a second.
    w.code(0x02505ba4, 0xe51b301c, movi(3, 1), "rate denominator (code)")
    w.code(0x02505bac, 0xe51b3018, movi(3, 75), "rate numerator (code)")
    w.code(0x0233cf44, 0xe3a0003c, movi(0, 75), "recorder frames per second (code)")
    w.u32(INDEX+4*111, "sensor mode, request 111", 0x84020000 | FREE_ROW)
    return w.out([INDEX+4*111])


def size(ram):
    w = Words(ram)
    w.u32(WIDTH, "UHD width", 2880)
    return w.out()


def tail(ram, i):
    bank = i // 4
    base = (0x54dc5000, 0x9aa80000)[bank] + (i % 4)*CHUNK_BYTES
    assert struct.unpack_from("<12I", ram, CHUNK_ROWS+48*i) == (
        bank, base, base, 0, base, 0, CHUNK_BYTES, 0, 0, 0, 0, 0)
    # Keep 720 Mb/s plus 1/8 overshoot and the entire stock header.
    assert KEEP >= 90000000*9//8 + 0x93240
    start = (base + KEEP + 8191) & ~8191
    assert start + RAW_BYTES <= base + CHUNK_BYTES
    return start


def raw(ram):
    # The smaller mode keeps its existing six-address rotation. Both copies
    # of each address must switch together, including the three row fields.
    rows = []
    for i in range(6, 10):
        small = (0xbaf9c000, 0x01000000)[i % 2] + ((i-6)//2)*RAW_BYTES
        large = tail(ram, i-2)
        row = RAW_ROWS + 48*i
        old = struct.unpack_from("<Q", ram, RAW_LIST+8*i)[0]
        assert old >> 32 == i % 2
        for a in (RAW_LIST+8*i, row+4, row+8, row+16):
            assert struct.unpack_from("<I", ram, a)[0] == old & 0xffffffff
            rows.append((a, old & 0xffffffff, small, large, "RAW %d" % i))
    return rows


def full(ram):
    w = Words(ram)
    assert struct.unpack_from("<2I", ram, OUT_DIR) == (22, OUT_LIST)
    slot, new = 0x16ad000, 0x16ad000*2880//2160
    assert new*16+0xf1e000 == slot*22 and not new & 4095
    assert 20*new <= 0x78000000 - 0x50000000  # encoder virtual mapping before references
    assert struct.unpack_from("<2I", ram, 0x02735480) == (8, CHUNK_ROWS)
    assert struct.unpack_from("<2I", ram, 0x02735498) == (10, RAW_ROWS)
    w.u32(OUT_DIR, "output pool, pictures", 20)
    for i in range(8):
        w.u32(CHUNK_ROWS+48*i+24, "one-second buffer %d" % i, KEEP)
    # The recorder requests a hardcoded cluster size. If it exceeds one row,
    # 0x022941CC combines two noncontiguous rows, whose tails hold pictures.
    assert KEEP & 0xffff == 0 and KEEP >> 16 < 0x10000
    hi = KEEP >> 16
    w.code(0x0232d878, 0xe3a03a07, 0xe3a03000, "one-second allocation request, low (code)")
    w.code(0x0232d87c, 0xe3403814, 0xe3403000 | (hi & 0xf000) << 4 | (hi & 0xfff),
           "one-second allocation request, high (code)")
    # RAW 6..9 now live in bank 1, below 4 GiB. Odd entries used to be in bank 2.
    for i in (7, 9):
        row = RAW_ROWS + 48*i
        w.u32(row, "RAW bank", 1)
        for a in (RAW_LIST+8*i+4, row+12, row+20):
            w.u32(a, "RAW high word", 0)
    # Publish the actual capacity minus the offset computed by 0x022964c4.
    assert RAW_BYTES == 0x1f40000 + 0x32000
    w.code(0x0232c734, 0xe263374b, 0xe263377d, "rsb r3,r3,#0x1f40000")
    w.code(0x0232c738, 0xe2833a1e, 0xe2833a32, "add r3,r3,#0x32000")
    for i in range(22):
        lo = OUT_BASE+slot*i
        assert struct.unpack_from("<12I", ram, OUT_LIST+48*i) == (0, lo, lo, 0, lo, 0, slot, 11008, 8192, 2160, 0, 0), i
    for i in range(20):
        lo = OUT_BASE+new*i if i < 16 else tail(ram, i-16)
        w.u32(OUT_LIST+48*i, "output pool, picture %d" % i, 0, lo, lo, 0, lo, 0, new, 11008, 8192, 2880)
    w.u32(WIDTH+0x300, "UHD height", 2880)
    return w.out()


SETS = {"size": size, "full": full, "raw": raw, "rates": rates, "hfr75": hfr75}


def main():
    source = Path(sys.argv[1])
    if source.suffix.lower() == ".dat":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from packer.dat_unpack import load_ram_from_dat
        _, ram, _ = load_ram_from_dat(source)
    else:
        ram = source.read_bytes()
        if hashlib.sha256(ram).hexdigest() != RAM_SHA:
            raise ValueError("Not the 2.13 image")
    for name, make in SETS.items():
        rows = make(ram)
        fields = "small 4:3, full 4:3" if name == "raw" else "new value"
        text = "/* SPDX-License-Identifier: GPL-2.0-only\n * Generated by tools/make_movie_words.py. Address, 2.13 value, " + fields + ". */\n"
        for *values, note in rows:
            text += "    {" + ", ".join("0x%08xu" % v for v in values) + "}, /* %s */\n" % note
        (Path(sys.argv[2])/("pro_movie_words_%s.inc" % name)).write_text(text)
        print(name, len(rows))


if __name__ == "__main__":
    main()
