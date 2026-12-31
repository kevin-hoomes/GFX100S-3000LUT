/* SPDX-License-Identifier: GPL-2.0-only
 * Slot 1 look file: CUSTOM 3D LUT, folder, file name, opacity, T-Fn3 and the
 * shooting curve. Text, so a card reader can show it. Not stock BKUP. */
#ifndef PRO_LOOK_CFG_H
#define PRO_LOOK_CFG_H
#include <stdint.h>
#include "pro_curve.h"

enum { PRO_LOOK_CFG_BYTES = 1024, PRO_LOOK_LEAF = 48 };

typedef struct {
    uint8_t lut;            /* CUSTOM 3D LUT: 0 off, 1 display, 2 stills and display */
    uint8_t folder;         /* 0 is LT1 */
    uint8_t opacity;        /* 0..100, 100 is the full LUT */
    uint8_t tfn3_folder;
    uint8_t tfn3_file;      /* 0 is OFF, 1 is the first name */
    char file[PRO_LOOK_LEAF];
    char tfn3_name[PRO_LOOK_LEAF];
    uint8_t n[PRO_CURVE_CHANS];
    uint8_t pt[PRO_CURVE_CHANS][PRO_CURVE_MAX][2];
} ProLookCfg;

uint32_t pro_look_cfg_encode(char *out, uint32_t cap, const ProLookCfg *c);
uint32_t pro_look_cfg_decode(const char *in, uint32_t len, ProLookCfg *c);
void pro_look_cfg_defaults(ProLookCfg *c);

#endif
