"""Replay the packed UHD hooks with the zero-based 2.13 RAM image (pip install unicorn).

SPDX-License-Identifier: GPL-2.0-only
"""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_R2, UC_ARM_REG_R4,
                               UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_R11,
                               UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R3, UC_CPU_ARM_CORTEX_A7)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features
import verify
from packer.movie_buffers import check_layout, pool_rows

MODE, UI, RUN = 0x033cf4e8, 0x01c97eb8, 0x02d64ec0
REQ, FRONT, SENSOR = 0x028de98c, 0x0274bbb4, 0x0283ee98
STACK, STOP, OUT = 0x05100000, 0x05000000, 0x05001000
START, WARN, RESET = 0x020bb544, 0x02126bb0, 0x02294b78
STATE, POOL, SLOT, CALLBACK = 0x035179b8, 0x02d7daac, OUT + 0x100, OUT + 0x800
SELECT, TRANSITION, ALLOCATE = 0x0232ca3c, 0x0232cc1c, 0x0232c55c


def replay(ram, images, slot, dispatch, payload, probe, trial, record_diag=None, evf_probe=False,
           gate_43_60=False, crop_level=None):
    both = trial == 8
    mode4 = trial in (7, 8)
    if mode4:
        trial = 6  # retain the V6 display and small-mode regression suite
    assert trial in (0, 5, 6)
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
    cpu.mem_map(0, STACK)
    cpu.mem_write(0, ram)
    cpu.mem_write((verify.SLOT_A_BASE, verify.SLOT_B_BASE)[slot], images[slot])
    cpu.mem_write(verify.ROOM_BASES[slot], images[2 + slot])
    # Exercise the actual display BL, trampoline and active slot dispatch.
    hdr = struct.unpack_from('<24I', payload)
    for i in range(hdr[5]):
        addr, size, offset = struct.unpack_from('<3I', payload, hdr[17]+12*i)
        if 0x898000 <= addr < 0x89a000:
            cpu.mem_write(addr, payload[offset:offset+size])
    cpu.mem_write(0x898ff8, struct.pack('<I', 0x899000 + slot*1024))
    sites = {0x0126961c, 0x01281408}
    if crop_level:
        # Simulate switching to MOVIE with 2x still crop selected. Include
        # all shared live-view, AF and sensor selector call sites.
        from packer.live_crop import CALLS
        cpu.mem_write(int(crop_level, 16), b'\3')
        sites.update(addr for _, calls in CALLS.values() for addr in calls)
    if trial:
        sites.add(features.MONITOR_43_HOOK.addr)
    if trial == 6:
        sites.update(h.addr for h in features.MONITOR_CINEMA_HOOKS)
    if mode4:
        sites.update(h.addr for h in features.MONITOR_MODE4_HOOKS)
        sites.update((0x012daed4, 0x012db044, 0x02295d1c, 0x0239ac0c, 0x022acbb0))
    if gate_43_60:
        sites.add(0x0232C430)
        src = Path(__file__).resolve().parents[1] / 'payload/src'
        dynamic = set()
        for name in ('cinema_full', 'cinema_pair', 'cinema_words', 'movie_words_raw'):
            text = (src / f'pro_{name}.inc').read_text()
            for a, old in re.findall(r'\{(0x[0-9a-f]+)u, (0x[0-9a-f]+)u,', text):
                addr = int(a, 16)
                assert addr not in dynamic and int(old, 16) == struct.unpack_from('<I', ram, addr)[0]
                dynamic.add(addr)
    switch_fixed = any(struct.unpack_from('<I', payload, hdr[16]+12*i)[0] == features.MONITOR_SWITCH_HOOK.addr
                       for i in range(hdr[4]))
    if switch_fixed:
        assert trial == 6
        sites.add(features.MONITOR_SWITCH_HOOK.addr)
    for i in range(hdr[4]):
        addr, old, new = struct.unpack_from('<3I', payload, hdr[16]+12*i)
        if mode4:
            assert addr not in dynamic, hex(addr)
        if addr in (features.MONITOR_43_HOOK.addr, features.MONITOR_SWITCH_HOOK.addr):
            assert trial and new >> 24 == 0xea
        if addr in {h.addr for h in features.MONITOR_CINEMA_HOOKS}:
            assert trial == 6 and new >> 24 == 0xeb
        if addr in sites:
            assert old == struct.unpack_from('<I', ram, addr)[0]
            cpu.mem_write(addr, struct.pack('<I', new))
            sites.remove(addr)
    assert not sites, sites
    addresses = [int(s, 16) for s in dispatch]
    entries = dict(zip(features.AAPCS_SYM_ORDER, addresses))
    entries.update(zip(features.ZCLOB_SYM_ORDER, addresses[240:]))
    events = []

    def stub(uc, pc, size, data):
        events.append((pc, uc.reg_read(UC_ARM_REG_R0)))
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for address in (START, WARN, RESET, CALLBACK, 0x01328ee4, 0x01328f1c,
                    0x012e40f4, 0x0232c9d8, 0x012b6834, 0x012b6884, 0x02294cbc,
                    0x021ea70c, 0x02312110, ALLOCATE, 0x025b52b8, 0x0232ff00):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=address, end=address)

    def pool_hook(uc, pc, size, name):
        uc.reg_write(UC_ARM_REG_LR, pc + 4)
        uc.reg_write(UC_ARM_REG_PC, entries[name])

    for site, name in ((0x0232cd94, 'pro_gate_watch_restore'), (0x0232cc9c, 'pro_gate_pools_closed')):
        cpu.hook_add(UC_HOOK_CODE, pool_hook, name, begin=site, end=site)

    def reference(uc, pc, size, data):
        uc.reg_write(UC_ARM_REG_PC, entries['pro_uhd_hfr_reference'])

    cpu.hook_add(UC_HOOK_CODE, reference, begin=0x024d8430, end=0x024d8430)

    def call(name, arg=0, second=0, saved=0, limit=100000, stack_args=()):
        top = STACK - 4*len(stack_args)
        if stack_args:
            cpu.mem_write(top, struct.pack(f'<{len(stack_args)}I', *stack_args))
        cpu.reg_write(UC_ARM_REG_SP, top - saved)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, arg)
        cpu.reg_write(UC_ARM_REG_R1, second)
        pc = entries['pro_' + name] if isinstance(name, str) else name
        cpu.emu_start(pc, STOP, count=limit)
        pc, sp = cpu.reg_read(UC_ARM_REG_PC), cpu.reg_read(UC_ARM_REG_SP)
        assert (pc, sp) == (STOP, top), f'{name}: PC={pc:#x}, SP={sp:#x}'
        if stack_args:
            cpu.reg_write(UC_ARM_REG_SP, STACK)
        return cpu.reg_read(UC_ARM_REG_R0)

    def select(rate, size=8, row=0, variant=0):
        for block in (UI, RUN):
            cpu.mem_write(block, bytes([44]))
            cpu.mem_write(block + 0x6c, bytes([size, 0, rate+1, rate+1, 2]))
        cpu.mem_write(0x89e101, bytes([row, 0]))
        cpu.mem_write(MODE, bytes([91 if size == 8 else 111]))
        cpu.mem_write(MODE + 0x86, bytes([rate]))
        # Let the two stock selectors (0x0232c3d0 and 0x0232c4b8) choose
        # the actual pool, then run the standby transition up to allocation.
        cpu.mem_write(0x01b1e245, bytes([size]))
        cpu.mem_write(0x01b1e24e, bytes([rate + 1]))
        cpu.mem_write(0x01b1e634, bytes([variant]))
        cpu.mem_write(0x01b1e646, b'\0')
        cpu.mem_write(0x02d6a7b7, b'\0')
        call(SELECT)
        events.clear()
        call(TRANSITION, 2, limit=200000)
        selected = [arg for pc, arg in events if pc == ALLOCATE]
        expected = 0 if size == 7 else 6
        if size == 8 and rate in (4, 5) and not (
                gate_43_60 and ((row == 0x20 and rate in (4, 5)) or (row == 0x22 and rate == 5))):
            expected = 3 if variant in (0, 1, 3) else 4
        assert selected == [expected], (rate, variant, selected)
        assert [arg for pc, arg in events if pc == RESET] == selected

    def record(allowed):
        events.clear()
        call('gate_rec_start')
        assert [pc for pc, _ in events] == [START if allowed else WARN], events
        cpu.mem_write(0x02d6a83e, b'\0\0')

    def pools_restored():
        for start, n in ((0x0232c734, 8), (0x0232d878, 8), (0x02724ae0, 8*48), (0x02725320, 10*48),
                         (0x027445b8, 80), (0x02726160, 22*48), (0x027354b0, 8),
                         (0x0176c980, 16*560), (0x0271cf20, 17*32)):
            assert cpu.mem_read(start, n) == ram[start:start+n], hex(start)

    def stock():
        pools_restored()
        if mode4:
            for a in dynamic:
                assert cpu.mem_read(a, 4) == ram[a:a+4], hex(a)
        for base, step in ((REQ, 12), (FRONT, 12), (SENSOR, 4)):
            start = base + 91 * step
            assert cpu.mem_read(start, 16 * step) == ram[start:start + 16 * step]

    def word(a):
        return struct.unpack('<I', cpu.mem_read(a, 4))[0]

    def put(a, v):
        cpu.mem_write(a, struct.pack('<I', v))

    def monitor_layout(full=False):
        # Run stock's actual Live View layout builder and descriptor writer.
        # Only the inputs are synthetic. No display buffer or DMA is mapped.
        lv, desc, out = 0x032bd278, OUT+0x3000, 0x034e9ce0
        last = 0x0344b764 + 0x5d
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                 ((lv, 0x2cf0), (out, 0x110), (last, 2))}
        put(lv+0xec, 0x00100009)  # running 16:9 request, not the UI selection
        cpu.mem_write(lv+0x15f, b'\0')
        cpu.mem_write(lv+0x180, b'\0')
        # These tables are also used in standby. V3 changed them while
        # the pool was open, exposing invalid rows even before REC.
        for base, size in ((0x0176c980, 160*56), (0x0271cf20, 17*32)):
            assert cpu.mem_read(base, size) == ram[base:base+size], hex(base)
        for eye, (width, height) in enumerate(((1024, 768), (1280, 960))):
            put(lv+0x110, eye*2)
            native = full and trial == 6
            y, h = (0, height) if native else (height//8, height*3//4)
            for state, mode in ((0, 0), (13, 0), (14, 0), (16, 0), (0, 2)):
                cpu.mem_write(lv+0x1c, bytes([state]))
                cpu.mem_write(lv+0x2cef, bytes([mode]))
                cpu.mem_write(desc, bytes(64))
                put(desc, 0x3e7c4e00)
                put(desc+8, 1600)
                # Short and full-height incoming frames must retain their own extent.
                source_h = height*3//4 if state == 13 or mode == 2 else height
                put(desc+12, source_h)
                put(desc+16, width)
                call(0x02512658, desc, 1)
                cpu.reg_write(UC_ARM_REG_R2, desc+60)
                assert call(0x02389834, 2, desc) == 0
                rect = struct.unpack('<4H', cpu.mem_read(out+0x50, 8))
                assert rect == (0, y, width, h), (eye, state, mode, rect, y, h)
                assert word(out+0x70) == 0x3e7c4e00 and word(out+0x74) == 0
                assert struct.unpack('<5H', cpu.mem_read(out+0x5c, 10)) == (
                    width, source_h, width, h if state or mode else height, 1600)
                assert rect[0]+rect[2] <= width and rect[1]+rect[3] <= height

            # The second selector returns an independent panel rectangle
            # plus an unchanged surface descriptor and byte offset.
            cpu.reg_write(UC_ARM_REG_R2, 0)
            cpu.reg_write(UC_ARM_REG_R3, 0)
            aspect = 2
            if native:
                # Execute the UI's patched read, which feeds this selector.
                saved_regs = [cpu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R2)]
                cpu.mem_write(desc+48, bytes(0x74))
                cpu.mem_write(desc+48+0x70, b'\2')
                cpu.reg_write(UC_ARM_REG_R2, desc+48)
                cpu.ctl_remove_cache(0x0226f1ac, 0x0226f1b0)
                cpu.emu_start(0x0226f1ac, 0x0226f1b0, count=2)
                aspect = cpu.reg_read(UC_ARM_REG_R0)
                assert aspect == 0
                cpu.reg_write(UC_ARM_REG_R0, saved_regs[0])
                cpu.reg_write(UC_ARM_REG_R2, saved_regs[1])
            call(0x0226ef98, 0, eye, stack_args=(aspect, desc, desc+24, desc+32))
            assert struct.unpack('<4H', cpu.mem_read(desc+24, 8)) == (0, y, width, h)
            assert struct.unpack('<7H', cpu.mem_read(desc, 14)) == (0, 0, width, height, width, height, 1600)
            assert word(desc+32) == 0
        for a, data in saved.items():
            cpu.mem_write(a, data)

    def cinema_aspect_test(active, native):
        # Execute every shared dispatcher call through its packed trampoline.
        lv, src, dst = 0x032bd278, OUT+0x5000, OUT+0x5010
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                 ((lv+0xec, 4), (lv+0x15f, 1), (src, 32), (0x01cbfc98, 1))}
        cpu.mem_write(0x01cbfc98, b'\3')
        cpu.mem_write(lv+0x15f, b'\0')

        def run(site, r0, r1=0, r2=0, r5=RUN):
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_R0, r0)
            cpu.reg_write(UC_ARM_REG_R1, r1)
            cpu.reg_write(UC_ARM_REG_R2, r2)
            cpu.reg_write(UC_ARM_REG_R5, r5)
            cpu.emu_start(site, site+4, count=10000)
            assert cpu.reg_read(UC_ARM_REG_PC) == site+4
            assert cpu.reg_read(UC_ARM_REG_SP) == STACK
            assert cpu.reg_read(UC_ARM_REG_R5) == r5
            return cpu.reg_read(UC_ARM_REG_R0)

        try:
            rows = [tuple(int(x, 16) for x in row) for row in re.findall(
                r'\{(0x[0-9a-f]+)u, (0x[0-9a-f]+)u, (0x[0-9a-f]+)u\}',
                (Path(__file__).resolve().parents[1] / 'payload/src/pro_cinema_words.inc').read_text())]
            assert len(rows) == 101
            for a, old, new in rows:
                assert word(a) == (new if active else old), (hex(a), hex(word(a)), active)
            # Only Mode 4 has matched 2975-line ROI, input and output tables.
            cpu.ctl_remove_cache(0x0236dc3c, 0x0236dfc4)
            # High-frame-rate modes temporarily remap these requests.
            req_start, req_size = REQ + 91*12, (122-91)*12
            req_saved = bytes(cpu.mem_read(req_start, req_size))
            try:
                cpu.mem_write(req_start, ram[req_start:req_start+req_size])
                for request in range(91, 99):
                    cpu.reg_write(UC_ARM_REG_R2, 0)
                    actual = call(0x0236dc3c, request)
                    expected = 21 if request <= 94 else 22
                    if native:
                        expected += 2
                    # 59.94p keeps the request-208 ISP row while these
                    # request words are restored for the aspect check.
                    if gate_43_60 and word(0x0236df48) == 0xe3a00019:
                        expected = 25
                    assert actual == expected, (active, request, actual, expected)
                for request, standby in ((111, 18), (112, 19)):
                    cpu.reg_write(UC_ARM_REG_R2, 0)
                    actual = call(0x0236dc3c, request)
                    assert actual == (25 if active else standby), (active, request, actual)
            finally:
                cpu.mem_write(req_start, req_saved)
            for playback in (False, True):
                cpu.mem_write(0x01cbfc98, b'\4' if playback else b'\3')
                convert = native and not playback
                for aspect, ratio in ((2, 0x00100009), (7, 0x00110009), (0, 0x00040003)):
                    run(0x012e2368, dst, aspect)
                    if convert and aspect == 2:
                        ratio = 0x00040003
                    assert word(dst) == ratio, (active, playback, aspect, hex(word(dst)))
                for site in (0x02510b78, 0x02511840):
                    put(src, 0x00100009)
                    assert run(site, lv+0xec, src, 4) == lv+0xec
                    assert word(lv+0xec) == (0x00040003 if convert else 0x00100009)
                    assert word(src) == 0x00100009
                    assert run(site, dst, src, 4) == dst
                    assert word(dst) == 0x00100009
                    cpu.mem_write(lv+0x15f, b'\1')
                    run(site, lv+0xec, src, 4)
                    assert word(lv+0xec) == 0x00100009
                    cpu.mem_write(lv+0x15f, b'\0')
                if convert:
                    other = OUT+0x5100
                    for size, rate in ((7, 1), (8, 6)):
                        cpu.mem_write(other, bytes([44]))
                        cpu.mem_write(other+0x6c, bytes([size, 0, rate, rate, 2]))
                        run(0x012e2368, dst, 2, r5=other)
                        assert word(dst) == 0x00100009
                # Mode 13 must accept the ratio actually passed by the image builder.
                run(0x012e2368, dst, 2)
                lookup_saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                                ((OUT+0x5030, 8), (0x019fade4, 4))}
                try:
                    cpu.mem_write(OUT+0x5030, bytes(8))
                    cpu.reg_write(UC_ARM_REG_SP, STACK)
                    cpu.reg_write(UC_ARM_REG_LR, STOP)
                    cpu.reg_write(UC_ARM_REG_R0, OUT+0x5030)
                    cpu.reg_write(UC_ARM_REG_R1, 13)
                    cpu.reg_write(UC_ARM_REG_R2, dst)
                    cpu.emu_start(0x0228cc90, STOP, count=10000)
                    assert cpu.reg_read(UC_ARM_REG_PC) == STOP
                    assert cpu.reg_read(UC_ARM_REG_R0) == 1
                    assert word(OUT+0x5030) and word(OUT+0x5034)
                    if native:
                        width = word(0x0175a638)
                        expected_size = ((2160, 2880) if width == 2880 else
                                         (2400, 3200) if width == 3200 else (2880, 3840))
                        assert (word(OUT+0x5030), word(OUT+0x5034)) == expected_size
                finally:
                    for a, data in lookup_saved.items():
                        cpu.mem_write(a, data)
            cpu.mem_write(0x01cbfc98, b'\3')
            for site in (0x024ff6c4, 0x02501f9c):
                if native:
                    for request in (*range(81, 86), *range(91, 107)):
                        expected = ram[SENSOR + request*4]
                        if gate_43_60 and word(0x0236df48) == 0xe3a00019:
                            expected = 50
                        assert run(site, request) == expected
                for request in (111, 112, 113, 121):
                    original = ram[0x0283ee98 + request*4]
                    assert run(site, request) == original, (hex(site), request)
                    normal = cpu.mem_read(0x0283ee98 + request*4, 1)[0]
                    if active and request >= 111:
                        assert normal == 50
        finally:
            for a, data in saved.items():
                cpu.mem_write(a, data)

    def evf_chroma_test(native):
        # The submit wrapper must exchange a swapped EVF body once, keep the
        # correct leading rows, and leave an already correct frame alone.
        hooks = features.MONITOR_SUBMIT_HOOKS
        saved_words = {h.addr: word(h.addr) for h in hooks}
        for h in hooks:
            patched = None
            hdr = struct.unpack_from('<24I', payload)
            for i in range(hdr[4]):
                addr, old, new = struct.unpack_from('<3I', payload, hdr[16]+12*i)
                if addr == h.addr:
                    assert old == h.exp_orig
                    patched = new
            assert patched is not None and patched >> 24 == 0xeb, hex(h.addr)
            put(h.addr, patched)
        site = hooks[0].addr
        imm = word(site) & 0xffffff
        if imm & 0x800000:
            imm -= 0x1000000
        tramp = site + 8 + imm*4

        lv = 0x032bd278
        buf = 0x3e7c4e00
        base = buf & ~0xfff
        length = ((buf + 960*2560 + 0xfff) & ~0xfff) - base
        cpu.mem_map(base, length)
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in (
            (lv, 0x2cf4), (0x00120000, 0x4000), (0x0005b624, 4),
            (0x02f3bdec, 4), (0x02a449f8, 1), (0x02d6a7b4, 1), (0x02fecd64, 1),
            (0x0175a938, 4), (0x027354b0, 4), (0x01cbfc98, 4), (0x01b08a24, 1),
            (0x01cb1ce8, 16))}
        submitted = []

        def submit_stub(uc, pc, size, data):
            submitted.append(1)
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        hook = cpu.hook_add(UC_HOOK_CODE, submit_stub, begin=0x02512e04, end=0x02512e04)
        try:
            cpu.mem_write(lv, bytes(0x2cf4))
            cpu.mem_write(lv+0x1c, b'\x0d')
            cpu.mem_write(lv+0x155, b'\x01')
            cpu.mem_write(lv+0x15f, b'\x00')
            put(lv+0xec, 0x00040003)
            put(lv+0x110, 2)
            cpu.mem_write(lv+0x2c7a, struct.pack('<H', 1))
            ring = lv + 48 + 0x1a18
            put(ring, buf)
            put(ring+4, 0)
            put(ring+12, 1280)
            put(ring+16, 1280)
            put(ring+20, 960)
            put(0x02f3bdec, 0x02f3bdf0)
            cpu.mem_write(0x02a449f8, b'\x02')
            cpu.mem_write(0x02d6a7b4, b'\x03')
            cpu.mem_write(0x02fecd64, b'\x06')
            cpu.mem_write(0x01cbfc98, b'\x03\x00\x00\x00')
            cpu.mem_write(0x01b08a24, b'\x00')
            put(0x01cb1ce8+8, 0x11010)
            put(0x0005b624, 0x00120000)
            cpu.mem_write(0x00120000, bytes(0x4000))
            for page in range(buf >> 20, ((buf + 960*2560 - 1) >> 20) + 1):
                put(0x00120000 + page*4, page << 20 | 0x00016c16)

            yellow = bytes((226, 226, 0, 148)) * 640
            swapped = bytes((226, 226, 148, 0)) * 640
            pink = bytes((180, 180, 148, 140)) * 640
            bad = yellow*8 + swapped*952
            good = yellow*960
            # Camera diagnostic: row 0 was not the yellow reference.
            mixed = pink*4 + yellow*4 + swapped*952

            def run(frame):
                cpu.mem_write(buf, frame)
                submitted.clear()
                call(tramp, 2, 0, limit=30000000)
                assert submitted == [1]
                return bytes(cpu.mem_read(buf, 960*2560))

            if native:
                assert run(bad) == bad and run(mixed) == mixed and run(good) == good
                return
            fixed = run(bad)
            assert fixed[:8*2560] == bad[:8*2560]
            assert fixed[8*2560:] == good[8*2560:]
            assert run(fixed) == fixed
            assert run(good) == good
            fixed_mixed = run(mixed)
            assert fixed_mixed[:8*2560] == mixed[:8*2560]
            assert fixed_mixed[8*2560:] == good[8*2560:]
            assert run(fixed_mixed) == fixed_mixed
            put(lv+0x110, 0)
            assert run(bad) == bad
        finally:
            cpu.hook_del(hook)
            cpu.mem_unmap(base, length)
            for a, data in saved.items():
                cpu.mem_write(a, data)
            for addr, old in saved_words.items():
                put(addr, old)

    def preview_path(full, small=False):
        # Execute the stock dual-output size builder, the queue metadata
        # writer and the local display submission. No pixels mapped.
        lv, out, tmp = 0x032bd278, 0x034e9ce0, OUT+0x4000
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in (
            (lv, 0x2cf4), (out, 0x110), (0x0344b764+0x5d, 2), (0x02dc6fb0, 4))}
        put(0x02dc6fb0, 0)
        cpu.mem_write(lv, bytes(0x2cf4))
        put(lv+0xec, 0x00100009)
        cpu.mem_write(lv+0x155, b'\1')
        for panel, pw, ph in ((0, 1024, 768), (1, 1024, 768), (2, 1280, 960)):
            # Run stock's actual panel selector. V5 missed ID 1.
            assert call(0x0136a42c, panel, 0) == int(panel == 2)
            reduce = full and (trial == 6 or (trial == 5 and panel != 1))
            put(lv+0x110, panel)
            h = ph*3//4
            for state, route, stream, mode in ((13, 0, 0, 13), (14, 0, 0, 13), (13, 0, 2, 13),
                                               (13, 2, 0, 13), (0, 0, 0, 13), (16, 0, 0, 13),
                                               (13, 0, 1, 14), (13, 0, 2, 14)):
                h = ph*3//4
                cpu.mem_write(lv+0x1c, bytes([state]))
                cpu.mem_write(lv+0x15f, bytes([route]))
                cpu.mem_write(lv+0xf2, bytes([mode]))
                def build():
                    cpu.mem_write(tmp, bytes(40))
                    cpu.reg_write(UC_ARM_REG_R2, tmp+8)
                    cpu.reg_write(UC_ARM_REG_R3, tmp+24)
                    call(0x0250f854, stream, tmp, stack_args=(0, 0))
                    return bytes(cpu.mem_read(tmp, 40))
                # Compare every output byte with an unmodified 2.13 call.
                site = features.MONITOR_43_HOOK.addr
                branch = word(site)
                def stock_build():
                    put(site, features.MONITOR_43_HOOK.exp_orig)
                    cpu.ctl_remove_cache(site, site+4)
                    result = build()
                    put(site, branch)
                    cpu.ctl_remove_cache(site, site+4)
                    return result
                expected = bytearray(stock_build())
                local = stream != 2 and not route and state in (13, 14, 16)
                if local:
                    assert struct.unpack_from('<3I', expected, 24) == (h, pw, 1280)
                    if reduce:
                        changes = [(0x02a449f8, 4), (0x02d6a7b4, 2), (0x02fecd64, 3),
                                   (0x02f3bdec, 0), (0x027354b0, 20 if small else 22),
                                   (0x0175a938, 0), (lv+0xee, 17)]
                        if small:
                            changes += [(0x0175a638, 3840), (0x02736ab8, 0xf1c), (0x02736abc, 2176)]
                        if trial == 6:
                            # The loaded 4:3 table also governs standby.
                            changes = [(0x01cbfc98, 4)]
                        for a, v in changes:
                            n = 4 if a in (0x0175a638, 0x02736ab8, 0x02736abc) else 1
                            old = bytes(cpu.mem_read(a, n))
                            cpu.mem_write(a, struct.pack('<I', v)[:n])
                            # DCI (17:9) also changes the other stock output.
                            assert build() == stock_build(), hex(a)
                            cpu.mem_write(a, old)
                        if trial == 6:
                            struct.pack_into('<I', expected, 24, ph)
                        else:
                            struct.pack_into('<I', expected, 28, pw*3//4)
                if trial == 6 and reduce and stream != 2 and not local:
                    # Cinema uses the full panel for every local Live View state.
                    eh, ew = struct.unpack_from('<2I', expected, 24)
                    if ew == pw and eh == ph*3//4:
                        struct.pack_into('<I', expected, 24, ph)
                    elif route and panel == 2:
                        struct.pack_into('<2I', expected, 24, ph, pw)
                actual = build()
                assert actual == expected, (state, route, stream, actual, expected)
                if not local:
                    continue
                w = pw if reduce and trial == 6 else pw*3//4 if reduce else pw
                h = ph if reduce and trial == 6 else ph*3//4
                index = 1
                ring = lv + 0x1a18 + 48*index
                put(ring, 0x3e7c4e00)
                cpu.mem_write(lv+0x2c7a, struct.pack('<H', index))
                cpu.reg_write(UC_ARM_REG_R2, 0)
                cpu.reg_write(UC_ARM_REG_R3, index)
                call(0x02514adc, stream, tmp+8)
                assert struct.unpack('<3I', cpu.mem_read(ring+12, 12)) == (1280, w, h)
                if switch_fixed:
                    # State 14 waits here for a frame matching the target display.
                    switch_saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                                    ((lv+0x1c, 1), (lv+0x108, 2), (0x02dc6f8c, 4), (0x02a449f8, 1))}
                    cpu.mem_write(lv+0x1c, b'\x0e')

                    def switch(frame_w, frame_h, complete, pitch=1280, pending=2):
                        put(ring+12, pitch)
                        put(ring+16, frame_w)
                        put(ring+20, frame_h)
                        cpu.mem_write(lv+0x108, bytes([pending, 0]))
                        put(0x02dc6f8c, CALLBACK)
                        before = bytes(cpu.mem_read(ring, 48))
                        events.clear()
                        call(0x02513250)
                        assert bytes(cpu.mem_read(ring, 48)) == before
                        assert events == ([(CALLBACK, 0)] if complete else []), (
                            panel, state, frame_w, frame_h, pitch, pending, events)
                        assert cpu.mem_read(lv+0x108, 1)[0] == (0 if complete else pending)
                        assert word(0x02dc6f8c) == (0 if complete else CALLBACK)

                    switch(w, h, True)
                    switch(pw, h, True)
                    switch(w, h, False, pending=1)
                    # A queued frame from the other display must not finish the switch.
                    other_w, other_h = (768, 576) if panel == 2 else (960, 720)
                    if reduce and trial == 6:
                        other_w, other_h = (1024, 768) if panel == 2 else (1280, 960)
                    switch(other_w, other_h, False)
                    if not (reduce and trial == 6):
                        switch(other_w*4//3, other_h, False)
                    if reduce and trial != 6:
                        switch(w, h+2, False)
                        switch(w, h, False, pitch=1440)
                        # Recording may stop before the last queued preview is displayed.
                        cpu.mem_write(0x02a449f8, b'\x04')
                        switch(w, h, True)
                        cpu.mem_write(0x02a449f8, switch_saved[0x02a449f8])
                    put(ring+12, 1280)
                    put(ring+16, w)
                    put(ring+20, h)
                    for a, data in switch_saved.items():
                        cpu.mem_write(a, data)
                call(0x02512e04, 2, 0)
                assert word(out+0x70) == 0x3e7c4e00 and word(out+0x74) == 0
                window_h = ph if reduce and trial == 6 else h
                assert struct.unpack('<5H', cpu.mem_read(out+0x5c, 10)) == (w, h, pw, window_h, 1280), (
                    panel, state, struct.unpack('<5H', cpu.mem_read(out+0x5c, 10)))
                assert struct.unpack('<4H', cpu.mem_read(out+0x50, 8)) == (
                    0, 0 if reduce and trial == 6 else ph//8, pw, window_h)
                # Run the two stock Q12 divisions on that exact descriptor,
                # stopping before the driver touches the panel controller.
                fp = cpu.reg_read(UC_ARM_REG_R11)
                cpu.reg_write(UC_ARM_REG_R11, tmp+0x100)
                cpu.reg_write(UC_ARM_REG_R3, out+0x58)
                cpu.emu_start(0x012517a4, 0x012517e4, count=20)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x012517e4
                if reduce and trial == 6:
                    assert word(tmp+0x100-0x1c) == 0x10001000, hex(word(tmp+0x100-0x1c))
                else:
                    assert word(tmp+0x100-0x1c) == (0x10000c00 if reduce else 0x10001000)
                cpu.reg_write(UC_ARM_REG_R11, fp)
        for a, data in saved.items():
            cpu.mem_write(a, data)

    boxes = []
    def clear(uc, pc, size, data):
        boxes.append(tuple(uc.reg_read(reg) for reg in
                           (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    cpu.hook_add(UC_HOOK_CODE, clear, begin=0x0136ba34, end=0x0136ba34)
    cpu.hook_add(UC_HOOK_CODE, stub, begin=0x0136ab1c, end=0x0136ab1c)

    def probe_screen(panel, expected=None):
        w, h = panel & 0xfff, panel >> 16
        boxes.clear()
        for reg, v in ((UC_ARM_REG_R0, 0), (UC_ARM_REG_R1, 0), (UC_ARM_REG_R2, w),
                       (UC_ARM_REG_R3, h), (UC_ARM_REG_SP, STACK)):
            cpu.reg_write(reg, v)
        cpu.emu_start(0x01281408, 0x0128140c, count=150000)
        assert cpu.reg_read(UC_ARM_REG_PC) == 0x0128140c and cpu.reg_read(UC_ARM_REG_SP) == STACK
        assert boxes[0] == (0, 0, w, h) and len(boxes) <= 481
        if expected is None:
            assert len(boxes) == 1
            return
        # Reconstruct digits from the actual VG rectangles, not the C inputs.
        k = w//256
        pixels = set()
        for x, y, dx, dy in boxes[2:]:
            assert x+dx <= w and y+dy <= h
            if evf_probe:
                assert k <= dy <= 5*k and dy % k == 0
            else:
                assert dy == k
            pixels.update((i, h-y-dy+j) for i in range(x, x+dx, k) for j in range(0, dy, k))
        glyphs = [0x7b6f, 0x749a, 0x73e7, 0x79a7, 0x49ed, 0x79cf, 0x7bc9, 0x24a7, 0x7bef, 0x49ef]
        def digit(x, y):
            bits = sum(1 << i for i in range(15) if (x+i%3*k, y+i//3*k) in pixels)
            return glyphs.index(bits)
        for row, fields in enumerate(expected):
            y = (38 + row*8)*k
            nums = [digit(46*k, y)]
            for i in range(7):
                nums.append(sum(digit((56+22*i+4*j)*k, y)*10**(3-j) for j in range(4)))
            assert nums == fields, (nums, fields)

    def monitor(full, small=False):
        monitor_layout(full)
        native = mode4 and full and (both or not small)
        if trial == 6:
            cinema_aspect_test(full, native)
        # Stock video register sequence, with synthetic shadow snapshots.
        # Never map the video buffers: the interrupt must not touch pixels.
        shadow, lcd = 0x01cb1ce8, 0xfffa9000
        link, pool, clock = 0x02f3bdec, 0x02fecd64, 0x5c104
        ui, menu = 0x01cbfc98, 0x01b08a24
        owner, state, tail = 0x02a449f8, 0x02d6a7b4, 0x89e101
        lcd_on, evf_on = 0x018a4186, 0x018a4188
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                 ((shadow, 0x180), (link, 4), (pool, 1), (ui, 4), (menu, 1), (clock, 4),
                  (owner, 1), (state, 1), (tail, 1), (lcd_on, 3))}
        cpu.mem_map(lcd, 4096)
        put(ui, 3)
        cpu.mem_write(menu, b'\0')
        cpu.mem_write(pool, b'\6')
        cpu.mem_write(owner, b'\2')
        cpu.mem_write(state, b'\3')
        cpu.mem_write(lcd_on, b'\1\0\0')
        put(shadow+8, 0x11010)
        rear, eye = 768 << 16 | 1024, 960 << 16 | 1280
        wide, unity = 576 << 16 | 1024, 0x10001000

        def commit(panel, pos, size, step, expected=None, src=rear, pitch=320, bank=0,
                   canvas=None, hi=0, offset=0, extra=0x1234, trim=False, evf_mode=0):
            if evf_probe and not evf_mode and panel == eye:
                # A pause longer than one second restarts the diagnostic cycle.
                put(clock, (word(clock) + 101) & 0xffffffff)
            put(shadow+0x44, panel if canvas is None else canvas)
            buf = 0x3e7c4e00 + bank*0x200000 + offset
            words = (hi, buf, pitch, src, pos, size, step, 0, extra)
            cpu.mem_write(shadow+0x150, struct.pack('<9I', *words))
            before = cpu.mem_read(shadow, 0x180)
            cpu.reg_write(UC_ARM_REG_R4, shadow)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.emu_start(0x01269590, 0x01269620, count=2000)
            assert cpu.reg_read(UC_ARM_REG_PC) == 0x01269620
            assert cpu.reg_read(UC_ARM_REG_SP) == STACK
            assert cpu.mem_read(shadow, 0x180) == before
            actual = struct.unpack('<9I', cpu.mem_read(lcd+0x164, 36))
            if probe:
                assert actual == words, (actual, words)
                return
            want = words if expected is None else (
                *words[:4], pos & 0xe000e000, panel | (size & 0xf000f000),
                expected | (step & 0x80008000), *words[7:])
            if trim:
                sw, sh = src & 4095, src >> 16 & 4095
                left = 0 if evf_mode in (2, 3) else 16
                top = 0 if evf_mode in (2, 4) else (sh - sh*(sw-16)//sw)//2
                vertical = 0 if evf_mode in (2, 4) else sh - sh*(sw-16)//sw
                w = sw - left
                h = sh - vertical
                stride = (pitch & 4095)*8
                start = buf + top * stride + left*2
                want = (hi, start, pitch, (src & 0xf000f000) | h << 16 | w, *want[4:])
                # Check horizontal and vertical sampling separately, including
                # the last byte of the last row of the actual packed result.
                assert actual[1] % 32 == 0 and actual[1] >= buf
                assert (actual[1]-buf) % stride == left*2
                assert (actual[1]-buf) % stride + 2*w <= sw*2
                assert actual[1]+(h-1)*stride+2*w <= buf+(sh-1)*stride+2*sw
                assert (actual[6] & 32767) * (panel & 4095) <= w << 12
                assert (actual[6] >> 16 & 32767) * (panel >> 16) <= h << 12
            assert actual == want, ([hex(v) for v in actual], [hex(v) for v in want])
            if expected is not None:
                xspan = (panel & 0xfff) * (expected & 0xffff)
                yspan = (panel >> 16) * (expected >> 16)
                assert xspan <= min((src & 0xfff) << 12, (pitch & 0xfff) << 14, (size & 0xfff)*(step & 0x7fff))
                if src == panel and step == 0x15551000:
                    # Q12 rounding in the stock letterbox loses less than one source row.
                    assert yspan <= (src >> 16 & 0xfff) << 12
                else:
                    assert yspan <= min((src >> 16 & 0xfff) << 12, (size >> 16 & 0xfff)*(step >> 16 & 0x7fff))

        def cinema_screen(panel, pixels=False):
            pw, ph = panel & 4095, panel >> 16
            colours, drawn = [], []

            def colour(uc, pc, size, data):
                ptr = uc.reg_read(UC_ARM_REG_R2)
                colours[:] = [tuple(round(v*255) for v in struct.unpack('<4f', uc.mem_read(ptr, 16)))[:3]]

            def rectangle(uc, pc, size, data):
                drawn.append((tuple(uc.reg_read(reg) for reg in
                                    (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)),
                              colours[0] if colours else None))

            hooks = [cpu.hook_add(UC_HOOK_CODE, colour, begin=0x0136ab1c, end=0x0136ab1c),
                     cpu.hook_add(UC_HOOK_CODE, rectangle, begin=0x0136ba34, end=0x0136ba34)]

            def draw():
                boxes.clear()
                drawn.clear()
                put(clock, (word(clock) + 14) & 0xffffffff)
                for reg, v in ((UC_ARM_REG_R0, 0), (UC_ARM_REG_R1, 0),
                               (UC_ARM_REG_R2, pw), (UC_ARM_REG_R3, ph), (UC_ARM_REG_SP, STACK)):
                    cpu.reg_write(reg, v)
                cpu.emu_start(0x01281408, 0x0128140c, count=500000)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x0128140c
                assert cpu.reg_read(UC_ARM_REG_SP) == STACK
                assert len(boxes) <= 481
                for x, y, dx, dy in boxes[1:]:
                    assert x >= 0 and y >= 0 and x+dx <= pw and y+dy <= ph

            red = (255, 20, 36)
            border = [(0, ph-12, pw, 12), (0, 0, pw, 12),
                      (0, 12, 12, ph-24), (pw-12, 12, 12, ph-24)]
            try:
                draw()
                assert [r for r, c in drawn if c == red] == border, drawn[-8:]
                if not pixels:
                    return
                buf = word(shadow+0x154)
                length = ph*2560
                base = buf & ~0xfff
                mapped = ((buf+length+0xfff) & ~0xfff) - base
                cpu.mem_map(base, mapped)
                saved_mem = {a: bytes(cpu.mem_read(a, n)) for a, n in
                             ((buf, length), (0x00120000, 0x4000), (0x0005b624, 4),
                              (owner, 1), (state, 1), (link, 4), (tail, 1),
                              (UI, 1), (UI+0x6c, 5))}
                try:
                    put(0x0005b624, 0x00120000)
                    cpu.mem_write(0x00120000, bytes(0x4000))
                    for page in range(buf >> 20, ((buf+length-1) >> 20)+1):
                        put(0x00120000+page*4, page << 20 | 0x00016c16)
                    for luma, expected in ((100, (68, 255, 136)), (250, (255, 40, 48))):
                        picture = bytes((luma, luma, 128, 128)) * (length//4)
                        cpu.mem_write(buf, picture)
                        draw()
                        points = [r for r, c in drawn if c == expected]
                        assert len(points) == 64, (luma, len(points), drawn[:12])
                        assert all(r[0] >= pw*2//3 and ph-r[1]-r[3] >= ph*2//3 for r in points)
                        assert bytes(cpu.mem_read(buf, length)) == picture
                    # Stopping removes the red border while retaining the standby waveform.
                    cpu.mem_write(owner, b'\0')
                    cpu.mem_write(state, b'\2')
                    put(link, 0)
                    cpu.mem_write(tail, b'\x20')
                    cpu.mem_write(UI, bytes([44]))
                    cpu.mem_write(UI+0x6c, bytes([8, 0, 1, 1, 2]))
                    draw()
                    assert not [r for r, c in drawn if c == red]
                    assert len([r for r, c in drawn if c == (255, 40, 48)]) == 64
                    # Other movie modes do not get this overlay.
                    cpu.mem_write(tail, b'\0')
                    draw()
                    assert not [r for r, c in drawn if c in (red, (255, 40, 48), (68, 255, 136))]
                finally:
                    for a, data in saved_mem.items():
                        cpu.mem_write(a, data)
                    cpu.mem_unmap(base, mapped)
            finally:
                for hook in hooks:
                    cpu.hook_del(hook)

        def evf_probe_test(commit, lv):
            buf = 0x3e7c4e00
            base = buf & ~0xfff
            length = ((buf + 720*2560 + 0xfff) & ~0xfff) - base
            cpu.mem_map(base, length)
            colours = []

            def colour(uc, pc, size, data):
                ptr = uc.reg_read(UC_ARM_REG_R2)
                colours.append(tuple(round(v*255) for v in struct.unpack('<4f', uc.mem_read(ptr, 16))))

            hook = cpu.hook_add(UC_HOOK_CODE, colour, begin=0x0136ab1c, end=0x0136ab1c)

            def draw():
                boxes.clear()
                colours.clear()
                for reg, v in ((UC_ARM_REG_R0, 0), (UC_ARM_REG_R1, 0),
                               (UC_ARM_REG_R2, 1280), (UC_ARM_REG_R3, 960), (UC_ARM_REG_SP, STACK)):
                    cpu.reg_write(reg, v)
                cpu.emu_start(0x01281408, 0x0128140c, count=150000)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x0128140c
                assert cpu.reg_read(UC_ARM_REG_SP) == STACK
                assert 1 < len(boxes) <= 481, len(boxes)
                for x, y, dx, dy in boxes[1:]:
                    assert x >= 0 and y >= 0 and x+dx <= 1280 and y+dy <= 960
                    assert 960-y-dy >= 500, (x, y, dx, dy)  # keep the top of the video clear

            try:
                # Top row yellow; the remaining rows blue. Packed Y0 Y1 Cb Cr.
                yellow = bytes((226, 226, 0, 148))
                blue = bytes((29, 29, 255, 107))
                cpu.mem_write(buf, yellow*640 + blue*(719*640))
                original = bytes(cpu.mem_read(buf, 720*2560))
                put(lv+0x110, 1)
                commit(rear, 96 << 16, 576 << 16 | 1024, 0x10000c00,
                       (564*4096//768) << 16 | (752*4096//1024),
                       src=576 << 16 | 768, extra=0, trim=True)
                # End any previous recording so the next EVF frame is the baseline.
                put(link, 0)
                commit(rear, 96 << 16, wide, unity)
                put(link, 0x02f3bdf0)
                put(lv+0x110, 2)
                put(clock, 10000)
                src = 720 << 16 | 960
                dst = 720 << 16 | 1280
                pos = 120 << 16
                scale = (708*4096//960) << 16 | (944*4096//1280)

                def rows():
                    k = 5
                    pixels = {(i, 960-y-dy+j)
                              for x, y, dx, dy in boxes[1:] if dy <= 5*k and dy % k == 0 and dx <= 3*k
                              for i in range(x, x+dx, k) for j in range(0, dy, k)}
                    glyphs = [0x7b6f, 0x749a, 0x73e7, 0x79a7, 0x49ed, 0x79cf, 0x7bc9, 0x24a7, 0x7bef, 0x49ef]
                    def digit(x, y):
                        bits = sum(1 << i for i in range(15) if (x+i%3*k, y+i//3*k) in pixels)
                        return glyphs.index(bits)
                    out = []
                    for yy in (102, 110):
                        y = yy*k
                        out.append([digit(46*k, y)] + [
                            sum(digit((56+22*i+4*j)*k, y)*10**(3-j) for j in range(4))
                            for i in range(7)])
                    return out

                high, alias = 0x89960000, 0xa0960000
                alias_base = alias & ~0xfff
                cpu.mem_map(alias_base, length)
                cpu.mem_write(alias, original)
                saved_pages = {x: bytes(cpu.mem_read(x, n)) for x, n in
                               ((0x00120000, 0x4000), (0x0005b624, 4), (0x034e1768, 1))}
                calls = []
                mapper = {'fail': 0, 'unmap_fail': 0}

                def set_mapping(pa, va, kind):
                    cpu.mem_write(0x00120000, bytes(0x4000))
                    if kind == 'none':
                        return
                    for page in range(pa >> 20, ((pa + 720*2560 - 1) >> 20) + 1):
                        v = (va >> 20) + page - (pa >> 20)
                        if kind == 'section':
                            d = page << 20 | 0x00016c16
                        else:
                            d = (page << 20 & 0xff000000) | 0x00056c16
                            if kind == 'bank':
                                d |= 1 << 20
                        put(0x00120000 + v*4, d)

                def map_stub(uc, pc, size, data):
                    sp = uc.reg_read(UC_ARM_REG_SP)
                    n, wait, out, handle = struct.unpack('<4I', uc.mem_read(sp, 16))
                    pa = uc.reg_read(UC_ARM_REG_R2)
                    assert uc.reg_read(UC_ARM_REG_R3) == 0 and wait == 0
                    assert pa == high & 0xff000000 and n == 0x01000000, (hex(pa), hex(n))
                    calls.append('map')
                    if not mapper['fail']:
                        set_mapping(high, alias, 'super')
                        put(out, alias & 0xff000000)
                        put(handle, 0x1234)
                    uc.reg_write(UC_ARM_REG_R0, mapper['fail'])
                    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

                def unmap_stub(uc, pc, size, data):
                    assert uc.reg_read(UC_ARM_REG_R0) == 0x1234
                    calls.append('unmap')
                    set_mapping(high, alias, 'none')
                    uc.reg_write(UC_ARM_REG_R0, mapper['unmap_fail'])
                    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

                map_hooks = [cpu.hook_add(UC_HOOK_CODE, map_stub, begin=0x02312f18, end=0x02312f18),
                             cpu.hook_add(UC_HOOK_CODE, unmap_stub, begin=0x02313520, end=0x02313520)]
                try:
                    put(0x0005b624, 0x00120000)
                    # The top 20 rows are yellow; the rest are blue.
                    picture = yellow*(20*640) + blue*(700*640)
                    cpu.mem_write(buf, picture)
                    cpu.mem_write(alias, picture)

                    def sample(address, va, kind, mode, width=960, fresh=True):
                        if fresh:
                            put(clock, word(clock) + 50)
                        set_mapping(address, va, kind)
                        cpu.mem_write(0x034e1768, bytes([mode]))
                        cut = 9 if width == 1280 else 12
                        w = width - 16
                        fit = ((720-cut)*4096//960) << 16 | (w*4096//1280)
                        step = 0x10001000 if width == 1280 else 0x10000c00
                        commit(eye, pos, dst, step, fit, src=720 << 16 | width,
                               extra=0, offset=address-buf, trim=True, evf_mode=1)
                        draw()
                        shown = rows()
                        assert shown[0][0:3] == [1, 15, width], shown
                        return shown

                    def swatches():
                        return len([b for b in boxes if b[2:] == (120, 55)])

                    for address, va, kind, mode in (
                            (buf, buf, 'section', 1),
                            (high, high, 'super', 1),
                            (high, alias, 'super', 0),
                            (high, alias, 'section', 0)):
                        if va == high:
                            cpu.mem_map(high, length)
                            cpu.mem_write(high, picture)
                        for width in (1280, 960):
                            shown = sample(address, va, kind, mode, width)
                            assert shown[0][3:6] == [0, mode, 1], shown
                            assert shown[1] == [2, 0, 148, 255, 107, 255, 107, 20], shown
                            assert swatches() == 24, (len(boxes), swatches())
                            assert any(c[0] > 200 and c[1] > 200 and c[2] < 30 for c in colours), colours
                            assert any(c[2] > 200 and c[0] < 60 and c[1] < 60 for c in colours), colours
                        if va == high:
                            assert bytes(cpu.mem_read(high, 720*2560)) == picture
                            cpu.mem_unmap(high, length)
                    assert not calls, calls

                    # A mapping of another physical bank must not be read.
                    shown = sample(high, alias, 'bank', 1)
                    assert shown[0][3] == 16 and swatches() == 0, shown
                    shown = sample(high, alias, 'none', 0)
                    assert shown[0][3] == 16 and swatches() == 0 and not calls, shown

                    shown = sample(high, alias, 'none', 2)
                    assert shown[0][3:6] == [0, 2, 2] and swatches() == 24, (shown, calls)
                    assert calls == ['map', 'unmap'], calls
                    shown = sample(high, alias, 'none', 2, fresh=False)
                    assert swatches() == 24 and calls == ['map', 'unmap'], (shown, calls)

                    mapper['fail'] = 12
                    shown = sample(high, alias, 'none', 2)
                    assert shown[0][3] == 128 and shown[1][-1] == 12 and swatches() == 0, shown
                    assert calls == ['map', 'unmap', 'map'], calls
                    mapper['fail'] = 0
                    mapper['unmap_fail'] = 9
                    from unicorn import UC_HOOK_MEM_WRITE
                    disabled_writes = []
                    room = verify.ROOM_BASES[slot]

                    def track_disabled(uc, access, address, size, value, data):
                        if size == 4 and value == 1:
                            disabled_writes.append(address)

                    track = cpu.hook_add(UC_HOOK_MEM_WRITE, track_disabled,
                                         begin=room, end=room + 0x3ffff)
                    try:
                        shown = sample(high, alias, 'none', 2)
                    finally:
                        cpu.hook_del(track)
                    assert shown[0][3] == 256 and swatches() == 0, shown
                    # evf_pixels: valid, disabled, tick, start, errors, method, ...
                    candidates = [a for a in set(disabled_writes)
                                  if word(a) == 1 and word(a - 4) == 1 and
                                  word(a + 12) == 256 and word(a + 16) == 2]
                    assert len(candidates) == 1, [hex(a) for a in candidates]
                    before_calls = list(calls)
                    shown = sample(high, alias, 'none', 2)
                    assert shown[0][3] == 16 and calls == before_calls, (shown, calls)
                    # Restore the diagnostic state for the next test mode.
                    put(candidates[0], 0)

                    assert bytes(cpu.mem_read(buf, 720*2560)) == picture
                    assert bytes(cpu.mem_read(alias, 720*2560)) == picture
                    cpu.mem_write(buf, original)
                finally:
                    for h in map_hooks:
                        cpu.hook_del(h)
                    for x, data in saved_pages.items():
                        cpu.mem_write(x, data)
                    cpu.mem_unmap(alias_base, length)

                put(clock, word(clock) + 31)
                draw()
                assert rows()[0][3] == 4, rows()
                assert not [b for b in boxes if b[2:] == (120, 55)]

                # LCD retains the existing trim in every diagnostic phase.
                put(lv+0x110, 1)
                for cycle in range(4):
                    put(clock, 10000 + cycle*512)
                    scale = (564*4096//768) << 16 | (752*4096//1024)
                    commit(rear, 96 << 16, 576 << 16 | 1024, 0x10000c00, scale,
                           src=576 << 16 | 768, extra=0, trim=True)
                assert bytes(cpu.mem_read(buf, 720*2560)) == original
            finally:
                cpu.hook_del(hook)
                cpu.mem_unmap(base, length)

        put(link, 0)
        cpu.mem_write(state, b'\2')
        commit(rear, 96 << 16, wide, unity)
        if probe:
            probe_screen(rear, ([4, 320, 1024, 768, 0, 96, 1024, 576],
                                [2, 4096, 4096, 0, 0, 4660, 0, 0]) if full else None)
        cpu.mem_write(state, b'\3')
        put(link, 0x02f3bdf0)
        preview_path(full, small)
        if full and trial == 6:
            evf_chroma_test(native)
        if full:
            if trial:
                lv = 0x032bd278
                old = bytes(cpu.mem_read(lv, 0x2cf0))
                for offset, value in ((0x1c, 13), (0x155, 1), (0x15f, 0), (0xf2, 13), (0x2cef, 2)):
                    cpu.mem_write(lv+offset, bytes([value]))
                for panel, w, h in ((rear, 768, 576), (eye, 960, 720)):
                    dst = h << 16 | (panel & 0xfff)
                    for i in range(6):
                        commit(panel, (h//6)<<16, dst, 0x10000c00, 0x0c000c00,
                               src=h<<16 | w, bank=i%3)
                    if trial == 5:
                        probe_screen(panel, ([5, w, h, 13, 1, 0, 13, 2],))
                if trial == 6:
                    put(lv+0xec, 0x00100009)
                    cpu.mem_write(lv+0x1c, b'\x0e')
                    cpu.mem_write(lv+0x2cef, b'\0')
                    for device, panel in ((1, rear), (2, eye), (0, rear)):
                        put(lv+0x110, device)
                        pw, ph = panel & 4095, panel >> 16
                        h, pos = ph*3//4, ph//8 << 16
                        dst = h << 16 | pw
                        for w, dx in ((pw, 4096), (pw*3//4, 3072)):
                            src, step = h << 16 | w, 4096 << 16 | dx
                            fit = 3072 << 16 | dx
                            scale = (w-16)*4096//pw
                            cropped = ((w-16)*h//w*4096//ph) << 16 | scale
                            for i in range(9):
                                commit(panel, pos, dst, step, fit if native else cropped, src=src,
                                       bank=i%3, hi=i%2, extra=0, trim=not native)
                            def screen(trim):
                                if evf_probe and device == 2:
                                    # The video buffer is deliberately unmapped here.
                                    put(clock, (word(clock) + 31) & 0xffffffff)
                                    boxes.clear()
                                    cpu.reg_write(UC_ARM_REG_R0, 0)
                                    cpu.reg_write(UC_ARM_REG_R1, 0)
                                    cpu.reg_write(UC_ARM_REG_R2, pw)
                                    cpu.reg_write(UC_ARM_REG_R3, ph)
                                    cpu.reg_write(UC_ARM_REG_SP, STACK)
                                    cpu.emu_start(0x01281408, 0x0128140c, count=150000)
                                    assert cpu.reg_read(UC_ARM_REG_PC) == 0x0128140c
                                    assert 1 < len(boxes) <= 481
                                    return
                                if record_diag is None or small:
                                    cinema_screen(panel)
                                else:
                                    d = struct.unpack('<14I', cpu.mem_read(record_diag, 56))
                                    assert d[0] == 1
                                    probe_screen(panel, ([7, d[1], d[3], d[4] >> 20, d[5], d[6], d[7], d[8]],
                                                         [8, d[12], d[11], d[10]//10, cpu.mem_read(owner, 1)[0],
                                                          cpu.mem_read(state, 1)[0], d[2], d[13]]))
                            screen(16)
                            if w == pw:
                                full_fit = unity
                                for i in range(3):
                                    commit(panel, pos, dst, 0x15551000, full_fit, src=panel,
                                           bank=i, hi=i%2, extra=0)
                                for aspect in (0x00100009, 0x00040003):
                                    put(lv+0xec, aspect)
                                    commit(panel, 0, panel, unity, src=panel, extra=0)
                                commit(panel, pos, dst, 0x15551000, full_fit, src=panel, extra=0, offset=8)
                                cinema_screen(panel, pixels=True)
                            for off in (8, 0xffffffff-0x3e7c4e00-31):
                                commit(panel, pos, dst, step, fit, src=src, extra=0, offset=off)
                            screen(0)
                            commit(panel, pos, dst, step, fit, src=src, extra=1)
                            commit(panel, pos | 8, dst, step, fit, src=src, extra=0)
                            commit(panel, pos, dst, step, fit, src=src, extra=0, pitch=324)
                            for addr, value, expect in ((owner, 4, None), (state, 2, None),
                                                        (menu, 1, None), (pool, 4, None),
                                                        (lv+0x110, 4, fit), (lv+0x1c, 12, fit),
                                                        (lv+0x15f, 2, fit), (lv+0x155, 0, fit)):
                                prev = bytes(cpu.mem_read(addr, 1))
                                cpu.mem_write(addr, bytes([value]))
                                commit(panel, pos, dst, step, expect, src=src, extra=0)
                                cpu.mem_write(addr, prev)
                if evf_probe:
                    evf_probe_test(commit, lv)
                cpu.mem_write(lv, old)
            if probe:
                commit(rear, 96 << 16, wide, unity)
                commit(rear, 96 << 16 | 12, wide, unity, offset=24)
                probe_screen(rear, ([4, 320, 1024, 768, 12, 96, 1024, 576],
                                    [3, 4096, 4096, 0, 0, 4660, 0, 512+2+16]))
                commit(eye, 120 << 16, 720 << 16 | 1280, unity, src=eye)
                probe_screen(eye, ([4, 320, 1280, 960, 0, 120, 1280, 720],
                                   [3, 4096, 4096, 0, 0, 4660, 0, 0]))
            # First two seconds, letterbox change, switching to the EVF,
            # repeated x shifts while the current image address alternates.
            for i in range(180):
                put(clock, 1000 + i*4)
                if i < 50:
                    commit(rear, 0, rear, unity, None if trial == 6 else unity, bank=i%2)
                elif i < 75:
                    commit(rear, (96 << 16) | 36, wide, unity, 0x0c001000, bank=i%2)
                elif i < 100:
                    commit(rear, (114 << 16) | 32, 540 << 16 | 960, unity, 0x0b400f00, bank=i%2)
                else:
                    cpu.mem_write(lcd_on, b'\0\0\1')
                    commit(eye, (120 << 16) | (i%2)*48, 720 << 16 | 1280,
                           0x0ccd0ccd, 0x09990ccc, bank=i%2)
            # The UI selection can change independently of the loaded movie tables.
            cpu.mem_write(tail, b'\0')
            for i in range(32):
                commit(eye, 156 << 16 | (32 if i%2 else 64), 648 << 16 | 1152,
                       unity, 0x0acc0e66, src=eye, bank=i%2, canvas=720 << 16 | 1280)
            cpu.mem_write(tail, saved[tail])
            cpu.mem_write(lcd_on, b'\1\0\0')
            # The high bits are not part of the 13/12/15-bit fields.
            commit(rear, 0x80600020, wide | 0x80001000, 0x90009000, 0x0c001000,
                   canvas=rear | 0x80008000, pitch=0x10140, hi=1)
            commit(rear, 114 << 16 | 32, 540 << 16 | 960, 0x11121112, 0x0c001000,
                   canvas=864 << 16 | 1024)
            commit(rear, 96 << 16, wide, unity, canvas=720 << 16 | 1280)
            commit(eye, 0, 720 << 16 | 1280, unity, 0x0c001000, src=eye)
            commit(eye, 0, rear, unity, 0x0ccc0ccc)
            commit(eye, 0, eye, unity, 0x10000ccc, src=eye, pitch=256)
            commit(rear, 0, rear, unity, 0x0c001000, src=wide)
            commit(eye, 0, wide, 0)
            commit(rear, 0, wide, unity, pitch=0)
            commit(rear, 0, wide, unity, src=0)
            commit(1080 << 16 | 1920, 0, wide, unity)
            commit(eye, 0, 300 << 16 | 400, unity)
            commit(rear, 0, 432 << 16 | 768, unity)
            changes = [(ui, 4), (ui+3, 4), (ui+3, 5), (ui+3, 13), (ui+3, 14), (ui+3, 15),
                       (menu, 1), (pool, 4), (shadow+8, 0), (state, 2), (owner, 4),
                       (0x027354b0, 20 if small else 22), (0x0175a938, 0)]
            if small:
                changes += [(0x0175a638, 3840)]
                if both:
                    changes += [(0x0175a630, 0), (0x0175a930, 0)]
                else:
                    changes += [(0x02736ab8, 0xf1c), (0x02736abc, 2176)]
            for addr, value in changes:
                n = 4 if addr in (0x0175a630, 0x0175a638, 0x0175a930, 0x02736ab8, 0x02736abc) else 1
                old = bytes(cpu.mem_read(addr, n))
                cpu.mem_write(addr, struct.pack('<I', value)[:n])
                commit(rear, 96 << 16, wide, unity)
                if probe and (addr, value) != (state, 2):
                    probe_screen(rear)
                cpu.mem_write(addr, old)
        else:
            commit(rear, 96 << 16, wide, unity)
            commit(eye, 32, wide, unity)
        put(link, 0xffffffff)
        commit(rear, 96 << 16, wide, unity)
        cpu.mem_unmap(lcd, 4096)
        for a, data in saved.items():
            cpu.mem_write(a, data)

    def encoder(rows):
        # Feed the actual directory addresses to the stock encoder mapper
        # through the packed hook. The work area and reference inputs are synthetic.
        state, work = OUT + 0x8000, 0x05200000
        cpu.mem_map(work, 0x400000)
        put(0x01a3d20c, state)
        for offset, value in ((0, 2880), (4, 3840), (0x10, state+0x800), (0x18, work),
                              (0x28, 0x9a000000), (0x2c, 1), (0x30, 0x4000000),
                              (0x38, 0xc5400000), (0x40, 0x0a0a6000), (0x44, 1),
                              (0x50, 20971520), (0x58, 0xc6800000), (0x60, 0xc9a00000),
                              (0x68, 0xccc00000), (0x78, 0x3200000), (0x180, rows[0][6])):
            put(state + offset, value)
        for i, row in enumerate(rows):
            put(state + 0x80 + 8*i, row[4])
        call('movie_encoder_map', limit=6000000)
        assert word(state+0x20c) == len(rows)
        top, leaves = word(state+0x1c8), word(state+0x1cc)
        def mapped(va, pa):
            assert word(top + (va >> 22)*4) & 3, hex(va)
            page = word(leaves + (va >> 12)*4)
            assert (page & 3) and (page & 0x3ffffffc) << 10 == pa, (hex(va), hex(pa), hex(page))
        for i, row in enumerate(rows):
            va = 0x50000000 + i*row[6]
            assert word(state+0x210+4*i) == va
            for offset in (0, row[6]-4096):
                mapped(va+offset, row[4]+offset)
        mapped(0x78000000, 0xc5400000)
        mapped(0x7a800000, 0x4ca85000)
        mapped(0x7a800000+0xf1e000-4096, 0x4d9a2000)
        assert not word(leaves + (0x7a800000+0xf1e000)//1024)
        cpu.mem_unmap(work, 0x400000)

    def chunk_bound(chunks):
        # Feed the packed DMA copy guard the actual mode-6 chunk limits.
        # Stub the trace call and the stock clip-stop service, never start DMA.
        rec, chunk, items = OUT+0x10000, OUT+0x20000, OUT+0x21000
        put(rec+0x7678, chunk)
        put(rec+0x7a0c, 1)
        for start, end in chunks:
            put(chunk+0x90, start)
            put(chunk+0xa0, end-start)
            for length in (4096, 4097):
                cpu.mem_write(items, struct.pack('<4I', 0x1000, end-4096, length, 0))
                cpu.reg_write(UC_ARM_REG_R7, rec)
                cpu.reg_write(UC_ARM_REG_R5, length)
                cpu.reg_write(UC_ARM_REG_R11, items+0x150)
                events.clear()
                call('movie_mjpeg_copy')
                fits = length == 4096
                assert cpu.reg_read(UC_ARM_REG_R5) == (length if fits else 0)
                assert word(items) == (0x1000 if fits else 0)
                assert [pc for pc, _ in events] == ([0x025b52b8] if fits else [0x025b52b8, 0x0232ff00])

    def chunk_allocations(full):
        # Run the recorder's size selector and the stock allocator together.
        # A request larger than one row combines rows, including the picture
        # memory stored in the tails of FULL's shortened rows.
        clip, ring, handle = 0x02f3bdf0, OUT+0x22000, OUT+0x23000
        ring_ptr = 0x02d88a6c+4*22
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                 ((clip-4, 4), (clip+0xf48, 3), (ring_ptr, 4), (ring, 64),
                  (handle, 64), (0x02fecd64, 1))}
        translate = cpu.hook_add(UC_HOOK_CODE, stub, begin=0x02313880, end=0x02313880)
        put(clip-4, clip)
        cpu.mem_write(clip+0xf48, bytes([3, 0, 0]))
        mode = cpu.mem_read(0x02fecd64, 1)[0]
        if mode not in range(3, 9):
            mode = 6
        cpu.mem_write(0x02fecd64, bytes([mode]))
        rows = pool_rows(bytes(cpu.mem_read(0, 0x02740000)), mode, 22)
        expected = 0x061c0000 if full else 0x08147000
        for kind in range(3, 9):
            cpu.mem_write(clip+0xf48, bytes([kind]))
            request = call(0x0232d814)
            assert request == expected, (full, mode, kind, hex(request), hex(expected))
        put(ring_ptr, ring)
        cpu.mem_write(ring, bytes(64))
        put(ring+16, len(rows))
        # The stock ring reserves one descriptor to distinguish full from empty.
        for i, row in enumerate(rows[:-1]):
            cpu.mem_write(handle, bytes(64))
            cpu.reg_write(UC_ARM_REG_R2, handle)
            assert call(0x022941cc, 22, request) == 1
            assert word(handle+0x38) == 1, (full, i, word(handle+0x38))
            assert word(handle+0x20) == row[6] == expected
            assert word(handle+0x10) == row[2]
            assert word(ring+12) == i+1
        # The smaller request selected by clip+0xf4a remains unchanged.
        cpu.mem_write(clip+0xf4a, b'\1')
        assert call(0x0232d814) == 0x0440e000
        cpu.hook_del(translate)
        for a, data in saved.items():
            cpu.mem_write(a, data)

    def cinema_pipeline(small=False):
        width, height = (2880, 2160) if small else (3840, 2880)
        # Run both stock recording-row scans, not just the two size getters.
        # The encoder matches (8,2) without mutating its (8,0) request.
        ctx, cfg = OUT+0x40000, OUT+0x50000
        cpu.mem_write(ctx, bytes(0xd000))
        cpu.mem_write(cfg, bytes(0xb00))
        put(ctx+0x7670, cfg)
        cpu.mem_write(ctx+0xcdc, b'\1')
        for fps in ((1, 2, 3, 4) if small else (1, 2)):
            cpu.mem_write(ctx+0x8e2, bytes([fps, fps]))
            for aspect in (0, 2, 7):
                cpu.mem_write(ctx+0xc8c0, bytes([8, aspect]))
                cpu.mem_write(ctx+0x8da, bytes([aspect]))
                cpu.reg_write(UC_ARM_REG_R0, ctx)
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.emu_start(0x0233d554, 0x0233d640, count=20000)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x0233d640
                row = cpu.reg_read(UC_ARM_REG_R5)
                assert bytes(cpu.mem_read(row, 5)) == bytes([0, 8, aspect or 2, fps, 1])
                if aspect != 7:
                    assert struct.unpack('<2H', cpu.mem_read(cfg+0xa94, 4)) == (width, height)
                assert call(0x0233d6f0, ctx) == row
                assert cpu.mem_read(ctx+0xc8c0, 2) == bytes([8, aspect])
                assert cpu.mem_read(ctx+0x8da, 1)[0] == aspect

        isp, inp, desc = 0x0343ef5c, OUT+0x60000, OUT+0x60100
        saved = {a: bytes(cpu.mem_read(a, n)) for a, n in
                 ((MODE, 1), (isp, 0xc0), (0x02d6cce4, 0x80))}
        cpu.ctl_remove_cache(0x022acc78, 0x022acc8c)
        cpu.ctl_remove_cache(0x02554068, 0x02554078)
        for g in (4, 5):
            roi = call(0x02295d1c, g)
            assert struct.unpack('<2I', cpu.mem_read(roi+16, 8)) == (3868, 2896)
            assert word(roi+16+5*24+4) == (2976 if g == 4 else 3006)
        for half in (0, 1):
            assert call(0x022acc24, 4, half) == 1456
            assert call(0x022acbb0, 4, half) == (1952, 1935)[half]
        for request in range(91, 107):
            cpu.mem_write(MODE, bytes([request]))
            assert call(0x025097a0, request) == call(0x0250cf08, request) == 40
            assert call(0x0235c2fc, request) == 16
            assert call(0x02553d9c, request) == 13 and call(0x02554068) == 0
            call(0x0239ac0c, request, inp)
            assert struct.unpack('<8I', cpu.mem_read(inp, 32)) == (0, 16, 28, 3920, 0, 44, 2908, 4096)
            cpu.reg_write(UC_ARM_REG_R2, inp)
            call(0x0239a17c, request, 1)
            assert struct.unpack('<4I', cpu.mem_read(inp, 16)) == (10, 36, 2896, 3868)
            for panel, w, h, step in ((1, 1024, 768, 5153), (2, 1280, 960, 4121)):
                cpu.mem_write(isp, bytes(0xc0))
                cpu.mem_write(isp+0x29, b'\1')
                cpu.mem_write(isp+0x9e, b'\7')
                put(isp+0x84, panel)
                cpu.mem_write(isp+0x38, struct.pack('<3I', height, width, width))
                if small:
                    cpu.mem_write(isp+0x14, struct.pack('<5I', 0, 0, height, width, width))
                cpu.mem_write(isp+0x48, struct.pack('<3I', h, w, 1280))
                for channel in (0, 1):
                    cpu.reg_write(UC_ARM_REG_R2, inp)
                    cpu.reg_write(UC_ARM_REG_R3, 0)
                    call(0x02367dc0, request, channel)
                    row = cpu.mem_read(0x02d6cce4, 1)[0]
                    assert row == 23 + ((request-91)//4 % 2), (request, row)
                    cpu.mem_write(desc, bytes(0x48))
                    cpu.reg_write(UC_ARM_REG_R2, isp)
                    cpu.reg_write(UC_ARM_REG_R3, desc)
                    call(0x0236c26c, row, inp, stack_args=(channel, 0))
                    d = struct.unpack('<16H', cpu.mem_read(desc, 32))
                    if small and not channel:
                        # Same intermediate width and scale as the previous
                        # 2880 x 2160 recording path.
                        assert d[6:14] == (4144, 0, 2975, 0, 0, 3878, 0, 2934), d
                        assert d[14:] == (3072, 2160), d
                        assert d[3:5] == (5495, 5496), d
                    else:
                        assert d[6:14] == (3887, 0, 2975, 0, 0, 3878, 0, 2934), d
                        assert d[14:] == ((w, h) if channel else (3840, 2880)), d
                        assert d[3:5] == ((step, step) if channel else (4121, 4121)), d
        for a, data in saved.items():
            cpu.mem_write(a, data)

    def full_gate():
        if mode4:
            cinema_pipeline()
        image = cpu.mem_read(0, 0x02740000)
        chunks = check_layout(image, 6)
        raw, pictures = (pool_rows(image, 6, k) for k in (25, 28))
        assert (len(chunks), len(raw), len(pictures)) == (8, 10, 16 if mode4 else 20)
        cpu.mem_write(0x02fecd64, b'\6')
        for i, (start, end) in enumerate(chunks):
            assert end-start >= 90000000*9//8 + 0x93240
            if mode4 and 1 <= i < 4:
                continue
            new = pictures[(15 if mode4 else 16)+i] if i < 4 else raw[i+2]
            assert end <= new[4] and new[4]+new[6] <= start+0x8147000
        for kind, rows, base in ((25, raw, 0x02725320), (28, pictures, 0x02726160)):
            for i, row in enumerate(rows):
                pa = row[4] | row[5] << 32
                assert row[1] == row[2] == row[4] and row[3] == row[5]
                if kind == 28 and mode4:
                    assert row[6:10] == (0x1ee0000, 11008, 8192, 2940)
                    assert row[6] >= row[7]*row[9]
                    assert pa+row[6] <= 0x4ca85000 or pa >= 0x4d9a3000
                else:
                    assert row[6] == (0x1f72000 if kind == 25 else 11008*2880)
                for at in (pa, pa+row[6]-1):
                    cpu.reg_write(UC_ARM_REG_R2, kind)
                    assert call(0x022950b8, at & 0xffffffff, at >> 32) == base+48*i
        for flag in (0, 1):
            cpu.mem_write(0x01b1e286, bytes([flag]))
            call(0x0232c6c8, OUT+0x2000)
            assert word(OUT+0x2400) == 10
            for i, row in enumerate(raw):
                at, size = struct.unpack('<QI', cpu.mem_read(OUT+0x2000+16*i, 12))
                base = row[4] | row[5] << 32
                assert base <= at and at+size == base+row[6] and size >= 2912*8192
        rec = 0x02f3bdf0
        put(rec-4, rec)
        cpu.mem_write(rec+0xaf8, bytes([28]))
        for mode, reserve in enumerate((11, 11, 14, 14, 11, 11, 11, 13), 1):
            cpu.mem_write(rec+0xf49, bytes([mode]))
            call(0x0232f110)
            assert word(0x02fdcfd8) == len(pictures)-reserve
        encoder(pictures)
        chunk_bound(chunks)
        last_pic = 0x02726160 + (len(pictures)-1)*48 + 4
        critical = (0x0236df48, 0x02736bdc, 0x0275b27c, 0x0175ab70) if mode4 else ()
        for addr in (0x02724af8, 0x027445e8, 0x02725480, last_pic, 0x0232c734, *critical):
            value = word(addr)
            put(addr, value ^ 0x1000)
            record(False)
            put(addr, value)
        record(True)

    def handoff():
        # One real stock metadata completion (bit 1) with bits 2 and 4 pending.
        # Stub only the consumer and lock calls; run stock 0x024d36e8 to release.
        cpu.mem_write(0x035059c0, b'\0')
        cpu.mem_write(POOL, struct.pack('<II', 1, SLOT))
        cpu.mem_write(STATE + 0x5bc, b'\1')
        cpu.mem_write(STATE + 0x5c8, struct.pack('<II', 0, OUT + 0x200))
        cpu.mem_write(OUT + 0x278, bytes(4))
        cpu.mem_write(0x035159b8 + 0x1f4, struct.pack('<I', CALLBACK))
        for _ in range(64):
            events.clear()
            cpu.mem_write(STATE + 0x5f4, b'\6')
            cpu.mem_write(STACK - 8, struct.pack('<II', 0, STOP))
            cpu.reg_write(UC_ARM_REG_R3, STATE)
            call('uhd_hfr_ready', saved=8)
            assert events == [(CALLBACK, 0)], events
            flag, refs = cpu.mem_read(STATE + 0x5f4, 1)[0], cpu.mem_read(SLOT + 0x38, 1)[0]
            assert (flag, refs) == (0, 1), (flag, refs)
            call(0x024d36e8)
            assert cpu.mem_read(SLOT + 0x38, 1)[0] == 0
        cpu.mem_write(STATE + 0x5bc, b'\0')

    for rate, variant in ((5, 0), (4, 2), (5, 2), (4, 1), (5, 3)):
        select(rate, variant=variant)
        pools_restored()
        monitor(False)
        record(True)
        cpu.mem_write(UI + 0x6e, bytes([5 if rate == 5 else 6]))
        record(False)
        cpu.mem_write(UI + 0x6e, bytes([rate + 1]))
        for _ in range(2):
            call('uhd_hfr_window', 91, OUT)
            assert struct.unpack('<8I', cpu.mem_read(OUT, 32))[5:7] == (
                154 if rate == 5 else 380, 1108)
            record(True)
            for second in (0, 1):
                assert call('uhd_hfr_height_hook', 4, second) == (556, 546)[second]
            assert call('uhd_hfr_height_hook', 5) == 1952
            geom = call('uhd_hfr_geom', 4)
            assert struct.unpack('<I', cpu.mem_read(geom + 0x14, 4))[0] == 1088
        for mode in range(91, 107):
            i = FRONT + mode * 12
            assert cpu.mem_read(i + 1, 1)[0] == ram[i + 1]
            fast = (112 if ram[REQ + mode * 12 + 1] == 5 else 111) if rate == 5 else 113
            assert cpu.mem_read(SENSOR + mode * 4, 4) == ram[SENSOR + fast*4:SENSOR + fast*4+4]
        for addr in (FRONT + 91 * 12, REQ + 105 * 12 + 6, SENSOR + 92 * 4):
            value = cpu.mem_read(addr, 1)[0]
            cpu.mem_write(addr, bytes([value ^ 1]))
            record(False)
            cpu.mem_write(addr, bytes([value]))
        record(True)
        if rate == 5:
            handoff()
        call(TRANSITION, 1, limit=200000)
        stock()
        # The old replay manually supplied pool 6 for all UHD rates.
        # That mismatch must not install HFR or let REC through.
        call('gate_watch_restore', 6)
        record(False)
        stock()

    modes = [(0x20, 0), (0x21, 0), (0x20, 1)]
    if trial == 6:
        modes += [(0x21, 1), (0x21, 2), (0x21, 3)]
    for row, rate in modes:
        select(rate, row=row)
        assert word(SENSOR + 91 * 4) == (40 if mode4 and (row == 0x20 or both) else 0x84020028)
        record(True)
        small = row == 0x21 and trial == 6
        if small:
            assert (word(0x0175a638), word(0x0175a938), word(0x027354b0)) == (2880, 2160, 22)
        monitor(row == 0x20 or small, small)
        chunk_allocations(row == 0x20)
        if row == 0x20:
            full_gate()
        else:
            assert word(0x027354b0) == 22 and word(0x02724af8) == 0x8147000
            assert cpu.mem_read(0x027445e8, 32) == cpu.mem_read(0x027445b8, 32)
            if both and small:
                assert (word(0x0175a630), word(0x0175a930)) == (2880, 2160)
                cinema_pipeline(small=True)
                image = cpu.mem_read(0, 0x02740000)
                # The smaller mode retains its existing rotation of RAW addresses.
                raw, pictures = (pool_rows(image, 6, k) for k in (25, 28))
                assert (len(raw), len(pictures)) == (10, 22)
                assert cpu.mem_read(0x02726160, 22*48) == ram[0x02726160:0x02726160+22*48]
                for picture in pictures:
                    assert picture[6] == 11008*2160 and picture[9] == 2160
                for flag in (0, 1):
                    cpu.mem_write(0x01b1e286, bytes([flag]))
                    call(0x0232c6c8, OUT+0x2000)
                    assert word(OUT+0x2400) == 10
                    for i, item in enumerate(raw):
                        at, size = struct.unpack('<QI', cpu.mem_read(OUT+0x2000+16*i, 12))
                        base = item[4] | item[5] << 32
                        assert base <= at and at+size == base+item[6] and size >= 2956*8192
                for addr in (0x0236df48, 0x02736bdc, 0x0275b27c, 0x0175ab70, 0x0175a930):
                    value = word(addr)
                    put(addr, value ^ 0x1000)
                    record(False)
                    put(addr, value)
                record(True)
        call(TRANSITION, 1, limit=200000)
        stock()
    select(5)
    pools_restored()
    record(True)
    handoff()
    call(TRANSITION, 1, limit=200000)
    stock()
    for rate, size in ((0, 8), (3, 8), (5, 7)):
        select(rate, size)
        monitor(False)
        assert call('uhd_hfr_height_hook', 4) == 1952
        assert call('uhd_hfr_height_hook', 4, 1) == 1935
        record(True)
        call(TRANSITION, 1, limit=200000)
        stock()
    if gate_43_60:
        timing = 0x0283d778 + 28 * 50
        geometry = 0x0275b60c
        isp, inp, desc = 0x0343ef5c, OUT+0x60000, OUT+0x60100

        def fast_restored():
            stock()
            for a, n in ((timing, 28), (geometry + 58*4, 116),
                         (REQ + 91*12, 16*12), (FRONT + 91*12, 16*12),
                         (0x028dd11c, 3*64), (0x0233b578, 4), (0x0233cf1c, 4),
                         (0x0175a630, 4), (0x0175a638, 4), (0x0175a930, 4), (0x0175a938, 4)):
                assert cpu.mem_read(a, n) == ram[a:a+n], hex(a)

        def fast_raw(pool):
            # Exp4 had ten entries but six distinct addresses. Check what
            # the recorder actually publishes, including its RAW offset.
            for a, n in ((0x027445b8, 80), (0x02725320, 480), (0x0232c734, 8)):
                assert cpu.mem_read(a, n) == ram[a:a+n], hex(a)
            raw = pool_rows(ram, pool, 25)
            assert len(raw) == 10
            cpu.ctl_remove_cache(0x0232c6c8, 0x0232c780)
            saved = bytes(cpu.mem_read(0x01b1e286, 1))
            for flag in (0, 1):
                cpu.mem_write(0x01b1e286, bytes([flag]))
                call(0x0232c6c8, OUT+0x2000)
                assert word(OUT+0x2400) == 10
                addresses = set()
                for i, item in enumerate(raw):
                    at, size = struct.unpack('<QI', cpu.mem_read(OUT+0x2000+16*i, 12))
                    base = item[4] | item[5] << 32
                    assert at not in addresses and base <= at and at+size == base+item[6]
                    assert item[7] == 8192 and item[9] >= 1504 and size >= 1504*item[7]
                    addresses.add(at)
            cpu.mem_write(0x01b1e286, saved)

        for variant in (0, 2):
            select(5, row=0x21, variant=variant)
            record(True)
            fast_raw(3 if variant == 0 else 4)
            assert (word(0x0175a638), word(0x0175a930), word(0x027354b0)) == (2880, 2160, 22)
            for g in (4, 5):
                assert cpu.mem_read(geometry + 58*g, 58) == ram[geometry + 58*10:geometry + 58*11]
                roi = call(0x02295d1c, g)
                assert struct.unpack('<2I', cpu.mem_read(roi+16, 8)) == (3868, 1448)
            assert struct.unpack('<7I', cpu.mem_read(timing, 28)) == (1504, 1504, 798, 800, 1504, 59990, 12)
            cpu.ctl_remove_cache(0x022acc78, 0x022acc8c)
            cpu.ctl_remove_cache(0x0236dc3c, 0x0236dfc4)
            for half in (0, 1):
                assert call(0x022acc24, 4, half) == 728

            for request in range(91, 107):
                cpu.mem_write(MODE, bytes([request]))
                assert call(0x025097a0, request) == call(0x0250cf08, request) == 50
                assert call(0x0235c2fc, request) == 20
                assert call(0x023991c8, request) == 3
                assert (word(FRONT + 12*request + 4), word(FRONT + 12*request + 8)) == (0x100, 1)
                assert cpu.mem_read(REQ + 12*request + 6, 1)[0] == 12
                call(0x0239ac0c, request, inp)
                assert struct.unpack('<8I', cpu.mem_read(inp, 32)) == (0, 16, 16, 3920, 0, 32, 1456, 4096)
                cpu.reg_write(UC_ARM_REG_R2, inp)
                call(0x0239a17c, request, 1)
                assert struct.unpack('<4I', cpu.mem_read(inp, 16)) == (3, 16, 1456, 3882)
                cpu.mem_write(isp, bytes(0xc0))
                cpu.mem_write(isp+0x29, b'\1')
                cpu.mem_write(isp+0x9e, b'\7')
                put(isp+0x84, 1)
                cpu.mem_write(isp+0x38, struct.pack('<3I', 2160, 2880, 2880))
                cpu.mem_write(isp+0x14, struct.pack('<5I', 0, 0, 2160, 2880, 2880))
                cpu.mem_write(isp+0x48, struct.pack('<3I', 768, 1024, 1280))
                for channel in (0, 1):
                    cpu.reg_write(UC_ARM_REG_R2, inp)
                    cpu.reg_write(UC_ARM_REG_R3, 0)
                    call(0x02367dc0, request, channel)
                    row = cpu.mem_read(0x02d6cce4, 1)[0]
                    assert row == 25, (request, row)
                    cpu.mem_write(desc, bytes(0x48))
                    cpu.reg_write(UC_ARM_REG_R2, isp)
                    cpu.reg_write(UC_ARM_REG_R3, desc)
                    call(0x0236c26c, row, inp, stack_args=(channel, 0))
                    d = struct.unpack('<16H', cpu.mem_read(desc, 32))
                    if channel:
                        assert d[14:] == (1024, 768) and d[3] == d[4], d
                    else:
                        assert d[14:] == (3072, 2160) and d[3:5] == (5495, 2747), d

            for site in (0x024ff6c4, 0x02501f9c):
                for request in (*range(81, 86), *range(91, 107)):
                    cpu.reg_write(UC_ARM_REG_SP, STACK)
                    cpu.reg_write(UC_ARM_REG_R0, request)
                    cpu.emu_start(site, site+4, count=10000)
                    assert cpu.reg_read(UC_ARM_REG_PC) == site+4
                    assert cpu.reg_read(UC_ARM_REG_R0) == 50, (hex(site), request)

            ctx, cfg = OUT+0x40000, OUT+0x50000
            cpu.mem_write(ctx, bytes(0xd000))
            cpu.mem_write(cfg, bytes(0xb00))
            put(ctx+0x7670, cfg)
            cpu.mem_write(ctx+0xcdc, b'\1')
            cpu.mem_write(ctx+0x8e2, bytes([6, 6]))
            for aspect in (0, 2):
                cpu.mem_write(ctx+0xc8c0, bytes([8, aspect]))
                cpu.mem_write(ctx+0x8da, bytes([aspect]))
                cpu.reg_write(UC_ARM_REG_R0, ctx)
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.emu_start(0x0233d554, 0x0233d640, count=20000)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x0233d640
                row = cpu.reg_read(UC_ARM_REG_R5)
                assert bytes(cpu.mem_read(row, 5)) == bytes([0, 8, 2, 6, 1])
                assert struct.unpack('<2H', cpu.mem_read(cfg+0xa94, 4)) == (2880, 2160)
                assert call(0x0233d6f0, ctx) == row

            monitor_layout(True)
            image = cpu.mem_read(0, 0x02740000)
            for pool in (3, 4):
                check_layout(image, pool)
                assert len(pool_rows(image, pool, 28)) == 22

            cpu.mem_write(MODE, bytes([91]))
            handoff()
            for addr in (0x0236df48, 0x0275b71c, timing, FRONT + 91*12 + 4, REQ + 106*12 + 4,
                         0x027445e8, 0x02725444, 0x0232c734):
                value = word(addr)
                put(addr, value ^ 0x1000)
                record(False)
                put(addr, value)
            record(True)
            cpu.mem_write(UI + 0x6e, bytes([4]))
            record(False)
            cpu.mem_write(UI + 0x6e, bytes([6]))
            record(True)
            call(TRANSITION, 1, limit=200000)
            fast_restored()

        # Switch directly between the experimental mode and every neighbouring mode.
        sequence = [(0x21, 5), (0, 5), (0x21, 5), (0, 4), (0x21, 5),
                    (0x21, 3), (0x21, 5), (0x20, 1), (0x20, 4), (0x20, 5),
                    (0x22, 0), (0x22, 5), (0x21, 5), (0, 0)]
        for row, rate in sequence:
            for block in (UI, RUN):
                cpu.mem_write(block, bytes([44]))
                cpu.mem_write(block + 0x6c, bytes([8, 0, rate+1, rate+1, 2]))
            cpu.mem_write(0x89e101, bytes([row, 0]))
            cpu.mem_write(0x02d6a7b4, b'\2')
            call('gate_watch_restore', 6 if row in (0x20, 0x22) or rate < 4 else 4, limit=200000)
            record(True)
            fast = (rate == 5 and row in (0x20, 0x21, 0x22)) or (rate == 4 and row == 0x20)
            assert (word(0x0236df48) == 0xe3a00019) == fast
            if fast:
                assert word(timing) == (2256 if rate == 4 else 1504) and word(FRONT + 91*12 + 4) == 0x100
                fast_raw(6 if row in (0x20, 0x22) else 4)
                if row == 0x22:
                    assert (word(0x0175a630), word(0x0175a638), word(0x0175a930), word(0x0175a938)) == (3200, 3200, 2400, 2400)
            else:
                assert word(timing) == 1502
        cpu.mem_write(0x02d6a7b4, b'\2')
        call('gate_pools_closed', 0, limit=200000)
        fast_restored()

        # 3840 x 2880 at 59.94p uses the same request 208 readout and the FULL pool.
        for variant in (0, 2):
            select(5, row=0x20, variant=variant)
            record(True)
            assert cpu.mem_read(0x02fecd64, 1) == b'\6'
            assert (word(0x0175a630), word(0x0175a638), word(0x0175a930), word(0x027354b0)) == (3840, 3840, 2880, 16)
            fast_raw(6)
            assert word(0x0236df48) == 0xe3a00019 and word(timing) == 1504
            image = cpu.mem_read(0, 0x02740000)
            pictures = pool_rows(image, 6, 28)
            assert len(pictures) == 16
            for picture in pictures:
                assert picture[6:10] == (0x1ee0000, 11008, 8192, 2940)
            encoder(pictures)
            chunk_allocations(True)
            cpu.mem_write(MODE, bytes([91]))
            handoff()
            monitor(True)
            call(TRANSITION, 1, limit=200000)
            fast_restored()

        # 3840 x 2880 at 40p stands on the stock 50p item and keeps pool 6.
        for variant in (0, 2):
            select(4, row=0x20, variant=variant)
            record(True)
            assert cpu.mem_read(0x02fecd64, 1) == b'\6'
            assert (word(0x0175a630), word(0x0175a638), word(0x0175a930), word(0x027354b0)) == (3840, 3840, 2880, 16)
            fast_raw(6)
            assert word(0x0236df48) == 0xe3a00019
            assert struct.unpack('<7I', cpu.mem_read(timing, 28)) == (2256, 2256, 798, 800, 2256, 40000, 12)
            assert word(0x0233cf1c) == 0xe3a00028 and word(0x0233b578) == 0xe3a01828
            assert struct.unpack('<H', cpu.mem_read(0x028dd11c + 6, 2))[0] == 4000
            assert word(0x028dd150) == 40 and word(0x028dd144) == 40000
            assert call(0x0233cecc, 5) == 40
            image = cpu.mem_read(0, 0x02740000)
            pictures = pool_rows(image, 6, 28)
            assert len(pictures) == 16
            for picture in pictures:
                assert picture[6:10] == (0x1ee0000, 11008, 8192, 2940)
            encoder(pictures)
            chunk_allocations(True)
            cpu.mem_write(MODE, bytes([91]))
            handoff()
            monitor(True)
            cpu.mem_write(UI + 0x6e, bytes([6]))
            record(False)
            cpu.mem_write(UI + 0x6e, bytes([5]))
            record(True)
            call(TRANSITION, 1, limit=200000)
            fast_restored()

        # 3200 x 2400 uses the FULL pool. 59.94p keeps request 208 and pool 6.
        select(0, row=0x22)
        record(True)
        assert (word(0x0175a630), word(0x0175a638), word(0x0175a930), word(0x0175a938), word(0x027354b0)) == (3200, 3200, 2400, 2400, 16)
        assert word(0x0236df48) != 0xe3a00019
        monitor(True)
        call(TRANSITION, 1, limit=200000)
        fast_restored()
        for variant in (0, 2):
            select(5, row=0x22, variant=variant)
            record(True)
            assert cpu.mem_read(0x02fecd64, 1) == b'\6'
            assert (word(0x0175a630), word(0x0175a638), word(0x0175a930), word(0x0175a938), word(0x027354b0)) == (3200, 3200, 2400, 2400, 16)
            fast_raw(6)
            assert word(0x0236df48) == 0xe3a00019 and word(timing) == 1504
            image = cpu.mem_read(0, 0x02740000)
            pictures = pool_rows(image, 6, 28)
            assert len(pictures) == 16
            for picture in pictures:
                assert picture[6:10] == (0x1ee0000, 11008, 8192, 2940)
            chunk_allocations(True)
            ctx, cfg = OUT+0x40000, OUT+0x50000
            cpu.mem_write(ctx, bytes(0xd000))
            cpu.mem_write(cfg, bytes(0xb00))
            put(ctx+0x7670, cfg)
            cpu.mem_write(ctx+0xcdc, b'\1')
            cpu.mem_write(ctx+0x8e2, bytes([6, 6]))
            for aspect in (0, 2):
                cpu.mem_write(ctx+0xc8c0, bytes([8, aspect]))
                cpu.mem_write(ctx+0x8da, bytes([aspect]))
                cpu.reg_write(UC_ARM_REG_R0, ctx)
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.emu_start(0x0233d554, 0x0233d640, count=20000)
                assert cpu.reg_read(UC_ARM_REG_PC) == 0x0233d640
                row = cpu.reg_read(UC_ARM_REG_R5)
                assert bytes(cpu.mem_read(row, 5)) == bytes([0, 8, 2, 6, 1])
                assert struct.unpack('<2H', cpu.mem_read(cfg+0xa94, 4)) == (3200, 2400)
                assert call(0x0233d6f0, ctx) == row
            cpu.mem_write(MODE, bytes([91]))
            handoff()
            monitor(True)
            call(TRANSITION, 1, limit=200000)
            fast_restored()
        select(4, row=0x22)
        fast_restored()
        call(TRANSITION, 1, limit=200000)
        fast_restored()

        # 2880 x 2160 at 50p stays closed. UHD 50p keeps the stock 50-frame rows.
        select(4, row=0x21)
        fast_restored()
        call(TRANSITION, 1, limit=200000)
        fast_restored()
        select(4, size=8)
        assert call(0x0233cecc, 5) == 50 and word(timing) == 1502
        call(TRANSITION, 1, limit=200000)
        stock()
        print(f"Slot {'AB'[slot]}: experimental 4:3 59.94p, 40p and 3200 x 2400, request 208, encoder, display, handoff and switching passed")
    print(f"Slot {'AB'[slot]}: UHD 59.94/50, REC guard, LCD/EVF native layouts and transitions, 4:3 10 RAW/{16 if mode4 else 20} output, queue, encoder pages, stock UHD/FHD passed")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ram', type=Path)
    parser.add_argument('build', type=Path)
    args = parser.parse_args()
    stock_ram = args.ram.read_bytes()
    payload = (args.build / 'ffboot.bin').read_bytes()[verify.HYB2_OFFSET:]
    slots = verify.hyb2_images(payload)
    manifest = json.loads((args.build / 'ab_manifest.json').read_text())
    flags = json.loads((args.build / 'manifest.json').read_text())
    for index, key in enumerate(('slot_a', 'slot_b')):
        replay(stock_ram, slots, index, manifest[key]['dispatch'], payload,
               flags.get('monitor_probe', False),
               flags.get('monitor_revision', 5) if flags.get('monitor_43') else 0,
               int(flags['record_probe']['address'][index], 16) if flags.get('record_probe') else None,
               flags.get('evf_probe', False), flags.get('gate_43_60', False), flags.get('crop_level'))
