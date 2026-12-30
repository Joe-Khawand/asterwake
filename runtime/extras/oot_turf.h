// SPDX-License-Identifier: MIT
// The Legend of Zelda: Ocarina of Time (Switch 2): the grass blades' density (DM_OOT_TURF_DENSITY=<10..100>, a percent of the game's own; 100 or unset: the game's).
//
// The turf (the ground's grass blades) is drawn by a task / mesh pipeline from the scenes' Foliage/ResFoliageScene parameters, all of which are in one archive, content:/Pack/
// Foliage.pack.zs: a SARC of binary YAML (BYML) files. hle_fs.c hands the decompressed archive to oot_turf_patch when the game opens it; the scenes' turf density values are
// scaled in place (32-bit floats kept inline in their dictionaries), so no size and no table changes, and the game's file on disk is never written. Read once, when the game
// loads the archive (at its start): a change takes a restart.
//
// Adapted from Royal-Leiru/evenwake 9a5884b56 (MIT).
#pragma once
#include "guest/hle.h"
#include "base/dm.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { OOT_T_ARRAY = 0xc0, OOT_T_DICT = 0xc1, OOT_T_KEYS = 0xc2, OOT_T_FLOAT = 0xd2, OOT_DEPTH = 24, OOT_SEEN = 4096 };
typedef struct { uint8_t *p; uint32_t n, keys, nkeys; double scale; int hits; uint32_t oot_seen[OOT_SEEN]; int nseen; } oot_byml_t;

static uint32_t oot_rd32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static uint32_t oot_rd24(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16; }

static int oot_turf_percent(void) {   // 100: the game's own
    const char *e = getenv("DM_OOT_TURF_DENSITY");
    if (!e || !*e) return 100;
    char *end; long v = strtol(e, &end, 10);
    return *end || v < 10 || v > 100 ? 100 : (int)v;
}
static int oot_turf_wants(const char *path) {   // the archive the game opens is the one to patch
    static const char tail[] = "/Pack/Foliage.pack.zs"; size_t n = strlen(path), t = sizeof tail - 1;
    return n >= t && !strcmp(path + n - t, tail) && oot_turf_percent() < 100;
}

static const char *oot_key_name(const oot_byml_t *b, uint32_t i) {   // the i-th dictionary key, NULL when the table does not hold it
    if (i >= b->nkeys) return NULL;
    uint32_t at = b->keys + 4 + 4 * i; if ((uint64_t)at + 4 > b->n) return NULL;
    uint64_t s = (uint64_t)b->keys + oot_rd32(b->p + at); if (s >= b->n || !memchr(b->p + s, 0, b->n - s)) return NULL;
    return (const char *)b->p + s;
}
static int oot_seen(oot_byml_t *b, uint32_t at) {   // nodes are shared between places in the tree: each once
    for (int i = 0; i < b->nseen; i++) if (b->oot_seen[i] == at) return 1;
    if (b->nseen == OOT_SEEN) return 1;
    b->oot_seen[b->nseen++] = at; return 0;
}
static void oot_walk(oot_byml_t *b, uint32_t at, uint32_t type, int depth) {
    if (depth > OOT_DEPTH || (uint64_t)at + 4 > b->n || b->p[at] != type || oot_seen(b, at)) return;
    uint32_t n = oot_rd24(b->p + at + 1);
    if (type == OOT_T_ARRAY) {   // n type bytes, padded to 4, then n values
        uint32_t v = at + 4 + ((n + 3) & ~3u); if (n > b->n || v + 4ull * n > b->n) return;
        for (uint32_t i = 0; i < n; i++) { uint32_t t = b->p[at + 4 + i]; if (t == OOT_T_ARRAY || t == OOT_T_DICT) oot_walk(b, oot_rd32(b->p + v + 4 * i), t, depth + 1); }
        return;
    }
    if (at + 4 + 8ull * n > b->n) return;
    for (uint32_t i = 0; i < n; i++) {   // an entry: the key's index (24 bits), the value's type, the value or its offset
        uint8_t *e = b->p + at + 4 + 8 * i; uint32_t t = e[3], v = oot_rd32(e + 4);
        if (t == OOT_T_ARRAY || t == OOT_T_DICT) { oot_walk(b, v, t, depth + 1); continue; }
        const char *k = oot_key_name(b, oot_rd24(e)); if (!k || strncmp(k, "Turf", 4)) continue;
        float f; memcpy(&f, &v, 4);
        if (t != OOT_T_FLOAT || !strstr(k, "Density") || !isfinite(f) || f <= 0 || b->scale >= 1) continue;
        f = (float)(f * b->scale); memcpy(e + 4, &f, 4); b->hits++;
    }
}
static int oot_patch_byml(uint8_t *p, uint32_t n, double scale) {
    if (n < 16 || n > INT32_MAX || p[0] != 'Y' || p[1] != 'B') return 0;
    oot_byml_t *b = calloc(1, sizeof *b); if (!b) return 0;
    b->p = p; b->n = n; b->keys = oot_rd32(p + 4); b->scale = scale;
    uint32_t root = oot_rd32(p + 12); int hits = 0;
    if (b->keys && (uint64_t)b->keys + 4 <= n && p[b->keys] == OOT_T_KEYS && root && (uint64_t)root + 4 <= n) {
        b->nkeys = oot_rd24(p + b->keys + 1);
        if (p[root] == OOT_T_DICT || p[root] == OOT_T_ARRAY) oot_walk(b, root, p[root], 0);
        hits = b->hits;
    }
    free(b); return hits;
}
// The archive: SARC (little-endian), its file table SFAT, its names SFNT. Returns the parameters scaled (0: served as it is)
static int oot_turf_patch(const char *path, uint8_t *a, size_t an) {
    int pct = oot_turf_percent();
    if (pct == 100 || an < 0x20 || an > INT32_MAX || memcmp(a, "SARC", 4) || oot_rd32(a + 8) != an) return 0;
    uint32_t hs = a[4] | a[5] << 8, data = oot_rd32(a + 12);
    if (hs < 0x14 || hs + 12 > an || memcmp(a + hs, "SFAT", 4)) return 0;
    const uint8_t *t = a + hs;
    uint32_t nf = t[6] | t[7] << 8, names = hs + 12 + 16 * nf;
    if (names + 8 > data || data > an || memcmp(a + names, "SFNT", 4)) return 0;
    int hits = 0;
    for (uint32_t i = 0; i < nf; i++) {
        const uint8_t *e = t + 12 + 16 * i;
        uint32_t b = oot_rd32(e + 8), c = oot_rd32(e + 12);
        if (c < b || c > an - data) return 0;   // caller discards the temporary copy
        hits += oot_patch_byml(a + data + b, c - b, pct / 100.0);
    }
    if (hits) LOGQ(fs, "oot turf: %s: %d density values at %d %%", path, hits, pct);
    return hits;
}
