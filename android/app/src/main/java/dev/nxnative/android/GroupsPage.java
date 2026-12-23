package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.ColorMatrix;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.Insets;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Rect;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowMetrics;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntConsumer;
import java.util.function.Supplier;

/** A game's page and Asterwake's settings in the Groups design: every section is a leaning slice, one of them is open and holds the rows.
 *  The rows themselves are the app's own ({@link Ui.Setting}); whoever makes the page puts them into {@link #pane}. */
@SuppressLint("ViewConstructor")
class GroupsPage extends FrameLayout {
    private static final float GAP = 7, FIRST = -40, LAST = 330, ROWS_TOP = 138, ROWS_HIGH = 372, PHONE_TOP = 96, PHONE_FOOT = 86, SIDE = 26;
    private static final int LIVE_MS = 700;

    /** One section: its name, a line on what is in it, and its colour */
    static final class Part {
        final String name, about;
        final int colour;
        Part(String name, String about, int colour) { this.name = name; this.about = about; this.colour = colour; }
        boolean dark() { return colour == R.color.groups_1 || colour == R.color.groups_2 || colour == R.color.groups_quiet; }
        int title() { return colour == R.color.groups_quiet ? R.color.groups_line : dark() ? R.color.groups_title : colour; }
    }

    private static final class Act {
        final Supplier<String> label;
        final String letter;
        final int key;
        final OnClickListener act;
        Slab.Btn btn;
        Act(Supplier<String> label, String letter, int key, OnClickListener act) { this.label = label; this.letter = letter; this.key = key; this.act = act; }
    }

    final LinearLayout pane;
    final Ui.PadScroll scroll;

    final MainActivity a;
    private final List<Part> parts;
    private final int open;
    private final IntConsumer pick;
    private final String name;
    private final Supplier<String> line;
    final Runnable back;
    final List<Act> acts = new ArrayList<>();
    private final Rect placed = new Rect();
    Insets edge = Insets.NONE;
    Slab s;
    float across, high;
    Slab.Board board;
    Drawable cover;
    private ImageView badge;
    private Drawable own;
    private TextView footTitle, footLine;
    private Ui.Setting touched;

    private final Runnable live = new Runnable() {
        @Override public void run() {
            tick();
            postDelayed(this, LIVE_MS);
        }
    };

    /** What can change while the page is open: the buttons' words, a button without words being away */
    void tick() {
        for (Act x : acts) if (x.btn != null) {
            String words = x.label.get();
            if (words != null && !TextUtils.equals(x.btn.getText(), words)) x.btn.setText(words);
            if (x.btn.getVisibility() != (words == null ? GONE : VISIBLE)) x.btn.setVisibility(words == null ? GONE : VISIBLE);
        }
        foot();
    }

    /** @param line what the foot says while no row is selected */
    GroupsPage(MainActivity a, List<Part> parts, int open, IntConsumer pick, String name, Supplier<String> line, Runnable back) {
        super(a);
        this.a = a;
        this.parts = parts;
        this.open = open;
        this.pick = pick;
        this.name = name;
        this.line = line;
        this.back = back;
        setWillNotDraw(false);
        setClipChildren(false);
        scroll = new Ui.PadScroll(a) {
            @Override public View focusSearch(View focused, int dir) {   // down stays in the section while there is more of it to read
                return dir == View.FOCUS_DOWN && canScrollVertically(1) && !holds(super.focusSearch(focused, dir)) ? focused : super.focusSearch(focused, dir);
            }
        };
        scroll.setClipToPadding(false);
        scroll.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> v.setClipBounds(new Rect(0, 0, r - l, b - t)));
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
        pane = new LinearLayout(a);
        pane.setClipToPadding(false);
        pane.setClipChildren(false);   // the rows lean out of their column
        pane.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(pane, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        measureWindow();
        Ui.Setting.hush = s.wide;   // the foot says what the selected row does
    }

