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
    TAIL=0x0089e101, ROW_FULL=0x20, ROW=0x21, ROW_32K=0x22, ROW_75P=0x20, OWNER=0x02a449f8, TRANSITION=0x02d6a7b4,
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
#ifdef PRO_GATE_43_60
/* 2880 x 2160 at 59.94p: request 208 reads the whole 4:3 sensor, 3882 x 1456.
 * 72 MHz / 798 clocks / 1504 lines = 59.99 fps. */
static const Word k_fast43[] = {
    {0x0275b71cu, 0x00030003u, 0x00060003u}, /* geometry 4 sampling */
    {0x0275b720u, 0x00000303u, 0x00000603u}, /* geometry 4 sampling */
    {0x0275b728u, 0x12000400u, 0x14000400u}, /* geometry 4 */
    {0x0275b758u, 0x03030003u, 0x06030006u}, /* geometry 5 sampling */
    {0x0283dcf0u, 1502u, 1504u},
    {0x0283dcf4u, 1502u, 1504u},
    {0x0283dd00u, 1502u, 1504u},
    {0x0283dd04u, 60070u, 59990u},
};
enum { FAST43_FIXED = sizeof k_fast43 / sizeof k_fast43[0] };
#endif
/* The FULL-only run precedes the shared run so the latter can check the
 * right RAW addresses without trusting the current menu selection. */
#define SET(s) (1u << PRO_GATE_TABLE_##s)
#ifdef PRO_GATE_43_60
#define FAST43_SET SET(43_60)
#else
#define FAST43_SET 0u
#endif
#define RUN(words, sets) {words, sizeof(words)/sizeof(Word), sets}
enum { SHARED_RUN = 2, FULL_RUN = 1, FAST_RUN = 3, CINEMA_RUN = 4, FAST43_RUN = 5 };
static const struct { const Word *words; uint16_t n, sets; } k_runs[] = {
    RUN(k_small, SET(43) | FAST43_SET), [FULL_RUN] = RUN(k_full, SET(FULL)),
    /* 3840 x 2880 at 59.94p keeps the FULL output pool and adds the request 208 runs. */
    RUN(k_shared, SET(43) | SET(FULL) | FAST43_SET), [FAST_RUN] = RUN(k_fast, SET(HFR75)),
#ifdef PRO_MONITOR_43
    [CINEMA_RUN] = RUN(k_cinema, SET(43) | SET(FULL) | FAST43_SET)
#ifdef PRO_GATE_43_60
    , [FAST43_RUN] = {k_fast43, FAST43_FIXED + 16u, SET(43_60)}
#endif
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
    if (R8(TAIL) == ROW) {
#ifdef PRO_GATE_43_60
        if (b[0x6c] == 8 && rate == 5u) return PRO_GATE_TABLE_43_60;
#endif
        return b[0x6c] == 8 && rate <= PRO_GATE_43_LAST ? PRO_GATE_TABLE_43 : PRO_GATE_TABLE_STOCK;
    }
    if (R8(TAIL) == ROW_FULL) {
#ifdef PRO_GATE_43_60
        if (b[0x6c] == 8 && rate == 5u) return PRO_GATE_TABLE_FULL;
        if (b[0x6c] == 8 && rate == 4u) return PRO_GATE_TABLE_FULL_45;
#endif
        return b[0x6c] == 8 && rate <= PRO_GATE_FULL_LAST ? PRO_GATE_TABLE_FULL : PRO_GATE_TABLE_STOCK;
    }
#ifdef PRO_GATE_43_60
    /* 3200 x 2400 follows 2880 x 2160: 23.98 to 29.97p, and 59.94p. */
    if (R8(TAIL) == ROW_32K) {
        if (b[0x6c] == 8 && rate == 5u) return PRO_GATE_TABLE_32K_60;
        return b[0x6c] == 8 && rate <= PRO_GATE_43_LAST ? PRO_GATE_TABLE_32K : PRO_GATE_TABLE_STOCK;
    }
#endif
    return R8(TAIL) == 0 && R8(TAIL+1) == ROW_75P && b[0x6c] == 7 && rate == 5
           ? PRO_GATE_TABLE_HFR75 : PRO_GATE_TABLE_STOCK;
}

