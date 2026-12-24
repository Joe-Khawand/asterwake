// The picture a game without a profile starts with (hle_oe.c, DM_AUTO_MODE): Fast (handheld at graphics scale 2, a 1280x720 window, which the game's upscaler or the present takes to
// the screen) or Sharp (docked, the full picture). Pure, for t_oe.
//
// Switch 2 games start Fast, Switch 1 games Sharp, and the player's pick wins: speed never changes it. The one thing learned about a game is which of the two draws less, by the
// sizes of its scenes in play, used from the next start on: handheld is the larger scene in some games (Kirby Air Riders), and a scene that is small already gains nothing (PRAGMATA).
#ifndef OE_AUTO_H
#define OE_AUTO_H
enum { OA_PLAY_MS = 5000,                        // the stick held over that long in all while a 3D scene shows: somebody plays
       OA_SMALLER_PCT = 30,                      // Fast must draw this much less than Sharp
       OA_FLOOR = 960 * 540 * 12 / 10,           // a Sharp scene of at most about 960x540 is not made smaller
       OA_TINY = 960 * 540 * 8 / 10, OA_BIG = 1280 * 720 * 11 / 10,   // a Fast scene outside these: the next start is Sharp, to see its size
       OA_ENOUGH = 60, OA_ROOM_PART = 60,        // windows of play (5 s) before Sharp is suggested, and at most one in OA_ROOM_PART without room for it
       OA_PX_PCT = 60, OA_RATIO_PCT = 256 };     // a guess: this part of a frame's GPU time grows with the scene's pixels (Ocarina of Time 22, PRAGMATA 44); Sharp's pixels against Fast's while not seen (Ocarina's)
typedef struct { long px[2]; int n, tight; } oa_size;   // kept for the game: scene pixels [0] Sharp, [1] Fast (0: not seen); windows of play at Fast, those without room for Sharp
typedef struct { oa_size k; int fast; double t, played; } oe_auto;   // fast: this start's picture; played: ms
// The next start's picture, 1 Fast. sw2: a Switch 2 game
static inline int oa_next(const oa_size *k, int sw2) {
    if (!sw2) return 0;
    if (k->px[0]) return k->px[0] > OA_FLOOR && k->px[1] * 100 <= k->px[0] * (100 - OA_SMALLER_PCT);
    return !k->px[1] || (k->px[1] >= OA_TINY && k->px[1] <= OA_BIG);
}
static inline int oa_room(const oa_size *k) { return k->n >= OA_ENOUGH && k->tight * OA_ROOM_PART <= k->n; }   // the settings may suggest Sharp
// A shown frame: the largest 3D pass since the last one in pixels (0: none), and whether the stick is held over
static inline void oa_frame(oe_auto *a, double now_ms, long scene, int stick) {
    double dt = a->t > 0 && now_ms > a->t ? now_ms - a->t : 0; a->t = now_ms;
    if (scene > 0 && stick) a->played += dt > 100 ? 100 : dt;
    if (a->played >= OA_PLAY_MS && scene > a->k.px[a->fast]) a->k.px[a->fast] = scene;   // (the largest one: a cut scene or a dynamic resolution may draw a smaller one)
}
// The median GPU time over a window of a scene (vka_perf.c, 200 draws or more, the device not throttled) against the period the game asks for
static inline void oa_window(oe_auto *a, double gpu_ms, double asked_ms) {
    if (!a->fast || a->played < OA_PLAY_MS || gpu_ms <= 0 || asked_ms <= 0) return;
    oa_size *k = &a->k; double r = k->px[0] && k->px[1] ? (double)k->px[0] / k->px[1] : OA_RATIO_PCT / 100.0;
    k->n++; k->tight += gpu_ms * (r > 1 ? 1 + (r - 1) * OA_PX_PCT / 100 : 1) > asked_ms;
}
#endif
