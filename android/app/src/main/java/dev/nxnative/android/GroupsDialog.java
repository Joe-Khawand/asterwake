package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.AbsListView;
import android.widget.Button;
import android.widget.CheckedTextView;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.HeaderViewListAdapter;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;

/**
 * Pop-ups in the Groups look: Android's own AlertDialog with its parts dressed, so every dialog keeps its code, buttons and list.
 * Wide: a leaning box in the middle, the buttons below it on the same lean. Phone: a panel from the bottom with a slanted top edge.
 */
final class GroupsDialog {
    private static final float LEAN = (float) Math.tan(Math.toRadians(11)), SLOPE = (float) Math.tan(Math.toRadians(7));
    private static final int WIDE_BOX = 980, SIDE = 50, EDGE = 14, BAR = 10, LONG_TITLE = 26, LONG_TEXT = 220;
    private static final int[] ON = {android.R.attr.state_selected}, PRESSED = {android.R.attr.state_pressed}, REST = {};

    private final AlertDialog d;
    private final Slab s;
    private final boolean danger;
    private final int windowHeight;
    private ViewGroup panel, buttons;

    private GroupsDialog(AlertDialog d, Slab s, int windowHeight, boolean danger) {
        this.d = d;
        this.s = s;
        this.windowHeight = windowHeight;
        this.danger = danger;
    }

    /** The dialog theme for a screen, or 0 for the screen's own. The pop-ups over a running game keep theirs. */
    static int theme(Context c) { return Ui.groups() && !(c instanceof GameActivity) ? R.style.Theme_Asterwake_GroupsDialog : 0; }

    /** Marks a dialog that deletes something: its edge and its yes button take the danger colour. Before show(). */
    static void danger(AlertDialog d) { d.getWindow().getDecorView().setTag("danger"); }

    /** The measures for a dialog over c's window */
    static Slab slab(Context c) {
        Configuration conf = c.getResources().getConfiguration();
        float density = c.getResources().getDisplayMetrics().density;
        float width = conf.screenWidthDp * density, height = conf.screenHeightDp * density;
        boolean wide = conf.screenWidthDp >= 600 && width > height;
        return new Slab(c, wide, wide ? Math.min(width / 1280f, height / 720f) : Math.min(width / 412f, 1.6f * density));
    }