/* Sizes this build was made with. The others are never loaded, whatever a saved byte says. */
enum { BUILT = 1u << PRO_GATE_TABLE_STOCK
#ifdef PRO_OPEN_GATE
    | 1u << PRO_GATE_TABLE_43
#endif
#ifdef PRO_GATE_43_60
    | 1u << PRO_GATE_TABLE_43_60
#endif
#ifdef PRO_OPEN_GATE_FULL
    | 1u << PRO_GATE_TABLE_FULL
#endif
#ifdef PRO_GATE_43_60
    | 1u << PRO_GATE_TABLE_FULL_45
    | 1u << PRO_GATE_TABLE_32K | 1u << PRO_GATE_TABLE_32K_60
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
#ifdef PRO_GATE_43_60
    /* Keep the pools that stock uses for size 8 at high frame rates. */
    if (want == PRO_GATE_TABLE_43_60)
        return mode == 3u || mode == 4u ? want : PRO_GATE_TABLE_STOCK;
#endif
#ifdef PRO_GATE_43_60
    if (pro_gate_is_32k(want))
        return mode == 6u ? want : PRO_GATE_TABLE_STOCK;
#endif
    return want && mode == (want == PRO_GATE_TABLE_HFR75 ? 0u : 6u) ? want : PRO_GATE_TABLE_STOCK;
}

#ifdef PRO_UHD_HFR
static uint32_t is_uhd(uint32_t set) {
    return set == PRO_GATE_TABLE_UHD50 || set == PRO_GATE_TABLE_UHD60;
}
#endif

#ifdef PRO_GATE_43_60
enum { FAST43_BIT = 1u << 31 };

/* 39.99 fps: 72 MHz / 798 clocks / 2256 lines. The 50p movie rows, the
 * recorder count and the MVE rate follow 40 fps only while this set
 * is loaded. Aspect 2 is the row the 4:3 encoder lookup uses. */
static const Word k_rate45[] __attribute__((section(".rodata.pro_room.gate_45"))) = {
    {0x0283dcf0u, 1504u, 2256u},
    {0x0283dcf4u, 1504u, 2256u},
    {0x0283dd00u, 1504u, 2256u},
    {0x0283dd04u, 59990u, 40000u},
    {0x0233b578u, 0xe3a01832u, 0xe3a01828u}, /* MVE 50 -> 40 */
    {0x0233cf1cu, 0xe3a00032u, 0xe3a00028u}, /* recorder pictures 50 -> 40 */
    {0x028dd120u, 0x13880001u, 0x0fa00001u},
    {0x028dd144u, 0x0000c350u, 0x00009c40u},
    {0x028dd148u, 0x0000c350u, 0x00009c40u},
    {0x028dd150u, 0x00000032u, 0x00000028u},
    {0x028dd160u, 0x13880002u, 0x0fa00002u},
    {0x028dd184u, 0x0000c350u, 0x00009c40u},
    {0x028dd188u, 0x0000c350u, 0x00009c40u},
    {0x028dd190u, 0x00000032u, 0x00000028u},
    {0x028dd1a0u, 0x13880003u, 0x0fa00003u},
    {0x028dd1c4u, 0x0000c350u, 0x00009c40u},
    {0x028dd1c8u, 0x0000c350u, 0x00009c40u},
    {0x028dd1d0u, 0x00000032u, 0x00000028u},
};
enum { RATE45_N = sizeof k_rate45 / sizeof k_rate45[0] };
/* Settings frame-rate row for stock 50p, in the packed menu arena.
 * The four unused words after the detail hold the 40P text while it is shown. */
enum { RATE45_PROP = 0x00873cb8u, RATE45_TEXT = RATE45_PROP + 16u };

