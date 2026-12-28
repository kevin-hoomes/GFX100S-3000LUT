/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GFX_PRO_GATE_TABLE_H
#define GFX_PRO_GATE_TABLE_H
#include <stdint.h>

/* The group gate_rows opens 2880 x 2160 and 3840 x 2880, rate_75p opens Full HD 75p. Without them the rows are hidden, no
 * table loads for them, and a value left in memory counts as stock's own size and rate. 2880 x 2160 clips still play. */
#ifdef PRO_GATE_ROWS
#define PRO_GATE_43_CLOSED 0
#else
#define PRO_GATE_43_CLOSED 1
#endif
#if PRO_GATE_43_CLOSED
#undef PRO_OPEN_GATE
#undef PRO_OPEN_GATE_FULL
#endif
#ifndef PRO_RATE_75P
#undef PRO_FHD75
#endif
#if !defined(PRO_MONITOR_43)
/* The experimental 2.9K 59.94p mode builds on the full-screen 4:3 pipeline. */
#ifdef PRO_GATE_43_60
#undef PRO_GATE_43_60
#endif
#endif

/* Movie rows that replace stock table words while they are selected and standby
 * is open: 2880 x 2160 at 23.98 to 29.97p, 3840 x 2880 at 23.98 and 24p,
 * and with the experimental 59.94p switch both 4:3 sizes at 59.94p,
 * 3200 x 2400 at those rates, 3840 x 2880 at 40p, 1920 x 1080 at 75p,
 * and UHD 50/59.94p. */
enum { PRO_GATE_TABLE_STOCK, PRO_GATE_TABLE_43, PRO_GATE_TABLE_HFR75, PRO_GATE_TABLE_FULL,
       PRO_GATE_TABLE_UHD50, PRO_GATE_TABLE_UHD60, PRO_GATE_TABLE_43_60, PRO_GATE_TABLE_FULL_45,
       PRO_GATE_TABLE_32K, PRO_GATE_TABLE_32K_60,
       PRO_GATE_TABLE_SETS, PRO_GATE_TABLE_MIXED = 255 };
/* UHD fast readout shares 16 words with the 4:3 table. */
uint32_t pro_uhd_hfr_check(void);
uint32_t pro_uhd_hfr_shared(uint32_t address);
void pro_uhd_hfr_store(uint32_t set);
enum { PRO_GATE_UI_BLOCK = 0x01c97eb8, PRO_GATE_BLOCK = 0x02d64ec0 };

/* Frame rate of a stock settings block, as the item value of the rate list: 0 to 5 are 23.98, 24, 25, 29.97,
 * 50 and 59.94p. Both blocks hold that value + 1 (stored at 0x0115C0A0). 0 and anything above 6 is no rate:
 * 0xFF, larger than any item. */
static inline uint32_t pro_movie_rate(const volatile uint8_t *block) {
    uint32_t rate = block[0x6e] - 1u;
    return rate < 6u ? rate : 0xFFu;
}
/* Last rate item each 4:3 size is offered at. The menu closes the later ones, and no table loads for them. */
enum { PRO_GATE_43_LAST = 3, PRO_GATE_FULL_LAST = 1 };

static inline uint32_t pro_gate_43_rate(uint32_t full, uint32_t rate) {
    if (rate <= (full ? (uint32_t)PRO_GATE_FULL_LAST : (uint32_t)PRO_GATE_43_LAST)) return 1u;
#ifdef PRO_GATE_43_60
    if (rate == 5u) return 1u;
    /* 40p stands on the closed 50p item, and only for 3840 x 2880. */
    if (full && rate == 4u) return 1u;
#endif
    return 0u;
}

static inline uint32_t pro_gate_is_full(uint32_t set) {
    return set == PRO_GATE_TABLE_FULL
#ifdef PRO_GATE_43_60
        || set == PRO_GATE_TABLE_FULL_45
#endif
        ;
}

static inline uint32_t pro_gate_is_32k(uint32_t set) {
#ifdef PRO_GATE_43_60
    return set == PRO_GATE_TABLE_32K || set == PRO_GATE_TABLE_32K_60;
#else
    (void)set;
    return 0u;
#endif
}

/* 3200 x 2400 uses the 3840 x 2880 pool. Its slots hold 2940 lines. */
static inline uint32_t pro_gate_uses_full_pool(uint32_t set) {
    return pro_gate_is_full(set) || pro_gate_is_32k(set);
}

/* Read over USB. forced: restarts asked for. refused: record starts refused.
 * last: loaded | wanted << 8 of the latest refusal. */
typedef struct {
    uint32_t version, loads, restores, failures, forced, refused, last;
} ProGateTable;
extern ProGateTable g_pro_gate_table;

uint32_t pro_gate_selected(const uint8_t *block);
uint32_t pro_gate_for_pool(uint32_t mode);
uint32_t pro_gate_table_loaded(void);
uint32_t pro_gate_table_set(uint32_t on);
uint32_t pro_gate_pools_closed(uint32_t mode);
uint32_t pro_gate_params(const uint8_t *before, const uint8_t *after, uint32_t id, void *work);
uint32_t pro_gate_rule(const uint8_t *before, const uint8_t *after);
uint32_t pro_gate_rec_start(void);
uint32_t pro_gate_rec_send(const void *request);
#endif
