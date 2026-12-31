/* SPDX-License-Identifier: GPL-2.0-only
 * GFX100S 2.13. 4K 16:9 at 50p and 59.94p.
 *
 * Stock UHD stops at 29.97p. The sensor already has the skip-line readouts that
 * Full HD uses at 50p and 59.94p: 1488 lines at 50p, and 1262 or 1244 lines at
 * 59.94p. This keeps the UHD request numbers and, while the rate is 50 or
 * 59.94, points those requests at the fast readout. The frontend takes the
 * fast task and flags and keeps the stock 4K selector. Only the movie pool
 * owner switches the tables. RAW lookups must never change the readout.
 *
 * The readout idea follows xlxsui/gfx100s-firmware. The addresses here are the
 * 2.13 ones. Their published 4K60 build uses a 2.12 application image.
 */
#include "pro_gate_table.h"
#include "pro_room.h"
#include <stdint.h>

#define R8(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define R16(a) (*(const volatile uint16_t *)(uintptr_t)(a))
#define R32(a) (*(volatile uint32_t *)(uintptr_t)(a))

enum {
    MODE = 0x033cf4e8,
    REQ = 0x028de98c, SENSOR = 0x0283ee98, FRONT = 0x0274bbb4,
    WINDOW = 0x0275b1ec, GEOM = 0x0275b60c, RAWGEOM = 0x02736868,
    POOL = 0x035179b8, DONE = POOL + 0x5f4,
    FIRST = 0x5b, LAST = 0x6a, ROW = 0x120
};

static uint32_t s_half[ROW / 4] PRO_ROOM_SCRATCH;
static volatile uint32_t s_active;

static uint32_t uhd_now(void) {
    uint32_t mode = R8(MODE);
    return mode >= FIRST && mode <= LAST;
}

static uint32_t record60(void) {
#ifdef PRO_GATE_43_60
    /* The experimental 2.9K 59.94p mode uses the same frame handoff. */
    if (R32(0x0236df48u) == 0xe3a00019u)
        return uhd_now() && R8(POOL + 0x5bc) == 1u;
#endif
    return s_active == PRO_GATE_TABLE_UHD60 && uhd_now() && R8(POOL + 0x5bc) == 1u;
}

static void prepare_geometry(void) {
    /* Called after the 4:3 overrides have been restored. */
    for (uint32_t i = 0; i < ROW / 4; ++i) s_half[i] = R32(RAWGEOM + 2u * ROW + i * 4u);
    static const uint16_t vertical[] = {
        0x14, 0x2c, 0x34, 0x3c, 0x44, 0x4c, 0x54, 0x5c, 0x64, 0x6c, 0x74, 0x7c, 0x84, 0x8c, 0x94, 0x9c,
        0xa4, 0xac, 0xbc, 0xc4, 0xcc, 0xd4, 0xdc, 0xe4, 0xec, 0xf4, 0xfc, 0x104, 0x10c, 0x114
    };
    for (uint32_t i = 0; i < sizeof vertical / sizeof vertical[0]; ++i)
        s_half[vertical[i] / 4] /= 2u;
}

/* Requests 91..98 (through 106 for Cinema) share the first frontend word and sensor word with 4:3.
 * The gate checks and writes those words itself when fast readout is off. */
#ifdef PRO_MONITOR_43
enum { SHARED = LAST - FIRST + 1 };
#else
enum { SHARED = 8 };
#endif
uint32_t pro_uhd_hfr_shared(uint32_t address) {
    uint32_t f = address - (FRONT + FIRST * 12u);
    return (f < SHARED * 12u && f % 12u == 0) ||
           address - (SENSOR + FIRST * 4u) < SHARED * 4u;
}

static uint32_t table_word(uint32_t address, uint32_t expected, uint32_t write) {
    if (R32(address) == expected) return 1;
    if (!write) return 0;
    R32(address) = expected;
    __asm__ volatile("dmb sy\n mcr p15, 0, %0, c7, c10, 1" : : "r"(address) : "memory");
    return 1;
}

/* Fixed 2.13 rows, not a snapshot that could have been taken during 4:3.
 * The same description drives installation, verification and restoration. */