static uint32_t rate45_timing(uint32_t address, uint32_t value) {
    return (address == 0x0283dcf0u || address == 0x0283dcf4u || address == 0x0283dd00u) ? value == 2256u
         : address == 0x0283dd04u && value == 40000u;
}

static void rate45_write(uint32_t address, uint32_t value) {
    if (R32(address) == value) return;
    *(volatile uint32_t *)(uintptr_t)address = value;
    __asm__ volatile("dmb sy\n mcr p15, 0, %0, c7, c10, 1" : : "r"(address) : "memory");
}

static __attribute__((noinline, section(".text.pro_room.gate_45"))) void rate45_apply(uint32_t on) {
    for (unsigned i = 0; i < RATE45_N; ++i) {
        const uint32_t *w = k_rate45[i];
        /* Leaving 40p for 59.94p has already written the 59.94 timing. */
        if (!on && R32(w[0]) != w[2]) continue;
        rate45_write(w[0], on ? w[2] : w[1]);
    }
}

/* The redirected frame-rate list keeps the stock 50P icons. Point that row
 * at 40P while 3840 x 2880 is selected, including its slower rates. */
static __attribute__((noinline, section(".text.pro_room.gate_45"))) void rate45_label(uint32_t on) {
    uint32_t rail = R32(RATE45_PROP + 4u);
    if (R32(RATE45_PROP) != 0x981u) return;
    if (on) {
        if (rail != 0xff000b0bu && rail != RATE45_TEXT) return;
        rate45_write(RATE45_TEXT, 0x00503034u); /* "40P" */
        rate45_write(RATE45_PROP + 4u, RATE45_TEXT);
        rate45_write(RATE45_PROP + 8u, RATE45_TEXT);
        rate45_write(RATE45_PROP + 12u, RATE45_TEXT);
    } else if (rail == RATE45_TEXT) {
        rate45_write(RATE45_PROP + 4u, 0xff000b0bu);
        rate45_write(RATE45_PROP + 8u, 0xff000b0cu);
        rate45_write(RATE45_PROP + 12u, 0x983u);
        rate45_write(RATE45_TEXT, 0u);
    }
}

static uint32_t fast43_wanted(uint32_t set) {
    return set == PRO_GATE_TABLE_43_60 || set == PRO_GATE_TABLE_FULL_45 ||
           set == PRO_GATE_TABLE_32K_60 ||
           (set == PRO_GATE_TABLE_FULL &&
            pro_movie_rate((const uint8_t *)(uintptr_t)PRO_GATE_BLOCK) == 5u);
}

/* 3200 and 2400 replace the 4:3 size words after the FULL pool is in place.
 * 0x0175a638 belongs to the 2880 x 2160 run, so a 3200 there still counts as stock. */
enum { SIZE32_W0 = 0x0175a630u, SIZE32_W1 = 0x0175a638u, SIZE32_H0 = 0x0175a930u, SIZE32_H1 = 0x0175a938u };

static uint32_t size32_value(uint32_t address, uint32_t value) {
    return (address == SIZE32_W0 || address == SIZE32_W1) ? value == 3200u
         : (address == SIZE32_H0 || address == SIZE32_H1) && value == 2400u;
}

static __attribute__((noinline, section(".text.pro_room.gate_45"))) void size32_apply(uint32_t on) {
    static const uint32_t addr[] = {SIZE32_W0, SIZE32_W1, SIZE32_H0, SIZE32_H1};
    static const uint32_t stock[] = {0u, 3840u, 0u, 2160u};
    for (unsigned i = 0; i < 4u; ++i) {
        uint32_t want = i < 2u ? 3200u : 2400u, value = R32(addr[i]);
        if (on) rate45_write(addr[i], want);
        else if (value == want) rate45_write(addr[i], stock[i]);
    }
}

/* Requests 91 to 106 keep the 4:3 frontend. Only the 59.94p tick changes,
 * so the recorder still takes the high-frame-rate path. */
