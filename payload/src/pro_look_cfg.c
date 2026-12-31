/* SPDX-License-Identifier: GPL-2.0-only */
#include "pro_look_cfg.h"

static uint32_t put(char *out, uint32_t cap, uint32_t n, const char *s) {
    while (*s && n + 1u < cap) out[n++] = *s++;
    return n;
}

static uint32_t put_u(char *out, uint32_t cap, uint32_t n, uint32_t v) {
    char d[4];
    uint32_t i = 0u;
    if (v > 999u) v = 999u;
    d[i++] = (char)('0' + v / 100u);
    d[i++] = (char)('0' + (v / 10u) % 10u);
    d[i++] = (char)('0' + v % 10u);
    if (d[0] == '0') {
        d[0] = d[1];
        d[1] = d[2];
        i = 2u;
        if (d[0] == '0') {
            d[0] = d[1];
            i = 1u;
        }
    }
    d[i] = 0;
    return put(out, cap, n, d);
}

static uint32_t leaf_ok(const char *leaf) {
    uint32_t n = 0u;
    if (!leaf || !leaf[0]) return 1u;
    if (leaf[0] == '.' && leaf[1] == '_') return 0u;
    while (leaf[n]) {
        unsigned char c = (unsigned char)leaf[n];
        if (c < 0x20u || c > 0x7Eu || c == '\\' || c == '/' || c == ':' || c == ' ') return 0u;
        if (++n >= PRO_LOOK_LEAF) return 0u;
    }
    return 1u;
}

static uint32_t curve_ok(const ProLookCfg *c) {
    uint32_t ch, i;
    for (ch = 0u; ch < PRO_CURVE_CHANS; ++ch) {
        uint32_t n = c->n[ch];
        if (n < 2u || n > PRO_CURVE_MAX) return 0u;
        if (c->pt[ch][0][0] != 0u || c->pt[ch][n - 1u][0] != 255u) return 0u;
        for (i = 0u; i < n; ++i) {
            if (i && c->pt[ch][i][0] < c->pt[ch][i - 1u][0] + 4u) return 0u;
        }
    }
    return 1u;
}

void pro_look_cfg_defaults(ProLookCfg *c) {
    uint32_t ch;
    if (!c) return;
    c->lut = 2u;
    c->folder = 0u;
    c->opacity = 100u;
    c->tfn3_folder = 0u;
    c->tfn3_file = 0u;
    c->file[0] = 0;
    c->tfn3_name[0] = 0;
    for (ch = 0u; ch < PRO_CURVE_CHANS; ++ch) {
        c->n[ch] = 2u;
        c->pt[ch][0][0] = 0u; c->pt[ch][0][1] = 0u;
        c->pt[ch][1][0] = 255u; c->pt[ch][1][1] = 255u;
    }
}

uint32_t pro_look_cfg_encode(char *out, uint32_t cap, const ProLookCfg *c) {
    static const char *name[PRO_CURVE_CHANS] = { "RGB", "R", "G", "B" };
    uint32_t n = 0u, ch, i;
    if (!out || cap < 32u || !c || c->lut > 2u || c->folder >= 64u || c->opacity > 100u ||
        c->tfn3_folder >= 64u || c->tfn3_file > 64u || !leaf_ok(c->file) || !leaf_ok(c->tfn3_name) ||
        !curve_ok(c))
        return 0u;
    n = put(out, cap, n, "GFXPRO 1\nLUT ");
    n = put_u(out, cap, n, c->lut);
    n = put(out, cap, n, "\nFOLDER ");
    n = put_u(out, cap, n, (uint32_t)c->folder + 1u);
    n = put(out, cap, n, "\nFILE ");
    n = put(out, cap, n, c->file[0] ? c->file : "-");
    n = put(out, cap, n, "\nOPACITY ");
    n = put_u(out, cap, n, c->opacity);
    n = put(out, cap, n, "\nTFN3F ");
    n = put_u(out, cap, n, (uint32_t)c->tfn3_folder + 1u);
    n = put(out, cap, n, "\nTFN3N ");
    n = put(out, cap, n, c->tfn3_file && c->tfn3_name[0] ? c->tfn3_name : "OFF");
    n = put(out, cap, n, "\nTFN3I ");
    n = put_u(out, cap, n, c->tfn3_file);
    for (ch = 0u; ch < PRO_CURVE_CHANS; ++ch) {
        n = put(out, cap, n, "\n");
        n = put(out, cap, n, name[ch]);
        for (i = 0u; i < c->n[ch]; ++i) {
            n = put(out, cap, n, " ");
            n = put_u(out, cap, n, c->pt[ch][i][0]);
            n = put(out, cap, n, ",");
            n = put_u(out, cap, n, c->pt[ch][i][1]);
        }
    }
    n = put(out, cap, n, "\n");
    if (n > PRO_LOOK_CFG_BYTES || n > cap) return 0u;
    while (n < PRO_LOOK_CFG_BYTES && n < cap) out[n++] = '\n';
    if (n < cap) out[n] = 0;
    return n;
}

