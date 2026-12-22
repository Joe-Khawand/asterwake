// The process runs one generated profile. Java configures it before the first GPU check or guest thread.
#pragma once
#include <stdint.h>

#define DM_GENERIC_MAX_MODULES 12  // main, subsdk0 through subsdk9, sdk
struct generic_profile {
    char title_id[17];
    uint64_t program_id, reserve, alias, stack, pool, used, sys_resource;
    int nmodules, console, key_skip;   // key_skip: shader keys leave out GLSLC's compile information (game.tsv shader_key_skip)
    char modules[DM_GENERIC_MAX_MODULES][16];
    char builds[DM_GENERIC_MAX_MODULES][33];
    char display[16];
};

extern struct generic_profile dm_generic;
// Process-wide diagnostic set once before the guest starts, outside the validated pack metadata.
extern int dm_generic_render_cond;
void generic_render_configure(const char *value);
const char *generic_profile_read(struct generic_profile *out, const char *path,
                                 const char *title, const char *pack_modules, const char *pack_build);

#define DM_GAME_ID           dm_generic.title_id
#define DM_GAME_PROGRAM_ID   dm_generic.program_id
#define DM_GAME_MEM_RESERVE  dm_generic.reserve
#define DM_GAME_MEM_ALIAS    dm_generic.alias
#define DM_GAME_MEM_STACK    dm_generic.stack
#define DM_GAME_APP_POOL     dm_generic.pool
#define DM_GAME_MEM_USED     dm_generic.used
#define DM_GAME_SYS_RESOURCE dm_generic.sys_resource
#define DM_GAME_SHADER_KEY_SKIP_OFF 0x770
#define DM_GAME_SHADER_KEY_SKIP_LEN (dm_generic.key_skip ? 0x78 : 0)
