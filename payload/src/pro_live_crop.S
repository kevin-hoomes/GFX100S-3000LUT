/* SPDX-License-Identifier: GPL-2.0-only
 * Adapted 2026-12-28 from Zane0227/GFX100S-LiveCrop T7.1, commit
 * 0f626e8863fdf2b4565fcbb6fdba3de6b1ab265b (live.S, crop_rsz_t7.S,
 * jpeg_profiles.S). See NOTICE.md. FWUP0026 layout, A/B dispatch,
 * RAM-only Fn1 selection, no changes to guide settings or OSD painters.
 */
.syntax unified
.arm
.section .pro_late_state,"aw",%nobits
.balign 4
.global pro_crop_level
pro_crop_level:
    .space 4

.section .text.pro_room_crop,"ax",%progbits
.macro entry name
    .global \name
    .type \name, %function
\name:
.endm

/* Helpers preserve r0-r2. Return EQ for eligible, NE otherwise. */
still:
    ldr     ip, =0x01c97eb8
    ldrb    r3, [ip]
    sub     r3, r3, #33
    cmp     r3, #3                  /* P/S/A/M */
    bxhi    lr
    ldrb    r3, [ip, #0x70]
    cmp     r3, #0                  /* 4:3 */
    ldrbeq  r3, [ip, #0x58d]
    cmpeq   r3, #0                  /* 35mm off */
    bx      lr

entry pro_crop_cycle
    push    {r4, lr}
    bl      still
    movne   r0, #0
    popne   {r4, pc}
    ldr     ip, =pro_crop_level
    ldrb    r3, [ip]
    add     r3, r3, #1
    cmp     r3, #7
    movhs   r3, #0
    strb    r3, [ip]
    movw    r0, #0x50a              /* same redraw as 0x020df320 */
    ldr     ip, =0x02123e70
    blx     ip
    mov     r0, #1
    pop     {r4, pc}

selected:
    push    {r4, lr}
    bl      still
    pop     {r4, lr}
    bxne    lr
    ldr     ip, =pro_crop_level
    ldrb    r3, [ip]
    sub     r3, r3, #1              /* crop index 0..5; OFF underflows */
    cmp     r3, #5
    bxhi    lr
    cmp     r3, r3
    bx      lr

eligible:
    push    {r4, lr}
    bl      selected
    pop     {r4, lr}
    bxne    lr
    ldr     ip, =crop_zoom
    add     ip, ip, r3, lsl #1
    ldrh    ip, [ip]
    ldr     r3, =0x033cf4e8
    ldrb    r3, [r3]
    sub     r3, r3, #0x7a
    cmp     r3, #0x11
    bhi     .Ls1
    cmp     r3, #7
    cmpne   r3, #13
    beq     .Lno
.Lyes:
    movs    r3, #0
    bx      lr
.Ls1:
    sub     r3, r3, #0x29           /* S1 lock: a3..ac */
    cmp     r3, #9
    bls     .Lyes
    sub     r3, r3, #0x25           /* AF: c8..d0 */
    cmp     r3, #8
    bls     .Lyes
.Lno:
    movs    r3, #1
    bx      lr

/* Native zoom and dual display take priority. Preserve ip = position. */
display_free:
    push    {r4, lr}
    ldr     r4, =0x032bd278
    ldr     r3, [r4, #0xc4]
    cmp     r3, #0
    ldrbeq  r3, [r4, #0x155]
    cmpeq   r3, #0
    popne   {r4, pc}
    ldrb    r3, [r4, #0x154]
    sub     r3, r3, #0x35
    cmp     r3, #3
    ldrb    r3, [r4, #0x15f]
    pop     {r4, lr}
    bls     .Lno
    cmp     r3, #3
    blo     .Lyes
    b       .Lno

active:
    push    {r4, lr}
    bl      eligible
    pop     {r4, lr}
    bxne    lr
    b       display_free

entry pro_crop_view
    push    {r4, lr}
    bl      eligible
    bne     .Lpass
    ldr     r3, [r0]
    cmp     r3, #0
    ldrbeq  r3, [r0, #0x29]
    cmpeq   r3, #0
    bne     .Lpass
    ldrb    r3, [r0, #0x28]
    cmp     r3, #0
    ldrne   r3, [r0, #0x14]
    cmpne   r3, #0
    bne     .Lpass
    ldrb    r3, [r0, #0x2a]
    sub     r3, r3, #0x35
    cmp     r3, #3
    bls     .Lpass
    ldrb    r3, [r0, #0xac]
    cmp     r3, #3
    bhs     .Lpass
    sub     sp, sp, #48
    mov     r2, #40
.Lcopy:
    ldr     r3, [r0, r2]
    str     r3, [sp, r2]
    subs    r2, r2, #4
    bpl     .Lcopy
    mov     r0, sp
    str     ip, [r0]
    str     ip, [r0, #0x14]
    mov     r3, #32
    str     r3, [r0, #8]
    str     r3, [r0, #0x1c]
    ldr     ip, =0x02377c1c
    blx     ip
    add     sp, sp, #48
    pop     {r4, pc}
.Lpass:
    pop     {r4, lr}
    ldr     pc, =0x02377c1c

entry pro_crop_flip
    push    {r4, lr}
    bl      active
    pop     {r4, lr}
    moveq   r0, #0                  /* use the completed buffer */
    bxeq    lr
    ldr     pc, =0x02518e18

entry pro_crop_row
    push    {r4, lr}
    ldr     ip, =0x0129d568
    blx     ip
    bl      selected
    popne   {r4, pc}
    cmp     r0, #200
    pophs   {r4, pc}
    ldr     ip, =0x027687ac
    ldrb    r3, [ip, r0, lsl #1]
    cmp     r3, #0x7e
    cmpne   r3, #0x82
    moveq   r0, #147
    cmp     r3, #0x80
    moveq   r0, #188
    pop     {r4, pc}

/* Both AF paths add crop pixels, not zoom steps. Keep small optical
 * corrections; never magnify an already zoomed or overflowing product. */
entry pro_crop_rect
    push    {r4, lr}
    bl      active
    bne     .Lrect_pass
    ldr     r3, [r0, #12]
    cmp     r3, #0
    beq     .Lrect_pass
    ldr     r4, [r0, #4]
    umull   r3, r4, r4, r3
    cmp     r4, #0
    cmpeq   r3, #0x800
    bhs     .Lrect_pass
    add     r4, r3, ip, lsl #5
    sub     sp, sp, #32
    mov     r2, #28
.Lrect_copy:
    ldr     r3, [r0, r2]
    str     r3, [sp, r2]
    subs    r2, r2, #4
    bpl     .Lrect_copy
    mov     r0, sp
    str     r4, [r0, #4]
    mov     r3, #1
    str     r3, [r0, #12]
    mov     r3, #0
    str     r3, [r0, #16]
    str     r3, [r0, #20]
    ldr     ip, =0x0239a608
    blx     ip
    add     sp, sp, #32
    pop     {r4, pc}
.Lrect_pass:
    pop     {r4, lr}
    ldr     pc, =0x0239a608

entry pro_crop_fov
    push    {r4, lr}
    bl      active
    bne     .Lfov_pass
    ldr     r3, [r1, #8]
    ldr     r4, [r1]
    umull   r3, r4, r4, r3
    cmp     r4, #0
    cmpeq   r3, #0x800
    bhs     .Lfov_pass
    add     r4, r3, ip, lsl #5
    sub     sp, sp, #24
    str     r4, [sp]
    ldr     r3, [r1, #4]
    str     r3, [sp, #4]
    mov     r3, #1
    str     r3, [sp, #8]
    mov     r3, #0
    str     r3, [sp, #12]
    str     r3, [sp, #16]
    mov     r1, sp
    ldr     ip, =0x02386edc
    blx     ip
    add     sp, sp, #24
    pop     {r4, pc}
.Lfov_pass:
    pop     {r4, lr}
    ldr     pc, =0x02386edc

/* L 4:3 only. Latch the size on the shot, not when the JPEG is encoded. */
entry pro_crop_size
    push    {r4, lr}
    ldr     ip, =0x012e13a0
    blx     ip
    cmp     r0, #0
    ldrbeq  r3, [r4, #0x8da]
    cmpeq   r3, #0
    popne   {r4, pc}
    ldrb    r3, [r4, #0x8d8]
    cmp     r3, #4
    popeq   {r4, pc}
    bl      selected
    popne   {r4, pc}
    add     r4, r3, #14
    bl      display_free
    moveq   r0, r4
    pop     {r4, pc}

entry pro_crop_buf
    sub     r3, r0, #14
    cmp     r3, #5
    movls   r0, #0
    ldr     pc, =0x012dca44
entry pro_crop_raw_buf
    sub     r3, r0, #14
    cmp     r3, #5
    movls   r0, #0
    ldr     pc, =0x012dc9dc
entry pro_crop_multi
    ldrb    r3, [r4, #0xd46]
    sub     ip, r3, #14
    cmp     ip, #5
    movls   r3, #0
    bx      lr

/* Only the normal-still BNE leads here. Leave stock teleconverter code
 * intact. The RSZ origin is measured in half pixels. */
entry pro_crop_rsz
    ldrb    r2, [r5, #0xd46]
    sub     r3, r2, #14
    cmp     r3, #5
    bhi     .Lresume
    ldr     ip, [fp, #-0x2c]
    ldr     r1, [fp, #-0x28]
    cmp     ip, #11648
    movw    r3, #8736
    cmpeq   r1, r3
    bne     .Lresume
    ldr     r3, =0x0175a530
    add     r3, r3, r2, lsl #5
    ldr     r0, [r3]
    ldr     r3, [r3, #0x300]
    str     r0, [fp, #-0x2c]
    str     r3, [fp, #-0x28]
    sub     ip, ip, r0
    sub     r1, r1, r3
    ldr     r2, [fp, #-0x34]
    ldr     r3, [fp, #-0x30]
    add     r2, r2, ip
    add     r3, r3, r1
    str     r2, [fp, #-0x34]
    str     r3, [fp, #-0x30]
.Lresume:
    ldr     pc, =0x0229f8f0

/* Both JPEG callers are beyond BL range. Dispatch at the common lookup
 * entry instead, replaying its displaced prologue for every other caller.
 * r4 is the signed quality only at these two call sites. */
entry pro_crop_profile
    ldr     ip, =0x042f4e20
    cmp     lr, ip
    ldrne   ip, =0x042f5084
    cmpne   lr, ip
    bne     .Lstock
    cmp     r2, #1
    bne     .Lstock
    cmp     r4, #2
    bhi     .Lstock
    mov     r3, #0
.Lmatch:
    ldr     ip, =0x0175a6f0
    ldr     ip, [ip, r3, lsl #5]
    cmp     r0, ip
    ldreq   ip, =0x0175a9f0
    ldreq   ip, [ip, r3, lsl #5]
    cmpeq   r1, ip
    beq     .Lhit
    add     r3, r3, #1
    cmp     r3, #6
    blo     .Lmatch
.Lstock:
    push    {r4, r5, r6, fp, lr}
    add     fp, sp, #16
    ldr     pc, =0x042f49fc
.Lhit:
    ldr     ip, =0x042f5084
    cmp     lr, ip
    moveq   r0, #2                  /* metadata: L ratio, original quality */
    bxeq    lr
    /* T7.1: separate nine mutable records per bank in unused fourth
     * cells of rows 2..10. Never share the cached L target byte count. */
    add     r3, r3, r3, lsl #1
    add     r3, r3, r4
    lsl     r3, r3, #2
    add     r3, r3, #11
    add     r4, r4, #8
    ldr     ip, =0x03adf2fc
    mov     r0, #12
    mla     ip, r3, r0, ip
    str     ip, [r5]
    ldr     r0, [ip, #4]
    cmp     r0, #0
    moveq   r0, #0xa00
    streq   r0, [ip, #4]
    sub     r0, r9, #2
    cmp     r0, #1
    ldrls   ip, =0x03ae0ac0
    ldrhi   ip, =0x03adfd7c
    mov     r0, #20
    mla     r5, r3, r0, ip
    str     r5, [r8]
    ldr     r1, [r5, #16]
    cmp     r1, #0
    ldrne   pc, =0x042f4f8c
    mla     ip, r4, r0, ip
    ldr     r1, [ip]
    str     r1, [r5]
    mov     r1, #0xa00
    str     r1, [r5, #8]
    ldr     pc, =0x042f4eac          /* ratio * actual width * height / 80 */
    .balign 4
crop_zoom:
    .short  84, 136, 182, 243, 273, 319
    .balign 4
.ltorg
