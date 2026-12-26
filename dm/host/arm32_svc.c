// 32-bit games: system calls. Moves the 32-bit register layout of each call into the 64-bit one svc_dispatch() takes, and back.
// From seedds/nxnative dm/host/hle_arm32.c (MIT, dm/third_party/nxnative/LICENSE).
#include "hle.h"
#include "arm32.h"

uint64_t svc_dispatch(int num, uint64_t *regs, uint64_t orig_addr);

// Translates Horizon 32-bit SVC register conventions (verified against RF4S sdk.bin) into 64-bit svc_dispatch().
static inline uint64_t g32_to_host(uint32_t a) { return a ? (uint64_t)(uintptr_t)(g_guest32_base + (uint64_t)a) : 0; }
static inline uint32_t host_to_g32(uint64_t a) {
    if (!a) return 0;
    uintptr_t b = (uintptr_t)g_guest32_base;
    if (a >= b && a < b + 0x100000000ULL) return (uint32_t)(a - b);
    return (uint32_t)a;
}

void arm32_svc_dispatch(uint32_t num, arm32_ctx_t *ctx) {
    uint64_t r[32] = {0};
    uint32_t *g = ctx->r;
    uint32_t pc = ctx->r[15];
    switch (num) {
    case 0x01: // SetHeapSize: in r1=size; out r0=res, r1=addr32
        r[1] = g[1];
        svc_dispatch(0x01, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = host_to_g32(r[1]);
        return;
    case 0x02: // SetMemoryPermission(addr, size, perm)
        r[0] = g32_to_host(g[0]); r[1] = g[1]; r[2] = g[2];
        svc_dispatch(0x02, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x03: // SetMemoryAttribute(addr, size, mask, attr)
        r[0] = g32_to_host(g[0]); r[1] = g[1]; r[2] = g[2]; r[3] = g[3];
        svc_dispatch(0x03, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x04: case 0x05: // MapMemory / UnmapMemory(dst, src, size)
        r[0] = g32_to_host(g[0]); r[1] = g32_to_host(g[1]); r[2] = g[2];
        svc_dispatch((int)num, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x06: { // QueryMemory(MemoryInfo *out [r0], PageInfo *pout, addr [r2]) -> r0=res, r1=pageinfo
        uint64_t *mi = (uint64_t *)arm32_ptr(g[0]);
        r[0] = (uint64_t)(uintptr_t)mi; r[1] = 0; r[2] = g32_to_host(g[2]);
        svc_dispatch(0x06, r, pc);
        if (r[0] == 0 && mi) {
            // Convert MemoryInfo.addr (field 0, uint64_t) from host pointer to 32-bit guest offset
            uintptr_t b = (uintptr_t)g_guest32_base;
            if (mi[0] >= b && mi[0] < b + 0x100000000ULL) mi[0] -= b;
            else if (mi[0] >= b + 0x100000000ULL) mi[0] = 0x100000000ULL;
        }
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    }
    case 0x07: // ExitProcess
        svc_dispatch(0x07, r, pc);
        return;
    case 0x08: // CreateThread: in r0=prio, r1=entry, r2=arg, r3=stack_top, r4=core -> out r0=res, r1=handle
        r[1] = g32_to_host(g[1]); r[2] = g[2]; r[3] = g32_to_host(g[3]); r[4] = (int32_t)g[0]; r[5] = (int32_t)g[4];
        svc_dispatch(0x08, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    case 0x09: case 0x0A: case 0x11: case 0x12: case 0x16: case 0x17: case 0x19: // single handle/void SVCs
        r[0] = g[0];
        svc_dispatch((int)num, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x0B: // SleepThread(int64_t ns in r0:r1)
        r[0] = ((uint64_t)g[1] << 32) | g[0];
        svc_dispatch(0x0B, r, pc);
        return;
    case 0x0C: // GetThreadPriority(out*, handle [r1]) -> r0=res, r1=prio
        r[1] = g[1];
        svc_dispatch(0x0C, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    case 0x0D: // SetThreadPriority(handle [r0], prio [r1])
        r[0] = g[0]; r[1] = g[1];
        svc_dispatch(0x0D, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x0E: // GetThreadCoreMask(handle [r2]) -> r0=res, r1=core, r2:r3=mask
        r[2] = g[2];
        svc_dispatch(0x0E, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1]; g[2] = (uint32_t)r[2]; g[3] = (uint32_t)(r[2] >> 32);
        return;
    case 0x0F: // SetThreadCoreMask(handle [r0], core [r1], mask [r2:r3])
        r[0] = g[0]; r[1] = (int32_t)g[1]; r[2] = ((uint64_t)g[3] << 32) | g[2];
        svc_dispatch(0x0F, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x10: // GetCurrentProcessorNumber -> r0
        svc_dispatch(0x10, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x13: case 0x14: // MapSharedMemory / UnmapSharedMemory(handle, addr, size, perm)
        r[0] = g[0]; r[1] = g32_to_host(g[1]); r[2] = g[2]; r[3] = g[3];
        svc_dispatch((int)num, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x15: // CreateTransferMemory(addr [r1], size [r2], perm [r3]) -> r0=res, r1=handle
        r[1] = g32_to_host(g[1]); r[2] = g[2]; r[3] = g[3];
        svc_dispatch(0x15, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    case 0x18: // WaitSynchronization: r0:r3=timeout, r1=handles*, r2=num -> r0=res, r1=idx
        r[1] = g32_to_host(g[1]); r[2] = g[2]; r[3] = ((uint64_t)g[3] << 32) | g[0];
        svc_dispatch(0x18, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    case 0x1A: // ArbitrateLock(owner [r0], addr [r1], self [r2])
        r[0] = g[0]; r[1] = g32_to_host(g[1]); r[2] = g[2];
        svc_dispatch(0x1A, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x1B: // ArbitrateUnlock(addr [r0])
        r[0] = g32_to_host(g[0]);
        svc_dispatch(0x1B, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x1C: // WaitProcessWideKeyAtomic(addr [r0], cv [r1], self [r2], timeout [r3:r4])
        r[0] = g32_to_host(g[0]); r[1] = g32_to_host(g[1]); r[2] = g[2]; r[3] = ((uint64_t)g[4] << 32) | g[3];
        svc_dispatch(0x1C, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x1D: // SignalProcessWideKey(cv [r0], count [r1])
        r[0] = g32_to_host(g[0]); r[1] = (int32_t)g[1];
        svc_dispatch(0x1D, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x1E: // GetSystemTick -> r0:r1
        guest_clock_read_wait(); r[0] = guest_ticks();
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)(r[0] >> 32);
        return;
    case 0x1F: // ConnectToNamedPort(name [r1]) -> r0=res, r1=handle
        r[1] = g32_to_host(g[1]);
        svc_dispatch(0x1F, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1];
        return;
    case 0x21: { // SendSyncRequest(handle [r0]) -> message is at TLR[0..0x100)
        extern Result sf_send_sync_request(uint32_t h, uint32_t *m, uint64_t size);
        g[0] = sf_send_sync_request(g[0], (uint32_t *)arm32_ptr(ctx->tls32), 0x100);
        return;
    }
    case 0x22: { // SendSyncRequestWithUserBuffer(buf [r0], size [r1], handle [r2])
        extern Result sf_send_sync_request(uint32_t h, uint32_t *m, uint64_t size);
        g[0] = sf_send_sync_request(g[2], (uint32_t *)arm32_ptr(g[0]), g[1]);
        return;
    }
    case 0x25: // GetThreadId(handle [r1]) -> r0=res, r1:r2=tid
        r[1] = g[1];
        svc_dispatch(0x25, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1]; g[2] = (uint32_t)(r[1] >> 32);
        return;
    case 0x26: { // Break(reason, ptr, size)
        uint32_t poff = 0, loff = 0, val = (g[1] && g[2] == 4) ? *(const uint32_t *)arm32_ptr(g[1]) : 0;
        const char *pm = arm32_pc_desc(ctx->r[15], &poff), *lm = arm32_pc_desc(ctx->r[14], &loff);
        LOG("arm32 Break at %s+%#x lr=%s+%#x r0=%#x r1=%#x(*=%#x) r2=%#x fp=%#x sp=%#x", pm, poff, lm, loff, g[0], g[1], val, g[2], g[11], g[13]);
        // Walk ARM32 stack up to next 64 KiB boundary (never cross stack top guard page)
        char bt[512] = {0}; int pos = 0;
        uint32_t sp = g[13], sp_lim = (sp + 0x10000u) & ~0xffffu;
        if (sp_lim - sp > 0x400) sp_lim = sp + 0x400;
        for (uint32_t a = sp; a + 4 <= sp_lim && pos < 440; a += 4) {
            if (a < ARM32_MOD_START || a >= ARM32_HEAP_START + ARM32_HEAP_SIZE) break;
            uint32_t w = *(const uint32_t *)arm32_ptr(a);
            uint32_t moff = 0; const char *mn = arm32_pc_desc(w, &moff);
            if (mn && mn[0] != '?') pos += snprintf(bt + pos, sizeof bt - (size_t)pos, " [+0x%x]%s+%#x", a - sp, mn, moff);
        }
        if (pos) LOG("arm32 stack:%s", bt);
        r[0] = g[0]; r[1] = g32_to_host(g[1]); r[2] = g[2];
        svc_dispatch(0x26, r, pc);
        return;
    }
    case 0x27: // OutputDebugString(ptr, len)
        r[0] = g32_to_host(g[0]); r[1] = g[1];
        svc_dispatch(0x27, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x29: { // GetInfo: r1=id, r2=handle, r0:r3=subid -> r0=res, r1:r2=val
        uint32_t id = g[1];
        r[1] = id; r[2] = g[2]; r[3] = ((uint64_t)g[3] << 32) | g[0];
        svc_dispatch(0x29, r, pc);
        uint64_t v = r[1];
        // Convert address InfoTypes to 32-bit guest addresses
        if (r[0] == 0 && (id == 2 /*AliasAddr*/ || id == 4 /*HeapAddr*/ || id == 12 /*AslrAddr*/ || id == 14 /*StackAddr*/ || id == 19 /*UserExcAddr*/))
            v = host_to_g32(v);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)v; g[2] = (uint32_t)(v >> 32);
        return;
    }
    case 0x2C: case 0x2D: // MapPhysicalMemory / UnmapPhysicalMemory(addr, size)
        r[0] = g32_to_host(g[0]); r[1] = g[1];
        svc_dispatch((int)num, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x34: // WaitForAddress(addr [r0], arb_type [r1], value [r2], timeout [r3:r4])
        r[0] = g32_to_host(g[0]); r[1] = g[1]; r[2] = g[2]; r[3] = ((uint64_t)g[4] << 32) | g[3];
        svc_dispatch(0x34, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x35: // SignalToAddress(addr [r0], sig_type [r1], value [r2], count [r3])
        r[0] = g32_to_host(g[0]); r[1] = g[1]; r[2] = g[2]; r[3] = (int32_t)g[3];
        svc_dispatch(0x35, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    case 0x45: // CreateEvent() -> r0=res, r1=write_handle, r2=read_handle
        svc_dispatch(0x45, r, pc);
        g[0] = (uint32_t)r[0]; g[1] = (uint32_t)r[1]; g[2] = (uint32_t)r[2];
        return;
    default:
        r[0] = g[0]; r[1] = g[1]; r[2] = g[2]; r[3] = g[3];
        svc_dispatch((int)num, r, pc);
        g[0] = (uint32_t)r[0];
        return;
    }
}

