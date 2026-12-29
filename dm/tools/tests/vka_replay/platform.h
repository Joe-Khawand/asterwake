#pragma once
#include <stdint.h>
#include <stddef.h>
#include <time.h>

int plat_mem_read(uint64_t addr, void *out, size_t len);
int plat_mem_write(uint64_t addr, const void *src, size_t len);
uint64_t plat_clock_ns(clockid_t clock);
int64_t plat_footprint_bytes(void);

#ifdef __APPLE__
#define pthread_setname_np(thread, name) (pthread_setname_np)(name)
#endif