static const uint32_t *run_word(unsigned r, unsigned i, uint32_t *tmp) {
    if (r != FAST43_RUN || i < FAST43_FIXED) return k_runs[r].words[i];
    uint32_t q = i - FAST43_FIXED;
    static const uint8_t timing[4] = {8, 6, 5, 5};
    uint32_t base = q < 8u ? 0xa006u : 0xb006u;
    tmp[0] = 0x028de98cu + (91u + q) * 12u + 4u;
    tmp[1] = base | (uint32_t)timing[q & 3u] << 16;
    tmp[2] = base | 12u << 16;
    tmp[3] = 0;
    return tmp;
}

static uint32_t uhd_owns(unsigned r, uint32_t a) {
#ifdef PRO_UHD_HFR
    if (r == FAST43_RUN) {
        uint32_t q = a - (0x028de98cu + 91u * 12u);
        return q < 16u * 12u;
    }
    return pro_uhd_hfr_shared(a);
#else
    (void)r; (void)a;
    return 0;
#endif
}

static __attribute__((noinline)) uint32_t fast43_value(const uint32_t *w, uint32_t full) {
    uint32_t a = w[0], v = full && w[3] ? w[3] : w[2];
    /* Request 208 fits stock UHD RAW slots. Keep both address lists and
     * the publisher's capacity calculation in sync. At 59.94p the handoff
     * resolves an address to its FIRST slot: 6..9 must not alias 0..3. */
    if (a - 0x027445b8u < 10u * 8u || a - 0x02725320u < 10u * 48u ||
        a - 0x0232c734u < 8u) return w[1];
    if (a - 0x0275b6f4u < 116u) {
        /* Copy geometry 10 of request 208 into both recording geometries. */
        uint32_t off = a - 0x0275b6f4u, out = 0;
        for (unsigned b = 0; b < 4u; ++b, ++off) {
            uint32_t field = off >= 58u ? off - 58u : off;
            out |= (uint32_t)R8(0x0275b60cu + 58u * 10u + field) << (8u * b);
        }
        return out;
    }
    uint32_t roi = a - 0x02736ab8u;
    if (roi < 0x240u) {
        if (roi >= 0x120u) roi -= 0x120u;
        unsigned k = (roi >> 2) % 6u;
        return roi < 264u && (k == 1u || k == 4u || k == 5u) ? v >> 1 : v;
    }
    uint32_t sensor = a - 0x0283ee98u;
    if (sensor - 81u * 4u < 5u * 4u || sensor - 91u * 4u < 16u * 4u)
        return (v & ~0xffu) | 0x32u;
    uint32_t front = a - 0x0274bbb4u;
    if (front - 81u * 12u < 26u * 12u && front % 12u == 0u)
        return (v & ~0xffu) | 10u;
    uint32_t win = a - (0x0275b1ecu + 4u * 32u);
    if (win < 64u) {
        switch (win & 31u) {
        case 8: return 16u;
        case 20: return 32u;
        case 24: return 1456u;
        }
    }
    if (a == 0x022acc78u) return 0xe30032d8u;       /* first strip 728 */
    if (a == 0x022acc7cu) return 0xe30002d8u;       /* second strip 728 */
    if (a == 0x0236df48u || a == 0x0236df50u) return 0xe3a00019u; /* ISP row 25 */
    return v;
}
#define RUN_WORD(r, i) run_word(r, i, tmp)
#define UHD_OWNS(r, a) uhd_owns(r, a)
#else
#define RUN_WORD(r, i) k_runs[r].words[i]
#define UHD_OWNS(r, a) pro_uhd_hfr_shared(a)
#endif

static uint32_t active_word(const Word w, uint32_t on) {
    return (on & (1u << FULL_RUN)) && w[3] ? w[3] : w[2];
}

#ifdef PRO_GATE_43_60
static uint32_t raw_list_word(uint32_t a) {
    return a - 0x027445b8u < 10u * 8u || a - 0x02725320u < 10u * 48u ||
           a - 0x0232c734u < 8u;
}

