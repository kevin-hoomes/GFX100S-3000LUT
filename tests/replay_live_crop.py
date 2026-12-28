"""Replay LiveCrop from the actual card pair on both ARM slots with Unicorn.

python tests/replay_live_crop.py STOCK_RAM.bin BUILD_DIR
SPDX-License-Identifier: GPL-2.0-only
"""
import argparse
import json
from pathlib import Path
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0 as R0, UC_ARM_REG_R4 as R4, UC_ARM_REG_R5 as R5,
                               UC_ARM_REG_R11 as FP, UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC,
                               UC_ARM_REG_SP as SP, UC_CPU_ARM_CORTEX_A7)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify
from packer.live_crop import CALLS

UI, CMOS, LV = 0x01C97EB8, 0x033CF4E8, 0x032BD278
DESC, SHOT, FRAME, RESULT = 0x05001000, 0x05002000, 0x05010000, 0x05020000
STOP, STACK = 0x05000000, 0x050FF000
FULL = (11648, 8736)
CROPS = ((8960, 6720), (7296, 5472), (5824, 4368), (3872, 2904), (2912, 2184), (1440, 1080))


def replay(ram, boot, images, level, slot):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
    cpu.mem_map(0, 0x05100000)
    cpu.mem_write(0, ram)

    def put(addr, *values):
        cpu.mem_write(addr, struct.pack(f"<{len(values)}I", *values))

    def get(addr, count=1):
        return struct.unpack(f"<{count}I", cpu.mem_read(addr, count * 4))

    def byte(addr):
        return cpu.mem_read(addr, 1)[0]

    hdr = struct.unpack_from("<24I", boot)
    cpu.mem_write(level, b"\xff")
    for i in range(hdr[18]):
        addr, size = struct.unpack_from("<2I", boot, hdr[19] + i * 8)
        cpu.mem_write(addr, bytes(size))
    cpu.mem_write((verify.SLOT_A_BASE, verify.SLOT_B_BASE)[slot], images[slot])
    cpu.mem_write(verify.ROOM_BASES[slot], images[2 + slot])
    for i in range(hdr[5]):
        addr, size, off = struct.unpack_from("<3I", boot, hdr[17] + i * 12)
        if 0x860000 <= addr < 0x8A0000:
            cpu.mem_write(addr, boot[off:off + size])
    assert byte(level) == 0
    put(0x898FF8, 0x899000 + slot * 1024)
    for i in range(hdr[4]):
        addr, old, new = struct.unpack_from("<3I", boot, hdr[16] + i * 12)
        assert get(addr) == (old,), hex(addr)
        put(addr, new)

    def run(addr, *args, stop=STOP, saved=0):
        cpu.reg_write(SP, STACK)
        cpu.reg_write(LR, STOP)
        for i, value in enumerate(args[:4]):
            cpu.reg_write(R0 + i, value)
        put(STACK, *args[4:])
        cpu.emu_start(addr, stop, count=200000)
        assert (cpu.reg_read(PC), cpu.reg_read(SP)) == (stop, STACK - saved), (
            hex(addr), hex(cpu.reg_read(PC)), hex(cpu.reg_read(LR)))
        return cpu.reg_read(R0)

    def site(addr, *args):
        return run(addr, *args, stop=addr + 4)

    seen = []

    def mock(uc, pc, size, data):
        seen.append(pc)
        if pc in (0x02377C1C, 0x0239A608, 0x02386EDC):
            seen.append(get(uc.reg_read(R0 + (pc == 0x02386EDC)), 10))
        if pc == 0x02518E18:
            uc.reg_write(R0, 42)
        uc.reg_write(PC, uc.reg_read(LR))

    for dest in (0x02123E70, 0x012822C0, 0x02377C1C, 0x0239A608, 0x02386EDC, 0x0129D568, 0x02518E18):
        cpu.hook_add(UC_HOOK_CODE, mock, begin=dest, end=dest)

    def photo(size=1):
        cpu.reg_write(R4, SHOT)
        run(0x022E9348, size, 0, stop=0x022E9350)
        return byte(SHOT + 0xD46)

    def press(expected):
        seen.clear()
        assert run(0x020DEBC8, 0) == 0
        assert byte(level) == expected and 0x02123E70 in seen, seen

    def preview(pos):
        for name, (_, sites) in CALLS.items():
            if name not in ("pro_crop_view", "pro_crop_rect", "pro_crop_fov"):
                continue
            for addr in sites:
                desc = [0] * 44
                if name == "pro_crop_view":
                    args = DESC, 1
                elif name == "pro_crop_rect":
                    desc[1], desc[3] = 7, 8
                    args = DESC, RESULT
                else:
                    desc[0], desc[2] = 7, 8
                    args = 123, DESC, RESULT
                put(DESC, *desc)
                seen.clear()
                site(addr, *args)
                assert get(DESC, len(desc)) == tuple(desc)
                assert len(seen) == 2 and seen[0] == CALLS[name][0]
                if pos:
                    if name == "pro_crop_view":
                        desc[0] = desc[5] = pos
                        desc[2] = desc[7] = 32
                    else:
                        i = int(name == "pro_crop_rect")
                        desc[i], desc[i + 2] = 56 + 32 * pos, 1
                assert seen[1][:5] == tuple(desc[:5]), (hex(addr), seen, desc[:5])
        assert site(0x0252A44C, 1) == (0 if pos else 42)

    def resize(size, source=FULL):
        cpu.reg_write(R5, SHOT)
        cpu.reg_write(FP, FRAME)
        put(FRAME - 0x34, 64, 32, *source)
        run(0x0229FAA4, stop=0x0229F8F0)
        assert get(FRAME - 0x34, 4) == (64 + source[0] - size[0], 32 + source[1] - size[1], *size)

    cpu.mem_write(UI, b"\x21")
    cpu.mem_write(CMOS, b"\x84")
    cpu.mem_write(0x01CC0028, b"\x01")
    run(0x0215DEBC, 0x804, 5)
    assert photo() == 0
    preview(0)
    for index, (size, pos) in enumerate(zip(CROPS, (84, 136, 182, 243, 273, 319))):
        press(index + 1)
        resize(FULL if not index else CROPS[index - 1])  # previous shot is still queued
        preview(pos)
        for addr in CALLS["pro_crop_row"][1]:
            assert [site(addr, row) for row in (0, 3, 4, 200)] == [147, 147, 188, 200]
        assert photo(2) == 1 and photo(3) == 2
        key = photo()
        assert key == 14 + index
        # Enter through the cinema trampolines, not directly through the table.
        assert (run(0x012DAED4, key, 0), run(0x012DB044, key, 0)) == size
        assert (run(0x012DAED4, 22, 0), run(0x012DB044, 22, 0)) == (4000, 3000)
        for addr in (0x022EFD70, 0x02301184, 0x022F2B58):
            for quality in range(3):
                assert site(addr, key, quality, 0) == site(addr, 0, quality, 0) > 0
        cpu.reg_write(R4, SHOT)
        site(0x022CE7F8)
        assert cpu.reg_read(R0 + 3) == 0
        resize(size)
        resize((4000, 3000), (4000, 3000))
    press(0)
    resize(CROPS[-1])
    assert photo() == 0 and site(0x02460F84, 4) == 4
    press(1)
    for addr, value in ((UI, 44), (UI + 0x70, 2), (UI + 0x58D, 1)):
        old = cpu.mem_read(addr, 1)
        cpu.mem_write(addr, bytes([value]))
        assert photo() == 0 and site(0x02460F84, 4) == 4
        preview(0)
        run(0x020DEBC8, 0, stop=0x020DEBCC, saved=16)  # native push {r4,r5,fp,lr}
        cpu.mem_write(addr, bytes(old))
    for addr, value in ((LV + 0x154, 0x35), (LV + 0x155, 1), (LV + 0x15F, 3), (LV + 0xC4, 1)):
        cpu.mem_write(addr, bytes([value]))
        assert photo() == 0 and site(0x0252A44C, 1) == 42
        cpu.mem_write(addr, b"\0")
    for mode in (0x81, 0x87, 91, 0xA3, 0xC8):
        cpu.mem_write(CMOS, bytes([mode]))
        preview(84 if mode in (0xA3, 0xC8) else 0)
    run(0x0215DEBC, 0x804, 0)
    assert byte(level) == 0

    # Simulate initialized JPEG calibration only. Run both real stock
    # callers including their guards, budget arithmetic and cache reads.
    cpu.mem_write(0x03ADF13D, b"\1")
    for bank, selector in ((0x03ADFD7C, 1), (0x03AE0AC0, 2), (0x03AE0AC0, 3)):
        for q in range(3):
            ratio = 8 + q
            pair = 0x03ADF154 + 2 * (8 + q)
            cpu.mem_write(pair, bytes([ratio, 0]))
            put(bank + 20 * (8 + q), 512 + q)
            for dims in (FULL, *CROPS, *reversed(CROPS), FULL):
                cell = 8 + q if dims == FULL else 11 + 12 * CROPS.index(dims) + 4 * q
                run(0x042F5058, selector, *dims, 1, q, 0, RESULT)
                assert get(RESULT) == (pair,)
                assert run(0x042F4DE8, selector, *dims, 1, q, 0, RESULT, RESULT + 4, RESULT + 8) == 0
                primary = bank + 20 * cell
                assert get(RESULT, 3) == (primary, 0x03ADF2FC + 12 * cell, 0x042F648C)
                assert get(primary) == (512 + q,)
                assert get(primary + 16) == (dims[0] * dims[1] * ratio // 80,)
    assert run(0x042F49F4, *FULL, 1) == 2
    assert run(0x042F49F4, *CROPS[0], 1) == 0  # unknown callers stay stock
    print(f"Slot {'AB'[slot]}: Fn1, preview/AF, mode guards, latched RSZ, JPEG sizing and both banks passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ram", type=Path)
    p.add_argument("build", type=Path)
    args = p.parse_args()
    ram = args.ram.read_bytes()
    boot = (args.build / "ffboot.bin").read_bytes()[verify.HYB2_OFFSET:]
    images = verify.hyb2_images(boot)
    level = int(json.loads((args.build / "manifest.json").read_text())["crop_level"], 16)
    for slot in range(2):
        replay(ram, boot, images, level, slot)
