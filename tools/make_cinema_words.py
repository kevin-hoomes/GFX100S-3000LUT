"""Generate --monitor-43 tables from the verified GFX100S 2.13 RAM image.

Mode 4 geometry: YuYue1208/gfx-cinema-firmware v9.2.1, GFX100S.
Keep the local encoder's reference pages, RAW banks and chunk allocator.
SPDX-License-Identifier: GPL-2.0-only
"""
import argparse
from pathlib import Path
import re
import struct
import sys

from make_movie_words import (GEOM, INDEX, ISP, OUT_BASE, OUT_DIR, OUT_LIST,
                              WIDTH, Words, full, rates, tail)

SRC = Path(__file__).resolve().parents[1] / "payload/src"
sys.path.insert(0, str(SRC.parents[1]))
from packer.dat_unpack import load_ram_from_dat


def recording(ram):
    w = Words(ram)
    # Share the allocator and its bounds with the non-monitor build.
    for a, _, value, note in full(ram):
        if not OUT_LIST <= a < OUT_LIST + 22*48 and a != OUT_DIR:
            w.u32(a, note, value)
    # 15 local frames leave the existing extension at 4ca85000 intact.
    # Frame 15 fits in the same first chunk tail used by local frame 16.
    slot = 0x1ee0000
    assert 11008*2940 <= slot and OUT_BASE + slot*15 <= 0x4ca85000
    assert tail(ram, 0) + slot <= 0x54dc5000 + 0x8147000
    w.u32(OUT_DIR, "output count", 16)
    for i in range(16):
        addr = OUT_BASE + i*slot if i < 15 else tail(ram, 0)
        w.u32(OUT_LIST + 48*i, f"output {i}", 0, addr, addr, 0, addr, 0,
              slot, 11008, 8192, 2940)

    # Keep the stored size row (8,2) as an alias. The live ratio (8,0)
    # needs both the mode-13 validity bit and the mode -> pixel mapping.
    w.u32(WIDTH - 8, "4:3 width", 3840)
    w.u32(WIDTH + 0x300 - 8, "4:3 height", 2880)
    w.put(0x02720218, b"\1", "4K accepts 4:3")
    w.put(0x0175ab70, b"\x08", "4K 4:3 pixel code")

    # Both banks use the same 10-bit window, including the zero X offset.
    geom = (3968, 2956, 16, 16, 3888, 2940, 0, 16, 3920, 2940, 16, 44,
            3887, 2912, 26, 52, 3868, 2896, 4, 3, 3, 3, 771, 0, 256, 256,
            1024, 4608, 16)
    raw = (3887, 2912, 10, 9, 8, 8)
    for g in (4, 5):
        w.put(GEOM + 58*g, struct.pack("<29H", *geom), f"geometry {g}")
        w.u32(0x0275b1ec + 32*g, f"SLVS {g}", 0, 16, 28, 3920, 0, 44, 2908, 4096)
        roi = [(3868, 2896, 0, 0, 0, 0), raw, raw,
               raw if g == 4 else (3920, 2940, 26, 26, 36, 8), raw,
               (4096, 2976, 74, 154, 40, 40) if g == 4 else (3968, 3006, 74, 26, 36, 74),
               (0,)*6, raw, (3911, 2936, 12, 12, 12, 12),
               (4015, 2972, 64, 64, 64, 64), (3868, 2896, 20, 18, 16, 16)]
        for i, fields in enumerate(roi):
            w.u32(0x02736aa8 + (g-4)*0x120 + 16 + 24*i, f"ROI {g}:{i}", *fields)
    for req in (*range(81, 86), *range(91, 107)):
        assert ram[INDEX + req*4] in (35, 36)
        w.put(INDEX + req*4, bytes([40]), f"sensor {req}")
        w.put(ISP + req*12, bytes([6]), f"OB index 16 request {req}")
    for a, old, new, note in (
        (0x022acc78, 0xe3003458, 0xe30035b0, "first strip 1456"),
        (0x022acc7c, 0xe3000444, 0xe30005b0, "second strip 1456"),
        (0x0236df48, 0xe3a00015, 0xe3a00017, "ISP row 23"),
        (0x0236df50, 0xe3a00016, 0xe3a00018, "ISP row 24"),
        (0x0239a100, 0x13500051, 0x13500056, "skip 11760 exception for 81"),
        (0x02553dc4, 0x02553e00, 0x02553e48, "geometry 4 no PDAF"),
        (0x02553dc8, 0x02553e08, 0x02553e48, "geometry 5 no PDAF"),
        (0x02554070, 0xebffff85, 0xe3a00000, "can_use_pdaf = false"),
        (0x023c3e30, 0x1a00000c, 0x1a000006, "CDAF fallback"),
        # can_use_pdaf = 0 makes the stock PDAF gate return 1. Movie AF-S
        # then reports lock, and AF-C stores state 5 and stops. Keep hunting
        # with contrast AF, including the state-6 path used when PDAF is off.
        (0x023e12c4, 0x1affffd8, 0x1affffd6, "AF-S no PDAF keeps hunting"),
        (0x023e3128, 0xe3500000, 0xe3500001, "AF-C no PDAF cmp"),
        (0x023e312c, 0x0a000003, 0x9a000003, "AF-C no PDAF continues"),
        (0x023e7064, 0x1afffe4b, 0xeafffe4b, "AF-C state 6 continues"),
        (0x023dc420, 0xe3500000, 0xe3500001, "AF status no PDAF cmp"),
        (0x023dc424, 0x13a02000, 0x83a02000, "AF status no PDAF keep"),
        (0x023dc428, 0x1affff4f, 0x8affff4f, "AF status no PDAF continue"),
        (0x023ddee4, 0xe3500000, 0xe3500001, "AF flag no PDAF cmp"),
        (0x023ddee8, 0x03a03000, 0x93a03000, "AF flag no PDAF clear"),
        (0x023ddeec, 0x054b3024, 0x954b3024, "AF flag no PDAF store"),
    ):
        w.code(a, old, new, note)
    return w


