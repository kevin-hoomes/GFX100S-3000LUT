/* SPDX-License-Identifier: GPL-2.0-only
 * GFX100S 2.13. Loads the 4:3 movie table while no movie pool is open.
 * Stock builds and clears its pools in 0x0232CC1C under semaphore 0x82. The
 * table changes only there, so no pool is ever built from half a table. */
#include "pro_gate_table.h"
#ifdef PRO_RECDIAG
#include "pro_recdiag.h"
#endif

#define R32(a) (*(const volatile uint32_t *)(uintptr_t)(a))
#define R16(a) (*(const volatile uint16_t *)(uintptr_t)(a))
#define R8(a) (*(const volatile uint8_t *)(uintptr_t)(a))
enum {
    TAIL=0x0089e101, ROW_FULL=0x20, ROW=0x21, ROW_75P=0x20, OWNER=0x02a449f8, TRANSITION=0x02d6a7b4,
    UI_RECORD=0x02d6a83e, WARN_WRITE_MOVIE=37
};

typedef uint32_t Word[4]; /* address, stock, new, optional nonzero FULL override */
static const Word k_small[] = {
#include "pro_movie_words_size.inc"
};
/* Keep the expanded pool descriptors in the slot's read-only room. */
static const Word k_full[] __attribute__((section(".rodata.pro_room.gate_full"))) = {
#ifdef PRO_MONITOR_43
#include "pro_cinema_full.inc"
#else
#include "pro_movie_words_full.inc"
#endif
};
static const Word k_shared[] = {
#ifdef PRO_MONITOR_43
#include "pro_cinema_pair.inc"
#include "pro_movie_words_raw.inc"
#else
#include "pro_gate_words.inc"
#include "pro_movie_words_raw.inc"
#include "pro_movie_words_rates.inc"
#endif
};
static const Word k_fast[] = {
#include "pro_movie_words_hfr75.inc"
};
#ifdef PRO_MONITOR_43
static const Word k_cinema[] = {
#include "pro_cinema_words.inc"
};
#endif
/* The FULL-only run precedes the shared run so the latter can check the
 * right RAW addresses without trusting the current menu selection. */
#define SET(s) (1u << PRO_GATE_TABLE_##s)
#define RUN(words, sets) {words, sizeof(words)/sizeof(Word), sets}
enum { FULL_RUN = 1, FAST_RUN = 3, CINEMA_RUN = 4 };
static const struct { const Word *words; uint16_t n, sets; } k_runs[] = {
    RUN(k_small, SET(43)), [FULL_RUN] = RUN(k_full, SET(FULL)),
    RUN(k_shared, SET(43) | SET(FULL)), [FAST_RUN] = RUN(k_fast, SET(HFR75)),
#ifdef PRO_MONITOR_43
    [CINEMA_RUN] = RUN(k_cinema, SET(43) | SET(FULL))
#endif
};
enum { RUNS = sizeof k_runs / sizeof k_runs[0] };
_Static_assert(sizeof(ProGateTable) == 28, "status ABI");
ProGateTable g_pro_gate_table = {.version = 3};

/* Movie mode and 16:9 only. 4:3 stands on 4K at 23.98, 24, 25 or 29.97p
 * (items 0 to 3), 75p on Full HD at 59.94p (item 5). 3840 x 2880 stops at 24p,
 * where the encoder does what stock DCI 4K at 29.97p asks of it. */
static uint32_t chosen(const uint8_t *b) {
    uint32_t rate = pro_movie_rate(b);
    if (b[0] != 44 || b[0x70] != 2) return PRO_GATE_TABLE_STOCK;
#ifdef PRO_UHD_HFR
    if (b[0x6c] == 8 && R8(TAIL) == 0) {
        if (rate == 4) return PRO_GATE_TABLE_UHD50;
        if (rate == 5) return PRO_GATE_TABLE_UHD60;
    }
#endif
    if (R8(TAIL) == ROW)
        return b[0x6c] == 8 && rate <= PRO_GATE_43_LAST ? PRO_GATE_TABLE_43 : PRO_GATE_TABLE_STOCK;
    if (R8(TAIL) == ROW_FULL)
        return b[0x6c] == 8 && rate <= PRO_GATE_FULL_LAST ? PRO_GATE_TABLE_FULL : PRO_GATE_TABLE_STOCK;
    return R8(TAIL) == 0 && R8(TAIL+1) == ROW_75P && b[0x6c] == 7 && rate == 5
           ? PRO_GATE_TABLE_HFR75 : PRO_GATE_TABLE_STOCK;
}

