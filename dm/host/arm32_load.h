// Loading of 32-bit modules (arm32_load.c), called by loader.c where module_t.is_arm32 is set
#pragma once
void arm32_check_layout(const module_t *m, const char *path);
void arm32_map_image(module_t *m, const char *dir);
void arm32_parse_dynamic(module_t *m);
void arm32_relocate(module_t *m);
void arm32_module_init(module_t *m);
