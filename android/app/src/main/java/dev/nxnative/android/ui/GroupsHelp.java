package dev.nxnative.android.ui;

import dev.nxnative.android.R;
import dev.nxnative.android.base.Tx;

/**
 * One plain line for each setting that isn't obvious from its name, shown in the Groups look in place of the row's technical text. The dialogs a
 * row opens keep the full text. A row is found by its title. The two titles that both the app and a game use for different things (Resolution,
 * Volume) get their line where the row is built.
 */
final class GroupsHelp {
    private GroupsHelp() {}

    private static final int[][] LINES = {
            {R.string.common_upscaler, R.string.help_upscaler}, {R.string.game_fit_to_screen, R.string.help_fit_to_screen},
            {R.string.game_aspect_ratio, R.string.help_wide_screen}, {R.string.game_texture_detail, R.string.help_texture_detail},
            {R.string.game_fast_or_sharp, R.string.game_size_note}, {R.string.game_console_mode, R.string.help_console_mode}, {R.string.game_motion_clarity, R.string.help_motion_clarity},
            {R.string.common_frame_rate_cap, R.string.help_frame_rate}, {R.string.common_dynamic_resolution, R.string.help_dynamic_resolution},
            {R.string.common_gpu_driver, R.string.help_graphics_driver}, {R.string.game_motion_sensitivity, R.string.help_motion_aiming},
            {R.string.game_cover_image, R.string.help_cover}, {R.string.game_name_row, R.string.help_name},
            {R.string.home_back_up_saves, R.string.help_back_up_saves}, {R.string.settings_language_title, R.string.help_language},
            {R.string.settings_home_layout, R.string.help_home_layout}, {R.string.settings_game_colours, R.string.help_game_colours}, {R.string.settings_ui_sounds, R.string.help_menu_sounds},
            {R.string.settings_lower_screen, R.string.help_lower_screen}, {R.string.settings_frame_generation, R.string.help_frame_generation},
            {R.string.settings_npu, R.string.help_npu}, {R.string.common_use_fast_cores, R.string.help_fast_cores},
            {R.string.settings_overlay, R.string.help_stats}, {R.string.game_mods, R.string.help_mods},
            {R.string.game_ram_saver, R.string.help_ram_saver}, {R.string.game_gpu_timing, R.string.help_gpu_timing},
            {R.string.game_driver_features_title, R.string.help_driver_features}, {R.string.game_hold_resolution, R.string.help_hold_resolution},
            {R.string.game_keep_gpu_clock_up, R.string.help_keep_chip_awake}, {R.string.prepare_only_charging, R.string.help_only_charging}, {R.string.game_skip_query_waits, R.string.help_skip_waits},
            {R.string.game_instanced_draws, R.string.help_group_objects}, {R.string.game_classic_render_passes, R.string.help_older_drawing},
            {R.string.game_fast_fp16_shader_math, R.string.help_shader_math}, {R.string.game_extra_environment, R.string.help_extra_environment},
            {R.string.common_screen_scaling, R.string.help_screen_scaling}, {R.string.settings_startup_log, R.string.help_startup_log},
            {R.string.settings_debug_logs, R.string.help_detailed_logs}, {R.string.settings_shader_workers, R.string.help_cores},
    };

    /** The line for the row with this title; null: it has none, or another look is on */
    static String of(String title) {
        if (!Ui.groups()) return null;
        for (int[] line : LINES) if (Tx.s(line[0]).equals(title)) return Tx.s(line[1]);
        return null;
    }
}
