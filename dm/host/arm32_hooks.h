// 32-bit games: what the common host code (loader.c, hle_svc.c, hle_thread.c, hle_sf.c) asks of the arm32_*.c files. Every definition here is weak, so a program without those
// files (the unit tests) has 64-bit games only; the arm32_*.c files do not include this and their definitions win.
#pragma once
#include "arm32.h"
#define ARM32_WEAK __attribute__((weak))
ARM32_WEAK int g_is_arm32;
ARM32_WEAK uint8_t *g_guest32_base;
// loader.c: a module whose table says ARCH 32. Without the loader the first of them stops the program, so the others are never reached
ARM32_WEAK void arm32_check_layout(const module_t *m, const char *path) { die("%s: %s is a 32-bit module, this program has no loader for it", path, m->name); }
ARM32_WEAK void arm32_map_image(module_t *m, const char *dir) { (void)m; (void)dir; }
ARM32_WEAK void arm32_parse_dynamic(module_t *m) { (void)m; }
ARM32_WEAK void arm32_relocate(module_t *m) { (void)m; }
ARM32_WEAK void arm32_module_init(module_t *m) { (void)m; }
// hle_thread.c
ARM32_WEAK void arm32_thread_run(uint64_t entry, uint64_t arg, uint64_t stack_top) { (void)entry; (void)arg; (void)stack_top; }   // host addresses; does not come back
ARM32_WEAK arm32_ctx_t *arm32_thread_ctx(void) { return NULL; }
ARM32_WEAK int arm32_in_code(uint64_t pc) { (void)pc; return 0; }   // a host address inside translated game code
