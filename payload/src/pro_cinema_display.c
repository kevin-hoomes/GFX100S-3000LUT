/* SPDX-License-Identifier: GPL-2.0-only
 * GFX Cinema Firmware's full-panel 4:3 Live View, in standby and recording.
 * Mode 4 installs a native ratio as well as an alias for the stock encoder
 * row in both 4:3 sizes. Never change the persisted menu aspect. */
#include "pro_gate_table.h"

typedef uint32_t u32;
typedef uint8_t u8;
#define R8(a)  (*(const volatile u8 *)(uintptr_t)(a))
#define R32(a) (*(const volatile u32 *)(uintptr_t)(a))
#define LV 0x032bd278u

static int mode4(void) {
    u32 h = R32(0x0175a930u), count = R32(0x027354b0u);
    return (h == 2880u && count == 16u) ||
           (h == 2400u && count == 16u && R32(0x0175a630u) == 3200u && R32(0x0175a638u) == 3200u) ||
           (h == 2160u && count == 22u && R32(0x0175a630u) == 2880u &&
            R32(0x0175a638u) == 2880u && R32(0x0175a938u) == 2160u);
}

__attribute__((noinline)) int pro_cinema_active(void) {
    if (R8(0x01cbfc98u) == 4u) return 0;          /* playback */
    if (R32(0x025170f4u) == 0x83a03001u) return 1; /* 4:3 table is loaded */
    /* Recording can be entered with the table already selected. */
    if (R32(0x02f3bdecu) == 0x02f3bdf0u && R8(0x02a449f8u) == 2u &&
        R8(0x02d6a7b4u) == 3u && R8(0x02fecd64u) == 6u && R32(0x027354b0u) != 0u) {
        if (mode4()) return 1;
    }
    return 0;
}

static u32 read_ratio(u32 a) {
    return R8(a) | (u32)R8(a + 1) << 8 | (u32)R8(a + 2) << 16 | (u32)R8(a + 3) << 24;
}

/* f: r0-r3, r4-r6, return address. */
__attribute__((used, noinline)) void pro_cinema_dispatch(u32 *f) {
    u32 caller = f[7];
    if (caller == 0x0132aa80u) {
        u32 ratio = read_ratio(f[0]);
        /* 0132AA50: r6 selects the local group, r5 is LCD 0, EVF 1 or small EVF 2. */
        if (f[6] && f[5] <= 2u &&
            (ratio == 0x00100009u || ratio == 0x00030002u || ratio == 0x00040003u) &&
            R8(LV + 0x15fu) == 0u && pro_cinema_active()) {
            f[0] = 0;                              /* full panel, row 0 */
        } else {
            f[0] = ((u32 (*)(u32, u32, u32))(uintptr_t)0x0136a464u)(f[0], f[1], f[2]);
        }
    } else if (caller == 0x012e236cu) {
        u32 aspect = f[1];
        /* r5 is the settings block used by 012E235C. During a switch it
         * can already describe the next mode before pool 6 is released. */
        const u8 *block = (const u8 *)(uintptr_t)f[5];
        if (aspect == 2u && mode4() && pro_cinema_active()) {
            u32 height = R32(0x0175a930u);
            u32 loaded = height == 2880u ? PRO_GATE_TABLE_FULL
                       : height == 2400u ? PRO_GATE_TABLE_32K : PRO_GATE_TABLE_43;
            u32 selected = pro_gate_selected(block);
#ifdef PRO_GATE_43_60
            if (loaded == PRO_GATE_TABLE_43 && selected == PRO_GATE_TABLE_43_60 &&
                R32(0x0236df48u) == 0xe3a00019u) loaded = PRO_GATE_TABLE_43_60;
            if (loaded == PRO_GATE_TABLE_32K && selected == PRO_GATE_TABLE_32K_60 &&
                R32(0x0236df48u) == 0xe3a00019u) loaded = PRO_GATE_TABLE_32K_60;
            if (loaded == PRO_GATE_TABLE_FULL && selected == PRO_GATE_TABLE_FULL_45)
                loaded = PRO_GATE_TABLE_FULL_45;
#endif
            /* 4K 16:9 at 59.94p uses the same size and rate as 3840 x 2880.
             * The row marker stays set while this block can already describe
             * the next mode, so only the camera's own setting blocks count. */
            if (selected == loaded &&
                (block == (const u8 *)(uintptr_t)PRO_GATE_UI_BLOCK ||
                 block == (const u8 *)(uintptr_t)PRO_GATE_BLOCK ||
                 block == (const u8 *)(uintptr_t)0x01a23818u ||
                 block == (const u8 *)(uintptr_t)0x02a1bf34u))
                aspect = 0;
        }
        f[0] = ((u32 (*)(u32, u32))(uintptr_t)0x012de140u)(f[0], aspect);
    } else if (caller == 0x02510b7cu || caller == 0x02511844u) {
        const u32 ratio = 0x00040003u;
        u32 src = f[1];
        if (f[0] == LV + 0xec && f[2] == 4u && mode4() && pro_cinema_active() &&
            R8(LV + 0x15fu) == 0u &&
            read_ratio(src) == 0x00100009u)
            src = (u32)(uintptr_t)&ratio;
        f[0] = ((u32 (*)(u32, u32, u32))(uintptr_t)0x0132962cu)(f[0], src, f[2]);
    } else {
        /* Cinema keeps the original sensor mode for these two callers. */
        u32 request = f[0];
        if (R32(0x025170f4u) == 0x83a03001u && request >= 111u && request <= 121u)
            f[0] = request == 111u ? 47u : request == 112u ? 48u : 49u;
        else if (mode4() && ((request >= 81u && request <= 85u) ||
                             (request >= 91u && request <= 106u))) {
#ifdef PRO_GATE_43_60
            if (R32(0x0236df48u) == 0xe3a00019u) {
                f[0] = 50u;                     /* request 208 sensor mode */
                return;
            }
#endif
            f[0] = (request >= 95u && ((request - 91u) & 4u)) ? 36u : 35u;
        }
        else
            f[0] = ((u32 (*)(u32))(uintptr_t)0x025097a0u)(request);
    }
}

