/* SPDX-License-Identifier: GPL-2.0-only */
/* Reference memory for 3840 x 2880.
 *
 * Stock builds the video encoder's page table in 0x01206624, called once per
 * start from 0x012035AC. It maps 41,943,040 bytes for reference pictures. The
 * encoder takes two, each on a 4 MB step. Live at 2880 x 2160 one is 12,484,928
 * bytes, so at 3840 x 2880 two need about 47.4 MB. The camera does not check
 * the total, but the page after the area is unmapped.
 *
 * With 16 local pictures instead of 22, the output pool leaves 0xF1E000 bytes
 * at 0x4CA85000 that no list entry names. This maps them behind the reference
 * area, 57,794,560 bytes in all. The encoder's other area is one fixed 64 MB
 * block and small items, 67.3 of 75.5 MB, and stays stock.
 *
 * Four more pictures have their own physical pages after one-second buffers.
 * Keep SPARE at the end of the local 16. Stock 0x0232F110 budgets all 20
 * pictures, leaving 9 queued for class 1 after reserving 11. */
#include "pro_gate_table.h"

#define R32(a) (*(volatile uint32_t *)(uintptr_t)(a))
enum {
    STATE_PTR = 0x01a3d20c, OUT_DIR = 0x027354b0, OUT_BASE = 0x2e6c5000,
#ifdef PRO_MONITOR_43
    /* Mode 4 reserves 2940 rows per picture. Use one chunk tail and
     * leave the original encoder reference extension exactly in place. */
    SLOT = 0x1ee0000, LOCAL = 15, SLOTS = LOCAL + 1,
#else
    SLOT = 0x1e3c000, LOCAL = 16, SLOTS = LOCAL + 4,
#endif
    SPARE = 0x4ca85000, PAGES = 0xf1e000 / 4096, REF_BYTES = 20971520,
    FIRST = 0x1e0, NEXT = 0x1ea, TABLES = (PAGES + 1023) / 1024     /* 4 MB entries */
};
_Static_assert(OUT_BASE + LOCAL*SLOT <= SPARE, "output must end before reference extension");
_Static_assert(SPARE + PAGES*4096 == 0x4d9a3000, "reference pages end before type 29");
_Static_assert(SLOTS*SLOT <= (FIRST - 0x140)*0x400000, "output pages must not overlap references");
#define KIND 0xc0000003u

uint32_t pro_movie_encoder_map(void) {
    /* Live and here it returns 0x40000, and its caller ignores that. */
    uint32_t r = ((uint32_t (*)(void))(uintptr_t)0x01206624)();
    uint32_t s = R32(STATE_PTR);
    if (!s || R32(s) != 2880u || R32(s+4u) != 3840u || R32(s+0x194u) ||
        (pro_gate_table_loaded() != PRO_GATE_TABLE_FULL &&
         pro_gate_table_loaded() != PRO_GATE_TABLE_FULL_45) || R32(OUT_DIR) != SLOTS || R32(s+0x20cu) != SLOTS ||
        R32(s+0x180u) != SLOT || R32(s+0x80u) != OUT_BASE || R32(s+0x50u) != REF_BYTES)
        return r;
    uint32_t top = R32(s+0x1c8u), leaves = R32(s+0x1ccu);
    /* Entry format from the last stock entry of the area. */
    uint32_t table = R32(top+4u*NEXT-4u), page = R32(leaves+4096u*NEXT-4u) & KIND;
    if (!(table & 3u) || !(page & 3u)) return r;
    for (uint32_t i = 0; i < TABLES; ++i)
        if (R32(top+4u*(NEXT+i)) & 3u) return r;
    for (uint32_t i = 0; i < PAGES; ++i)
        R32(leaves+4096u*NEXT+4u*i) = ((SPARE+4096u*i) >> 10 & ~KIND) | page;
    __asm__ volatile("dsb sy" : : : "memory");
    for (uint32_t i = 0; i < TABLES; ++i)
        R32(top+4u*(NEXT+i)) = ((leaves+4096u*(NEXT+i)) >> 10 & ~KIND) | (table & KIND);
    __asm__ volatile("dsb sy" : : : "memory");
    return r;
}
