/* SPDX-License-Identifier: GPL-2.0-only
 * Optional recording diagnostics (--record-probe). Every wrapper calls the
 * stock function once and returns its result unchanged. */
#include "pro_recdiag.h"
#include "pro_gate_table.h"

#define R8(a)  (*(const volatile uint8_t *)(uintptr_t)(a))
#define R32(a) (*(const volatile uint32_t *)(uintptr_t)(a))
#define CALL(a, r, ...) ((r (*)(__VA_ARGS__))(uintptr_t)(a))
#define D g_pro_recdiag
enum { TICKS = 0x0005c104u, SECONDS_USED = 0x02fcf948u };

volatile ProRecDiag g_pro_recdiag;

void pro_recdiag_reset(void) {
    volatile uint32_t *p = (volatile uint32_t *)(void *)&D;
    D.active = 0u;
    for (uint32_t i = 1; i < sizeof(ProRecDiag) / 4u; ++i) p[i] = 0u;
    if (pro_gate_selected((const uint8_t *)(uintptr_t)PRO_GATE_BLOCK) == PRO_GATE_TABLE_FULL ||
        pro_gate_selected((const uint8_t *)(uintptr_t)PRO_GATE_BLOCK) == PRO_GATE_TABLE_FULL_45)
        D.active = 1u;
}

void pro_recdiag_note(uint32_t reason) {
    if (!D.active) return;
    D.last = reason;
    uint32_t none = 0u;
    (void)__atomic_compare_exchange_n(&D.first, &none, reason, 0, __ATOMIC_RELAXED, __ATOMIC_RELAXED);
}

static void queue(void) {
    uint32_t n = R32(SECONDS_USED);
    if (n > D.queue) D.queue = n;
}

void pro_recdiag_frame(uint32_t used, uint32_t copied) {
    if (!D.active) return;
    if (copied) ++D.frames;
    if (used > D.peak) D.peak = used;
    queue();
}

extern uint32_t pro_movie_raw_space(uint32_t rec);

uint32_t pro_recdiag_check(uint32_t rec) {
    uint32_t r = pro_movie_raw_space(rec);
    pro_recdiag_space(rec, r);
    return r;
}

void pro_recdiag_space(uint32_t rec, uint32_t result) {
    if (!D.active) return;
    uint32_t file = R32(rec + 0x7674u), c = R32(rec + 0x7678u);
    uint64_t need = ((uint64_t)R32(rec + 0xc8dcu) + R32(c + 0xe8u) + 0x1ffu) & ~511ull;
    uint64_t limit = (uint64_t)R32(file + 0x123bcu) << 32 | R32(file + 0x123b8u);
    uint64_t put = (uint64_t)R32(file + 0x12444u) << 32 | R32(file + 0x12440u);
    uint64_t left = limit > put ? limit - put : 0u;
    /* Remaining allowance in units of 100 MiB. */
    D.remaining = left >> 32 >= 1024u ? 9999u : (uint32_t)(left >> 20) / 100u;
    queue();
    if (!result) pro_recdiag_note(need > R32(c + 0xa0u) ? RECDIAG_BUFFER : RECDIAG_CARD);
}

uint32_t pro_recdiag_encoder(uint32_t rec) {
    uint32_t r = CALL(0x02330d48u, uint32_t, uint32_t)(rec);
    if (!r) pro_recdiag_note(RECDIAG_ENCODER);
    return r;
}

void pro_recdiag_queue(void) {
    if (D.active) { queue(); pro_recdiag_note(RECDIAG_QUEUE); }
    CALL(0x0232ff00u, void, void)();
}

uint32_t pro_recdiag_time(uint32_t rec) {
    uint32_t r = CALL(0x02333650u, uint32_t, uint32_t)(rec);
    if (r) pro_recdiag_note(RECDIAG_TIME);
    return r;
}

uint32_t pro_recdiag_file_end(uint32_t rec) {
    uint32_t r = CALL(0x0233318cu, uint32_t, uint32_t)(rec);
    if (r) pro_recdiag_note(RECDIAG_FILE_END);
    return r;
}

uint32_t pro_recdiag_drop(void) {
    uint32_t r = CALL(0x02332fe4u, uint32_t, void)();
    if (D.active) {
        ++D.drops;
        if (r) pro_recdiag_note(RECDIAG_DROPS);
    }
    return r;
}

static void write_result(uint32_t r) {
    if (!D.active || !r) return;
    if (!D.write_error) D.write_error = r;
    pro_recdiag_note(RECDIAG_WRITE);
}

uint32_t pro_recdiag_second(uint32_t rec) {
    if (D.active) D.stage = 1u;
    uint32_t r = CALL(0x0233b7d4u, uint32_t, uint32_t)(rec);
    write_result(r);
    if (D.active) D.stage = 2u;
    return r;
}

uint32_t pro_recdiag_final(uint32_t rec) {
    if (D.active) D.stage = 3u;
    uint32_t r = CALL(0x0233baf0u, uint32_t, uint32_t)(rec);
    write_result(r);
    if (D.active) D.stage = 4u;
    return r;
}

uint32_t pro_recdiag_media(uint32_t rec, uint32_t address, uint32_t length) {
    uint32_t active = D.active, start = R32(TICKS);
    if (active) {
        D.write_start = start;
        __atomic_add_fetch(&D.pending, 1u, __ATOMIC_RELAXED);
    }
    uint32_t r = CALL(0x0233ad4cu, uint32_t, uint32_t, uint32_t, uint32_t)(rec, address, length);
    if (active && D.active) {
        uint32_t t = R32(TICKS) - start;
        if (t > D.write_max) D.write_max = t;
        ++D.writes;
        __atomic_sub_fetch(&D.pending, 1u, __ATOMIC_RELAXED);
        write_result(r);
    }
    return r;
}
