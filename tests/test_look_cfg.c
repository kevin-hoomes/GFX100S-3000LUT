/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "../payload/src/pro_look_cfg.h"
#include "../payload/src/pro_look_cfg.c"

int main(void) {
    ProLookCfg a, b;
    char text[PRO_LOOK_CFG_BYTES + 1];
    uint32_t n;

    pro_look_cfg_defaults(&a);
    a.lut = 1u;
    a.folder = 2u;
    a.opacity = 70u;
    a.tfn3_folder = 1u;
    a.tfn3_file = 2u;
    memcpy(a.file, "PORTRA.CUB", 11);
    memcpy(a.tfn3_name, "LOOK.CUB", 9);
    a.n[0] = 3u;
    a.pt[0][1][0] = 128u;
    a.pt[0][1][1] = 180u;
    a.pt[0][2][0] = 255u;
    a.pt[0][2][1] = 255u;
    n = pro_look_cfg_encode(text, sizeof text, &a);
    assert(n == PRO_LOOK_CFG_BYTES);
    assert(!memcmp(text, "GFXPRO 1\n", 9));
    assert(pro_look_cfg_decode(text, n, &b));
    assert(b.lut == 1u && b.folder == 2u && b.opacity == 70u);
    assert(b.tfn3_folder == 1u && b.tfn3_file == 2u);
    assert(!strcmp(b.file, "PORTRA.CUB") && !strcmp(b.tfn3_name, "LOOK.CUB"));
    assert(b.n[0] == 3u && b.pt[0][1][0] == 128u && b.pt[0][1][1] == 180u);
    assert(b.n[1] == 2u && b.pt[1][1][1] == 255u);

    assert(!pro_look_cfg_decode("NOPE\n", 5, &b));
    assert(!pro_look_cfg_decode("GFXPRO 1\nLUT 9\n", 15, &b));
    text[0] = 'X';
    assert(!pro_look_cfg_decode(text, n, &b));

    pro_look_cfg_defaults(&a);
    n = pro_look_cfg_encode(text, sizeof text, &a);
    assert(n == PRO_LOOK_CFG_BYTES && pro_look_cfg_decode(text, n, &b));
    assert(b.lut == 2u && !b.folder && b.opacity == 100u && !b.file[0] && b.n[0] == 2u);

    puts("look config passed: encode, decode, defaults and a damaged file");
    return 0;
}