static uint32_t run_active_word(unsigned r, const uint32_t *w, uint32_t on) {
    /* Request 208 keeps the stock UHD RAW lists, including the high words
     * that the FULL table would otherwise clear. */
    if ((on & FAST43_BIT) && raw_list_word(w[0])) return w[1];
    if (r == SHARED_RUN && (on & FAST43_BIT)) return fast43_value(w, on & (1u << FULL_RUN));
    return active_word(w, on);
}
#define ACTIVE(r, w, on) run_active_word(r, w, on)
#else
#define ACTIVE(r, w, on) active_word(w, on)
#endif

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
#ifdef PRO_GATE_43_60
    uint32_t tmp[4];
    uint32_t fast = R32(0x0236df48u) == 0xe3a00019u ? FAST43_BIT : 0u;
#endif
    for (unsigned r = 0; r < RUNS; ++r) {
        unsigned old = 0, new = 0;
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = RUN_WORD(r, i);
#ifdef PRO_UHD_HFR
            /* Already checked against the complete active UHD set. */
            if (hfr && UHD_OWNS(r, w[0])) { ++old; continue; }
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
#ifdef PRO_GATE_43_60
            /* The 2880-wide run is off while 3200 x 2400 is loaded. */
            old += v == w[1] || (r == 0u && size32_value(w[0], v));
            new += v == ACTIVE(r, w, on | fast) || rate45_timing(w[0], v) ||
                   (r != 0u && size32_value(w[0], v));
#else
            old += v == w[1];
            new += v == active_word(w, on);
#endif
        }
        if (new == k_runs[r].n) on |= 1u << r;
        else if (old != k_runs[r].n) on |= 1u << RUNS;
    }
    return on;
}

static uint32_t runs_of(uint32_t set) {
    uint32_t on = 0;
#ifdef PRO_GATE_43_60
    if (set == PRO_GATE_TABLE_FULL_45 || pro_gate_is_32k(set)) set = PRO_GATE_TABLE_FULL;
#endif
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
        if (on == runs_of(s)) {
#ifdef PRO_GATE_43_60
            if (s == PRO_GATE_TABLE_FULL && R32(SIZE32_W1) == 3200u && R32(SIZE32_H0) == 2400u)
                return PRO_GATE_TABLE_32K;
#endif
            return s;
        }
#ifdef PRO_GATE_43_60
    if (on == runs_of(PRO_GATE_TABLE_43_60)) return PRO_GATE_TABLE_43_60;
    /* 3840 x 2880 at 59.94p keeps the FULL runs and adds the request 208
     * ticks. The 2880 x 2160 size words stay at their stock values. */
    if (R32(0x0236df48u) == 0xe3a00019u &&
        on == (runs_of(PRO_GATE_TABLE_FULL) | (1u << FAST43_RUN))) {
        if (R32(SIZE32_W1) == 3200u && R32(SIZE32_H0) == 2400u && R32(0x0283dcf0u) == 1504u)
            return PRO_GATE_TABLE_32K_60;
        if (R32(0x0283dcf0u) == 2256u && R32(0x0233cf1cu) == 0xe3a00028u)
            return PRO_GATE_TABLE_FULL_45;
        if (R32(0x0283dcf0u) == 1504u) return PRO_GATE_TABLE_FULL;
    }
#endif
    return PRO_GATE_TABLE_MIXED;
}

/* The tables and a few code words are read-only to stock. Same method as the
 * word patcher at 0x0089F334, but without its request block, which USB uses. */
