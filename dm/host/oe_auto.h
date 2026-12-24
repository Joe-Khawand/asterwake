// The automatic picture size's judgement (hle_oe.c, DM_AUTO_MODE): the full picture (docked) or the smaller one (handheld at graphics scale 2, a 1280x720 window, which the
// game's upscaler or the present takes to the screen), by the GPU time of the game's own play on this device. Pure, for t_oe.
//
// Safe first: a Switch 2 game starts smaller and gets the full picture only once OA_ENOUGH windows of play show room for it, a Switch 1 game starts full and leaves it once play shows it
// too slow. A title or an intro is never asked: they are the light scenes. The slowest stretches decide, not the average (oa_next). The size changes between starts, never in play.
// Pixels times frames a second against a budget for the chip do not tell the games apart: Ocarina of Time is too slow at 16 million scene pixels a second (960x540 at 30), Switch 1
// games run at 124 million (1920x1080 at 60). So the size says only where the smaller picture is not one: its scene is larger than OA_BIG (handheld is the larger scene in some games)
// or so small that full must be small already (PRAGMATA: 640x360 against 768x432). Only then, and only before anybody plays, the full size is looked at in the same start:
// at the next moment without a 3D scene, and left again at once if it is the larger one.
#ifndef OE_AUTO_H
#define OE_AUTO_H
enum { OA_PLAY_MS = 5000, OA_QUIET = 3,          // the stick held over that long in all while a 3D scene shows: somebody plays; frames without a 3D scene that make a moment to change the size in
       OA_SETTLE = 30,                           // shown frames after a change that may still be the old size's
       OA_SMALLER_PCT = 30,                      // the smaller picture must draw this much less, or full stays
       OA_FLOOR = 960 * 540 * 12 / 10,           // a full scene of at most about 960x540 is not made smaller
       OA_TINY = 960 * 540 * 8 / 10, OA_BIG = 1280 * 720 * 11 / 10,   // a smaller picture's scene outside these: the full size is looked at
       OA_SLOW_PCT = 105,                        // a window of play (5 s) that does not fit the period the game asks for
       OA_SLOW_N = 3, OA_SLOW_PART = 20,         // too slow: that many windows, and at least one in OA_SLOW_PART
       OA_ENOUGH = 60, OA_ROOM_PART = 60,        // windows of play before the full picture is tried (5 minutes), and at most one in OA_ROOM_PART without room for it
       OA_PX_PCT = 60, OA_RATIO_PCT = 256,       // a guess: this part of a frame's GPU time grows with the scene's pixels (Ocarina of Time 22, PRAGMATA 44); full's pixels against the smaller picture's while not seen (Ocarina's)
       OA_RULE = 3 };                            // raised by a build that judges differently: every game is measured again
typedef struct { long px[2]; int n[2], bad[2], was_slow; unsigned by; } oa_size;   // kept for the game, [0] full, [1] smaller: scene pixels (0: not seen), windows of play, those that did not fit
                                                                                    // (full) or left no room for full (smaller); was_slow: full was too slow for an earlier build; by: the build and driver
typedef struct { oa_size k; int now, want, look, quiet, settle; double t, played; } oe_auto;   // now: this start's size, 1 smaller; look: full is only being looked at; played: ms
enum { OA_NOTHING, OA_CHANGE };                  // OA_CHANGE: go to a->now
static inline int oa_no_smaller(const oa_size *k) { return k->px[0] && (k->px[0] <= OA_FLOOR || (k->px[1] && k->px[1] * 100 > k->px[0] * (100 - OA_SMALLER_PCT))); }
static inline int oa_too_slow(const oa_size *k) { return k->bad[0] >= OA_SLOW_N && k->bad[0] * OA_SLOW_PART >= k->n[0]; }
static inline int oa_room(const oa_size *k) { return k->n[1] >= OA_ENOUGH && k->bad[1] * OA_ROOM_PART <= k->n[1]; }
// The next start's size, 1 smaller. safe: a game that starts smaller while nothing is measured (Switch 2)
static inline int oa_next(const oa_size *k, int safe) {
    if (oa_no_smaller(k)) return 0;
    if (oa_too_slow(k)) return 1;
    if (oa_room(k) || k->n[0] >= OA_ENOUGH) return 0;
    return safe || k->was_slow;
}
static inline void oa_start(oe_auto *a, oa_size k, unsigned by, int safe) {
    int now = oa_next(&k, safe);   // (what the game was given, before the next line)
    if (k.by != by) { if (oa_too_slow(&k)) { k.was_slow = 1; k.n[0] = k.bad[0] = 0; } k.n[1] = k.bad[1] = 0; k.by = by; }   // measured again by another build or driver; a full picture that fits stays
    *a = (oe_auto){.k = k, .now = now, .want = now, .settle = OA_SETTLE};
}
// A shown frame: the largest 3D pass since the last one in pixels (0: none), and whether the stick is held over
static inline int oa_frame(oe_auto *a, double now_ms, long scene, int stick) {
    double dt = a->t > 0 && now_ms > a->t ? now_ms - a->t : 0; a->t = now_ms; if (dt > 100) dt = 100;
    if (scene > 0) {
        a->quiet = 0; if (stick) a->played += dt;
        if (a->settle) { a->settle--; return OA_NOTHING; }
        if (scene > a->k.px[a->now]) a->k.px[a->now] = scene;   // (the largest one: a cut scene or a dynamic resolution may draw a smaller one)
        if (!a->look || oa_no_smaller(&a->k) || a->played >= OA_PLAY_MS) return OA_NOTHING;
        a->look = 0; a->want = a->now = 1; a->settle = OA_SETTLE; return OA_CHANGE;   // full is the larger one: back at once
    }
    a->quiet++;
    if (a->want == a->now || a->quiet < OA_QUIET || a->played >= OA_PLAY_MS) return OA_NOTHING;
    a->now = a->want; a->look = !a->now; a->settle = OA_SETTLE; return OA_CHANGE;
}
// The median GPU time over a window of a scene (vka_perf.c, 200 draws or more, the device not throttled) against the period the game asks for. 1: a window of play, a->k is new
static inline int oa_window(oe_auto *a, double gpu_ms, double asked_ms) {
    if (gpu_ms <= 0 || asked_ms <= 0) return 0;
    oa_size *k = &a->k; int s = a->now;
    if (a->played < OA_PLAY_MS) { if (s && !k->px[0] && k->px[1] && (k->px[1] < OA_TINY || k->px[1] > OA_BIG)) a->want = 0; return 0; }
    double r = k->px[0] && k->px[1] ? (double)k->px[0] / k->px[1] : OA_RATIO_PCT / 100.0, need = s && r > 1 ? 1 + (r - 1) * OA_PX_PCT / 100 : 1;   // the smaller picture's time to full's
    k->n[s]++; k->bad[s] += gpu_ms * need * 100 > asked_ms * (s ? 100 : OA_SLOW_PCT);
    return 1;
}
#endif
