// Raw global memory's pool table (dmsh_abi.h DMSH_GMEM_MAP_*), the parts that need no device (vka_draw.c gmem_map, vka_mem.c vka_mem_sink; t_android_gmem):
// - the lookup hints: the translator's helper (GlobalToStorage.cs TryGenerateRawStorageOp) reads word 6 of entry (chunk & (entries - 1)) for the address's 2 MiB chunk
//   (DMSH_GMEM_HINT_SHIFT); a hint names the entry holding the whole chunk, tagged with the chunk (chunk << 13 | entry), 0 = none, so a missing or colliding one searches.
//   Entry 0's words 6 and 7 are the sink (vk_android_spv.py gmem_sink, the device address where an access in no pool goes), so the chunks that map to entry 0
//   (c = 8192, 16384, ...) get no hint: written there, a hint overwrote the sink's low word;
// - the page table behind the entries (DM_VK_RAWPAGE, vka_spv_rawpage.inc): a directory of 2^19 words, one for each 2 MiB chunk of guest addresses below 2^40, which names
//   the chunk's node (0: the empty one), and nodes of 512 words, the device's page number for each 4 KiB. A page in no pool has the number of a page of zeros
// - the sink's address: 8 KiB aligned, so its low word, read as a hint for those chunks, names entry 0 (its low 13 bits are 0), which the helper takes as no hint
#ifndef VKA_GMEM_H
#define VKA_GMEM_H
#include <stdint.h>
#include <string.h>
#include "../nvn/dmsh_abi.h"

#define VKA_GMEM_INDEX_BITS 13   // log2 DMSH_GMEM_MAP_ENTRIES (GlobalToStorage.GmemMapLog2)
#define VKA_GMEM_HINT_WORD 6
#define VKA_GMEM_CHUNK_BITS DMSH_GMEM_HINT_SHIFT
#define VKA_GMEM_DIR (1u << (40 - VKA_GMEM_CHUNK_BITS))
#define VKA_GMEM_NODE (1u << (VKA_GMEM_CHUNK_BITS - 12))
#define VKA_GMEM_DIR_AT (DMSH_GMEM_MAP_ENTRIES * DMSH_GMEM_MAP_ENTRY / 4u)   // word of the directory; the nodes follow it
#define VKA_GMEM_PAGES_AT (VKA_GMEM_DIR_AT + VKA_GMEM_DIR)
#define VKA_GMEM_SINK_ALIGN (1u << VKA_GMEM_INDEX_BITS)   // a sink address whose index bits are 0 is never a hint

_Static_assert(DMSH_GMEM_MAP_ENTRIES == 1 << VKA_GMEM_INDEX_BITS, "the hint's index bits are the table's");

// The entry whose word 6 holds chunk c's hint; 0 for the chunks whose entry is entry 0 (the sink's): they get none
static inline uint32_t vka_gmem_hint_entry(uint64_t c) { return (uint32_t)(c & (DMSH_GMEM_MAP_ENTRIES - 1)); }

// The hints of a table whose entries 1..k hold the pools [lo, hi) by address (entry i + 1 = pool i): every 2 MiB chunk a pool holds whole, whose tag fits (chunks below
// 2^19, the helper's addrHigh < 256), at its entry unless that is entry 0. A later pool's chunk at the same entry replaces an earlier one's (the tag tells them apart)
// Every other entry's hint word is 0 first: an unused entry is all ones (start ~0), whose word 6 would read as entry 8191 tagged with chunk 2^19 - 1
static inline void vka_gmem_hints(uint8_t *table, const uint64_t *lo, const uint64_t *hi, int k) {
    for (uint32_t e = 1; e < DMSH_GMEM_MAP_ENTRIES; e++) memset(table + (size_t)e * DMSH_GMEM_MAP_ENTRY + VKA_GMEM_HINT_WORD * 4, 0, 4);
    for (int i = 0; i < k && i + 1 < DMSH_GMEM_MAP_ENTRIES; i++) {
        uint64_t size = 1ull << DMSH_GMEM_HINT_SHIFT, first = (lo[i] + size - 1) >> DMSH_GMEM_HINT_SHIFT, last = hi[i] >> DMSH_GMEM_HINT_SHIFT;
        for (uint64_t c = first; c < last && c < (1ull << (32 - VKA_GMEM_INDEX_BITS)); c++) {
            uint32_t e = vka_gmem_hint_entry(c);
            if (!e) continue;   // entry 0: the sink
            uint32_t hint = (uint32_t)(c << VKA_GMEM_INDEX_BITS | (unsigned)(i + 1));
            memcpy(table + (size_t)e * DMSH_GMEM_MAP_ENTRY + VKA_GMEM_HINT_WORD * 4, &hint, sizeof hint);
        }
    }
}

// The page table of the pools [lo, hi), in address order, at device addresses bda. dir and nodes NULL: only counts. The directory must be all 0; zero: the page of zeros.
// Returns the nodes used, the empty one with them. *left: the pages left out (a pool not on page borders, or past what a page number of 32 bits can say): they read 0
static inline uint32_t vka_gmem_pages(uint32_t *dir, uint32_t *nodes, const uint64_t *lo, const uint64_t *hi, const uint64_t *bda, int k, uint64_t zero, uint64_t *left) {
    uint32_t n = 1, z = (uint32_t)(zero >> 12); uint64_t at = 0; *left = 0;   // at: the chunk of the last node, + 1
    if (nodes) for (uint32_t j = 0; j < VKA_GMEM_NODE; j++) nodes[j] = z;
    for (int i = 0; i < k; i++) {
        if (((lo[i] | hi[i] | bda[i]) & 4095) || hi[i] > 1ull << 40 || bda[i] + (hi[i] - lo[i]) > 1ull << 44) { *left += (hi[i] - lo[i] + 4095) >> 12; continue; }
        for (uint64_t a = lo[i]; a < hi[i];) {
            uint64_t c = a >> VKA_GMEM_CHUNK_BITS, end = (c + 1) << VKA_GMEM_CHUNK_BITS; if (end > hi[i]) end = hi[i];
            if (c + 1 < at) { *left += (end - a) >> 12; a = end; continue; }   // (never: the pools are sorted)
            if (c + 1 != at) { at = c + 1; if (nodes) { dir[c] = n * VKA_GMEM_NODE; for (uint32_t j = 0; j < VKA_GMEM_NODE; j++) nodes[n * VKA_GMEM_NODE + j] = z; } n++; }
            if (nodes) for (uint32_t *p = nodes + (n - 1) * VKA_GMEM_NODE; a < end; a += 4096) p[a >> 12 & (VKA_GMEM_NODE - 1)] = (uint32_t)((a - lo[i] + bda[i]) >> 12);
            a = end;
        }
    }
    return n;
}

// The sink's address in a buffer at device address raw of at least 2 * VKA_GMEM_SINK_ALIGN bytes
static inline uint64_t vka_gmem_sink_at(uint64_t raw) { return (raw + VKA_GMEM_SINK_ALIGN - 1) & ~(uint64_t)(VKA_GMEM_SINK_ALIGN - 1); }
#endif