/* Sizes this build was made with. The others are never loaded, whatever a saved byte says. */
enum { BUILT = 1u << PRO_GATE_TABLE_STOCK
#ifdef PRO_OPEN_GATE
    | 1u << PRO_GATE_TABLE_43
#endif
#ifdef PRO_OPEN_GATE_FULL
    | 1u << PRO_GATE_TABLE_FULL
#endif
#ifdef PRO_FHD75
    | 1u << PRO_GATE_TABLE_HFR75
#endif
#ifdef PRO_UHD_HFR
    | 1u << PRO_GATE_TABLE_UHD50 | 1u << PRO_GATE_TABLE_UHD60
#endif
};
uint32_t pro_gate_selected(const uint8_t *b) {
    uint32_t set = chosen(b);
    return BUILT >> set & 1u ? set : PRO_GATE_TABLE_STOCK;
}

/* 2.13 0x0232C3D0 chooses selector 3 or 4 for size 8 and stored rates
 * 5/6. 0x0232C4B8 maps those to pools 3/4, not the 4:3 pool (6). */
uint32_t pro_gate_for_pool(uint32_t mode) {
    uint32_t want = pro_gate_selected((const uint8_t *)(uintptr_t)PRO_GATE_BLOCK);
#ifdef PRO_UHD_HFR
    if (want == PRO_GATE_TABLE_UHD50 || want == PRO_GATE_TABLE_UHD60)
        return mode == 3u || mode == 4u ? want : PRO_GATE_TABLE_STOCK;
#endif
    return want && mode == (want == PRO_GATE_TABLE_HFR75 ? 0u : 6u) ? want : PRO_GATE_TABLE_STOCK;
}

static uint32_t active_word(const Word w, uint32_t on) {
    return (on & (1u << FULL_RUN)) && w[3] ? w[3] : w[2];
}

#ifdef PRO_MONITOR_43
/* 4:3 standby and Full HD 75p change some of the same standby sensor words.
 * The two sets are never loaded together. */
static __attribute__((noinline)) const uint32_t *other_mode_word(unsigned r, uint32_t a) {
    if (a != 0x0274c0e8u && a != 0x0283f054u && a - 0x0275b7a0u > 0x28u) return 0;
    unsigned o;
    if (r == FAST_RUN) o = CINEMA_RUN;
    else if (r == CINEMA_RUN) o = FAST_RUN;
    else return 0;
    for (unsigned i = 0; i < k_runs[o].n; ++i)
        if (k_runs[o].words[i][0] == a) return k_runs[o].words[i];
    return 0;
}
#endif

/* Which runs hold their new words. Bit RUNS is set if one holds neither. */
static uint32_t runs_on(uint32_t hfr) {
    uint32_t on = 0;
    for (unsigned r = 0; r < RUNS; ++r) {
        unsigned old = 0, new = 0;
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = k_runs[r].words[i];
#ifdef PRO_UHD_HFR
            /* Already checked against the complete active UHD set. */
            if (hfr && pro_uhd_hfr_shared(w[0])) { ++old; continue; }
#else
            (void)hfr;
#endif
            uint32_t v = R32(w[0]);
#ifdef PRO_MONITOR_43
            const uint32_t *other = other_mode_word(r, w[0]);
            if (other) {
                /* Each set has a marker that the other never changes. */
                unsigned owner_other = r == FAST_RUN
                    ? R32(0x025170f4u) == 0x83a03001u
                    : R32(k_fast[0][0]) == k_fast[0][2];
                if (owner_other && v == other[2]) {
                    ++old;
                    continue;
                }
            }
#endif
            old += v == w[1];
            new += v == active_word(w, on);
        }
        if (new == k_runs[r].n) on |= 1u << r;
        else if (old != k_runs[r].n) on |= 1u << RUNS;
    }
    return on;
}