static uint32_t skip(const char *s, uint32_t len, uint32_t i) {
    while (i < len && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r')) ++i;
    return i;
}

static uint32_t parse_u(const char *s, uint32_t len, uint32_t *i, uint32_t *v) {
    uint32_t n = 0u, x = 0u;
    *i = skip(s, len, *i);
    while (*i < len && s[*i] >= '0' && s[*i] <= '9') {
        x = x * 10u + (uint32_t)(s[*i] - '0');
        if (x > 999u) return 0u;
        ++*i;
        ++n;
    }
    if (!n) return 0u;
    *v = x;
    return 1u;
}

static uint32_t parse_leaf(const char *s, uint32_t len, uint32_t *i, char *out) {
    uint32_t n = 0u;
    *i = skip(s, len, *i);
    while (*i < len && s[*i] != '\n' && s[*i] != '\r' && s[*i] != ' ' && s[*i] != '\t') {
        if (n + 1u >= PRO_LOOK_LEAF) return 0u;
        out[n++] = s[*i];
        ++*i;
    }
    out[n] = 0;
    return n != 0u;
}

static uint32_t key_is(const char *s, uint32_t len, uint32_t i, const char *k, uint32_t *after) {
    uint32_t n = 0u;
    while (k[n]) {
        if (i + n >= len || s[i + n] != k[n]) return 0u;
        ++n;
    }
    if (i + n < len && s[i + n] != ' ' && s[i + n] != '\t' && s[i + n] != '\n' && s[i + n] != '\r')
        return 0u;
    *after = i + n;
    return 1u;
}

static uint32_t parse_curve(const char *s, uint32_t len, uint32_t *i, uint8_t *n, uint8_t pt[][2]) {
    uint32_t count = 0u, x, y;
    *i = skip(s, len, *i);
    while (*i < len && s[*i] != '\n' && s[*i] != '\r') {
        if (count >= PRO_CURVE_MAX) return 0u;
        if (!parse_u(s, len, i, &x) || x > 255u) return 0u;
        *i = skip(s, len, *i);
        if (*i >= len || s[*i] != ',') return 0u;
        ++*i;
        if (!parse_u(s, len, i, &y) || y > 255u) return 0u;
        pt[count][0] = (uint8_t)x;
        pt[count][1] = (uint8_t)y;
        ++count;
        *i = skip(s, len, *i);
    }
    if (count < 2u) return 0u;
    *n = (uint8_t)count;
    return 1u;
}

uint32_t pro_look_cfg_decode(const char *in, uint32_t len, ProLookCfg *c) {
    uint32_t i = 0u, after, v, seen = 0u;
    if (!in || !c || !len) return 0u;
    pro_look_cfg_defaults(c);
    while (i < len && in[i]) {
        i = skip(in, len, i);
        if (i >= len || !in[i] || in[i] == '\n') {
            if (i < len && in[i] == '\n') ++i;
            continue;
        }
        if (key_is(in, len, i, "GFXPRO", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v != 1u) return 0u;
            seen |= 1u;
        } else if (key_is(in, len, i, "LUT", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v > 2u) return 0u;
            c->lut = (uint8_t)v;
            seen |= 2u;
        } else if (key_is(in, len, i, "FOLDER", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v < 1u || v > 64u) return 0u;
            c->folder = (uint8_t)(v - 1u);
            seen |= 4u;
        } else if (key_is(in, len, i, "FILE", &after)) {
            i = after;
            if (!parse_leaf(in, len, &i, c->file)) return 0u;
            if (c->file[0] == '-' && !c->file[1]) c->file[0] = 0;
            else if (!leaf_ok(c->file)) return 0u;
            seen |= 8u;
        } else if (key_is(in, len, i, "OPACITY", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v > 100u) return 0u;
            c->opacity = (uint8_t)v;
            seen |= 16u;
        } else if (key_is(in, len, i, "TFN3F", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v < 1u || v > 64u) return 0u;
            c->tfn3_folder = (uint8_t)(v - 1u);
        } else if (key_is(in, len, i, "TFN3N", &after)) {
            i = after;
            if (!parse_leaf(in, len, &i, c->tfn3_name)) return 0u;
            if ((c->tfn3_name[0] == 'O' || c->tfn3_name[0] == 'o') &&
                (c->tfn3_name[1] == 'F' || c->tfn3_name[1] == 'f') &&
                (c->tfn3_name[2] == 'F' || c->tfn3_name[2] == 'f') && !c->tfn3_name[3]) {
                c->tfn3_name[0] = 0;
                c->tfn3_file = 0u;
            } else if (!leaf_ok(c->tfn3_name)) return 0u;
        } else if (key_is(in, len, i, "TFN3I", &after)) {
            i = after;
            if (!parse_u(in, len, &i, &v) || v > 64u) return 0u;
            c->tfn3_file = (uint8_t)v;
        } else if (key_is(in, len, i, "RGB", &after)) {
            i = after;
            if (!parse_curve(in, len, &i, &c->n[0], c->pt[0])) return 0u;
            seen |= 32u;
        } else if (key_is(in, len, i, "R", &after)) {
            i = after;
            if (!parse_curve(in, len, &i, &c->n[1], c->pt[1])) return 0u;
            seen |= 64u;
        } else if (key_is(in, len, i, "G", &after)) {
            i = after;
            if (!parse_curve(in, len, &i, &c->n[2], c->pt[2])) return 0u;
            seen |= 128u;
        } else if (key_is(in, len, i, "B", &after)) {
            i = after;
            if (!parse_curve(in, len, &i, &c->n[3], c->pt[3])) return 0u;
            seen |= 256u;
        } else {
            while (i < len && in[i] && in[i] != '\n') ++i;
        }
        while (i < len && in[i] && in[i] != '\n') ++i;
        if (i < len && in[i] == '\n') ++i;
    }
    return seen == 511u && curve_ok(c);
}
