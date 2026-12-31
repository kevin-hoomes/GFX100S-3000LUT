/* SPDX-License-Identifier: GPL-2.0-only
 * RAW CONV. HDR HIF is not in this build. The NATURAL hooks still name these. */
#include "pro_hdr_still.h"

void pro_hdr_still_ccm(uint8_t *out, const int16_t m709_q10[9]) {
    (void)out;
    (void)m709_q10;
}

void pro_hdr_still_tone(uint8_t *out, uint32_t pq, uint32_t gain_pct) {
    (void)out;
    (void)pq;
    (void)gain_pct;
}