    /** Dresses the dialog as soon as it is on the screen, before its first frame */
    static void prepare(Context c, AlertDialog d) {
        Window w = d.getWindow();
        View decor = w.getDecorView();   // first: making it resets the window's size
        Slab s = slab(d.getContext());
        boolean wide = s.wide;
        w.setLayout(wide ? s.px(WIDE_BOX) : ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        w.setGravity(wide ? Gravity.CENTER : Gravity.BOTTOM);
        int below = 0;
        if (!wide && c instanceof Activity a) {   // the panel reaches the very bottom, its buttons stay above the system's bar
            WindowInsets in = a.getWindow().getDecorView().getRootWindowInsets();
            if (in != null) below = in.getInsets(WindowInsets.Type.navigationBars()).bottom;
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.setFitInsetsTypes(WindowInsets.Type.systemBars() & ~WindowInsets.Type.navigationBars());
            w.setAttributes(lp);
        }
        int bottom = below;
        decor.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) {
                v.removeOnAttachStateChangeListener(this);
                new GroupsDialog(d, s, Ui.dp(c, c.getResources().getConfiguration().screenHeightDp), "danger".equals(v.getTag())).dress(bottom);
            }
            @Override public void onViewDetachedFromWindow(View v) {}
        });
    }

    private <T extends View> T part(String name) {
        return d.findViewById(d.getContext().getResources().getIdentifier(name, "id", "android"));
    }

    private void dress(int below) {
        panel = part("parentPanel");
        buttons = part("buttonPanel");
        if (panel == null || buttons == null) return;   // a maker's own dialog layout: the theme's colours have to do
        View focus = panel.findFocus();
        title(part("alertTitle"));
        TextView words = d.findViewById(android.R.id.message);
        if (words != null) s.style(words, (s.wide ? 31 : 25) * (words.length() > LONG_TEXT ? .84f : 1), s.col(R.color.groups_line), Slab.SEMI);
        if (d.getListView() != null) list(d.getListView());
        ViewGroup custom = part("customPanel");
        if (custom != null && custom.getVisibility() != View.GONE) custom(custom, true);
        boolean any = buttons();
        ViewGroup content = d.findViewById(android.R.id.content);
        content.setPadding(0, s.px(s.wide ? 20 : 40), 0, s.wide ? s.px(20) : 0);
        panel.setBackground(new Box());
        if (s.wide) {
            for (int i = 0; i < 2; i++) {   // the lean needs more room at the sides the taller the box is
                panel.measure(View.MeasureSpec.makeMeasureSpec(s.px(WIDE_BOX), View.MeasureSpec.EXACTLY),
                        View.MeasureSpec.makeMeasureSpec(windowHeight - s.px(40), View.MeasureSpec.AT_MOST));
                sides(panel.getMeasuredHeight(), panel.getMeasuredHeight() - (any ? buttons.getMeasuredHeight() : 0));
            }
            panel.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
                if (b - t != ob - ot) v.post(() -> sides(v.getHeight(), boxBottom()));
            });
        } else {
            panel.setPadding(0, s.px(65), 0, s.px(any ? 26 : 30) + below);
            for (int i = 0; i < panel.getChildCount(); i++) {   // on the parts: the system's layout forgets the panel's own sides when it sizes them
                View v = panel.getChildAt(i);
                if (v != buttons) v.setPaddingRelative(s.px(24), i > 0 ? s.px(12) : 0, s.px(24), 0);
            }
        }
        if (focus != null) focus.requestFocus();
    }

    private void title(TextView t) {
        if (t == null) return;
        boolean isLong = t.length() > LONG_TITLE, tall = false;
        for (int i = 0; i < t.length(); i++) tall |= t.getText().charAt(i) > 0x24F;   // letters the title face lacks come from a taller one
        s.style(t, (s.wide ? isLong ? 46 : 60 : isLong ? 33 : 40) * (tall ? .8f : 1), s.col(R.color.groups_white), Slab.HEAVY);
        t.setSingleLine(false);
        t.setAllCaps(true);   // after setSingleLine, which would undo it
        t.setMaxLines(4);
        ((View) t.getParent()).setPadding(0, 0, 0, 0);
    }

    private int boxBottom() { return buttons.getVisibility() == View.GONE ? panel.getHeight() : buttons.getTop(); }

    /** Keeps the words of the wide box inside its slanted ends */
    private void sides(int height, int box) {
        int start = Math.round(LEAN * height) + s.px(SIDE + EDGE), end = Math.round(LEAN * box) + s.px(SIDE);
        boolean first = true;
        for (int i = 0; i < panel.getChildCount(); i++) {
            View v = panel.getChildAt(i);
            if (v == buttons || v.getVisibility() == View.GONE) continue;
            int top = s.px(first ? 32 : 14), bottom = last(i) ? s.px(34) : 0;
            first = false;
            if (v.getPaddingStart() != start || v.getPaddingEnd() != end || v.getPaddingBottom() != bottom || v.getPaddingTop() != top) v.setPaddingRelative(start, top, end, bottom);
        }
    }

    private boolean last(int i) {
        for (int n = i + 1; n < panel.getChildCount(); n++) if (panel.getChildAt(n) != buttons && panel.getChildAt(n).getVisibility() != View.GONE) return false;
        return true;
    }

    // ---- What a pop-up holds ----

    private ColorStateList ink() {
        return new ColorStateList(new int[][]{ON, PRESSED, REST}, new int[]{s.col(R.color.groups_night), s.col(R.color.groups_white), s.col(R.color.groups_white)});
    }

    private void list(ListView l) {
        l.setSelector(new ColorDrawable(0));   // the row itself turns lilac
        l.setDivider(null);
        l.setDividerHeight(s.px(6));
        l.setPadding(0, 0, 0, 0);
        ((View) l.getParent()).setScrollIndicators(0);
        l.setScrollIndicators(0);
        int now = l.getCheckedItemPosition();
        l.setAdapter(new HeaderViewListAdapter(null, null, l.getAdapter()) {   // rows are dressed before the list measures them
            @Override public View getView(int at, View old, ViewGroup parent) {
                View row = super.getView(at, old, parent);
                if (!(row.getBackground() instanceof Plate)) row(l, row);
                return row;
            }
        });
        if (now < 0) return;
        l.setItemChecked(now, true);
        l.setSelection(now);
    }

    private void row(ListView l, View row) {
        int height = Math.max(s.px(s.wide ? 62 : 54), Ui.dp(s.c, 44)), side = s.px(20) + Math.round(LEAN * height / 2);
        row.setBackground(new Plate(s, s.col(R.color.groups_second), true));
        row.setMinimumHeight(height);
        row.setPaddingRelative(side, s.px(8), side, s.px(8));
        words(row);
        if (row instanceof TextView t) {
            t.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
            t.setEllipsize(null);
            t.setSingleLine(false);
        }
        if (row instanceof CheckedTextView t && l.getChoiceMode() == AbsListView.CHOICE_MODE_SINGLE) {
            t.setCheckMarkDrawable(null);
            t.setCompoundDrawablesRelativeWithIntrinsicBounds(null, null, new Tick(s, ink()), null);
        } else if (row instanceof CheckedTextView t) {
            t.setCompoundDrawableTintList(ink());
        }
    }

    private void words(View v) {
        if (v instanceof TextView t) s.style(t, s.wide ? 30 : 23, 0, Slab.BOLD);
        if (v instanceof TextView t) t.setTextColor(ink());
        if (v instanceof ViewGroup g) for (int i = 0; i < g.getChildCount(); i++) words(g.getChildAt(i));
    }

    /** A dialog's own views: the app's typeface, a dark ground for text fields; the box already keeps the distance to its sides */
    private void custom(View v, boolean outer) {
        if (v instanceof EditText t) {
            s.style(t, s.wide ? 35 : 29, s.col(R.color.groups_white), Slab.BOLD);
            t.setBackground(new ColorDrawable(s.col(R.color.groups_night)));
            t.setPadding(s.px(20), s.px(12), s.px(20), s.px(12));
        } else if (v instanceof CompoundButton b) {
            s.style(b, s.wide ? 28 : 24, s.col(R.color.groups_white), Slab.SEMI);
            b.setButtonTintList(ColorStateList.valueOf(s.col(R.color.groups_lilac)));
        } else if (v instanceof SeekBar b) {
            b.setProgressTintList(ColorStateList.valueOf(s.col(R.color.groups_lilac)));
            b.setThumbTintList(ColorStateList.valueOf(s.col(R.color.groups_lilac)));
            b.setProgressBackgroundTintList(ColorStateList.valueOf(s.col(R.color.groups_line)));
        } else if (v instanceof TextView t) {
            if (t.getTypeface() != Slab.face(s.c, Slab.HEAVY)) t.setTypeface(Slab.face(s.c, t.getTypeface() != null && t.getTypeface().isBold() ? Slab.BOLD : Slab.SEMI));
        } else if (v instanceof ViewGroup g && !(v instanceof android.widget.AdapterView)) {
            if (outer) g.setPadding(0, g.getPaddingTop(), 0, g.getPaddingBottom());
            boolean frame = outer && (g instanceof ScrollView || g.getId() != View.NO_ID);   // Android's two frames and the sheet's scroller
            for (int i = 0; i < g.getChildCount(); i++) custom(g.getChildAt(i), frame);
        }
    }

    /** The dialog's buttons on a row of their own: the main one first. False: it has none */
    private boolean buttons() {
        LinearLayout row = new LinearLayout(s.c);
        row.setOrientation(s.wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        int height = Math.max(s.px(s.wide ? 68 : 60), Ui.dp(s.c, 44)), n = 0;
        for (int which : new int[]{AlertDialog.BUTTON_POSITIVE, AlertDialog.BUTTON_NEGATIVE, AlertDialog.BUTTON_NEUTRAL}) {
            Button b = d.getButton(which);
            if (b == null || b.getVisibility() == View.GONE) continue;
            boolean main = which == AlertDialog.BUTTON_POSITIVE;
            if (b.getParent() instanceof ViewGroup p) p.removeView(b);
            int fill = s.col(!main ? R.color.groups_second : danger ? R.color.groups_danger : R.color.groups_lilac), ink = s.col(main ? R.color.groups_night : R.color.groups_white);
            s.style(b, s.wide ? 30 : 27, ink, main ? Slab.HEAVY : Slab.BOLD);
            b.setAllCaps(main);
            b.setMaxLines(1);
            b.setEllipsize(android.text.TextUtils.TruncateAt.END);
            b.setBackground(new Plate(s, fill, false));
            b.setStateListAnimator(null);
            b.setMinWidth(0);
            b.setMinimumWidth(0);
            int side = s.px(s.wide ? 34 : 16) + Math.round(LEAN * height / 2);
            b.setPaddingRelative(side, 0, side, 0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(s.wide ? ViewGroup.LayoutParams.WRAP_CONTENT : ViewGroup.LayoutParams.MATCH_PARENT, height);
            if (s.wide && n > 0) lp.setMarginStart(s.px(7) - Math.round(LEAN * height));   // slanted ends lie side by side
            else if (n > 0) lp.topMargin = s.px(8);
            row.addView(b, lp);
            n++;
        }
        buttons.removeAllViews();
        if (n == 0) { buttons.setVisibility(View.GONE); return false; }
        int above = s.px(s.wide ? 7 : 20);
        row.setPadding(s.wide ? 0 : s.px(30), above, s.wide ? 0 : s.px(30), 0);
        row.setMinimumHeight(above + (s.wide ? height : n * height + (n - 1) * s.px(8)));
        buttons.setPadding(0, 0, 0, 0);
        buttons.addView(row, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return true;
    }

    // ---- Shapes ----

    private abstract static class Shape extends Drawable {
        final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Path path = new Path();

        /** Four corners, counted from the reading side */
        final void quad(Canvas k, boolean rtl, float w, float... p) {
            path.reset();
            for (int i = 0; i < p.length; i += 2) {
                float x = rtl ? w - p[i] : p[i];
                if (i == 0) path.moveTo(x, p[1]); else path.lineTo(x, p[i + 1]);
            }
            path.close();
            k.drawPath(path, paint);
        }

        @Override public void setAlpha(int a) {}
        @Override public void setColorFilter(ColorFilter f) {}
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    /** The pop-up's ground with its coloured edge */
    private final class Box extends Shape {
        @Override public void draw(Canvas k) {
            float w = getBounds().width(), h = getBounds().height();
            int ground = s.col(R.color.groups_row), edge = s.col(danger ? R.color.groups_danger : R.color.groups_lilac);
            if (s.wide) {
                float b = boxBottom(), top = LEAN * h, low = LEAN * (h - b), bar = s.px(EDGE);
                paint.setColor(ground);
                quad(k, s.rtl, w, top, 0, w, 0, w - LEAN * b, b, low, b);
                paint.setColor(edge);
                quad(k, s.rtl, w, top, 0, top + bar, 0, low + bar, b, low, b);
                return;
            }
            float rise = SLOPE * w, bar = s.px(BAR);
            paint.setColor(ground);
            quad(k, s.rtl, w, 0, rise, w, 0, w, h, 0, h);
            paint.setColor(edge);
            quad(k, s.rtl, w, 0, rise, w, 0, w, bar, 0, rise + bar);
        }
    }

    /** A leaning slab behind a button or a row of a list, with its own mark for the controller's focus */
    static final class Plate extends Shape implements PadFocus.OwnRing {
        private final Slab s;
        private final int fill;
        private final boolean row;

        Plate(Slab s, int fill, boolean row) { this.s = s; this.fill = fill; this.row = row; }

        @Override public boolean isStateful() { return true; }
        @Override public boolean hasFocusStateSpecified() { return true; }
        @Override protected boolean onStateChange(int[] now) { invalidateSelf(); return true; }

        @Override public void draw(Canvas k) {
            boolean on = false, focused = false, pressed = false, enabled = false;
            for (int i : getState()) {
                on |= i == android.R.attr.state_selected;
                focused |= i == android.R.attr.state_focused;
                pressed |= i == android.R.attr.state_pressed;
                enabled |= i == android.R.attr.state_enabled;
            }
            int color = row && on ? s.col(R.color.groups_lilac) : fill;
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(pressed ? Slab.mix(color, s.col(R.color.groups_white), .18f) : color);
            if (!enabled) paint.setAlpha(110);
            slab(k, 0);
            if (row || !focused) return;
            float line = s.px(4);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(line);
            paint.setColor(s.col(fill == s.col(R.color.groups_second) ? R.color.groups_white : R.color.groups_night));
            slab(k, s.px(5));
        }

        private void slab(Canvas k, float in) {
            float w = getBounds().width(), h = getBounds().height(), e = LEAN * h;
            k.save();
            k.translate(getBounds().left, getBounds().top);
            quad(k, s.rtl, w, e + in, in, w - in, in, w - e - in, h - in, in, h - in);
            k.restore();
        }
    }

    /** The mark behind the choice that is in use now */
    private static final class Tick extends Shape {
        private final Slab s;
        private final ColorStateList ink;

        Tick(Slab s, ColorStateList ink) { this.s = s; this.ink = ink; }

        @Override public int getIntrinsicWidth() { return s.px(30); }
        @Override public int getIntrinsicHeight() { return s.px(30); }
        @Override public boolean isStateful() { return true; }
        @Override protected boolean onStateChange(int[] now) { invalidateSelf(); return true; }

        @Override public void draw(Canvas k) {
            boolean checked = false;
            for (int i : getState()) checked |= i == android.R.attr.state_checked;
            if (!checked) return;
            float x = getBounds().left, y = getBounds().top, n = getBounds().width();
            paint.setColor(ink.getColorForState(getState(), 0));
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(n * .17f);
            path.reset();
            path.moveTo(x + n * .08f, y + n * .52f);
            path.lineTo(x + n * .38f, y + n * .82f);
            path.lineTo(x + n * .94f, y + n * .18f);
            k.drawPath(path, paint);
        }
    }
}