def tables(ram):
    legacy = (SRC / "pro_gate_words.inc").read_text(encoding="utf8")
    rows = [tuple(int(v, 16) for v in row) for row in re.findall(
        r"\{(0x\w+)u, (0x\w+)u, (0x\w+)u\}", legacy)]
    assert len(rows) == legacy.count("{")
    rows += [(a, old, v) for a, old, v, _ in rates(ram)]
    w = recording(ram)
    # Each address belongs to exactly one run. An override can legitimately
    # equal stock (e.g. 4096), so include it even when Words.out omits it.
    pair = []
    shared = set()
    for a, old, small in rows:
        assert a not in shared and struct.unpack_from("<I", ram, a)[0] == old
        shared.add(a)
        if 0x02725320 <= a < 0x02725500 or 0x027445b8 <= a < 0x02744608:
            large = small
        else:
            large = int.from_bytes(bytes(w.image.get(a+i, ram[a+i]) for i in range(4)), "little")
            # Both output sizes capture and monitor the same Mode 4 image.
            small = large
        if small == old and large == old:
            continue
        assert large or not small, hex(a)
        pair.append((a, old, small, large, w.note.get(a, "RAW")))

    # Only the larger output needs the expanded output pool and shortened
    # compressed-data chunks. Both sizes have the same expanded RAW capacity.
    allocation = {a for a, _, _, _ in full(ram)} - {WIDTH + 0x300, 0x0232c734, 0x0232c738}
    allocation.update(range(OUT_LIST, OUT_LIST + 22*48, 4))
    allocation.add(OUT_DIR)
    only_full = []
    for a, old, large, note in w.out():
        if a in shared:
            continue
        if a in allocation or a == WIDTH + 0x300:
            only_full.append((a, old, large, note))
        elif a == WIDTH - 8:
            pair.append((a, old, 2880, large, note))
        elif a == WIDTH + 0x300 - 8:
            pair.append((a, old, 2160, large, note))
        else:
            pair.append((a, old, large, large, note))
    return {"pair": pair, "full": only_full}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dat", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    _, data, _ = load_ram_from_dat(args.dat)
    for name, rows in tables(data).items():
        path = SRC / f"pro_cinema_{name}.inc"
        text = ("/* SPDX-License-Identifier: GPL-2.0-only\n"
                " * Generated by tools/make_cinema_words.py: address, stock, [small,] Mode 4. */\n")
        for *fields, note in rows:
            text += "    {" + ", ".join(f"0x{x:08x}u" for x in fields) + "}, /* " + note + " */\n"
        if args.check:
            assert path.read_text(encoding="utf8") == text, path
        else:
            path.write_text(text, encoding="utf8")
        print(path.name, len(rows))
