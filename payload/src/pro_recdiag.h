/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GFX_PRO_RECDIAG_H
#define GFX_PRO_RECDIAG_H
#include <stdint.h>

/* First automatic stop of a 3840 x 2880 clip, as shown on screen. */
enum {
    RECDIAG_COPY = 1,       /* the copy would pass the end of a one-second buffer */
    RECDIAG_BUFFER = 2,     /* stock: one-second buffer full */
    RECDIAG_CARD = 3,       /* stock: file or card limit */
    RECDIAG_QUEUE = 4,      /* no free one-second buffer */
    RECDIAG_ENCODER = 5,    /* encoder returned an invalid frame */
    RECDIAG_TIME = 6,       /* recording frame limit */
    RECDIAG_WRITE = 7,      /* card write error */
    RECDIAG_DROPS = 8,      /* more than 30 dropped frames */
    RECDIAG_FILE_END = 9,   /* file or card frame limit */
    RECDIAG_CUSTOM = 10,    /* another custom stop */
    RECDIAG_SLOW = 11       /* stock slow-card warning */
};

typedef struct {
    uint32_t active, first, last, frames, peak, queue, drops;
    uint32_t writes, pending, write_start, write_max, write_error;
    uint32_t remaining, stage;
} ProRecDiag;
extern volatile ProRecDiag g_pro_recdiag;

void pro_recdiag_reset(void);
void pro_recdiag_note(uint32_t reason);
void pro_recdiag_frame(uint32_t used, uint32_t copied);
void pro_recdiag_space(uint32_t rec, uint32_t result);
#endif