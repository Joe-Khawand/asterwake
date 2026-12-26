// 32-bit games: the host calls whose arguments hold pointers or sizes inside structs, by hand. The rest is generated (dm/tools/arm32_thunks.py).
// The struct layouts of the shared fonts, shaders and mapping requests: seedds/nxnative dm/host/hle_arm32.c (MIT, dm/third_party/nxnative/LICENSE)
#include "arm32_custom.h"

static uint32_t stack_word(const arm32_ctx_t *c, uint32_t off) { uint32_t v; memcpy(&v, g_guest32_base + c->r[13] + off, 4); return v; }
static uint64_t stack_long(const arm32_ctx_t *c, uint32_t off) { uint64_t v; memcpy(&v, g_guest32_base + c->r[13] + off, 8); return v; }

// ---- Inline keyboard: the callbacks get a struct without pointers that lies on the host's stack ----
#define KEYBOARD_ARG 0x3fc   // ikb_str_arg (hle_swkbd.c)
static _Atomic uint32_t g_text_fn[8];
static void text_run(int k, const void *arg) {
    static __thread uint32_t at; if (!at) at = arm32_alloc_aux(KEYBOARD_ARG, 8);
    memcpy(arm32_ptr(at), arg, KEYBOARD_ARG);
    arm32_call(g_text_fn[k], at, 0, 0, 0);
}
#define TEXT(k) static void text_##k(const void *arg) { text_run(k, arg); }
TEXT(0) TEXT(1) TEXT(2) TEXT(3) TEXT(4) TEXT(5) TEXT(6) TEXT(7)
void custom_keyboard_text(arm32_ctx_t *c, void *fn) {
    static void (*const host[8])(const void *) = {text_0, text_1, text_2, text_3, text_4, text_5, text_6, text_7};
    uint32_t f = c->r[1]; int k = 0;
    for (uint32_t had = 0; f && k < 8 && !__atomic_compare_exchange_n((uint32_t *)&g_text_fn[k], &had, f, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST) && had != f; had = 0) k++;
    if (k == 8) die("arm32: more than 8 keyboard callbacks");
    ((void (*)(void *, void (*)(const void *)))fn)(arm32_in(c->r[0]), f ? host[k] : NULL);
}

// ---- Shared fonts: the fonts are copied into the game's window once ----
typedef struct { uint32_t type, pad; const void *address; uint64_t size; } font64;
typedef struct { uint32_t type, address, size; } font32;
#define FONTS 16
void custom_shared_fonts(arm32_ctx_t *c, void *fn) {   // bool GetSharedFont(int *count, SharedFontData *out, int max, LanguageCode)
    font64 f[FONTS] = {0}; int n = 0, max = (int)c->r[2]; font32 *out = arm32_ptr(c->r[1]);
    unsigned ok = ((unsigned (*)(int *, font64 *, int, uint64_t))fn)(&n, f, max < 0 ? 0 : max > FONTS ? FONTS : max, stack_long(c, 0));
    for (int i = 0; i < n && i < max && i < FONTS; i++) out[i] = (font32){f[i].type, arm32_mirror(f[i].address, f[i].size), (uint32_t)f[i].size};
    *(int *)arm32_ptr(c->r[0]) = n; c->r[0] = ok;
}
void custom_font_lists(arm32_ctx_t *c, void *fn) {   // bool GetSharedFontInOrderOfPriority(int *count, SharedFontType *, const void **, size_t *, int max, LanguageCode)
    uint32_t type[FONTS]; const void *address[FONTS]; uint64_t size[FONTS]; int n = 0, max = (int)stack_word(c, 0);
    unsigned ok = ((unsigned (*)(int *, uint32_t *, const void **, uint64_t *, int, uint64_t))fn)(&n, type, address, size, max < 0 ? 0 : max > FONTS ? FONTS : max, stack_long(c, 8));
    uint32_t *t = arm32_ptr(c->r[1]), *a = arm32_ptr(c->r[2]), *s = arm32_ptr(c->r[3]);
    for (int i = 0; i < n; i++) { t[i] = type[i]; a[i] = arm32_mirror(address[i], size[i]); s[i] = (uint32_t)size[i]; }
    *(int *)arm32_ptr(c->r[0]) = n; c->r[0] = ok;
}
void custom_font_address(arm32_ctx_t *c, void *fn) {   // const void *GetSharedFontAddress(SharedFontType)
    uint64_t (*size)(int) = (uint64_t (*)(int))arm32_host_function("_ZN2nn2pl17GetSharedFontSizeENS0_14SharedFontTypeE", NULL);
    int type = (int)c->r[0];
    c->r[0] = arm32_mirror(((const void *(*)(int))fn)(type), size ? size(type) : 0);
}
// Built-in fonts: two bytes, then the address and the size
typedef struct { uint8_t type, flag, pad[6]; const void *address; uint64_t size; } built_in64;
static void built_in(uint32_t to, const built_in64 *f) { font32 o = {f->type | f->flag << 8, arm32_mirror(f->address, f->size), (uint32_t)f->size}; memcpy(arm32_ptr(to), &o, sizeof o); }
void custom_built_in_font(arm32_ctx_t *c, void *fn) {   // bool GetBuiltInFontData(BuiltInFontDataNx *, BuiltInFontTypeNx, bool)
    built_in64 f = {0};
    unsigned ok = ((unsigned (*)(void *, int, unsigned))fn)(&f, (int)c->r[1], c->r[2] & 0xff);
    if (ok & 1) built_in(c->r[0], &f);
    c->r[0] = ok;
}
void custom_built_in_fonts(arm32_ctx_t *c, void *fn) {   // bool GetBuiltInFontDataSet(int *count, BuiltInFontDataNx *, const BuiltInFontTypeNx *, int n, LanguageCode, bool)
    built_in64 f[FONTS] = {0}; int n = 0, want = (int)c->r[3];
    unsigned ok = ((unsigned (*)(int *, void *, const void *, int, uint64_t, unsigned))fn)(&n, f, arm32_ptr(c->r[2]), want > FONTS ? FONTS : want, stack_long(c, 0), stack_word(c, 8) & 0xff);
    for (int i = 0; i < n && i < FONTS; i++) built_in(c->r[1] + i * (uint32_t)sizeof(font32), &f[i]);
    if (c->r[0]) *(int *)arm32_ptr(c->r[0]) = n;
    c->r[0] = ok;
}

