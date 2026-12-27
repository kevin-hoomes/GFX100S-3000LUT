"""Replay the optional recording diagnostics in both packed slots.

SPDX-License-Identifier: GPL-2.0-only
"""
import argparse
import json
from pathlib import Path
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP,
                               UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_CPU_ARM_CORTEX_A7)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features
import verify

STACK, STOP = 0x05100000, 0x05000000
REC, FILE, CHUNK, LIST = 0x04800000, 0x04900000, 0x04a00000, 0x04b00000
NAMES = ('active first last frames peak queue drops writes pending write_start write_max '
         'write_error remaining stage').split()


def replay(ram, build, slot):
    manifest = json.loads((build / 'manifest.json').read_text())
    ab = json.loads((build / 'ab_manifest.json').read_text())
    payload = (build / 'ffboot.bin').read_bytes()[verify.HYB2_OFFSET:]
    images = verify.hyb2_images(payload)
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
    cpu.mem_map(0, STACK)
    cpu.mem_write(0, ram)
    cpu.mem_write((verify.SLOT_A_BASE, verify.SLOT_B_BASE)[slot], images[slot])
    cpu.mem_write(verify.ROOM_BASES[slot], images[2+slot])
    hdr = struct.unpack_from('<24I', payload)
    for i in range(hdr[5]):
        addr, size, offset = struct.unpack_from('<3I', payload, hdr[17]+12*i)
        if 0x898000 <= addr < 0x89a000:
            cpu.mem_write(addr, payload[offset:offset+size])
    cpu.mem_write(0x898ff8, struct.pack('<I', 0x899000+slot*1024))
    dispatch = [int(x, 16) for x in ab[('slot_a', 'slot_b')[slot]]['dispatch']]
    extra = list(dict.fromkeys((features.MONITOR_43_HOOK.target, features.MONITOR_SWITCH_HOOK.target,
                                "pro_monitor_submit", "pro_cinema_call",
                                *(h.target for h in features.MONITOR_MODE4_HOOKS
                                  if manifest.get("monitor_revision", 0) >= 7),
                                'pro_recdiag_check',
                                *(h.target for h in features.RECDIAG_HOOKS))))
    entries = dict(zip(features.AAPCS_SYM_ORDER, dispatch))
    entries.update(zip(extra, dispatch[len(features.AAPCS_SYM_ORDER):]))
    words = {int(w['address'], 16): w for w in manifest['words']}
    for h in features.RECDIAG_HOOKS:
        w = words[h.addr]
        assert int(w['old'], 16) == h.exp_orig
        cpu.mem_write(h.addr, struct.pack('<I', int(w['new'], 16)))
    for a in (0x0234409c, 0x02344178):
        cpu.mem_write(a, struct.pack('<I', int(words[a]['new'], 16)))

    diag = int(manifest['record_probe']['address'][slot], 16)
    def put(a, v): cpu.mem_write(a, struct.pack('<I', v & 0xffffffff))
    def put64(a, v): cpu.mem_write(a, struct.pack('<Q', v))
    def state(): return dict(zip(NAMES, struct.unpack('<14I', cpu.mem_read(diag, 56))))

    result = [0]
    calls, boxes = [], []
    regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)

    def stub(uc, pc, size, data):
        if pc == 0x0233ad4c:
            assert state()['pending'] == state()['active']
        calls.append((pc, tuple(uc.reg_read(r) for r in regs[:3])))
        uc.reg_write(UC_ARM_REG_R0, result[0])
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def clear(uc, pc, size, data):
        boxes.append(tuple(uc.reg_read(r) for r in regs))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def color(uc, pc, size, data):
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for a in (0x02330d48, 0x02333650, 0x0233318c, 0x02332fe4, 0x0233b7d4,
              0x0233baf0, 0x0233ad4c, 0x02126bb0, 0x012b8f14, 0x012b8f60, 0x02311548):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
    cpu.hook_add(UC_HOOK_CODE, clear, begin=0x0136ba34, end=0x0136ba34)
    cpu.hook_add(UC_HOOK_CODE, color, begin=0x0136ab1c, end=0x0136ab1c)

    def call(name, *args):
        pc = name if isinstance(name, int) else entries[name]
        for r, v in zip(regs, (*args, 0, 0, 0, 0)):
            cpu.reg_write(r, v)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        end = pc+4 if isinstance(name, int) else STOP
        cpu.emu_start(pc, end, count=200000)
        assert cpu.reg_read(UC_ARM_REG_PC) == end, (name, hex(cpu.reg_read(UC_ARM_REG_PC)))
        assert cpu.reg_read(UC_ARM_REG_SP) == STACK
        return cpu.reg_read(UC_ARM_REG_R0)

    def reset(full=True):
        b = 0x02d64ec0
        cpu.mem_write(b, b'\x2c')
        cpu.mem_write(b+0x6c, bytes([8, 0, 1, 1, 2]))
        cpu.mem_write(0x89e101, bytes([0x20 if full else 0]))
        call('pro_recdiag_reset')
        assert state()['active'] == int(full)
        assert not any(list(state().values())[1:])

    # Reset is not exported through the call table; take it from the ELF.
    from packer.build_payload import read_elf_syms
    elf = build / '_build' / f'gfx100s_pro_slot_{"ab"[slot]}.elf'
    syms = read_elf_syms(elf)
    for n in ('pro_recdiag_reset', 'pro_movie_chunk_bound'):
        entries[n] = syms[n]

    put(REC+0x7670, 0x02f3bdf0)
    put(REC+0x7674, FILE); put(REC+0x7678, CHUNK)
    put(CHUNK+0x90, 0x10000000); put(CHUNK+0xa0, 0x61c0000)
    put(0x02f3bdec, 0x02f3bdf0)
    put(0x02fcf948, 3)

    def space(fill=1000, length=1000, limit=47*1024**3):
        put(CHUNK+0xe8, fill); put(REC+0xc8dc, length)
        put64(FILE+0x123b8, limit); put64(FILE+0x12440, 0)

    reset()
    space()
    assert call(0x0234409c, REC) == 1
    assert state()['first'] == 0 and state()['remaining'] == 47*1024//100
    put(LIST, 0x11000000); put(LIST+4, 0x10000000+0x93240)
    assert call('pro_movie_chunk_bound', REC, LIST, 50*1024**2, LIST+64) == 50*1024**2
    assert state()['frames'] == 1 and state()['peak'] == 0x93240+50*1024**2
    space(limit=100)
    assert call(0x02344178, REC) == 0 and state()['first'] == 3
    result[0] = 2
    assert call(0x02339e50, REC) == 2
    assert state()['first'] == 3 and state()['last'] == 7 and state()['write_error'] == 2

    reset()
    space(fill=0x61c0000)
    assert call(0x0234409c, REC) == 0 and state()['first'] == 2

    reset()
    cpu.mem_write(0x02f3bdf0+0xf7c, b'\0')
    put(LIST, 0x11000000); put(LIST+4, 0x10000000+0x61c0000-10)
    assert call('pro_movie_chunk_bound', REC, LIST, 11, LIST+64) == 0
    assert state()['first'] == 1 and cpu.mem_read(0x02f3bdf0+0xf7c, 1) == b'\1'

    expected = {
        'pro_recdiag_encoder': (0x02330d48, 1, 0, 5),
        'pro_recdiag_queue': (0x0232ff00, None, None, 4),
        'pro_recdiag_time': (0x02333650, 0, 1, 6),
        'pro_recdiag_file_end': (0x0233318c, 0, 1, 9),
        'pro_recdiag_drop': (0x02332fe4, 0, 1, 8),
        'pro_recdiag_second': (0x0233b7d4, 0, 4, 7),
        'pro_recdiag_final': (0x0233baf0, 0, 2, 7),
        'pro_recdiag_media': (0x0233ad4c, 0, 2, 7),
    }
    for h in features.RECDIAG_HOOKS:
        target, good, bad, reason = expected[h.target]
        reset()
        if good is not None:
            result[0] = good
            calls.clear()
            assert call(h.addr, REC, 0x12345678, 4096) == good
            assert state()['first'] == 0 and len(calls) == 1 and calls[0][0] == target
            if h.target == 'pro_recdiag_media':
                assert calls[0][1] == (REC, 0x12345678, 4096)
                assert state()['writes'] == 1 and state()['pending'] == 0
            result[0] = bad
        returned = call(h.addr, REC, 0x12345678, 4096)
        if target != 0x0232ff00:
            assert returned == bad
        assert state()['first'] == reason, (h.name, state())

    reset()
    result[0] = 0
    call('pro_movie_slow_card', 37)
    assert state()['first'] == 11

    def screen(w, h):
        boxes.clear()
        for r, v in zip(regs, (0, 0, w, h)):
            cpu.reg_write(r, v)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.emu_start(0x01281408, 0x0128140c, count=200000)
        assert cpu.reg_read(UC_ARM_REG_PC) == 0x0128140c
        return len(boxes)

    cpu.mem_write(0x01281408, struct.pack('<I', int(words[0x01281408]['new'], 16)))
    cpu.ctl_remove_cache(0x01281408, 0x0128140c)
    cpu.mem_write(0x01cbfc98, bytes([3, 0, 0, 0]))
    cpu.mem_write(0x01b08a24, b'\0')
    put(0x01cb1ce8+8, 0)                 # saving screen without a video layer
    cpu.mem_write(0x02a449f8, b'\4')
    for w, h in ((1024, 768), (1280, 960)):
        assert screen(w, h) > 100
        # Worst case for the digit renderer: every field is 0000.
        saved = bytes(cpu.mem_read(diag, 56))
        cpu.mem_write(diag, struct.pack('<14I', 1, *([0]*13)))
        cpu.mem_write(0x02a449f8, b'\0'); cpu.mem_write(0x02d6a7b4, b'\0')
        drawn = screen(w, h)
        if manifest.get('evf_probe', False):
            # Earlier EVF diagnostic builds drew each digit row separately.
            assert drawn in (1+1+3+7+2*28*4, 1+1+5+7+2*28*8), drawn
            # Merged rectangles must still draw exactly the original digits.
            k = w//256
            pixels = []
            for x, y, dx, dy in boxes[2:]:
                assert x >= 0 and y >= 0 and x+dx <= w and y+dy <= h
                assert k <= dy <= 5*k and dy % k == 0 and k <= dx <= 3*k and dx % k == 0
                pixels.extend((i, h-y-dy+j) for i in range(x, x+dx, k) for j in range(0, dy, k))
            wanted = set()
            for row, prefix in enumerate((7, 8)):
                glyphs = [(46, (0x24a7, 0x7bef)[row])]
                glyphs += [(56+22*i+4*j, 0x7b6f) for i in range(7) for j in range(4)]
                for gx, bits in glyphs:
                    wanted.update(((gx+i%3)*k, (38+row*8+i//3)*k) for i in range(15) if bits >> i & 1)
            assert len(pixels) == len(wanted) and set(pixels) == wanted
        else:
            assert drawn == 1+1+5+7+2*28*8, drawn
        cpu.mem_write(diag, saved)
        cpu.mem_write(0x02a449f8, b'\4')
        cpu.mem_write(0x01b08a24, b'\1')
        menu_boxes = screen(w, h)
        cpu.mem_write(0x01b08a24, b'\0')
        menu = boxes.copy()
        cpu.mem_write(0x01b08a24, b'\1')
        reset(False)
        screen(w, h)
        assert boxes == menu and menu_boxes == len(menu)
        cpu.mem_write(0x01b08a24, b'\0')
        reset()
    reset(False)
    result[0] = 0
    assert call(0x0234407c, REC) == 0 and not any(state().values())
    print(f"Slot {'AB'[slot]}: recording diagnostics, original results, LCD/EVF display while saving passed")


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('ram', type=Path)
    p.add_argument('build', type=Path)
    a = p.parse_args()
    for slot in (0, 1):
        replay(a.ram.read_bytes(), a.build, slot)
