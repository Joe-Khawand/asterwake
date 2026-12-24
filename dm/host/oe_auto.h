// The automatic console mode's judgement (hle_oe.c, DM_AUTO_MODE): docked or handheld, by which picture is smaller, before the player plays. Handheld is not the smaller one in every
// game (Kirby Air Riders draws its scene at 1920x1080 there and at 1536x864 docked). A game sets its sizes in its first frames and follows a mode change while it runs, as on the console, so the
// first start looks at both during the first seconds. Pure, for t_oe
#ifndef OE_AUTO_H
#define OE_AUTO_H
enum { OA_LOOK_MS = 3000, OA_LOOK_FRAMES = 30,   // a mode is looked at for this long at least, from its first shown frame on
       OA_LIMIT_MS = 8000,                       // and for this long at most, while its 3D scene has not shown or the picture did not follow the change
       OA_SMALLER_PCT = 30,                      // handheld has to draw this much less, else docked. A million scene pixels cost about 10 ms (Ocarina of Time on the Thor, the one game
                                                 // measured): its 1440x810 against 1536x864, 12 % less, gives 1 to 2 ms of 47, not worth the picture; 30 % gives about 4
       OA_RULE = 1 };                            // raised by a build that draws differently enough or judges differently: every game is looked at again
typedef struct { int phase; double t0; unsigned frames; long crop[2], scene[2]; } oe_auto;   // phase 0 docked, 1 handheld, 2 done; pixels by operation mode: the window's crop, the 3D scene
enum { OA_NOTHING, OA_TO_HANDHELD, OA_STAY_HANDHELD, OA_BACK_TO_DOCKED };
// A shown frame: its crop and the largest 3D pass since the last one, in pixels (0: none). What to do now
static inline int oa_frame(oe_auto *a, double now_ms, long crop, long scene) {
    if (a->phase > 1 || crop <= 0) return OA_NOTHING;
    int m = !a->phase; if (!a->frames++) a->t0 = now_ms;
    a->crop[m] = crop; if (scene) a->scene[m] = scene;   // (the newest: the first frames after the change are still docked ones)
    double t = now_ms - a->t0; int seen = a->scene[m] && (m || a->crop[0] != a->crop[1] || a->scene[0] != a->scene[1]);
    if (a->frames < OA_LOOK_FRAMES || t < OA_LOOK_MS || (!seen && t < OA_LIMIT_MS)) return OA_NOTHING;
    a->frames = 0; a->phase++;
    if (m) return OA_TO_HANDHELD;
    const long *p = a->scene[0] && a->scene[1] ? a->scene : !a->scene[0] && !a->scene[1] ? a->crop : 0;   // (a scene in one mode alone says nothing: docked)
    return p && p[0] * 100 <= p[1] * (100 - OA_SMALLER_PCT) ? OA_STAY_HANDHELD : OA_BACK_TO_DOCKED;
}
#endif
