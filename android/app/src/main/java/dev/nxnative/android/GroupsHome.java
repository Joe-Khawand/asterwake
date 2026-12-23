package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Insets;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.LayerDrawable;
import android.text.Editable;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.text.style.ForegroundColorSpan;
import android.text.style.RelativeSizeSpan;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.text.Collator;
import java.text.NumberFormat;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * Home sorted into groups by itself: what was played last, what is new, what is getting ready, and everything. The groups are leaning slices, one of them open; the
 * chosen game's name, state and buttons stand at the bottom. The games' own tiles ({@link MainActivity#gameCard}) stay in the page, out of sight: they do the checks and hold the state.
 */
@SuppressLint("ViewConstructor")
final class GroupsHome extends FrameLayout {
    static final int[] COLOURS = {R.color.groups_1, R.color.groups_2, R.color.groups_3, R.color.groups_4};
    /** Up to this many games there is nothing to sort: one group */
    private static final int FEW_GAMES = 6, RECENT_MAX = 8;
    private static final int LONG_LINE = 70;   // letters that fit in one line of the wide foot
    private static final long HOLD_MS = 500, REGROUP_MS = 120;
    private static final float PHONE_TOP = 96, PHONE_FOOT = 214, PHONE_LEAN = 26, COVER_TOP = 138, PHONE_COVER_TOP = 112, PHONE_SWITCH = 48, WIDE_REST = 348;

    /** What the player looked at last; Home is built anew after every change */
    private static String openKey, chosen, spot = "cover";
    private static boolean byPlayed;
    /** Whether a game still has to be prepared, as last found: a new Home knows it before its checks are done */
    private static final Map<String, Boolean> PREP = new HashMap<>();
    private static final Map<String, String> LAST = new HashMap<>();
    /** How far each group is scrolled, and what each game's check said last: a new Home looks as the one before it */
    private static final Map<String, Integer> SCROLLED = new HashMap<>();
    private static final Map<String, String> SAID = new HashMap<>();

    /** One game in one group */
    static final class Item {
        final TextView tile;   // null for a queued game that is not in the list yet
        final MainActivity.TileInfo ti;
        final Game g;
        final String name, id;
        boolean ready = true;
        int turn = -1;   // its place in the queue
        Cover cover;

        Item(TextView tile, MainActivity.TileInfo ti, String name, String id) {
            this.tile = tile;
            this.ti = ti;
            this.g = ti == null ? null : ti.g;
            this.name = name;
            this.id = id;
        }

        boolean ready() { return ready; }

        /** The game's picture once it is read, or null */
        Drawable picture() {
            Drawable d = tile == null ? null : tile.getBackground();
            return d instanceof Ui.CoverDrawable || d instanceof LayerDrawable ? d : null;
        }

        Item copy() {
            Item i = new Item(tile, ti, name, id);
            i.ready = ready;
            i.turn = turn;
            return i;
        }
    }

    private static final class Group {
        final String key, name, note;
        final int colour;
        final List<Item> items;

        Group(String key, int colour, int name, int note, List<Item> items) {
            this.key = key;
            this.colour = colour;
            this.name = Tx.s(name);
            this.note = Tx.s(note);
            this.items = items;
        }
    }

    private final MainActivity a;
    private final FrameLayout holder;
    private final List<View> tiles = new ArrayList<>();
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Runnable regroup = () -> arrange(false);
    private List<Group> groups = new ArrayList<>();
    private Slab s;
    private Insets edge = Insets.NONE;
    private float wide, high;   // this view in design units
    private String made = "";
    private boolean ready, pad;
    private int open;
    private GroupsBoard board;
    private GroupsBoard.Grid grid;
    private Item now;
    private TextView title, line;
    private Slab.Btn main, more, first, add, settings, users, sort;

    GroupsHome(MainActivity a) {
        super(a);
        this.a = a;
        setWillNotDraw(false);
        setClipChildren(false);
        holder = new FrameLayout(a);
        holder.setVisibility(GONE);
        addView(holder);
    }

    /** Keeps a view of Home that is not shown here attached, so that its owner can go on using it */
    void keep(View v) {
        if (v.getParent() instanceof ViewGroup p) p.removeView(v);
        holder.addView(v);
    }

    void add(View tile) {
        MainActivity.TileInfo ti = (MainActivity.TileInfo) tile.getTag();
        tiles.add(tile);
        keep(tile);
        ti.changed = () -> changed(ti);
        ti.st.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence t, int start, int count, int after) { }
            @Override public void onTextChanged(CharSequence t, int start, int before, int count) { }
            @Override public void afterTextChanged(Editable t) { changed(ti); }
        });
    }

    /** All tiles are in */
    void done(String keepSelected) {
        ready = true;
        if (keepSelected != null) chosen = keepSelected;
        arrange(false);
    }

    private void changed(MainActivity.TileInfo ti) {
        if (!ready || now == null) return;
        if (ti.g != null && ti.prep != null && !ti.prep.equals(PREP.put(ti.g.titleId, ti.prep))) { removeCallbacks(regroup); postDelayed(regroup, REGROUP_MS); }
        if (grid != null) for (List<Cover> row : grid.rows) for (Cover c : row) if (c.item.ti == ti) { say(c.item); c.invalidate(); }
        for (GroupsBoard.Slice slice : board.slices) slice.invalidate();
        if (now.ti == ti) foot();
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        post(regroup);
    }

    @Override public WindowInsets onApplyWindowInsets(WindowInsets in) {
        post(regroup);
        return super.onApplyWindowInsets(in);
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(regroup);
        removeCallbacks(hold);
        super.onDetachedFromWindow();
    }

    // ---- What is in which group ----

    /** Sorts the games anew, and builds the screen only when something moved */
    private void arrange(boolean animate) {
        View from = getWidth() > 0 || !(getParent() instanceof View) ? this : (View) getParent();
        int w = from.getWidth(), h = from.getHeight();
        if (!ready || w == 0 || h == 0) return;
        measure(from, w, h);
        List<Group> next = sorted();
        StringBuilder sig = new StringBuilder().append(w).append('x').append(h).append(edge).append(pad);
        for (Group g : next) {
            sig.append('|').append(g.key);
            for (Item i : g.items) sig.append(',').append(i.id).append(i.ready);
        }
        if (sig.toString().equals(made)) return;
        made = sig.toString();
        groups = next;
        build();
    }

    private void measure(View from, int w, int h) {
        android.content.res.Configuration conf = getResources().getConfiguration();
        boolean isWide = conf.screenWidthDp >= 600 && w > h;
        float density = getResources().getDisplayMetrics().density;
        s = new Slab(a, isWide, isWide ? Math.min(w / 1280f, h / 720f) : Math.min(w / 412f, 1.6f * density));
        wide = w / s.unit;
        high = h / s.unit;
        pad = HintBar.hasPad(a);
        WindowInsets in = a.getWindow().getDecorView().getRootWindowInsets();
        Insets all = in == null ? Insets.NONE : in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
        int[] at = new int[2];
        from.getLocationInWindow(at);
        edge = Insets.of(all.left, Math.max(0, all.top - at[1]), all.right, all.bottom);   // the file access card above already stands clear of the top
    }

    private List<Group> sorted() {
        List<Job> queue = queue();
        List<Item> all = new ArrayList<>(), recent = new ArrayList<>(), fresh = new ArrayList<>(), waiting = new ArrayList<>();
        for (View tile : tiles) {
            MainActivity.TileInfo ti = (MainActivity.TileInfo) tile.getTag();
            Item i = new Item((TextView) ((ViewGroup) tile).getChildAt(0), ti, ti.name, ti.id == null ? "adding" : ti.id);
            if (ti.g != null) for (int n = 0; n < queue.size(); n++) if (ti.g.titleId.equals(queue.get(n).titleId())) i.turn = n;
            i.ready = !waiting(i);
            if (ti.g != null) all.add(i);
            if (!i.ready) waiting.add(i);
            else (Prefs.playedMs(a, ti.g.titleId) > 0 ? recent : fresh).add(i);
        }
        for (int n = 0; n < queue.size(); n++) {   // queued, and not in the list yet
            Job job = queue.get(n);
            boolean listed = false;
            for (Item i : all) listed |= i.turn == n;
            if (listed) continue;
            Item i = new Item(null, null, job.name(), "queue" + job.titleId());
            i.ready = false;
            i.turn = n;
            waiting.add(i);
        }
        waiting.sort(Comparator.comparingInt((Item i) -> i.ti != null && i.ti.work ? -1 : i.turn < 0 ? Integer.MAX_VALUE : i.turn));
        List<Group> out = new ArrayList<>();
        if (all.size() <= FEW_GAMES) {
            List<Item> few = new ArrayList<>(all);
            for (Item i : waiting) if (i.g == null) few.add(i);
            if (!few.isEmpty()) out.add(new Group("yours", 3, R.string.groups_yours, R.string.groups_yours_note, few));
            return out;
        }
        recent.sort(Comparator.comparingLong((Item i) -> i.g.used).reversed());
        if (recent.size() > RECENT_MAX) recent = recent.subList(0, RECENT_MAX);
        Collator words = Collator.getInstance(getResources().getConfiguration().getLocales().get(0));
        Comparator<Item> order = (x, y) -> words.compare(x.name, y.name);
        if (byPlayed) order = Comparator.comparingLong((Item i) -> Prefs.playedMs(a, i.g.titleId)).reversed().thenComparing(order);
        List<Item> every = new ArrayList<>();
        for (Item i : all) every.add(i.copy());
        every.sort(order);
        if (!recent.isEmpty()) out.add(new Group("recent", 0, R.string.groups_recent, R.string.groups_recent_note, recent));
        if (!fresh.isEmpty()) out.add(new Group("new", 1, R.string.groups_new, R.string.groups_new_note, fresh));
        if (!waiting.isEmpty()) out.add(new Group("ready", 2, R.string.groups_ready, R.string.groups_ready_note, waiting));
        out.add(new Group("all", 3, R.string.groups_all, R.string.groups_all_note, every));
        return out;
    }

    private List<Job> queue() {
        List<Job> out = new ArrayList<>();
        for (String path : PackService.queued(a)) {
            try { out.add(Job.read(new File(path))); }
            catch (IOException e) { android.util.Log.w("nx", "Home: a queued job cannot be read: " + path, e); }
        }
        return out;
    }

    /** A game that has to be prepared before it can be played. One that only gets an update stays where it is. */
    private static boolean waiting(Item i) {
        if (i.g == null) return true;
        if (i.ti.prep != null) PREP.put(i.g.titleId, i.ti.prep);
        Boolean known = PREP.get(i.g.titleId);
        return known != null ? known : i.ti.work || i.turn >= 0;
    }

    // ---- The screen ----

    private void build() {
        boolean focused = hasFocus();
        String back = spot;
        while (getChildCount() > 1) removeViewAt(getChildCount() - 1);
        grid = null;
        sort = null;
        now = null;
        board = null;
        boolean none = groups.isEmpty();
        if (none) empty(); else slices();
        buildFoot();
        buildCorner(none);
        if (none) { main.setFocusedByDefault(true); foot(); }
        else {
            open = home();
            fill(open, item(groups.get(open), chosen));
            board.show(open, false);
        }
        View chip = a.buildKindChip();
        if (chip != null) {
            LayoutParams lp = new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, s.wide ? Gravity.BOTTOM | Gravity.END : Gravity.TOP | Gravity.START);
            lp.setMargins(s.px(16) + edge.left, s.px(20) + edge.top, s.px(16) + edge.right, s.px(96) + edge.bottom);
            addView(chip, lp);
        }
        if (focused) focus(back);
        else if (!isInTouchMode() && a.getCurrentFocus() == null) focus(back);
    }

    /** The group to open: the one the player was in, if it still has the chosen game */
    private int home() {
        int same = -1, with = -1;
        for (int i = 0; i < groups.size(); i++) {
            if (groups.get(i).key.equals(openKey)) same = i;
            if (with < 0 && item(groups.get(i), chosen) != null) with = i;
        }
        if (same >= 0 && (with < 0 || item(groups.get(same), chosen) != null)) return same;
        return with >= 0 ? with : 0;
    }

    private static Item item(Group g, String id) {
        for (Item i : g.items) if (i.id.equals(id)) return i;
        return null;
    }

    private void slices() {
        float top = PHONE_TOP + edge.top / s.unit;
        board = s.wide ? new GroupsBoard(s, GroupsBoard.WIDE_START, wide + GroupsBoard.WIDE_EXTRA) : new GroupsBoard(s, top, high - top - PHONE_FOOT - PHONE_LEAN - edge.bottom / s.unit);
        for (int n = 0; n < groups.size(); n++) {
            Group g = groups.get(n);
            int which = n;
            GroupsBoard.Slice slice = board.add(s.col(COLOURS[g.colour]), s.col(g.colour < 2 ? R.color.groups_white : R.color.groups_night), g.name, NumberFormat.getInstance().format(g.items.size()), g.items.get(0)::picture);
            slice.setContentDescription(g.name + ", " + NumberFormat.getInstance().format(g.items.size()));
            slice.setOnClickListener(v -> go(which, last(which), false));
        }
        addView(board, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
    }

    private Item last(int group) {
        Item i = item(groups.get(group), LAST.get(groups.get(group).key));
        return i != null ? i : groups.get(group).items.get(0);
    }

    /** The four colours with nothing in them yet */
    private void empty() {
        Slab.Board b = new Slab.Board(s);
        for (int i = 0; i < COLOURS.length; i++) {
            View v = new View(a);
            v.setBackgroundColor(s.col(COLOURS[i]));
            if (s.wide) s.put(b, v, wide - 480 + i * 192, 0, i == COLOURS.length - 1 ? 400 : 185, high);
            else s.put(b, v, 0, PHONE_TOP + edge.top / s.unit + i * 126, wide, i == COLOURS.length - 1 ? high : 120);
        }
        addView(b, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
    }

    /** Opens a group with one of its games chosen */
    private void go(int which, Item item, boolean focus) {
        open = which;
        fill(which, item);
        board.show(which, true);
        if (focus) grid.post(() -> focus("cover"));
    }

    private void fill(int which, Item first) {
        Group g = groups.get(which);
        GroupsBoard.Slice slice = board.slices.get(which);
        slice.removeAllViews();
        openKey = g.key;
        FrameLayout panel = new FrameLayout(a);
        panel.setClipChildren(false);
        boolean last = which == groups.size() - 1, start = which == 0;
        float inset = !s.wide ? 18 : start ? 84 : 32, inner = s.wide ? board.open(which) - inset - (last ? 205 : 26) : wide - 36, top = s.wide ? 24 : 16;
        LinearLayout head = new LinearLayout(a);
        head.setOrientation(LinearLayout.VERTICAL);
        head.setClipChildren(false);
        TextView name = new Slab.Label(s, g.name, s.wide ? 64 : 40, s.col(g.colour < 2 ? R.color.groups_title : COLOURS[g.colour]), Slab.HEAVY);
        name.setAllCaps(true);
        name.setMaxLines(1);
        name.setEllipsize(TextUtils.TruncateAt.END);
        head.addView(name);
        TextView note = new Slab.Label(s, g.note, s.wide ? 28 : 22, s.col(s.wide ? R.color.groups_line : R.color.groups_line_phone), Slab.SEMI);
        note.setMaxLines(s.wide ? 1 : 2);
        note.setEllipsize(TextUtils.TruncateAt.END);
        head.addView(note);
        s.put(panel, head, inset, top, inner, LayoutParams.WRAP_CONTENT);
        sort = null;
        if (g.key.equals("all")) sort = new Slab.Btn(s, Tx.s(byPlayed ? R.string.groups_sort_played : R.string.groups_sort_name), s.col(R.color.groups_second), s.col(R.color.groups_white), s.wide ? 27 : 20, s.wide ? 20 : 12, Slab.BOLD, true, v -> { byPlayed = !byPlayed; SCROLLED.remove("all"); spot = "sort"; arrange(false); });
        else if (g.key.equals("ready")) sort = Slab.charging(s, s.wide ? 27 : 20, s.wide ? 20 : 12, true);
        if (sort != null) {
            boolean under = !s.wide && g.key.equals("ready");   // a phone has no room for the switch beside the title
            LayoutParams lp = new LayoutParams(LayoutParams.WRAP_CONTENT, s.px(s.wide ? 48 : 40), Gravity.TOP | (under ? Gravity.START : Gravity.END));
            lp.setMarginStart(s.px(under ? inset : 0));
            lp.setMarginEnd(s.px(s.wide ? last ? 205 : 26 : 18));
            lp.topMargin = s.px(under ? PHONE_COVER_TOP : top + 4);
            panel.addView(sort, lp);
            track(sort, "sort");
        }
        covers(g, panel, inset, inner, which);
        slice.addView(panel);
        choose(first != null ? first : g.items.get(0), false);
    }

    private void covers(Group g, FrameLayout panel, float inset, float inner, int which) {
        boolean lines = g.key.equals("ready");
        int n = g.items.size(), per = lines ? 1 : s.wide ? n <= 4 ? n : g.key.equals("all") ? 6 : 4 : n == 1 ? 1 : n <= 6 ? 2 : 3, rows = (n + per - 1) / per;
        float top = s.wide ? COVER_TOP : lines ? PHONE_COVER_TOP + PHONE_SWITCH : PHONE_COVER_TOP, room = s.wide ? high - WIDE_REST - edge.bottom / s.unit : board.open(which) - top - 14, each;
        if (lines) each = s.wide ? (room - GroupsBoard.GAP) / Math.max(2, Math.min(3, n)) - GroupsBoard.GAP / 2 : 110;
        else if (s.wide) each = (room - GroupsBoard.GAP * (Math.min(3, rows) - 1)) / Math.min(3, rows);
        else each = Math.min(320, Math.max(150, (room - GroupsBoard.GAP * (rows - 1)) / rows));
        float words = lines ? s.wide ? 37 : 25 : s.wide ? rows == 1 ? 32 : rows == 2 ? 27 : 22 : per == 1 ? 28 : per == 2 ? 22 : 18;
        List<List<Cover>> all = new ArrayList<>();
        for (int r = 0, at = 0; r < rows; r++) {   // spread evenly: 13 games are 5, 4 and 4
            List<Cover> row = new ArrayList<>();
            for (int left = (n - at + rows - r - 1) / (rows - r); left > 0; left--) row.add(cover(g.items.get(at++), words, lines ? s.wide ? 370 : 130 : 0));
            all.add(row);
        }
        grid = new GroupsBoard.Grid(s, all, each, lines ? 1 : s.wide ? 2.1f : 1.6f, s.wide && !lines ? 2 : 0);
        ScrollView scroll = new ScrollView(a);
        scroll.setFocusable(false);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setOverScrollMode(OVER_SCROLL_NEVER);
        scroll.addView(grid);
        scroll.setClipBounds(new android.graphics.Rect(0, 0, s.px(inner), s.px(room)));   // the panel around it lets its children draw outside themselves
        GroupsBoard.keepScroll(scroll, SCROLLED, g.key);
        s.put(panel, scroll, inset, top, inner, room);
        for (Item i : g.items) say(i);
    }

    private Cover cover(Item i, float words, float picture) {
        Cover c = new Cover(s, i, words, picture);
        i.cover = c;
        c.setFocusable(true);
        c.setOnClickListener(v -> { if (now == i) main.performClick(); else choose(i, true); });
        c.setOnLongClickListener(v -> { choose(i, true); return menu(); });
        track(c, "cover");
        return c;
    }

    private boolean menu() {
        if (now == null || now.g == null || now.ti.work) return false;
        a.optionsMenu(now.g);
        return true;
    }

    /** Remembers where a controller is, for a Home that is built anew under it */
    private void track(View v, String where) {
        v.setOnFocusChangeListener((x, on) -> {
            if (on) {
                spot = where;
                if (x instanceof Cover c && c.item != now) choose(c.item, true);
            }
            if (now != null && now.cover != null) { now.cover.thin = !now.cover.isFocused() && !isInTouchMode(); now.cover.invalidate(); }
        });
    }

    private void choose(Item i, boolean animate) {
        now = i;
        chosen = i.id;
        LAST.put(openKey, i.id);
        i.cover.setFocusedByDefault(true);
        grid.choose(i.cover, animate);
        foot();
    }

    // ---- The bottom: the chosen game and what can be done with it ----

    private void buildFoot() {
        LinearLayout foot = s.wide ? new Slab.Lean(s, true, edge.left) : new LinearLayout(a);
        foot.setOrientation(LinearLayout.VERTICAL);
        foot.setClickable(true);   // a tap beside the buttons is not one on the slices behind
        foot.setClipChildren(false);
        foot.setClipToPadding(false);
        if (!s.wide) foot.setBackgroundColor(s.col(R.color.groups_night));
        title = new TextView(a);
        title.setMaxLines(1);
        title.setEllipsize(TextUtils.TruncateAt.END);
        title.setAllCaps(true);
        line = new TextView(a);
        s.style(line, s.wide ? 29 : 22, s.col(s.wide ? R.color.groups_line : R.color.groups_line_phone), Slab.SEMI);
        line.setMaxLines(s.wide ? 1 : 2);
        line.setEllipsize(TextUtils.TruncateAt.END);
        line.setFocusable(false);
        int most = s.px(wide * .56f), side = s.px(s.wide ? 56 : 22) + edge.left;
        if (s.wide) { title.setMaxWidth(most); line.setMaxWidth(most); }
        LinearLayout.LayoutParams tl = Ui.wrap(), ll = Ui.wrap();
        tl.setMarginStart(side);
        tl.setMarginEnd(s.px(s.wide ? 44 : 22));
        ll.setMarginStart(side);
        ll.setMarginEnd(s.px(s.wide ? 44 : 22));
        tl.topMargin = -s.px(s.wide ? 10 : 4);   // the font keeps room above and below its capitals
        ll.topMargin = s.px(s.wide ? -5 : 1);
        foot.addView(title, tl);
        if (!s.wide) ll.weight = 1;   // the buttons stay in one place under one line of words or two
        foot.addView(line, ll);
        float tall = s.wide ? 70 : 58;
        main = new Slab.Btn(s, "", s.col(R.color.groups_lilac), s.col(R.color.groups_night), s.wide ? 40 : 28, s.wide ? 44 : 14, Slab.HEAVY, false, null);
        main.setAllCaps(true);
        more = new Slab.Btn(s, "", s.col(R.color.groups_second), s.col(R.color.groups_white), s.wide ? 29 : 25, s.wide ? 30 : 14, Slab.BOLD, false, null);
        first = new Slab.Btn(s, Tx.s(R.string.groups_first), s.col(R.color.groups_second), s.col(R.color.groups_white), s.wide ? 29 : 25, s.wide ? 30 : 14, Slab.BOLD, false, v -> doFirst());
        first.setVisibility(GONE);
        LinearLayout row = s.wide ? new Slab.Lean(s, false, edge.left) : new LinearLayout(a);
        row.setClipChildren(false);
        if (s.wide) {
            row.setPaddingRelative(s.px(73) + edge.left, 0, 0, 0);
            row.addView(main, new LinearLayout.LayoutParams(LayoutParams.WRAP_CONTENT, s.px(tall)));
            LinearLayout.LayoutParams ml = new LinearLayout.LayoutParams(LayoutParams.WRAP_CONTENT, s.px(tall));
            ml.setMarginStart(-s.px(Slab.Btn.slant(s, tall) - 7));
            row.addView(more, ml);
            row.addView(first, new LinearLayout.LayoutParams(ml));
        } else {
            row.setPaddingRelative(side, 0, s.px(22) + edge.right, 0);
            row.addView(main, new LinearLayout.LayoutParams(0, s.px(tall), 1.6f));
            LinearLayout.LayoutParams ml = new LinearLayout.LayoutParams(0, s.px(tall), 1);
            ml.setMarginStart(s.px(8));
            row.addView(more, ml);
            row.addView(first, new LinearLayout.LayoutParams(ml));
            for (Slab.Btn b : new Slab.Btn[]{main, more, first}) s.shrink(b);
        }
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(s.wide ? LayoutParams.WRAP_CONTENT : LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT);
        rl.topMargin = s.px(s.wide ? 8 : 14);
        foot.addView(row, rl);
        foot.setPadding(0, s.px(s.wide ? 12 : 16), s.wide ? s.px(20) : 0, edge.bottom + (s.wide ? 0 : s.px(18)));
        addView(foot, new LayoutParams(s.wide ? LayoutParams.WRAP_CONTENT : LayoutParams.MATCH_PARENT, s.wide ? LayoutParams.WRAP_CONTENT : s.px(PHONE_FOOT) + edge.bottom, Gravity.BOTTOM | Gravity.START));
        track(main, "main");
        track(more, "more");
        track(first, "first");
        if (pad) { main.letter("A"); more.letter("X"); first.letter("Y"); }
    }

    private void buildCorner(boolean none) {
        LinearLayout corner = s.wide ? new Slab.Lean(s, null, edge.left) : new LinearLayout(a);
        corner.setClipChildren(false);
        float tall = s.wide ? 58 : 46, size = s.wide ? 29 : 23, side = s.wide ? 28 : 14;
        int fill = s.col(R.color.groups_second), ink = s.col(R.color.groups_white);
        users = null;
        List<Users.User> people = Users.list(a);
        if (people.size() > 1) users = new Slab.Btn(s, Users.current(a).name, fill, ink, size, side, Slab.BOLD, false, v -> a.openUsers());
        add = none ? null : new Slab.Btn(s, Tx.s(R.string.home_add_game), fill, ink, size, side, Slab.BOLD, false, v -> a.addGame());
        settings = new Slab.Btn(s, Tx.s(R.string.home_settings), fill, ink, size, side, Slab.BOLD, false, v -> a.page(true));
        settings.dot(Updater.dot(a));
        for (Slab.Btn b : new Slab.Btn[]{users, add, settings}) {
            if (b == null) continue;
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LayoutParams.WRAP_CONTENT, s.px(tall));
            if (corner.getChildCount() > 0) lp.setMarginStart(-s.px(s.wide ? Slab.Btn.slant(s, tall) - 7 : -8));
            corner.addView(b, lp);
            track(b, b == users ? "users" : b == add ? "add" : "settings");
        }
        if (s.wide) corner.setPaddingRelative(s.px(18), s.px(7), s.px(12) + edge.right, s.px(12) + edge.bottom);
        LayoutParams lp = new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, (s.wide ? Gravity.BOTTOM : Gravity.TOP) | Gravity.END);
        if (!s.wide) { lp.topMargin = s.px(12) + edge.top; lp.setMarginEnd(s.px(16) + edge.right); }
        addView(corner, lp);
    }

    void updateDot(boolean on) { if (settings != null) settings.dot(on); }

    /** Home shows again: file access may have been allowed meanwhile */
    void look() {
        if (grid != null) for (List<Cover> row : grid.rows) for (Cover c : row) say(c.item);
        foot();
    }

    /** Says the chosen game's name and state and sets what the two buttons do */
    private void foot() {
        if (main == null) return;
        String name = now == null ? Tx.s(R.string.groups_empty) : now.name;
        s.style(title, s.wide ? name.length() > 22 ? 64 : 80 : name.length() > 16 ? 34 : 44, s.col(R.color.groups_white), Slab.HEAVY);
        set(title, name);
        String says = now == null ? Tx.s(R.string.home_add_a_game_to_start) : line(now);
        boolean small = s.wide && says.length() > LONG_LINE;   // two smaller lines take the height of one
        if (small) s.style(title, 64, s.col(R.color.groups_white), Slab.HEAVY);
        s.style(line, s.wide ? small ? 24 : 29 : 22, s.col(s.wide ? R.color.groups_line : R.color.groups_line_phone), Slab.SEMI);
        line.setMaxLines(s.wide && !small ? 1 : 2);
        set(line, says);
        boolean blocked = now == null ? a.lacksAccess(null) : now.g != null && a.lacksAccess(now.g);
        more.setVisibility(now == null && !blocked ? GONE : VISIBLE);
        boolean behind = now != null && !now.ready && now.turn > 0;
        if (!behind && first.isFocused()) main.requestFocus();
        first.setVisibility(behind ? VISIBLE : GONE);
        line.setOnClickListener(null);
        line.setClickable(false);
        if (now == null) {
            act(R.string.home_add_game, v -> a.addGame());
            set(more, Tx.s(R.string.home_allow_file_access));
            more.setOnClickListener(v -> a.openAccessSettings());
            return;
        }
        Item i = now;
        if (i.ti != null && !i.ti.work && i.ti.st.hasOnClickListeners()) line.setOnClickListener(v -> i.ti.st.performClick());
        set(more, Tx.s(i.ready ? R.string.groups_options : R.string.home_more));
        more.setOnClickListener(v -> { if (i.ti != null && !i.ti.work) a.manage(i.g); else if (i.ti != null && i.ready) a.manage(i.g); else details(i); });
        boolean work = i.ti != null && i.ti.work;
        TextView go = work && !i.ready ? Ondevice.goButton() : null;
        if (work && !i.ready && Ondevice.tileState() == Ondevice.TILE_FAILED) set(more, Tx.s(R.string.common_details));
        if (blocked) act(R.string.home_allow_file_access, v -> a.openAccessSettings());
        else if (go != null) {
            set(main, go.getText());
            main.setOnClickListener(v -> go.performClick());
        }
        else if (i.ti == null || !i.ready && (work || i.turn >= 0)) act(R.string.common_details, v -> details(i));
        else if (i.ti.act == null) act(R.string.common_details, v -> a.manage(i.g));
        else {
            String label = i.ti.act.label.getText().toString(), button = "button " + i.id;
            if (label.isEmpty() && i.ti.prep == null) label = SAID.getOrDefault(button, ""); else SAID.put(button, label);
            set(main, label.isEmpty() ? Tx.s(R.string.common_play) : label);
            main.setOnClickListener(v -> i.ti.act.performClick());
        }
    }

    /** Do this first: the chosen game goes to the front of those that wait */
    private void doFirst() {
        if (now == null) return;
        for (String path : PackService.queued(a)) {
            try { if (now.id.equals("queue" + Job.read(new File(path)).titleId()) || now.g != null && now.g.titleId.equals(Job.read(new File(path)).titleId())) Ondevice.first(a, path); }
            catch (IOException e) { android.util.Log.w("nx", "Home: a queued job cannot be read: " + path, e); }
        }
    }

    private void act(int words, OnClickListener does) {
        set(main, Tx.s(words));
        main.setOnClickListener(does);
    }

    private static void set(TextView t, CharSequence words) { if (!TextUtils.equals(t.getText(), words)) t.setText(words); }

    /** Whether the game cannot be played before it is prepared, as its last check said */
    static boolean needsPreparing(Game g) { return PREP.getOrDefault(g.titleId, true); }

    /** The sheet of the running work, or the queue for a game that waits in it */
    private void details(Item i) {
        Game job = i.ti != null && i.ti.work ? i.g != null ? i.g : Ondevice.jobGame() : null;
        if (job != null) GameSettings.openWork(a, job); else Ondevice.queueButton().performClick();
    }

    private void say(Item i) {
        if (i.cover == null) return;
        boolean work = i.ti != null && i.ti.work;
        float done = work ? Ondevice.progress() : -1;
        String state = line(i), tag = i.ready ? "" : work && done >= 0 ? percent(done) : i.turn == 0 ? Tx.s(R.string.groups_next) : i.turn > 0 ? Tx.s(R.string.groups_waiting) : "";
        SpannableStringBuilder words = new SpannableStringBuilder(i.name).append('\n');
        int from = words.length();
        words.append(state);
        words.setSpan(new RelativeSizeSpan(.74f), from, words.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        words.setSpan(new ForegroundColorSpan(s.col(R.color.groups_line)), from, words.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        i.cover.say(words, tag, i.ready ? -1 : done, i.name + ", " + state);
    }

    static String percent(float part) { return NumberFormat.getPercentInstance().format(Math.floor(part * 100) / 100); }

    private String line(Item i) {
        if (i.ti == null) return Tx.s(R.string.groups_turn);
        if (i.ti.work) return working(i.ready);
        if (i.g != null && a.lacksAccess(i.g)) return Tx.s(R.string.groups_needs_access);
        if (!i.ready && i.turn >= 0) return Tx.s(R.string.groups_turn);
        boolean hidden = i.ti.st.getTag() instanceof Integer kind && (kind & MainActivity.ST_HIDDEN) != 0;
        String said = i.ti.st.getText().toString().replaceFirst("^[\\u25CF\\u2022\\s]+", "");
        if (i.ti.prep == null && SAID.containsKey(i.id)) return SAID.get(i.id);   // until this check is done
        SAID.remove(i.id);
        if (!hidden && !said.isEmpty()) { SAID.put(i.id, said); return said; }
        if (i.ti.prep == null && !i.ready) return Tx.s(R.string.home_needs_preparing);   // as its last check said, until this one is done
        long played = i.g == null ? 0 : Prefs.playedMs(a, i.g.titleId);
        return played > 0 ? Tx.s(R.string.groups_played, GameSettings.playedTime(a, played)) : Tx.s(R.string.groups_ready_to_play);
    }

    /** How the running job stands; `ready` when its game can be played meanwhile */
    static String working(boolean ready) {
        float part = Ondevice.progress();
        String done = percent(Math.max(0, part)), more = Ondevice.progressLine();
        return switch (Ondevice.tileState()) {
            case Ondevice.TILE_RUNNING -> ready ? Tx.s(R.string.groups_update_running, done) : join(Tx.s(R.string.groups_getting_ready, done), more);
            case Ondevice.TILE_PAUSED -> join(Tx.s(ready ? R.string.groups_update_paused : R.string.groups_paused, done), more.equals(Tx.s(R.string.prepare_paused)) ? "" : more.replace(Tx.s(R.string.prepare_paused_name, ""), ""));
            case Ondevice.TILE_QUEUED -> Tx.s(ready ? R.string.groups_update_waiting : R.string.groups_turn);
            default -> more.isEmpty() ? Tx.s(R.string.groups_ready_to_play) : more;
        };
    }

    private static String join(String x, String y) { return y.isEmpty() ? x : x + " · " + y; }

    // ---- A controller or keyboard ----

    private final Runnable hold = () -> { held = true; menu(); };
    private boolean held;

    /** Moves through the leaning screen; a search by position, as Android does it, gets lost in it */
    boolean key(KeyEvent e) {
        int code = e.getKeyCode(), tab = PadFocus.tabStep(code);
        boolean move = code == KeyEvent.KEYCODE_DPAD_LEFT || code == KeyEvent.KEYCODE_DPAD_RIGHT || code == KeyEvent.KEYCODE_DPAD_UP || code == KeyEvent.KEYCODE_DPAD_DOWN;
        boolean x = code == KeyEvent.KEYCODE_BUTTON_X, y = code == KeyEvent.KEYCODE_BUTTON_Y && first != null && first.getVisibility() == VISIBLE, start = code == KeyEvent.KEYCODE_BUTTON_START, select = code == KeyEvent.KEYCODE_BUTTON_SELECT;
        if (main == null || !move && tab == 0 && !x && !y && !start && !select) return false;
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN, once = down && e.getRepeatCount() == 0;
        if (x) {
            if (once) { held = false; postDelayed(hold, HOLD_MS); }
            if (!down) { removeCallbacks(hold); if (!held && now != null) more.performClick(); }
        } else if (y) { if (once) first.performClick(); }
        else if (start) { if (once) settings.performClick(); }
        else if (select) { if (once) a.addGame(); }
        else if (down && tab != 0) { if (now != null && open + tab >= 0 && open + tab < groups.size()) go(open + tab, last(open + tab), true); }
        else if (down) {
            if (!hasFocus()) focus(now == null ? "main" : "cover");
            else if (code == KeyEvent.KEYCODE_DPAD_UP || code == KeyEvent.KEYCODE_DPAD_DOWN) vertical(code == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : -1);
            else sideways((code == KeyEvent.KEYCODE_DPAD_RIGHT ? 1 : -1) * (s.rtl ? -1 : 1));
        }
        return true;
    }

    private void sideways(int by) {
        if (!spot.equals("cover") || now == null) {
            if (spot.equals("sort")) return;
            List<Slab.Btn> row = new ArrayList<>();
            boolean top = spot.equals("add") || spot.equals("settings") || spot.equals("users");
            for (Slab.Btn b : s.wide ? new Slab.Btn[]{main, more, first, users, add, settings} : top ? new Slab.Btn[]{users, add, settings} : new Slab.Btn[]{main, more, first}) if (b != null && b.getVisibility() == VISIBLE) row.add(b);
            int at = row.indexOf(findFocus()) + by;
            if (at >= 0 && at < row.size()) row.get(at).requestFocus();
            return;
        }
        int[] at = place();
        List<Cover> row = grid.rows.get(at[0]);
        int to = at[1] + by;
        if (to >= 0 && to < row.size()) row.get(to).requestFocus();
        else if (s.wide && open + by >= 0 && open + by < groups.size()) {
            go(open + by, groups.get(open + by).items.get(0), true);
            if (by < 0) { List<Cover> first = grid.rows.get(0); choose(first.get(first.size() - 1).item, false); }   // coming from the right: the nearest cover
        }
    }

    private int[] place() {
        for (int r = 0; r < grid.rows.size(); r++) { int c = grid.rows.get(r).indexOf(now.cover); if (c >= 0) return new int[]{r, c}; }
        return new int[]{0, 0};
    }

    private void vertical(int by) {
        if (now == null) {
            if (!s.wide) (by > 0 ? main : settings).requestFocus();
            return;
        }
        switch (spot) {
            case "cover" -> {
                int row = place()[0] + by;
                if (row >= 0 && row < grid.rows.size()) nearest(grid.rows.get(row)).requestFocus();
                else if (by < 0) { if (sort != null) sort.requestFocus(); else above(); }
                else if (!s.wide && open + 1 < groups.size()) go(open + 1, groups.get(open + 1).items.get(0), true);
                else main.requestFocus();
            }
            case "sort" -> { if (by > 0) focus("cover"); else above(); }
            case "main", "more", "first" -> { if (by < 0) focus("cover"); }
            default -> { if (s.wide ? by < 0 : by > 0) focus("cover"); }
        }
    }

    /** Up from the open group's top (phone): the group above, then the buttons over them */
    private void above() {
        if (s.wide) return;
        if (open == 0) { settings.requestFocus(); return; }
        List<Item> items = groups.get(open - 1).items;
        go(open - 1, items.get(items.size() - 1), true);
    }

    private Cover nearest(List<Cover> row) {
        float middle = (now.cover.getLeft() + now.cover.getRight()) / 2f;
        Cover best = row.get(0);
        for (Cover c : row) if (Math.abs((c.getLeft() + c.getRight()) / 2f - middle) < Math.abs((best.getLeft() + best.getRight()) / 2f - middle)) best = c;
        return best;
    }

    private void focus(String where) {
        View v = switch (where) {
            case "main" -> main;
            case "more" -> more;
            case "first" -> first;
            case "add" -> add;
            case "settings" -> settings;
            case "users" -> users;
            case "sort" -> sort;
            default -> null;
        };
        if (v == null || v.getVisibility() != VISIBLE) v = now != null ? now.cover : main;
        v.requestFocus();
    }

    // ---- Drawing ----

    /** The sky: the same few stars every time */
    @Override protected void onDraw(Canvas k) {
        k.drawColor(getContext().getColor(R.color.groups_night));
        paint.setColor(getContext().getColor(R.color.groups_white));
        java.util.Random at = new java.util.Random(7);
        float dp = getResources().getDisplayMetrics().density;
        for (int i = 0; i < 40; i++) {
            paint.setAlpha(60 + at.nextInt(120));
            k.drawCircle(at.nextFloat() * getWidth(), at.nextFloat() * getHeight(), dp * (.5f + at.nextFloat() * .7f), paint);
        }
    }
}
