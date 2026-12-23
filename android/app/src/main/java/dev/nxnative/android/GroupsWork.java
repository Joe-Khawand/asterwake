package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.List;
import java.util.Locale;

/** A game that is getting ready, in the Groups look: its picture fills with colour as far as the work is, with what that means for the player beside it.
 *  Once the work is done it says so and offers Play. The numbers, the words and Pause / Resume / Retry are the job's own (Ondevice). */
@SuppressLint("ViewConstructor")
final class GroupsWork extends GroupsPage {
    private static final float ART_LEFT = -100, ART_WIDE = 760, TEXT_LEFT = 760, TEXT_WIDE = 470, TEXT_TOP = 56;   // wide, in the design's units
    private static final float BAND_TOP = 108, BAND_PART = .3f, HEAD_FOOT = 86;   // phone
    private static final float EDGE = 6;

    private final Game g;
    private final boolean ready;   // it can be played meanwhile: the work is an update
    private final Runnable options;
    private Art art;
    private TextView percent, state, once, leave;
    private Slab.Btn charging;
    private boolean done, left, focused;

    /** @param options shows the game's page instead; also once the job is gone (forgotten, or its files were deleted) */
    GroupsWork(MainActivity a, Game g, boolean ready, Runnable options, Runnable back) {
        super(a, List.of(), 0, null, g.name, () -> line(ready), back);
        this.g = g;
        this.ready = ready;
        this.options = options;
        act(this::mainWords, "X", KeyEvent.KEYCODE_BUTTON_X, v -> { if (done || ready) a.launch(g); else press(); });
        act(() -> ready && !done ? jobWords() : null, "Y", KeyEvent.KEYCODE_BUTTON_Y, v -> press());
        act(() -> done ? null : Tx.s(Ondevice.tileState() == Ondevice.TILE_FAILED ? R.string.common_details : R.string.home_more), "", KeyEvent.KEYCODE_UNKNOWN, v -> Ondevice.sheet(a));
        if (!ready) act(() -> Tx.s(R.string.groups_options), "", KeyEvent.KEYCODE_UNKNOWN, v -> options.run());
    }

    /** Whether the game's job is under way: running, waiting, paused or failed */
    static boolean on(Game g) { return Ondevice.shows(g) && Ondevice.tileState() != Ondevice.TILE_DONE; }

    /** How far the job is, for a button that leads here */
    static String brief(boolean ready) {
        String part = GroupsHome.percent(Math.max(0, Ondevice.progress()));
        if (Ondevice.tileState() == Ondevice.TILE_FAILED) return Tx.s(R.string.prepare_could_not_prepare);
        return Tx.s(Ondevice.tileState() == Ondevice.TILE_PAUSED ? R.string.groups_paused : ready ? R.string.groups_updating : R.string.groups_getting_ready, part);
    }

    private static String line(boolean ready) {
        if (ready) return GroupsHome.working(true);
        int now = Ondevice.tileState();
        if (now == Ondevice.TILE_DONE) return Tx.s(R.string.groups_ready_to_play);
        return now == Ondevice.TILE_PAUSED || now == Ondevice.TILE_FAILED ? brief(false) : Tx.s(R.string.groups_preparing);
    }

    private String mainWords() { return done || ready ? Tx.s(R.string.common_play) : jobWords(); }

    private static String jobWords() {
        TextView go = Ondevice.goButton();
        return go == null ? null : go.getText().toString();
    }

    private static void press() {
        TextView go = Ondevice.goButton();
        if (go != null) go.performClick();
    }

