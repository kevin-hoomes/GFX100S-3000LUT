/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdint.h>
#include <string.h>

uint8_t gfx_pro_ui_get_starlight(void) { return 0; }

#include "../payload/src/pro_curve.c"

static void tone_id(uint8_t *tone) {
    uint32_t c, i;
    memset(tone, 0, 196);
    for (c = 0; c < 3u; ++c)
        for (i = 0; i < 31u; ++i) {
            uint32_t y = i * 16383u / 30u;
            tone[c * 62u + i * 2u] = (uint8_t)y;
            tone[c * 62u + i * 2u + 1u] = (uint8_t)(y >> 8);
        }
}

static uint32_t knot(const uint8_t *tone, uint32_t c, uint32_t i) {
    return (uint32_t)tone[c * 62u + i * 2u] | (uint32_t)tone[c * 62u + i * 2u + 1u] << 8;
}

int main(void) {
    static uint32_t big[1024 * 768];
    uint8_t tone[196], before[196], x, y;
    uint32_t tap[5];
    int gx, gy, gs;

    assert(!gfx_pro_curve_on());
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 0) == 0);
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 128) == 128);
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 255) == 255);
    tone_id(tone);
    memcpy(before, tone, sizeof tone);
    gfx_pro_curve_apply(tone);
    assert(!memcmp(tone, before, sizeof tone));

    assert(gfx_pro_curve_add(PRO_CURVE_RGB, 128, 180));
    assert(gfx_pro_curve_count(PRO_CURVE_RGB) == 3);
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 128) == 180);
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 64) > 64);
    assert(gfx_pro_curve_eval(PRO_CURVE_RGB, 64) != 90);     /* smooth, not the straight chord */
    {
        uint32_t x, prev = 0;
        for (x = 0; x < 256u; ++x) {
            uint8_t v = gfx_pro_curve_eval(PRO_CURVE_RGB, (uint8_t)x);
            assert(v >= prev);
            prev = v;
        }
    }
    gfx_pro_curve_apply(tone);
    assert(knot(tone, 0, 15) > knot(before, 0, 15));
    assert(knot(tone, 1, 15) > knot(before, 1, 15));

    gfx_pro_curve_reset(PRO_CURVE_RGB);
    tone_id(tone);
    assert(gfx_pro_curve_add(PRO_CURVE_R, 128, 40));
    gfx_pro_curve_apply(tone);
    assert(knot(tone, 0, 15) < knot(before, 0, 15));
    assert(knot(tone, 1, 15) == knot(before, 1, 15));
    assert(knot(tone, 2, 15) == knot(before, 2, 15));

    assert(gfx_pro_curve_move(PRO_CURVE_R, 1, 160, 60));
    gfx_pro_curve_point(PRO_CURVE_R, 1, &x, &y);
    assert(x == 160 && y == 60);
    assert(gfx_pro_curve_del(PRO_CURVE_R, 1));
    assert(gfx_pro_curve_count(PRO_CURVE_R) == 2);
    assert(!gfx_pro_curve_del(PRO_CURVE_R, 0));
    gfx_pro_curve_reset(PRO_CURVE_R);
    assert(!gfx_pro_curve_on());

    assert(!gfx_pro_curve_open_now());
    assert(gfx_pro_curve_swipe() == 1 && gfx_pro_curve_open_now());
    gfx_pro_curve_draw(big, 1024, 1024, 768);
    assert(big[(64 + 2) * 1024 + 64 + 2] != 0);

    /* graph square on the rear screen */
    gs = 624 - 78 - 78 - 44;
    gx = 64 + 36;
    gy = 64 + 78 + (624 - 78 - 78 - gs) / 2;
    tap[0] = 1;
    tap[1] = (uint32_t)(gx + gs / 2);
    tap[2] = (uint32_t)(gy + gs / 2 - 40);
    tap[3] = tap[1];
    tap[4] = tap[2];
    gfx_pro_curve_touch(0xB00F, tap);                       /* tap adds a point */
    assert(gfx_pro_curve_count(PRO_CURVE_RGB) == 3);
    gfx_pro_curve_point(PRO_CURVE_RGB, 1, &x, &y);
    tap[1] = (uint32_t)(gx + x * gs / 255 + 36);            /* press beside the point */
    tap[2] = (uint32_t)(gy + gs - y * gs / 255);
    tap[3] = tap[1];
    tap[4] = tap[2];
    gfx_pro_curve_touch(0xB00D, tap);
    tap[2] = (uint32_t)(gy + gs / 2 + 40);
    gfx_pro_curve_touch(0xB011, tap);
    gfx_pro_curve_touch(0xB00C, tap);
    gfx_pro_curve_point(PRO_CURVE_RGB, 1, &x, &y);
    assert(y < 128);                                       /* the larger hit box still grabs it */

    tap[1] = (uint32_t)(64 + 160 + 20);                     /* R tab */
    tap[2] = 64 + 20;
    tap[3] = tap[1];
    tap[4] = tap[2];
    gfx_pro_curve_touch(0xB00F, tap);
    tap[1] = (uint32_t)(gx + gs / 2);
    tap[2] = (uint32_t)(gy + gs / 2);
    tap[3] = tap[1];
    tap[4] = tap[2];
    gfx_pro_curve_touch(0xB00F, tap);                       /* add a point on R */
    gfx_pro_curve_touch(0xB00D, tap);
    tap[2] = (uint32_t)(gy + gs / 2 + 50);
    gfx_pro_curve_touch(0xB011, tap);                       /* drag the new point down */
    gfx_pro_curve_touch(0xB00C, tap);
    assert(gfx_pro_curve_count(PRO_CURVE_R) == 3);
    gfx_pro_curve_point(PRO_CURVE_R, 1, &x, &y);
    assert(y < 128);

    tap[1] = 64 + 896 * 2 / 3 + 20;                         /* BACK */
    tap[2] = 64 + 624 - 20;
    gfx_pro_curve_touch(0xB00F, tap);
    assert(!gfx_pro_curve_open_now());

    {
        uint8_t n[PRO_CURVE_CHANS], pt[PRO_CURVE_CHANS][PRO_CURVE_MAX][2];
        gfx_pro_curve_export(n, pt);
        assert(n[PRO_CURVE_RGB] == 3u && n[PRO_CURVE_R] == 3u);
        gfx_pro_curve_reset(PRO_CURVE_RGB);
        gfx_pro_curve_reset(PRO_CURVE_R);
        assert(!gfx_pro_curve_on());
        assert(gfx_pro_curve_import(n, pt));
        assert(gfx_pro_curve_count(PRO_CURVE_RGB) == 3u && gfx_pro_curve_on());
        gfx_pro_curve_point(PRO_CURVE_R, 1, &x, &y);
        assert(y < 128);
    }
    return 0;
}