/* Both scans just matched the codec byte. Recover live ip from that row
 * after A/B dispatch. Only alias (8,0) for comparison: the dimensions of
 * (8,0) and (8,2) are identical while the Mode 4 table is installed. */
__attribute__((naked)) void pro_cinema_pair(void) {
    __asm__ volatile(
        "ldrb ip, [r3]\n"
        "ldrh r4, [r1]\n"
        "cmp r4, #8\n"
        "ldreq r2, 1f\n"
        "ldreq r2, [r2]\n"
        "bne 3f\n"
        "cmp r2, #2880\n"
        "cmpne r2, #2400\n"
        "cmpne r2, #2160\n"
        "moveq r4, #0x208\n"
        "3: ldr pc, 2f\n"
        "1: .word 0x0175a930\n"
        "2: .word 0x0233d5e0\n");
}

__attribute__((naked)) void pro_cinema_aspect(void) {
    __asm__ volatile(
        "ldrb ip, [r2]\n"
        "ldrb r5, [r3, #0x8da]\n"
        "cmp r1, #8\n"
        "cmpeq r5, #0\n"
        "ldreq r1, 1f\n"
        "ldreq r1, [r1]\n"
        "bne 3f\n"
        "cmp r1, #2880\n"
        "cmpne r1, #2400\n"
        "cmpne r1, #2160\n"
        "moveq r5, #2\n"
        "3: ldr pc, 2f\n"
        "1: .word 0x0175a930\n"
        "2: .word 0x0233d764\n");
}

__attribute__((naked)) void pro_cinema_call(void) {
    __asm__ volatile(
        "push {r0-r6, lr}\n"
        "mov r0, sp\n"
        "bl pro_cinema_dispatch\n"
        "pop {r0-r6, pc}\n");
}

/* Same point as Cinema: after the HDMI check, before the local size is chosen. */
__attribute__((naked)) void pro_monitor_43(void) {
    __asm__ volatile(
        "push {r0-r3, ip, lr}\n"
        "bl pro_cinema_active\n"
        "cmp r0, #0\n"
        "pop {r0-r3, ip, lr}\n"
        "bne 1f\n"
        "movw r3, #0xd278\n"
        "ldr pc, 2f\n"
        "1: ldr pc, 3f\n"
        "2: .word 0x0250fda0\n"
        "3: .word 0x0250fe5c\n");
}