    @Override void body() {
        art = new Art();
        float slant = Math.abs(s.lean) * across / 2, band = high * BAND_PART, top = BAND_TOP + edge.top / s.unit;
        if (s.wide) s.put(board, art, ART_LEFT, 0, ART_WIDE, high);
        else s.put(board, art, 0, top, across, band);
        percent = text("", s.wide ? 140 : 104, R.color.groups_lilac, Slab.HEAVY);
        state = text("", s.wide ? 40 : 28, R.color.groups_white, Slab.BOLD);
        percent.setIncludeFontPadding(false);
        pane.removeAllViews();
        pane.setPadding(0, 0, 0, 0);
        put(percent, 0);
        put(lines(state), s.wide ? 4 : 0);
        put(once = lines(text(Tx.s(ready ? R.string.groups_work_play : R.string.groups_work_once), s.wide ? 31 : 20, R.color.groups_white, Slab.SEMI)), s.wide ? 24 : 12);
        charging = Slab.charging(s, s.wide ? 27 : 20, s.wide ? 20 : 14, false);
        LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, s.px(s.wide ? 52 : 48));
        cl.topMargin = s.px(s.wide ? 20 : 14);
        pane.addView(charging, cl);
        put(leave = lines(text(Tx.s(R.string.groups_work_leave), s.wide ? 29 : 19, R.color.groups_line, Slab.SEMI)), 14);   // last: the only part that may be left out
        if (s.wide) s.put(this, scroll, TEXT_LEFT, TEXT_TOP, Math.min(TEXT_WIDE, across - TEXT_LEFT - 24 - edge.right / s.unit), high - TEXT_TOP - BAR - 12 - edge.bottom / s.unit);
        else {
            float from = top + band + slant + 14;
            s.put(this, scroll, 22, from, across - 44, high - HEAD_FOOT - edge.bottom / s.unit - from);
        }
    }

    private void put(View v, float gap) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        p.topMargin = s.px(gap);
        pane.addView(v, p);
    }

    private static TextView lines(TextView t) {
        t.setSingleLine(false);
        t.setEllipsize(null);
        t.setMaxLines(Integer.MAX_VALUE);
        return t;
    }

    @Override void tick() {
        if (!done && Ondevice.shows(g)) done = Ondevice.tileState() == Ondevice.TILE_DONE;
        else if (!done && !left) {
            left = true;
            post(options);
            return;
        }
        super.tick();
        float part = done ? 1 : Ondevice.progress();
        percent.setVisibility(part < 0 ? GONE : VISIBLE);
        say(percent, GroupsHome.percent(Math.max(0, part)));
        say(state, words());
        int now = Ondevice.tileState();
        once.setVisibility(done ? GONE : VISIBLE);
        charging.setVisibility(done ? GONE : VISIBLE);
        if (done || now == Ondevice.TILE_PAUSED || now == Ondevice.TILE_FAILED) leave.setVisibility(GONE);
        else leave.setVisibility(leave.getBottom() <= scroll.getHeight() ? VISIBLE : INVISIBLE);   // whole or not at all
        art.set(Math.max(0, part), !done && Ondevice.tileState() != Ondevice.TILE_RUNNING);
        if (!focused && !isInTouchMode()) post(() -> focused = focused || focusMain());
    }

    /** What the job is doing, without the part that stands above in large */
    private String words() {
        if (done) return Tx.s(R.string.groups_ready_to_play);
        if (Ondevice.tileState() == Ondevice.TILE_QUEUED) return Tx.s(R.string.groups_turn);
        String said = Ondevice.progressLine();
        for (String cut : Tx.s(R.string.compute_tile, "\n").split("\n")) if (!cut.isBlank() && said.startsWith(cut)) said = cut.replaceFirst("[\\s·:,]+$", "");
        return said.isEmpty() ? Tx.s(R.string.groups_ready) : said;
    }

    /** The game's picture: dark where work is left, in full colour as far as it is done */
    private final class Art extends View {
        private final Paint paint = new Paint(), letter = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final String first = g.name.isBlank() ? "?" : g.name.strip().substring(0, g.name.strip().offsetByCodePoints(0, 1)).toUpperCase(Locale.ROOT);
        private float part;
        private boolean still;

        Art() {
            super(a);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
            letter.setTypeface(Slab.face(a, Slab.HEAVY));
            letter.setTextAlign(Paint.Align.CENTER);
            letter.setColor(s.col(R.color.groups_white));
            letter.setTextSize(s.px(s.wide ? 300 : 170));
        }

        /** Where the picture starts to be seen: on wide screens its left end is off the screen */
        private float from() { return s.wide ? -ART_LEFT * s.unit : 0; }

        void set(float part, boolean still) {
            if (this.part == part && this.still == still) return;
            this.part = part;
            this.still = still;
            invalidate();
        }

        @Override protected void onDraw(Canvas k) {
            int w = getWidth(), h = getHeight();
            float from = from(), at = from + part * (w - from), x = s.rtl ? w - at : at;
            draw(k, 0, w, true);
            if (part <= 0) return;
            draw(k, s.rtl ? x : 0, s.rtl ? w : x, false);
            if (part >= 1) return;
            paint.setColor(s.col(R.color.groups_white));
            k.drawRect(x - s.px(EDGE) / 2f, 0, x + s.px(EDGE) / 2f, h, paint);
        }

        private void draw(Canvas k, float from, float to, boolean dim) {
            int w = getWidth(), h = getHeight(), side = Math.round(s.wide ? Math.max(h, w + Math.abs(s.lean) * h) : Math.max(w, h + Math.abs(s.lean) * w));
            k.save();
            k.clipRect(from, 0, to, h);
            k.drawColor(s.col(dim ? R.color.groups_1 : still ? R.color.groups_2 : R.color.groups_3));
            if (cover != null) {
                s.upright(k, w / 2f, h / 2f);
                cover.setBounds((w - side) / 2, (h - side) / 2, (w + side) / 2, (h + side) / 2);
                cover.setColorFilter(dim ? Slab.tint(1, .45f) : still ? Slab.tint(.7f, .7f) : null);
                cover.draw(k);
                cover.setColorFilter(null);
            } else {   // no picture: the game's first letter, as on its tile on Home
                s.upright(k, (from() + w) / 2f, h / 2f);
                letter.setAlpha(dim ? 60 : 110);
                k.drawText(first, (from() + w) / 2f, h * (s.wide ? .55f : .66f), letter);
            }
            k.restore();
        }
    }
}