static uint32_t rows(uint32_t set, uint32_t write) {
    static const uint8_t timing[4] = {8, 6, 5, 5};
    for (uint32_t m = FIRST; m <= LAST; ++m) {
        uint32_t i = m - FIRST, second = (i >> 2) & 1u;
        uint32_t geom = 4u + second, task = 3u + second, sensor = 0x23u + second;
        uint32_t ticks = timing[i & 3u];
        if (set) {
            geom = set == PRO_GATE_TABLE_UHD60 ? 7u + second : 9u;
            task = geom;
            sensor = 0x2fu + geom - 7u;
            ticks = geom == 9u ? 11u : 12u;
        }
        uint32_t req = REQ + m * 12u, front = FRONT + m * 12u;
#ifdef PRO_GATE_43_60
        /* The 4:3 experimental table owns the fast frontend while it is loaded. */
        if (!set && !write && R32(0x0236df48u) == 0xe3a00019u) {
            if (!table_word(req, 0x030001u | (geom << 8), 0) ||
                !table_word(req + 4, (i < 8 ? 0xa006u : 0xb006u) | (12u << 16), 0) ||
                !table_word(front + 4, 0x100u, 0) ||
                !table_word(front + 8, 1u, 0)) return 0;
            continue;
        }
#endif
        if (!table_word(req, 0x030001u | (geom << 8), write) ||
            !table_word(req + 4, (i < 8 ? 0xa006u : 0xb006u) | (ticks << 16), write) ||
            !table_word(front + 4, set ? 0x40u : 0x100u, write) ||
            !table_word(front + 8, set ? 2u : 1u, write)) return 0;
        if (set || i >= SHARED) {
            if (!table_word(front, task | ((15u + second) << 8), write) ||
                !table_word(SENSOR + m * 4u, sensor, write)) return 0;
        }
    }
    return 1;
}

uint32_t pro_uhd_hfr_check(void) {
    uint32_t set = s_active;
    return rows(set, 0) ? set : PRO_GATE_TABLE_MIXED;
}

/* Inside pro_gate_table's pool lock and write section only. */
void pro_uhd_hfr_store(uint32_t set) {
    if (set != PRO_GATE_TABLE_UHD50 && set != PRO_GATE_TABLE_UHD60) set = 0;
    if (!set && !s_active) return;
    if (set) prepare_geometry();
    rows(set, 1);
    __asm__ volatile("dmb sy" : : : "memory");
    s_active = set;
}

static void fill_window(uint32_t geometry, uint32_t *row) {
    const uint32_t *ref = (const uint32_t *)(uintptr_t)(WINDOW + 9u * 32u);
    for (uint32_t i = 0; i < 8u; ++i) row[i] = ref[i];
    uint32_t start = R16(GEOM + geometry * 58u + 14u);
    row[2] = start - row[1];
    row[5] = start;
    row[6] = R16(GEOM + geometry * 58u + 18u);
}

void pro_uhd_hfr_window(uint32_t mode, uint32_t *dst) {
    uint32_t geometry = R8(REQ + mode * 12u + 1u);
    const uint32_t *src = (const uint32_t *)(uintptr_t)(WINDOW + geometry * 32u);
    uint32_t row[8];
    if (s_active == PRO_GATE_TABLE_UHD60 && mode >= FIRST && mode <= LAST && (geometry == 7u || geometry == 8u)) {
        fill_window(geometry, row);
        src = row;
    }
    for (uint32_t i = 0; i < 8u; ++i) dst[i] = src[i];
}

uint32_t pro_uhd_hfr_geom(uint32_t sel) {
    static const uint8_t row_of[] = {6, 0, 6, 1, 2, 3, 4, 5};
    uint32_t row = sel < 8u ? row_of[sel] : 6u;
    if (sel >= 8u || (sel != 1u && sel != 3u && sel != 4u && sel != 5u && sel != 6u && sel != 7u)) {
        ((void (*)(uint32_t, uint32_t, uint32_t))(uintptr_t)0x02311548)(0x027372bcu, 0u, 0u);
        row = 6u;
    }
    if (sel == 4u && s_active && uhd_now()) return (uint32_t)(uintptr_t)s_half;
    return RAWGEOM + row * ROW;
}

uint32_t pro_uhd_hfr_height(uint32_t kind, uint32_t second) {
    if (kind == 4u && s_active && uhd_now()) return second ? 546u : 556u;
    return 0xffffffffu;
}