static void store(uint32_t set) {
    uint32_t on = runs_of(set);
    uint32_t cpsr, dacr;
    __asm__ volatile("mrs %0, cpsr\n cpsid if\n mrc p15, 0, %1, c3, c0, 0\n"
                     "mcr p15, 0, %2, c3, c0, 0\n isb" : "=&r"(cpsr), "=&r"(dacr) : "r"(~0u) : "memory");
#ifdef PRO_GATE_43_60
    uint32_t tmp[4];
    if (fast43_wanted(set))
        on |= FAST43_BIT | (1u << FAST43_RUN);
#endif
    for (unsigned r = 0; r < RUNS; ++r)
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = RUN_WORD(r, i);
#ifdef PRO_UHD_HFR
            if (is_uhd(set) && UHD_OWNS(r, w[0])) continue;
#endif
            uint32_t v = (on >> r & 1u) ? ACTIVE(r, w, on) : w[1];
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
#ifdef PRO_GATE_43_60
    /* Leaving UHD restores the request ticks to stock. Install the
     * experimental 59.94p ticks after that restoration. */
    if (fast43_wanted(set)) {
        for (unsigned i = FAST43_FIXED; i < k_runs[FAST43_RUN].n; ++i) {
            const uint32_t *w = RUN_WORD(FAST43_RUN, i);
            if (R32(w[0]) == w[2]) continue;
            *(volatile uint32_t *)(uintptr_t)w[0] = w[2];
            __asm__ volatile("dmb sy\n mcr p15, 0, %0, c7, c10, 1" : : "r"(w[0]) : "memory");
        }
    }
    /* 40p retimes the request 208 frame after the 59.94p words are in place.
     * The menu label follows the 3840 x 2880 row, not only the 40p rate. */
    rate45_apply(set == PRO_GATE_TABLE_FULL_45);
    rate45_label(pro_gate_is_full(set));
    size32_apply(pro_gate_is_32k(set));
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
#ifdef PRO_GATE_43_60
    uint32_t tmp[4];
#endif
    for (unsigned r = 0; r < RUNS; ++r) {
        for (unsigned i = 0; i < k_runs[r].n; ++i) {
            const uint32_t *w = RUN_WORD(r, i);
#ifdef PRO_UHD_HFR
            if (is_uhd(have) && UHD_OWNS(r, w[0])) continue;
#endif
            uint32_t v = R32(w[0]);
#ifdef PRO_MONITOR_43
            const uint32_t *other = other_mode_word(r, w[0]);
            if (other && v == other[2]) continue;
#endif
#ifdef PRO_GATE_43_60
            if ((have == PRO_GATE_TABLE_43_60 || pro_gate_uses_full_pool(have)) &&
                r == SHARED_RUN && v == fast43_value(w, pro_gate_uses_full_pool(have))) continue;
            if (have == PRO_GATE_TABLE_FULL_45 && rate45_timing(w[0], v)) continue;
            if (pro_gate_is_32k(have) && size32_value(w[0], v)) continue;
#endif
            if (v != w[1] && v != w[2] && !(pro_gate_uses_full_pool(have) && w[3] && v == w[3])) {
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

/* 0x0232C430 chooses pool 3 or 4 for size 8 at 50p and 59.94p.
 * 3840 x 2880 needs the 4:3 pool, whose output slots hold 2940 lines.
 * 40p stands on stored rate 5, the stock 50p code. UHD 50p keeps tail 0. */
uint32_t pro_gate_hfr_pool(uint32_t pick3) {
#ifdef PRO_GATE_43_60
    if (R8(0x01b1e245u) == 8u &&
        ((R8(TAIL) == ROW_FULL && (R8(0x01b1e24eu) == 6u || R8(0x01b1e24eu) == 5u)) ||
         (R8(TAIL) == ROW_32K && R8(0x01b1e24eu) == 6u))) return 6u;
#endif
    return pick3 ? 3u : 4u;
}

__attribute__((naked)) void pro_gate_hfr_select(void) {
    __asm__ volatile(
        "push {r0-r2, lr}\n"
        "mov r0, r4\n"
        "bl pro_gate_hfr_pool\n"
        "mov r3, r0\n"
        "pop {r0-r2, lr}\n"
        "ldr pc, 1f\n"
        "1: .word 0x0232c4ac\n");
}

/* 0x0220A4FC, the service command that bypasses the UI. */
uint32_t pro_gate_rec_send(const void *request) {
    if (!rec_allowed()) return ~0u;
#ifdef PRO_RECDIAG
    pro_recdiag_reset();
#endif
    return ((uint32_t (*)(const void *))(uintptr_t)0x021f6a0c)(request);
}