static uint32_t runs_of(uint32_t set) {
    uint32_t on = 0;
    for (unsigned r = 0; r < RUNS; ++r) on |= (k_runs[r].sets >> set & 1u) << r;
    return on;
}

uint32_t pro_gate_table_loaded(void) {
    uint32_t hfr = 0;
#ifdef PRO_UHD_HFR
    hfr = pro_uhd_hfr_check();
    if (hfr == PRO_GATE_TABLE_MIXED) return hfr;
#endif
    uint32_t on = runs_on(hfr);
    if (hfr) return on == 0 ? hfr : PRO_GATE_TABLE_MIXED;
    for (unsigned s = 0; s < PRO_GATE_TABLE_UHD50; ++s)
        if (on == runs_of(s)) return s;
    return PRO_GATE_TABLE_MIXED;
}

/* The tables and a few code words are read-only to stock. Same method as the
 * word patcher at 0x0089F334, but without its request block, which USB uses. */
static void store(uint32_t set) {
    uint32_t on = runs_of(set);
    uint32_t cpsr, dacr;
    __asm__ volatile("mrs %0, cpsr\n cpsid if\n mrc p15, 0, %1, c3, c0, 0\n"
                     "mcr p15, 0, %2, c3, c0, 0\n isb" : "=&r"(cpsr), "=&r"(dacr) : "r"(~0u) : "memory");
    for (unsigned r = 0; r < RUNS; ++r)
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = k_runs[r].words[i];
#ifdef PRO_UHD_HFR
            if (set >= PRO_GATE_TABLE_UHD50 && pro_uhd_hfr_shared(w[0])) continue;
#endif
            uint32_t v = (on >> r & 1u) ? active_word(w, on) : w[1];
#ifdef PRO_MONITOR_43
            if (!(on >> r & 1u) && other_mode_word(r, w[0]) &&
                (on >> (r == FAST_RUN ? CINEMA_RUN : FAST_RUN) & 1u)) continue;
#endif
            if (R32(w[0]) == v) continue;
            *(volatile uint32_t *)(uintptr_t)w[0] = v;
            __asm__ volatile("dmb sy\n mcr p15, 0, %0, c7, c10, 1" : : "r"(w[0]) : "memory");
        }
#ifdef PRO_UHD_HFR
    pro_uhd_hfr_store(set);
#endif
    __asm__ volatile("dsb sy\n mcr p15, 0, %1, c3, c0, 0\n isb\n msr cpsr_c, %0\n"
                     /* Some words are instructions. Drop them from all four cores. */
                     "mcr p15, 0, %2, c7, c1, 0\n mcr p15, 0, %2, c7, c1, 6\n dsb sy\n isb"
                     : : "r"(cpsr), "r"(dacr), "r"(0) : "memory");
}

/* Only call with every movie pool closed, inside the stock pool lock. A word
 * that is neither value is not ours: leave everything, and recording refuses. */
uint32_t pro_gate_table_set(uint32_t want) {
    ProGateTable *s = &g_pro_gate_table;
    uint32_t have = pro_gate_table_loaded();
    if (want >= PRO_GATE_TABLE_SETS || !(BUILT & (1u << want))) return 0;
    if (have == want) return 1;
#ifdef PRO_UHD_HFR
    if (pro_uhd_hfr_check() == PRO_GATE_TABLE_MIXED) {
        ++s->failures;
        return 0;
    }
#endif
    for (unsigned r = 0; r < RUNS; ++r) {
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = k_runs[r].words[i];
#ifdef PRO_UHD_HFR
            if ((have == PRO_GATE_TABLE_UHD50 || have == PRO_GATE_TABLE_UHD60) &&
                pro_uhd_hfr_shared(w[0])) continue;
#endif
            uint32_t v = R32(w[0]);
#ifdef PRO_MONITOR_43
            const uint32_t *other = other_mode_word(r, w[0]);
            if (other && v == other[2]) continue;
#endif
            if (v != w[1] && v != w[2] && !(have == PRO_GATE_TABLE_FULL && w[3] && v == w[3])) {
                ++s->failures;
                return 0;
            }
        }
    }
    store(want);
    if (pro_gate_table_loaded() != want) {
        ++s->failures;
        return 0;
    }
    ++*(want ? &s->loads : &s->restores);
    return 1;
}

