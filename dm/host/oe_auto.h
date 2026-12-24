// The automatic picture size's judgement (hle_oe.c, DM_AUTO_MODE): the full picture (docked) or the smaller one (handheld at graphics scale 2, a 1280x720 window, which the
// game's upscaler or the present takes to the screen), by the GPU time of the game's own scenes on this device. Pure, for t_oe.
//
// Known games start in the size the sessions before found. A game's first start begins full: its title or intro shows the scene's size and what it costs, and unless that leaves
// plenty of room the game goes to the smaller picture at the next moment without a 3D scene (a black frame, a loading screen), as long as nobody plays yet. Playing is the stick held
// over while a 3D scene shows, OA_PLAY_MS in all: a title, a movie and a menu do not get there, and once it is there nothing changes until the next start. What the session's
// scenes cost decides that one. Full once found too slow is not tried again by the same app build and graphics driver, so the size does not go back and forth; another build or driver
// that leaves the smaller picture plenty of room tries it once more.
// Why a first start is not begun smaller: before a game draws, nothing says how large its scenes are. Handheld is the larger scene in some games (Kirby Air Riders) and needlessly small
// in others (PRAGMATA). What the device's other Switch 2 games needed is known, though: where most needed the smaller picture, the title's cost is not waited for (OA_FIRST_PCT).
#ifndef OE_AUTO_H
#define OE_AUTO_H
enum { OA_PLAY_MS = 5000, OA_QUIET = 3,          // frames without a 3D scene that make a moment to change the size in
       OA_SETTLE = 30,                           // shown frames after a change that may still be the old size's
       OA_SMALLER_PCT = 30,                      // the smaller picture must draw this much less (Ocarina of Time: about 15 ms for a million scene pixels), or full stays: handheld is the larger scene in some games
       OA_MIN_PX = 960 * 540 * 12 / 10,          // a full scene of at most about 960x540 is not made smaller (PRAGMATA: 768x432)
       OA_FIRST_PCT = 35,                        // of the period the game asks for: a title that costs more says play will not fit at the full size (a title is the lighter scene)
       OA_SLOW_PCT = 105, OA_EASY_PCT = 50,      // a window of play that does not fit; one with room for the full picture
       OA_WINDOWS = 12,                          // windows of play (5 s each) before a session says anything
       OA_RULE = 2 };                            // raised by a build that draws differently enough or judges differently: every game is looked at again
enum { OA_KNOWN = 1, OA_FULL_SLOW = 2, OA_NO_SMALLER = 4 };   // a size was decided; full was too slow in play; the smaller picture is none, or full is small already
typedef struct { int small, flags; long px[2]; unsigned by; } oa_size;   // what is kept for the game: the next start's size; scene pixels full, small (0: not seen); by: the build and driver that found it
typedef struct { oa_size k; int now, want, quiet, settle, n, slow, easy; double t, played; } oe_auto;   // now: this start's size; played: ms
enum { OA_NOTHING, OA_CHANGE, OA_KEEP };       // OA_CHANGE: go to a->now; OA_KEEP: a->k is new, keep it
static inline void oa_start(oe_auto *a, oa_size k, unsigned by) {
    if (k.by != by) k.flags &= ~OA_FULL_SLOW;
    k.by = by; *a = (oe_auto){.k = k, .now = k.small, .want = k.small, .settle = OA_SETTLE}; }
// A shown frame: the largest 3D pass since the last one in pixels (0: none), and whether the stick is held over
static inline int oa_frame(oe_auto *a, double now_ms, long scene, int stick) {
    double dt = a->t > 0 && now_ms > a->t ? now_ms - a->t : 0; a->t = now_ms; if (dt > 100) dt = 100;
    if (scene > 0) {
        a->quiet = 0; if (stick) a->played += dt;
        if (a->settle) { a->settle--; return OA_NOTHING; }
        long *p = &a->k.px[a->now]; int grew = scene > *p; if (grew) *p = scene;   // (the largest one: a cut scene or a dynamic resolution may draw a smaller one)
        if (grew && a->now && a->k.px[0] && scene * 100 > a->k.px[0] * (100 - OA_SMALLER_PCT)) { a->k.flags |= OA_NO_SMALLER | OA_KNOWN; a->k.small = a->want = 0; return OA_KEEP; }
        return OA_NOTHING;
    }
    a->quiet++;
    if (a->want == a->now || a->quiet < OA_QUIET || a->played >= OA_PLAY_MS) return OA_NOTHING;
    a->now = a->want; a->settle = OA_SETTLE; a->n = a->slow = a->easy = 0; return OA_CHANGE;
}
// The median GPU time over a window of a scene (vka_perf.c, 200 draws or more, the device not throttled) against the period the game asks for. first: the percentage of it a first start's title may cost, -1: a title says nothing
static inline int oa_window(oe_auto *a, double gpu_ms, double asked_ms, int first) {
    if (gpu_ms <= 0 || asked_ms <= 0) return OA_NOTHING;
    int can = a->k.px[0] > OA_MIN_PX && !(a->k.flags & OA_NO_SMALLER);
    if (a->played < OA_PLAY_MS) {
        if (first < 0 || a->now || (a->k.flags & OA_KNOWN) || !can || gpu_ms * 100 <= asked_ms * first) return OA_NOTHING;
        a->want = a->k.small = 1; a->k.flags |= OA_KNOWN; return OA_KEEP;
    }
    a->n++; a->slow += gpu_ms * 100 > asked_ms * OA_SLOW_PCT; a->easy += gpu_ms * 100 <= asked_ms * OA_EASY_PCT;
    if (a->n < OA_WINDOWS) return OA_NOTHING;
    oa_size o = a->k; a->k.flags |= OA_KNOWN;
    if (!a->now) { a->k.small = can && a->slow * 10 >= a->n * 3; if (a->k.small) a->k.flags |= OA_FULL_SLOW; }
    else a->k.small = !(a->easy * 10 >= a->n * 9 && !(a->k.flags & (OA_FULL_SLOW | OA_NO_SMALLER))) && !(a->k.flags & OA_NO_SMALLER);
    return o.small != a->k.small || o.flags != a->k.flags ? OA_KEEP : OA_NOTHING;
}
#endif