static void pool_get(uint32_t **pool) {
    ((void (*)(uint32_t **))(uintptr_t)0x024d03f0)(pool);
}

uint32_t pro_uhd_hfr_slot(const uint32_t *pool, uint32_t requested) {
    const uint8_t *entries = (const uint8_t *)(uintptr_t)pool[1];
    uint32_t selected = requested;
    if (!record60() || requested >= pool[0]) return requested;
    const uint8_t *entry = entries + requested * 64u;
    if ((*(const uint32_t *)(entry + 0x34) | entry[0x38]) == 0u) return requested;
    for (uint32_t i = 0; i < pool[0]; ++i) {
        entry = entries + i * 64u;
        if (!entry[0x30] && !entry[0x38] && !*(const uint32_t *)(entry + 0x34)) return i;
    }
    return selected;
}

uint32_t pro_uhd_hfr_capture_advance(uint32_t low, uint32_t high) {
    if (!record60()) return 0u;
    ((void (*)(uint32_t))(uintptr_t)0x01328ee4)(8u);
    uint32_t *pool;
    pool_get(&pool);
    uint32_t id = 255u;
    for (uint32_t i = 0; i < pool[0]; ++i) {
        const uint32_t *entry = (const uint32_t *)(uintptr_t)(pool[1] + i * 64u);
        if (entry[0] == low && entry[1] == high) { id = i; break; }
    }
    if (id != 255u) {
        uint32_t previous = ((uint32_t (*)(uint32_t *, uint32_t))(uintptr_t)0x024d0328)(pool, 3u);
        if (previous != 255u && previous != id) {
            const uint8_t *entry = (const uint8_t *)(uintptr_t)(pool[1] + previous * 64u);
            uint32_t held = *(const uint32_t *)(entry + 0x34) | entry[0x38];
            ((void (*)(uint32_t *, uint32_t, uint32_t))(uintptr_t)0x024d0390)(pool, held ? 4u : 0u, previous);
        }
        ((void (*)(uint32_t *, uint32_t, uint32_t))(uintptr_t)0x024d0390)(pool, 3u, id);
        uint32_t next = ((uint32_t (*)(uint32_t *, uint32_t))(uintptr_t)0x024d0328)(pool, 1u);
        if (next != 255u) ((void (*)(uint32_t *, uint32_t, uint32_t))(uintptr_t)0x024d0390)(pool, 2u, next);
    }
    ((void (*)(uint32_t))(uintptr_t)0x01328f1c)(8u);
    return id != 255u;
}

void pro_uhd_hfr_from_id(uint32_t id);

uint32_t pro_uhd_hfr_complete(uint32_t id, uint32_t before) {
    pro_uhd_hfr_from_id(id);
    /* Stock 0x024d8390 clears the three ready bits on delivery. Do not
     * post bit 4 again for a frame just completed by metadata bit 1. */
    return before == 6u && R8(DONE) == 0u;
}

uint32_t pro_uhd_hfr_record60(void) { return record60(); }

uint32_t pro_uhd_hfr_publish(void) {
    volatile uint32_t *state = (volatile uint32_t *)(uintptr_t)POOL;
    uint32_t id = state[0x5c4 / 4];
    uint32_t *pool;
    pool_get(&pool);
    if (id < pool[0]) {
        uint8_t *entry = (uint8_t *)(uintptr_t)(pool[1] + id * 64u);
        entry[0x38] = (uint8_t)(entry[0x38] + 1u);
    }
    return id;
}