/* 0x0232CC9C. Stock has just emptied the pools. */
uint32_t pro_gate_pools_closed(uint32_t mode) {
    uint32_t r = ((uint32_t (*)(uint32_t))(uintptr_t)0x02294b78)(mode);
    (void)pro_gate_table_set(0);
    return r;
}

/* Stock keeps standby open when only this row changes. Ask its own restart
 * rule for one restart per disagreement. g_frame limits the answer to the
 * call that asked: the rule must run on the same stack, below this frame. */
static uint32_t asked, fired;
static uintptr_t g_frame;

/* 0x02281A1C. New parameters arrived. asked holds the wanted table + 1. */
uint32_t pro_gate_params(const uint8_t *before, const uint8_t *after, uint32_t id, void *work) {
    typedef uint32_t (*Evaluate)(const uint8_t *, const uint8_t *, uint32_t, void *);
    uint32_t want = pro_gate_selected(after), mine = 0;
    if (pro_gate_table_loaded() == want) asked = 0;
    else if (asked != want+1u && R8(OWNER) == 1 && R8(TRANSITION) == 2 && !R16(UI_RECORD)) {
        mine = 1;
        fired = 0;
        __atomic_store_n(&g_frame, (uintptr_t)__builtin_frame_address(0), __ATOMIC_RELEASE);
    }
    uint32_t r = ((Evaluate)(uintptr_t)0x0225d2e0)(before, after, id, work);
    if (mine) {
        __atomic_store_n(&g_frame, 0, __ATOMIC_RELEASE);
        if (fired) asked = want+1u;
    }
    return r;
}

/* 0x02280E28, inside the stock restart rule. Both blocks are movie mode and
 * standby is on. The evaluator reads this rule twice. */
uint32_t pro_gate_rule(const uint8_t *before, const uint8_t *after) {
    uint32_t r = ((uint32_t (*)(const uint8_t *, const uint8_t *))(uintptr_t)0x022bc1ec)(before, after);
    uintptr_t frame = __atomic_load_n(&g_frame, __ATOMIC_ACQUIRE);
    uintptr_t here = (uintptr_t)__builtin_frame_address(0);
    if (frame && here < frame && frame-here < 4096u) {
        if (!fired) {
            fired = 1;
            if (r != 1) ++g_pro_gate_table.forced;
        }
        r = 1;
    }
    return r;
}

/* Independent of the restart. Record only when the loaded table fits both
 * the settings on screen and the settings the camera is running. */
static uint32_t rec_allowed(void) {
    uint32_t have = pro_gate_table_loaded();
    uint32_t ui = pro_gate_selected((const uint8_t *)(uintptr_t)PRO_GATE_UI_BLOCK);
    uint32_t run = pro_gate_selected((const uint8_t *)(uintptr_t)PRO_GATE_BLOCK);
    if (have == ui && have == run) return 1;
    g_pro_gate_table.last = have | ui << 8 | run << 16;
    ++g_pro_gate_table.refused;
    return 0;
}

/* 0x01F83014 and 0x01F830E8, the only two UI steps that start a recording.
 * Refuse as the stock card check does: raise the warning and send nothing. */
uint32_t pro_gate_rec_start(void) {
    volatile uint16_t *state = (volatile uint16_t *)(uintptr_t)UI_RECORD;
    if (rec_allowed()) {
#ifdef PRO_RECDIAG
        pro_recdiag_reset();
#endif
        *state = 2;
        return ((uint32_t (*)(void))(uintptr_t)0x020bb544)();
    }
    *state = 0;
    ((void (*)(uint32_t))(uintptr_t)0x02126bb0)(WARN_WRITE_MOVIE);
    return 0;
}

/* 0x0220A4FC, the service command that bypasses the UI. */
uint32_t pro_gate_rec_send(const void *request) {
    if (!rec_allowed()) return ~0u;
#ifdef PRO_RECDIAG
    pro_recdiag_reset();
#endif
    return ((uint32_t (*)(const void *))(uintptr_t)0x021f6a0c)(request);
}
