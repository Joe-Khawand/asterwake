static void saver_returns(void) {
    rc_key old = {42, 1, 0x10000, 8192, 5}, next = old;
    uint64_t k = vktl_gone_key((void *)old.addr, 64, 32, 7), other = k + 1;
    vktl_gone *s = vktl_gone_slot(g_saver_gone, k);
    while (vktl_gone_slot(g_saver_gone, other) != s) other++;
    vktl_gone_note(g_saver_gone, k, 100);
    saver_diag_note(s, old, 9, 0, 1, 1);
    assert(vktl_gone_take(g_saver_gone, k, 130, 1800));
    assert(saver_diag_back(s, old, 130) == 2);
    assert(!vktl_gone_take(g_saver_gone, k, 130, 1800));
    assert(g_sd.cut[0] == 1 && g_sd.back[0] == 1 && g_sd.age[0] == 1 && g_sd.soon == 1);
    vktl_gone_note(g_saver_gone, k, 200);
    saver_diag_note(s, old, 61, 1, 1, 0);
    next.serial++;
    assert(vktl_gone_take(g_saver_gone, k, 2000, 1800));
    assert(saver_diag_back(s, next, 2000) == 1);
    assert(g_sd.repeat == 1 && g_sd.different == 1 && g_sd.back[2] == 1 && g_sd.age[3] == 1);
    vktl_gone_note(g_saver_gone, k, 2100);
    saver_diag_note(s, next, 30, 1, 0, 0);
    next.gen++;
    assert(vktl_gone_take(g_saver_gone, k, 2101, 1800));
    assert(saver_diag_back(s, next, 2101) == 1);
    assert(g_sd.cut[1] == 1 && g_sd.back[1] == 1 && g_sd.different == 2 && g_sd.age[2] == 1);
    vktl_gone_note(g_saver_gone, k, 2200);
    saver_diag_note(s, next, 25, 0, 1, 1);
    vktl_gone_note(g_saver_gone, other, 2201);
    assert(!vktl_gone_take(g_saver_gone, k, 2202, 1800));
    assert(vktl_gone_take(g_saver_gone, other, 2202, 1800));
    assert(!saver_diag_back(s, next, 2202) && g_sd.unknown == 1);
    assert(g_sd.eligible == 2 && g_sd.same == 1 && g_sd.soon == 2);
}

static void atlas_load(void) {
    static _Atomic uint32_t versions[4];
    g_tver = versions;
    atlas_image a[] = {{.serial=11}, {.serial=22}};
    g_ao.im = a; g_ao.n = 2; g_ao.start = 10; g_ao.end = 40;
    uint32_t bits = 1u << 3;
    g_pfb_r[0].n = g_pfb_r[1].n = sizeof bits;
    atlas_watch(3);
    vkps_put(g_sv, 3, &a[0], 11, NULL);
    atlas_feedback(0, &bits);  // pre-load copy
    assert(!a[0].first);
    atlas_capture(1);
    g_tver[3]++;
    vkps_put(g_sv, 3, &a[1], 22, NULL);  // ID reused before readback
    atlas_feedback(1, &bits);
    assert(a[0].count[AO_POOL] == 1 && a[0].read == 20 && a[0].first == 20);
    assert(!a[1].read && !a[1].first && g_ao.changed == 1);
    atlas_note(a + 1, AO_DIRECT, 40);
    assert(!a[1].first);
    vkps_free(g_sv);
    free(g_ao.slot);
}

