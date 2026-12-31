/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdint.h>
#include <string.h>

static uint32_t folder = 0, ready = 1, count = 2, lut_mode = 2, file = 1, opacity = 100, saved;
static uint32_t tfn_folder, tfn_slot, tfn_done, pending, published;
static char leaves[16][16] = {
    "A.CUB", "B.CUB", "C.CUB", "D.CUB", "E.CUB", "F.CUB", "G.CUB", "H.CUB",
    "I.CUB", "J.CUB", "K.CUB", "L.CUB", "M.CUB", "N.CUB", "O.CUB", "P.CUB"
};

const uint32_t g_pro_card_reader = 1;
uint32_t gfx_pro_hwlut_cube_supported(void) { return 1; }
uint32_t gfx_pro_native_menus_get_val(uint32_t id) {
    if (id == 4) return lut_mode;
    if (id == 56) return file;
    if (id == 57) return folder;
    return 0;
}
void gfx_pro_lut_enable(void) { lut_mode = 2; }
uint32_t gfx_pro_lut_opacity_pct(void) { return opacity; }
void gfx_pro_lut_opacity_set_pct(uint32_t pct, uint32_t save) { opacity = pct > 100u ? 100u : pct; if (save) saved = 1; }
void gfx_pro_lut_mark(uint32_t f, uint32_t s) { folder = f; file = s; }
void pro_card_lut_set_folder(uint32_t f) { folder = f; ready = 1; }
uint32_t pro_card_lut_folder(void) { return folder; }
uint32_t pro_card_lut_ready(void) { return ready; }
uint32_t pro_card_lut_count(void) { return ready ? count : 0; }
void pro_card_lut_scan(void) { ready = 1; }
uint32_t pro_card_lut_shown(uint32_t slot, char *out, uint32_t cap) {
    if (slot >= count || cap < 2) return 0;
    strncpy(out, leaves[slot], cap - 1);
    out[cap - 1] = 0;
    return 1;
}
void pro_card_lut_tfn(uint32_t f, uint32_t s) { tfn_folder = f; tfn_slot = s; tfn_done = 1; pending = 1; }
uint32_t pro_card_lut_tfn_done(void) { return tfn_done; }
uint32_t pro_card_lut_pending(void) { return pending; }
void pro_card_lut_publish(void) { pending = 0; published = 1; }
uint8_t gfx_pro_ui_get_starlight(void) { return 0; }

#include "../payload/src/pro_lut_pick.c"

int main(void) {
    static uint32_t big[1024 * 768];
    uint32_t tap[5];
    assert(!gfx_pro_lut_pick_open_now());
    assert(gfx_pro_lut_pick_swipe() == 1 && gfx_pro_lut_pick_open_now());
    gfx_pro_lut_pick_draw(big, 1024, 1024, 768);
    assert(big[(64 + 2) * 1024 + 64 + 2] != 0);
    {
        int lit = 0, yy, xx;
        for (yy = 64 + 8; yy < 64 + 70; yy++)
            for (xx = 64 + 16; xx < 64 + 140; xx++)
                if (big[yy * 1024 + xx] == 0xffffffffu || big[yy * 1024 + xx] == 0x8cc8ffffu) lit++;
        assert(lit > 8);                                    /* folder arrow or name */
    }
    {
        int left = 0, right = 0, yy, xx;
        for (yy = 64 + 78; yy < 64 + 78 + 78; yy++) {
            for (xx = 64 + 20; xx < 64 + 200; xx++)
                if (big[yy * 1024 + xx] == 0xffffffffu || big[yy * 1024 + xx] == 0x8cc8ffffu) left++;
            for (xx = 64 + 448 + 20; xx < 64 + 448 + 200; xx++)
                if (big[yy * 1024 + xx] == 0xffffffffu || big[yy * 1024 + xx] == 0x8cc8ffffu) right++;
        }
        assert(left > 8 && right > 8);                      /* first two files sit on one row */
    }
    tap[0] = 1; tap[1] = 200; tap[2] = 64 + 78 + 20; tap[3] = tap[1]; tap[4] = tap[2];
    gfx_pro_lut_pick_touch(0xB00F, tap);                    /* first file, left column */
    assert(tfn_folder == 0 && tfn_slot == 0 && tfn_done == 1);
    gfx_pro_lut_pick_draw(big, 1024, 1024, 768);
    {
        int blue = 0, yy, xx;
        for (yy = 64 + 78; yy < 64 + 78 + 78; yy++)
            for (xx = 64 + 20; xx < 64 + 200; xx++)
                if (big[yy * 1024 + xx] == 0x8cc8ffffu) blue++;
        assert(blue > 8);                                   /* chosen file turns blue before the load ends */
    }
    gfx_pro_lut_pick_poll();
    assert(published && file == 0 && folder == 0);
    tap[1] = 700; tap[2] = 64 + 78 + 20; tap[3] = tap[1]; tap[4] = tap[2];
    tfn_slot = 99;
    gfx_pro_lut_pick_touch(0xB00F, tap);                    /* second file, right column */
    assert(tfn_slot == 1);
    gfx_pro_lut_pick_poll();
    count = 16;
    tap[1] = 400; tap[2] = 200; tap[4] = 400;               /* swipe up: next page of twelve */
    gfx_pro_lut_pick_touch(0xB012, tap);
    tap[1] = 200; tap[2] = 64 + 78 + 20; tap[3] = tap[1]; tap[4] = tap[2];
    tfn_slot = 99;
    gfx_pro_lut_pick_touch(0xB00F, tap);
    assert(tfn_slot == 12);                                 /* first name on the second page */
    tap[1] = 20; tap[2] = 20;
    gfx_pro_lut_pick_touch(0xB00F, tap);                    /* outside closes */
    assert(!gfx_pro_lut_pick_open_now());
    assert(gfx_pro_lut_pick_swipe() == 1 && gfx_pro_lut_pick_open_now());
    gfx_pro_lut_pick_draw(big, 1024, 1024, 768);
    {
        int lit = 0, yy, xx;
        for (yy = 64 + 78 + 6 * 65; yy < 64 + 78 + 6 * 65 + 78; yy++)
            for (xx = 64 + 20; xx < 64 + 160; xx++)
                if (big[yy * 1024 + xx] == 0xffffffffu || big[yy * 1024 + xx] == 0x8cc8ffffu) lit++;
        assert(lit > 8);                                    /* OPACITY label on the slider row */
    }
    tap[0] = 1; tap[1] = 64 + 252; tap[2] = 64 + 78 + 6 * 65 + 30; tap[3] = tap[1]; tap[4] = tap[2];
    gfx_pro_lut_pick_touch(0xB00D, tap);                    /* press the left end of the track */
    gfx_pro_lut_pick_touch(0xB00C, tap);
    assert(opacity == 0 && saved);
    tap[1] = 64 + 896 - 160; tap[3] = tap[1];
    gfx_pro_lut_pick_touch(0xB00D, tap);                    /* press the right end */
    tap[1] = 64 + 252 + (896 - 252 - 160) / 2; tap[3] = tap[1];
    gfx_pro_lut_pick_touch(0xB011, tap);                    /* drag to the middle */
    gfx_pro_lut_pick_touch(0xB00C, tap);
    assert(opacity >= 45 && opacity <= 55);
    tap[1] = 20; tap[2] = 20;
    gfx_pro_lut_pick_touch(0xB00F, tap);
    assert(!gfx_pro_lut_pick_open_now());
    return 0;
}