/* Entry hooks. The A/B stub keeps lr, so a replaced call returns to the caller. */
__attribute__((naked)) void pro_uhd_hfr_height_hook(void) {
    __asm__ volatile(
        "push {r0-r2, lr}\n\t"
        "bl pro_uhd_hfr_height\n\t"
        "cmn r0, #1\n\t"
        /* BL overwrites lr. Return via the saved caller, keeping the result. */
        "strne r0, [sp]\n\t"
        "pop {r0-r2, lr}\n\t"
        "bxne lr\n\t"
        "sub r0, r0, #1\n\t"
        "ldr pc, 2f\n\t"
        "2: .word 0x022acbb4\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_reference(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n\t"
        "bl pro_uhd_hfr_record60\n\t"
        "cmp r0, #0\n\t"
        "pop {r0-r3, ip, lr}\n\t"
        "beq 1f\n\t"
        "bl pro_uhd_hfr_publish\n\t"
        "mov r1, r0\n\t"
        "mov r0, #0\n\t"
        "blx r5\n\t"
        /* Already held before the callback. Skip the stock increment
         * at 0x024d8440..68; release 0x024d36e8 drops just one ref. */
        "ldr pc, 2f\n\t"
        "1:\n\t"
        "ldr r4, 3f\n\t"
        "ldr pc, 4f\n\t"
        "2: .word 0x024d846c\n\t"
        "3: .word 0x035179b8\n\t"
        "4: .word 0x024d8434\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_ready(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n\t"
        "bl pro_uhd_hfr_record60\n\t"
        "cmp r0, #0\n\t"
        "pop {r0-r3, ip, lr}\n\t"
        "beq 1f\n\t"
        "push {r1-r3, lr}\n\t"
        "ldrb r1, [r3, #0x5f4]\n\t"
        "bl pro_uhd_hfr_complete\n\t"
        "cmp r0, #0\n\t"
        "pop {r1-r3, lr}\n\t"
        "ldrne pc, 2f\n\t"
        "ldreq pc, 3f\n\t"
        "1:\n\t"
        "ldrb r3, [r3, #0x5f4]\n\t"
        "ldr pc, 4f\n\t"
        "2: .word 0x024d88ac\n\t"
        "3: .word 0x024d8898\n\t"
        "4: .word 0x024d8888\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_retire(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n\t"
        "bl pro_uhd_hfr_record60\n\t"
        "cmp r0, #0\n\t"
        "pop {r0-r3, ip, lr}\n\t"
        "ldrbne r2, [r3, #0x38]\n\t"
        "ldr r3, [r3, #0x34]\n\t"
        "orrne r3, r3, r2\n\t"
        "cmp r3, #0\n\t"
        "ldr pc, 2f\n\t"
        "2: .word 0x024d365c\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_ring(void) {
    __asm__ volatile(
        "push {r0-r5, ip, lr}\n\t"
        "mov r0, r5\n\t"
        "mov r1, r4\n\t"
        "bl pro_uhd_hfr_slot\n\t"
        "str r0, [sp, #16]\n\t"
        "pop {r0-r5, ip, lr}\n\t"
        "ldr r3, [fp, #-0x10]\n\t"
        "ldr pc, 1f\n\t"
        "1: .word 0x024d0c44\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_capture(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n\t"
        "bl pro_uhd_hfr_record60\n\t"
        "cmp r0, #0\n\t"
        "pop {r0-r3, ip, lr}\n\t"
        "beq 1f\n\t"
        /* r4 is the callback status. 0x024B8CC0 treats 0 as a completed frame. */
        "cmp r4, #0\n\t"
        "bne 1f\n\t"
        "push {r4, lr}\n\t"
        "mov r0, r6\n\t"
        "mov r1, r7\n\t"
        "bl pro_uhd_hfr_capture_advance\n\t"
        "cmp r0, #0\n\t"
        "pop {r4, lr}\n\t"
        "bxne lr\n\t"
        "1:\n\t"
        "ldr pc, 2f\n\t"
        "2: .word 0x024d360c\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_meta(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n\t"
        "bl pro_uhd_hfr_record60\n\t"
        "cmp r0, #0\n\t"
        "pop {r0-r3, ip, lr}\n\t"
        "bxne lr\n\t"
        "ldr pc, 1f\n\t"
        "1: .word 0x024d849c\n\t");
}

__attribute__((naked)) void pro_uhd_hfr_from_id(uint32_t id) {
    __asm__ volatile(
        "movw r3, #0x79b8\n\t"
        "movt r3, #0x0351\n\t"
        "ldrb r3, [r3, #0x5bc]\n\t"
        "cmp r3, #0\n\t"
        "bxeq lr\n\t"
        "push {r4-r10, fp, lr}\n\t"
        "add fp, sp, #0x20\n\t"
        "sub sp, sp, #0x9c\n\t"
        "mov r5, r0\n\t"
        "ldr pc, 1f\n\t"
        "1: .word 0x024d84c0\n\t");
}