// AsyncContext PlayReport::Send(const Uid &): the SDK's own constructor makes a finished one in the caller's storage, as prepo_complete_send (hle_offline.c) does
void custom_prepo_send(arm32_ctx_t *c, void *fn) {
    (void)fn; uint32_t to = c->r[0]; void *init = guest_sym("_ZN2nn5prepo12AsyncContextC1ENS_6ResultE");
    if (!init) die("prepo: missing AsyncContext(Result) constructor");
    arm32_call(arm32_addr(init), to, 0, 0, 0); c->r[0] = to;
}

// ---- Graphics ----
static uint32_t function_by_name(const char *name, void *found) { return found ? arm32_hle_register(name) : 0; }
void custom_function_by_name0(arm32_ctx_t *c, void *fn) { const char *n = arm32_ptr(c->r[0]); c->r[0] = function_by_name(n, ((void *(*)(const char *))fn)(n)); }
void custom_function_by_name1(arm32_ctx_t *c, void *fn) { const char *n = arm32_ptr(c->r[1]); c->r[0] = function_by_name(n, ((void *(*)(void *, const char *))fn)(arm32_in(c->r[0]), n)); }

void custom_window_textures(arm32_ctx_t *c, void *fn) {   // the host keeps the array's address until the window is made
    uint64_t *kept = arm32_words(c->r[0]); const uint32_t *t = arm32_ptr(c->r[2]); int n = (int)c->r[1];
    for (int i = 0; t && i < n && i < 16; i++) kept[i] = (uint64_t)(uintptr_t)arm32_in(t[i]);
    ((void (*)(void *, int, void *))fn)(arm32_in(c->r[0]), n > 16 ? 16 : n, t ? kept : NULL);
}

// NVNshaderData: u64 data, control, and in the Ext form one more word; both are 16 bytes for a 32-bit game
static void shaders(arm32_ctx_t *c, void *fn, int words) {
    uint64_t to[8 * 3] = {0}; const uint8_t *from = arm32_ptr(c->r[2]); int n = (int)c->r[1];
    if (n < 0 || n > 8) { LOG("[RED] arm32: a program of %d shaders", n); c->r[0] = 0; return; }
    for (int i = 0; from && i < n; i++) {
        uint32_t w[4]; memcpy(w, from + i * 16, 16);
        to[i * words] = w[0] | (uint64_t)w[1] << 32; to[i * words + 1] = (uint64_t)(uintptr_t)arm32_ptr(w[2]);
        if (words == 3) to[i * words + 2] = (uint64_t)(uintptr_t)arm32_ptr(w[3]);
    }
    c->r[0] = ((uint8_t (*)(void *, int, const void *))fn)(arm32_in(c->r[0]), n, to);
}
void custom_program_shaders(arm32_ctx_t *c, void *fn) { shaders(c, fn, 2); }
void custom_program_shaders_ext(arm32_ctx_t *c, void *fn) { shaders(c, fn, 3); }

void custom_map_virtual(arm32_ctx_t *c, void *fn) {   // NVNmappingRequest: 0x28 bytes in both, only the pool's address at its start is narrower
    enum { REQUEST = 0x28 };
    int n = (int)c->r[1]; const uint8_t *from = arm32_ptr(c->r[2]); uint8_t *to = from && n > 0 ? malloc((size_t)n * REQUEST) : NULL;
    if (from && n > 0 && !to) die("arm32: %d mapping requests", n);
    for (int i = 0; to && i < n; i++) {
        uint32_t pool; memcpy(&pool, from + i * REQUEST, 4); uint64_t wide = (uint64_t)(uintptr_t)arm32_in(pool);
        memcpy(to + i * REQUEST, from + i * REQUEST, REQUEST); memcpy(to + i * REQUEST, &wide, 8);
    }
    c->r[0] = ((uint8_t (*)(void *, int, const void *))fn)(arm32_in(c->r[0]), n, to);
    free(to);
}