static void parked_slot(void) {
    uint64_t slot = 0;
    vka_img im = {.mem=(const uint8_t *)&slot, .L.size=8};
    struct park_ent entries[1];
    g_park = entries;
    g_npark = 1;
    g_park[0] = (struct park_ent){&im, 5, 7, 1, 2, 1, 1};
    test_dirty = 1;
    assert(!park_once_stale(&im, 100, 30));  // neighbouring write, zero slot
    slot = 1;
    assert(!park_once_stale(&im, 100, 30));  // unchanged pre-existing data on a dirty page
    slot = 2;
    tracked = 0;
    assert(!park_once_stale(&im, 100, 30));
    tracked = 1; unmapped = 1;
    assert(!park_once_stale(&im, 100, 30));
    unmapped = 0;
    assert(park_once_stale(&im, 100, 30));
    assert(!park_once_stale(&im, 100, 120));  // live increase to the ordinary window
    test_dirty = 0;
    assert(!park_once_stale(&im, 100, 30));  // old bytes
    test_dirty = 1;
    g_park[0].keep = 1;
    assert(!park_once_stale(&im, 100, 30));  // read after drawing
    g_park[0].keep = 0;
    assert(!park_once_stale(&im, 100, 30));
}

static void gpu_regret(void) {
    vka_img im = {.mem=(const uint8_t *)&im, .d={.width=8, .height=8, .format=10}, .first_fence=95};
    uint64_t key = vktl_gone_key(im.mem, 8, 8, 10);
    gpu_gone(&im, 10, GPU_LOAD);
    im.gpu_again = gpu_take(key, 40, 1);
    assert(im.gpu_again == GPU_LOAD && !gpu_take(key, 40, 1));
    im.wr_frame = 42;  // bound only
    vka_img_read(&im);
    vka_img_read(&im);
    assert(g_gpu_regret == 1 && im.gpu_history && !im.gpu_again);
    gpu_gone(&im, 41, GPU_GATE);
    im.gpu_again = gpu_take(key, 42, 1);
    assert(im.gpu_again == GPU_GATE);
    vka_img_drawn(&im);
    vka_img_read(&im);
    gpu_read(&im, 39, 94);  // before this incarnation
    gpu_read(&im, 42, 100);
    assert(!im.gpu_again && g_gpu_regret == 1 && im.gpu_history);
    gpu_read(&im, 41, 98);  // feedback delayed past the redraw
    gpu_read(&im, 41, 98);
    assert(g_gpu_regret == 2 && g_gpu_evicted[GPU_GATE] == 1 && g_gpu_evicted[GPU_LOAD] == 1);
    gpu_gone(&im, 44, GPU_GATE);
    assert(!gpu_take(key, 45, 0) && !gpu_take(key, 46, 1));
}

// The default has to follow memory pressure without a settings refresh.
// At 500 MiB the current state should persist in either direction.
static void keep_windows(void) {
    set_number("DM_VK_RAM_SAVER", 2);
    vktl_cfg cfg = {.saver = 2};
    unsigned generation = vka_env_gen;
    const int available[] = {1200, 500, 300, 500, 800};
    const int expected[] = {60, 60, 12, 12, 60};
    for (int i = 0; i < 5; ++i) {
        available_mb = available[i];
        frame += 300;
        img_limit_update(frame, cfg);
        assert(generation == vka_env_gen);
        assert(img_keep_frames_env() == expected[i]);
        assert(g_img_saver.keep_frames == expected[i]);
    }
    set_number("DM_VK_IMG_KEEP_FRAMES", 18);
    set_number("DM_VK_RAM_SAVER_KEEP_FRAMES", 32);
    available_mb = 200;
    img_limit_update(frame + 300, cfg);
    assert(g_img_tight && img_keep_frames_env() == 18 && g_img_saver.keep_frames == 32);
}

static void batch_claims(void) {
    alarm(10);  // A missed completion wakeup must fail the test.
    up_part parts[8] = {0};
    for (unsigned i = 0; i < 8; i++) parts[i].y0 = i;
    for (int batch = 0; batch < 4000; batch++) {
        unsigned n = batch & 1 ? 2 : 8;
        int fail;
        assert(up_parallel(&parts[8 - n], n, 1 << 20, &fail) && !fail);
        for (unsigned i = 0; i < 8; i++) assert(atomic_exchange(&visits[i], 0) == (i >= 8 - n));
    }
}