    private boolean holds(View v) {
        for (android.view.ViewParent p = v == null ? null : v.getParent(); p != null; p = p.getParent()) if (p == scroll) return true;
        return false;
    }

    /** A button at the foot, the first one being the main one. A letter is shown and its key works only where there is a controller. */
    void act(Supplier<String> label, String letter, int key, OnClickListener act) { acts.add(new Act(label, letter, key, act)); }

    void cover(Drawable d) {
        cover = d;
        if (badge != null) badge.setImageDrawable(picture());
        if (board != null) for (int i = 0; i < board.getChildCount(); i++) board.getChildAt(i).invalidate();
    }

    /** A picture for the badge alone: the slices stay plain */
    void badge(Drawable d) {
        own = d;
        if (badge != null) { badge.setImageDrawable(d); badge.setVisibility(VISIBLE); }
    }

    /** The badge needs bounds of its own, the slices draw the same picture much larger */
    private Drawable picture() { return own != null ? own : cover == null || cover.getConstantState() == null ? null : cover.getConstantState().newDrawable(getResources()); }

    boolean key(KeyEvent e) {
        for (Act x : acts) if (x.key == e.getKeyCode() && x.btn != null && x.btn.getVisibility() == VISIBLE) {
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) x.btn.performClick();
            return true;
        }
        return false;
    }

    // ---- Where everything is ----

    private boolean measureWindow() {
        WindowMetrics m = a.getWindowManager().getCurrentWindowMetrics();
        Rect r = new Rect(m.getBounds());
        if (getWidth() > 0 && getHeight() > 0) r.set(0, 0, getWidth(), getHeight());
        else r.offsetTo(0, 0);
        WindowInsets in = getRootWindowInsets() == null ? m.getWindowInsets() : getRootWindowInsets();
        Insets e = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
        if (s != null && r.equals(placed) && e.equals(edge)) return false;
        placed.set(r);
        edge = e;
        boolean wide = getResources().getConfiguration().screenWidthDp >= 600 && r.width() > r.height();
        float density = getResources().getDisplayMetrics().density;
        s = new Slab(a, wide, wide ? Math.min(r.width() / 1280f, r.height() / 720f) : Math.min(r.width() / 412f, 1.6f * density));
        across = r.width() / s.unit;
        high = r.height() / s.unit;
        return true;
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        measureWindow();
        arrange();
        post(live);
        getViewTreeObserver().addOnPreDrawListener(lean);
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(live);
        getViewTreeObserver().removeOnPreDrawListener(lean);
        super.onDetachedFromWindow();
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) { super.onSizeChanged(w, h, ow, oh); post(this::again); }
    @Override public WindowInsets onApplyWindowInsets(WindowInsets in) { post(this::again); return super.onApplyWindowInsets(in); }

    private void again() {
        if (!isAttachedToWindow() || !measureWindow()) return;
        View f = scroll.findFocus();
        boolean elsewhere = f == null && hasFocus();
        arrange();
        if (f != null) f.requestFocus();
        else if (elsewhere) focusMain();
    }

    /** The main button, the first one that is there */
    boolean focusMain() {
        for (Act x : acts) if (x.btn != null && x.btn.getVisibility() == VISIBLE) return x.btn.requestFocus();
        return false;
    }

    private void arrange() {
        removeAllViews();
        for (Act x : acts) x.btn = null;
        board = new Slab.Board(s);
        addView(board, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
        body();
        buildFoot();
        if (s.wide) buildCorner(); else buildHead();
        tick();
    }

    void body() { if (s.wide) slices(); else bands(); }

    private void slices() {
        int n = parts.size();
        float shut = n > 6 ? 84 : 104, wide = open == n - 1 ? across + 185 - (n - 1) * (shut + GAP) : across + 141 - LAST - GAP - (n - 2) * (shut + GAP);
        float x = FIRST, lean = Math.abs(s.lean);
        for (int i = 0; i < n; i++) {
            Part p = parts.get(i);
            float w = i == open ? wide : i == n - 1 ? LAST : shut;
            s.put(board, new Slice(i, x, w), x, 0, w, high);
            if (i == open) {
                float left = lean * (ROWS_TOP + ROWS_HIGH - high / 2), right = lean * (high / 2 - ROWS_TOP);
                float in = SIDE + Math.max(0, 16 + edge.left / s.unit - (x + SIDE - left));   // the lowest row stays on the screen
                float out = SIDE + (i == n - 1 ? 145 + right + edge.right / s.unit : 0);   // the last slice runs off the screen, its rows do not
                float room = wide - in - out;
                title(p, x + lean * (high / 2 - 55) + in, 22, room, 64);
                TextView about = text(p.about, 28, R.color.groups_line, Slab.SEMI);
                s.put(this, about, x + lean * (high / 2 - 108) + in, 92, room, LayoutParams.WRAP_CONTENT);
                s.put(this, scroll, x - left, ROWS_TOP, wide + left + right, ROWS_HIGH);
                pane.setPaddingRelative(s.px(left + in), 0, s.px(right + out), s.px(16));
            } else {
                String chip = !HintBar.hasPad(a) ? null : i == open - 1 ? "L" : i == open + 1 ? "R" : null;
                float room = i == n - 1 ? 190 : shut - 12;
                TextView t = name(p, 27, room);
                t.setMaxLines(4);
                s.put(board, t, x + 9, 58, room, LayoutParams.WRAP_CONTENT);
                if (chip != null) chip(p, chip, x + 9, 20);
            }
            x += w + GAP;
        }
    }

    private void bands() {
        int n = parts.size();
        float shut = high < 800 ? 42 : 48, gap = 6, top = PHONE_TOP + edge.top / s.unit, slant = Math.abs(s.lean) * across / 2;
        float bottom = high - (acts.isEmpty() ? 0 : PHONE_FOOT) - edge.bottom / s.unit, tall = bottom - slant - top - (n - 1) * (shut + gap), y = top;
        for (int i = 0; i < n; i++) {
            Part p = parts.get(i);
            float h = i == open ? tall : shut;
            s.put(board, new Slice(i, 0, 0), 0, y, across, i == n - 1 ? h + 2 * slant + high - bottom : h);
            if (i == open) {
                title(p, 22, y + slant + 6, across - 44, 38);
                TextView about = text(p.about, 18, R.color.groups_line_phone, Slab.SEMI);
                s.put(this, about, 22, y + slant + 46, across - 44, LayoutParams.WRAP_CONTENT);
                float from = y + slant + 74, to = i == n - 1 ? bottom : y + h - slant - 2;
                s.put(this, scroll, 0, from, across, to - from);
                pane.setPaddingRelative(s.px(16), 0, s.px(16), s.px(14));
            } else {
                TextView t = name(p, p.name.length() > 20 ? 21 : 24, across - 60);   // a long name would run out of the leaning band
                t.setMaxLines(1);
                t.setGravity(Gravity.CENTER_VERTICAL);
                float half = Math.min(across - 60, t.getPaint().measureText(t.getText().toString()) / s.unit) / 2;
                s.put(board, t, 22, y + slant * (1 - 2 * (22 + half) / across), across - 60, shut);   // the band is lower at its start
            }
            y += h + gap;
        }
    }

    private void title(Part p, float x, float y, float w, float size) {
        boolean tall = p.name.codePoints().anyMatch(c -> c >= 0x370 && (c < 0x1E00 || c > 0x1EFF));   // letters the title's font has not: the phone's own stand taller
        float k = p.name.length() > 16 || tall ? .8f : 1;
        TextView t = text(p.name, size * k, p.title(), Slab.HEAVY);
        t.setAllCaps(true);
        t.setAccessibilityHeading(true);
        t.setPadding(0, 0, s.px(10), 0);
        s.put(this, t, x, y + (tall ? 0 : size * (1 - k) * .8f), w, LayoutParams.WRAP_CONTENT);
    }

    TextView text(CharSequence words, float size, int colour, int weight) {
        TextView t = new TextView(a);
        s.style(t, size, s.col(colour), weight);
        t.setText(words);
        t.setMaxLines(1);
        t.setEllipsize(TextUtils.TruncateAt.END);
        return t;
    }

    /** A shut section's name, small enough for its longest word */
    private TextView name(Part p, float size, float room) {
        TextView t = new Slab.Label(s, p.name, size, s.col(p.dark() ? R.color.groups_white : R.color.groups_night), Slab.BOLD);
        float most = 0;
        for (String word : p.name.split("\\s+")) most = Math.max(most, t.getPaint().measureText(word));
        if (most > s.px(room)) s.style(t, Math.max(16, size * s.px(room) / most), t.getCurrentTextColor(), Slab.BOLD);
        t.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);   // the slice says it
        return t;
    }

    private void chip(Part p, String letter, float x, float y) {
        TextView t = new Slab.Label(s, letter, 20, s.col(p.dark() ? R.color.groups_night : p.colour), Slab.BOLD);
        t.setGravity(Gravity.CENTER);
        t.setBackgroundColor(s.col(p.dark() ? R.color.groups_line : R.color.groups_night));
        t.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        s.put(board, t, x, y, 32, 28);
    }

    private void buildFoot() {
        footTitle = footLine = null;
        if (!s.wide) {
            if (acts.isEmpty()) return;
            LinearLayout row = new LinearLayout(a);
            row.setBackgroundColor(s.col(R.color.groups_night));
            row.setPaddingRelative(s.px(18) + edge.left, s.px(14), s.px(18) + edge.right, edge.bottom);
            for (int i = 0; i < acts.size(); i++) {
                Slab.Btn b = button(i, 26, 14);
                s.shrink(b);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, s.px(58), i == 0 ? 1.6f : 1);
                if (i > 0) lp.setMarginStart(s.px(8));
                row.addView(b, lp);
            }
            addView(row, new LayoutParams(LayoutParams.MATCH_PARENT, s.px(PHONE_FOOT) + edge.bottom, Gravity.BOTTOM));
            return;
        }
        LinearLayout foot = new Slab.Lean(s, true, edge.left);
        foot.setOrientation(LinearLayout.VERTICAL);
        foot.setClipChildren(false);
        foot.setClipToPadding(false);
        int most = s.px(across * .56f), side = s.px(56) + edge.left;
        footTitle = text(name, 58, R.color.groups_white, Slab.HEAVY);
        footTitle.setAllCaps(true);
        footTitle.setMaxWidth(most);
        footTitle.setPadding(0, 0, s.px(10), 0);
        footLine = text("", 27, R.color.groups_line, Slab.SEMI);
        footLine.setMaxLines(2);
        footLine.setMaxWidth(most);
        LinearLayout.LayoutParams tl = Ui.wrap(), ll = Ui.wrap();
        tl.setMarginStart(side);
        tl.setMarginEnd(s.px(44));
        ll.setMarginStart(side);
        ll.setMarginEnd(s.px(60));
        foot.addView(footTitle, tl);
        foot.addView(footLine, ll);
        LinearLayout row = acts.isEmpty() ? new LinearLayout(a) : new Slab.Lean(s, false, edge.left);
        row.setPaddingRelative(acts.isEmpty() ? side : s.px(73) + edge.left, 0, 0, 0);
        List<Slab.Btn> all = new ArrayList<>();
        for (int i = 0; i < acts.size(); i++) all.add(button(i, i == 0 ? 36 : 27, i == 0 ? 44 : 30));
        Slab.Btn leave = new Slab.Btn(s, Tx.s(R.string.common_back), s.col(R.color.groups_second), s.col(R.color.groups_white), 27, 30, Slab.BOLD, false, v -> back.run());
        if (HintBar.hasPad(a)) leave.letter("B");
        all.add(acts.isEmpty() ? 0 : 1, leave);
        for (Slab.Btn b : all) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, s.px(64));
            if (b != all.get(0)) lp.setMarginStart(-s.px(Slab.Btn.slant(s, 64) - GAP));
            row.addView(b, lp);
        }
        LinearLayout.LayoutParams rl = Ui.wrap();
        rl.topMargin = s.px(10);
        foot.addView(row, rl);
        foot.setPadding(0, s.px(10), s.px(20), edge.bottom + s.px(14));
        foot.setOnTouchListener((v, e) -> true);   // the slices behind it are not under the finger
        addView(foot, new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.START));
    }

    private Slab.Btn button(int i, float size, float pad) {
        Act x = acts.get(i);
        x.btn = new Slab.Btn(s, "", s.col(i == 0 ? R.color.groups_lilac : R.color.groups_second), s.col(i == 0 ? R.color.groups_night : R.color.groups_white),
            size, pad, i == 0 ? Slab.HEAVY : Slab.BOLD, false, x.act);
        if (i == 0) x.btn.setAllCaps(true);
        if (HintBar.hasPad(a) && x.letter != null) x.btn.letter(x.letter);
        return x.btn;
    }

    /** What the corner says: the game the settings belong to */
    void corner(LinearLayout corner) { badge(corner, 58, 27); }

    private void buildCorner() {
        LinearLayout corner = new Slab.Lean(s, null, 0);
        corner.setGravity(Gravity.CENTER_VERTICAL);
        corner(corner);
        corner.setPaddingRelative(s.px(34), s.px(9), s.px(22) + edge.right, s.px(12) + edge.bottom);
        addView(corner, new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.END));
    }

    private void buildHead() {
        Slab.Btn leave = new Slab.Btn(s, Tx.s(R.string.common_back), s.col(R.color.groups_second), s.col(R.color.groups_white), 23, 14, Slab.BOLD, false, v -> back.run());
        LayoutParams lp = new LayoutParams(LayoutParams.WRAP_CONTENT, s.px(48), Gravity.TOP | Gravity.START);
        lp.topMargin = s.px(12) + edge.top;
        lp.setMarginStart(s.px(16) + edge.left);
        addView(leave, lp);
        LinearLayout head = new LinearLayout(a);
        head.setGravity(Gravity.CENTER_VERTICAL);
        badge(head, 46, 21);
        LayoutParams hl = new LayoutParams(LayoutParams.WRAP_CONTENT, s.px(48), Gravity.TOP | Gravity.END);
        hl.topMargin = lp.topMargin;
        hl.setMarginEnd(s.px(16) + edge.right);
        addView(head, hl);
    }

    private void badge(LinearLayout into, float size, float words) {
        TextView t = text(name, words, R.color.groups_white, Slab.BOLD);
        t.setMaxWidth(s.px(s.wide ? 300 : 200));
        t.setImportantForAccessibility(s.wide ? IMPORTANT_FOR_ACCESSIBILITY_NO : IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        badge = new ImageView(a);
        badge.setImageDrawable(picture());
        badge.setVisibility(picture() == null ? GONE : VISIBLE);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(s.px(size), s.px(size));
        lp.setMarginEnd(s.px(12));
        into.addView(badge, lp);
        into.addView(t);
    }

    // ---- Kept right while it is shown ----

    /** Rows follow the slice's leaning edge, and the foot follows the selected row */
    private final android.view.ViewTreeObserver.OnPreDrawListener lean = this::follow;

    private boolean follow() {
        if (s.wide && !parts.isEmpty()) {
            stagger(pane, scroll.getTop() - scroll.getScrollY());
            foot();
        }
        return true;
    }

    private void stagger(ViewGroup in, float top) {
        for (int i = 0; i < in.getChildCount(); i++) {
            View v = in.getChildAt(i);
            float y = top + v.getTop();
            boolean list = v instanceof LinearLayout && ((LinearLayout) v).getOrientation() == LinearLayout.VERTICAL && v.getBackground() == null && !v.isClickable();
            if (list) stagger((ViewGroup) v, y);
            else {
                float x = s.lean * (y + v.getHeight() / 2f - getHeight() / 2f);
                if (v.getTranslationX() != x) v.setTranslationX(x);
            }
        }
    }

    private void foot() {
        if (footTitle == null) return;
        View f = scroll.findFocus();
        if (f instanceof Ui.Setting.Row) touched = null;
        else if (isInTouchMode()) pressed(pane);
        Ui.Setting on = f instanceof Ui.Setting.Row ? ((Ui.Setting.Row) f).of : touched;
        say(footTitle, on == null ? name : on.title.getText().toString());
        String help = on == null ? line.get() : on.helper().toString();
        say(footLine, help == null || help.isEmpty() ? " " : help);
    }

    /** Under a finger no row keeps the focus: the last one touched is the one the foot explains */
    private void pressed(ViewGroup in) {
        for (int i = 0; i < in.getChildCount(); i++) {
            View v = in.getChildAt(i);
            if (v instanceof Ui.Setting.Row) { if (v.isPressed()) touched = ((Ui.Setting.Row) v).of; }
            else if (v instanceof ViewGroup) pressed((ViewGroup) v);
        }
    }

    static void say(TextView t, String words) { if (!TextUtils.equals(t.getText(), words)) t.setText(words); }

    @Override protected void onDraw(Canvas k) { k.drawColor(s.col(R.color.groups_night)); }

    /** One section's slab: shut it can be picked, open it is the ground its rows lie on */
    private final class Slice extends View implements PadFocus.OwnRing {
        private final Part part;
        private final boolean isOpen;
        private final float x, w;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

        Slice(int i, float x, float w) {
            super(a);
            part = parts.get(i);
            isOpen = i == open;
            this.x = x;
            this.w = w;
            if (isOpen) { setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO); return; }
            setContentDescription(part.name);
            setFocusable(true);
            setOnClickListener(Ui.clickFeedback(v -> pick.accept(i)));
        }

        @Override protected void drawableStateChanged() { super.drawableStateChanged(); invalidate(); }

        @Override protected void onDraw(Canvas k) {
            int fill = s.col(isOpen ? R.color.groups_panel : part.colour);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(isPressed() ? Slab.mix(fill, s.col(R.color.groups_white), .18f) : fill);
            k.drawRect(0, 0, getWidth(), getHeight(), paint);
            if (!isOpen && s.wide && cover != null) picture(k);
            if (!isFocused()) return;
            float line = s.px(6);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(line);
            paint.setColor(s.col(part.colour == R.color.groups_4 ? R.color.groups_night : R.color.groups_white));
            k.drawRect(line / 2, line / 2, getWidth() - line / 2, getHeight() - line / 2, paint);
        }

        /** One grey cover lies behind all slices; each shows the part it is over */
        private void picture(Canvas k) {
            int h = getHeight(), side = GroupsPage.this.getWidth(), from = Math.round(s.rtl ? -(side - s.px(x) - s.px(w)) : -s.px(x));
            Paint layer = new Paint();
            layer.setAlpha(140);
            layer.setBlendMode(android.graphics.BlendMode.MULTIPLY);   // the old mode of that name also clears what the layer leaves empty
            int n = k.save();
            k.clipRect(0, 0, getWidth(), h);
            k.saveLayer(0, 0, getWidth(), h, layer);
            int in = k.save();
            s.upright(k, getWidth() / 2f, h / 2f);
            ColorMatrix grey = new ColorMatrix();
            grey.setSaturation(0);
            cover.setBounds(from, (h - side) / 2, from + side, (h + side) / 2);
            cover.setColorFilter(new ColorMatrixColorFilter(grey));
            cover.draw(k);
            cover.setColorFilter(null);
            k.restoreToCount(in);
            Paint fade = new Paint();   // the names at the top stay readable
            fade.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));
            fade.setShader(new LinearGradient(0, s.px(150), 0, s.px(380), 0, 0xFF000000, Shader.TileMode.CLAMP));
            k.drawRect(0, 0, getWidth(), h, fade);
            k.restoreToCount(n);
        }
    }
}
