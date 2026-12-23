package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.ColorMatrix;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.function.BooleanSupplier;

/** The leaning shapes the Groups design is made of. A {@link Board} leans everything drawn in it; pictures and words lean back by themselves with {@link #upright}.
 *  All sizes are in the design's own units (1280x720 on a wide screen, 412 wide on a phone) and one factor turns them into pixels. */
final class Slab {
    private static final float WIDE_LEAN = (float) Math.tan(Math.toRadians(11)), PHONE_LEAN = (float) Math.tan(Math.toRadians(7));
    /** How much of the system's larger text the fixed shapes can take */
    private static final float MAX_TEXT_SCALE = 1.15f;
    static final int BOLD = 0, SEMI = 1, HEAVY = 2;
    private static Typeface[] faces;

    final Context c;
    final boolean wide, rtl;
    /** Pixels in one design unit */
    final float unit;
    /** How far a point moves sideways (wide) or down (phone) for each pixel along the other axis */
    final float lean;
    private final float textScale;

    Slab(Context c, boolean wide, float unit) {
        this.c = c;
        this.wide = wide;
        this.unit = unit;
        android.content.res.Configuration conf = c.getResources().getConfiguration();
        rtl = conf.getLayoutDirection() == View.LAYOUT_DIRECTION_RTL;
        lean = (rtl ? 1 : -1) * (wide ? WIDE_LEAN : PHONE_LEAN);
        textScale = Math.max(1f, Math.min(MAX_TEXT_SCALE, conf.fontScale));
    }

    int px(float units) { return Math.round(units * unit); }

    int col(int res) { return c.getColor(res); }

    static Typeface face(Context c, int weight) {
        if (faces == null) faces = new Typeface[]{c.getResources().getFont(R.font.barlow_bold), c.getResources().getFont(R.font.barlow_semibold), c.getResources().getFont(R.font.barlow_black_italic)};
        return faces[weight];
    }

    void style(TextView t, float size, int color, int weight) {
        t.setTypeface(face(c, weight));
        t.setTextSize(TypedValue.COMPLEX_UNIT_PX, size * unit * textScale);
        t.setTextColor(color);
        t.setIncludeFontPadding(false);
        t.setFallbackLineSpacing(false);   // Arabic, Japanese and the like come from the system's font, whose taller lines would not fit
    }

    /** Lets long words of another language shrink to fit a button of a fixed width */
    void shrink(TextView t) {
        int now = Math.round(t.getTextSize());
        t.setAutoSizeTextTypeUniformWithConfiguration(Math.min(px(15), now - 1), now, 1, TypedValue.COMPLEX_UNIT_PX);
    }

    /** Places a view by its design position, counted from the reading side. A negative size is one of LayoutParams' own. */
    void put(ViewGroup p, View v, float x, float y, float w, float h) {
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(w < 0 ? (int) w : px(w), h < 0 ? (int) h : px(h), Gravity.TOP | Gravity.START);
        lp.setMarginStart(px(x));
        lp.topMargin = px(y);
        p.addView(v, lp);
    }

    /** Leans the canvas about the middle of an area of this size */
    void lean(Canvas k, float w, float h) { skew(k, lean, w / 2, h / 2); }

    /** Takes the lean away again for something whose middle is at x, y */
    void upright(Canvas k, float x, float y) { skew(k, -lean, x, y); }

    private void skew(Canvas k, float by, float x, float y) {
        k.translate(x, y);
        if (wide) k.skew(by, 0); else k.skew(0, by);
        k.translate(-x, -y);
    }

    /** A picture's colours pulled towards the design's violet, and darker */
    static ColorMatrixColorFilter tint(float amount, float brightness) {
        float r = 0x5b, g = 0x4f, b = 0xa3, lt = .299f * r + .587f * g + .114f * b, keep = 1 - amount;
        float lr = .299f * amount, lg = .587f * amount, lb = .114f * amount;
        ColorMatrix m = new ColorMatrix(new float[]{
                keep + lr, lg, lb, 0, amount * (r - lt),
                lr, keep + lg, lb, 0, amount * (g - lt),
                lr, lg, keep + lb, 0, amount * (b - lt),
                0, 0, 0, 1, 0});
        ColorMatrix dark = new ColorMatrix();
        dark.setScale(brightness, brightness, brightness, 1);
        m.postConcat(dark);
        return new ColorMatrixColorFilter(m);
    }

    /** Leans its children, and leads touches back to where they really are */
    @SuppressLint("ViewConstructor")
    static class Board extends FrameLayout {
        final Slab s;

        Board(Slab s) { super(s.c); this.s = s; setClipChildren(false); }

        @Override protected void dispatchDraw(Canvas k) {
            int n = k.save();
            s.lean(k, getWidth(), getHeight());
            super.dispatchDraw(k);
            k.restoreToCount(n);
        }

        @Override public boolean dispatchTouchEvent(MotionEvent e) {
            Matrix m = new Matrix();
            m.setSkew(s.wide ? -s.lean : 0, s.wide ? 0 : -s.lean, getWidth() / 2f, getHeight() / 2f);
            MotionEvent flat = MotionEvent.obtain(e);
            flat.transform(m);
            boolean used = super.dispatchTouchEvent(flat);
            flat.recycle();
            return used;
        }
    }

    /** Text inside a board that stands upright and still follows the slab it is on */
    @SuppressLint({"ViewConstructor", "AppCompatCustomView"})
    static final class Label extends TextView {
        private final Slab s;

        Label(Slab s, CharSequence text, float size, int color, int weight) {
            super(s.c);
            this.s = s;
            s.style(this, size, color, weight);
            setText(text);
        }

        @Override protected void onDraw(Canvas k) {
            int n = k.save();
            s.upright(k, getWidth() / 2f, getHeight() / 2f);
            super.onDraw(k);
            k.restoreToCount(n);
        }
    }

    /** The switch that keeps preparing for the times the device is plugged in */
    static Btn charging(Slab s, float size, float sidePad, boolean onBoard) {
        return new Btn(s, Tx.s(R.string.groups_charging), s.col(R.color.groups_second), s.col(R.color.groups_white), size, sidePad, BOLD, onBoard, v -> {
            Prefs.onlyCharging(s.c, !Prefs.onlyCharging(s.c));
            ((Btn) v).told();
        }).toggle(() -> Prefs.onlyCharging(s.c));
    }

    /** A leaning button. Outside a board it draws its own lean; inside one it is already leaning and only its words stand up. */
    @SuppressLint({"ViewConstructor", "AppCompatCustomView"})
    static final class Btn extends TextView implements PadFocus.OwnRing {
        private final Slab s;
        private final boolean onBoard;
        private final int fill, ink;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path shape = new Path();
        private final float sidePad;
        private String letter = "";
        private boolean dot;
        private BooleanSupplier on;   // a small switch in place of the letter

        Btn(Slab s, CharSequence text, int fill, int ink, float size, float sidePad, int weight, boolean onBoard, OnClickListener act) {
            super(s.c);
            this.s = s;
            this.fill = fill;
            this.ink = ink;
            this.sidePad = sidePad;
            this.onBoard = onBoard;
            s.style(this, size, ink, weight);
            setGravity(Gravity.CENTER);
            setMaxLines(1);   // not setSingleLine: centred, it scrolls the canvas far away from the slab drawn under the words
            setEllipsize(android.text.TextUtils.TruncateAt.END);
            setText(text);
            setDefaultFocusHighlightEnabled(false);
            setFocusable(true);
            setOnClickListener(act);
            pad();
        }

        /** The controller button that does the same, or nothing */
        Btn letter(String l) {
            letter = l;
            pad();
            invalidate();
            return this;
        }

        /** A switch before the words; it reads its setting again when it comes back into view */
        Btn toggle(BooleanSupplier on) {
            this.on = on;
            pad();
            told();
            return this;
        }

        void told() {
            if (on == null) return;
            setStateDescription(Tx.s(on.getAsBoolean() ? R.string.game_on : R.string.game_off));
            invalidate();
        }

        @Override public void onVisibilityAggregated(boolean seen) {
            super.onVisibilityAggregated(seen);
            if (seen) told();
        }

        void dot(boolean on) { dot = on; invalidate(); }

        /** How much of the button's width is its slanted ends */
        static float slant(Slab s, float height) { return s.wide ? Math.abs(s.lean) * height : 0; }

        private float chip() { return on != null ? getTextSize() * 1.6f : letter.isEmpty() ? 0 : letterPaint().measureText(letter) + getTextSize() * .5f; }

        private Paint letterPaint() {
            paint.setTypeface(face(s.c, BOLD));
            paint.setTextSize(getTextSize() * .72f);
            return paint;
        }

        private void pad() {
            int side = s.px(sidePad), lead = chip() == 0 ? 0 : Math.round(chip() + getTextSize() * .32f);
            setPaddingRelative(side + lead, 0, side, 0);
        }

        @Override protected void drawableStateChanged() { super.drawableStateChanged(); invalidate(); }

        @Override protected void onDraw(Canvas k) {
            float w = getWidth(), h = getHeight(), e = onBoard || !s.wide ? 0 : Math.abs(s.lean) * h;
            shape.reset();
            slab(w, h, e, 0);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(isPressed() ? mix(fill, ink, .18f) : fill);
            if (!isEnabled()) paint.setAlpha(110);
            k.drawPath(shape, paint);
            if (isFocused()) {
                float line = s.px(4);
                shape.reset();
                slab(w, h, e, line / 2);
                paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(line);
                paint.setColor(fill == s.col(R.color.groups_lilac) ? s.col(R.color.groups_night) : s.col(R.color.groups_white));
                k.drawPath(shape, paint);
                paint.setStyle(Paint.Style.FILL);
            }
            int n = k.save();
            if (onBoard) s.upright(k, w / 2, h / 2);
            if (chip() > 0) letter(k, w, h);
            if (dot) { paint.setColor(s.col(R.color.groups_lilac)); k.drawCircle(s.rtl ? s.px(16) : w - s.px(16), s.px(15), s.px(6), paint); }
            super.onDraw(k);
            k.restoreToCount(n);
        }

        private void letter(Canvas k, float w, float h) {
            float chip = chip(), text = Math.min(getLayout() == null ? 0 : getLayout().getLineWidth(0), w), gap = getTextSize() * .32f;
            float x = (w - chip - gap - text) / 2, r = getTextSize() * .52f;
            if (s.rtl) x = w - x - chip;
            if (on != null) {
                boolean is = on.getAsBoolean();
                float half = getTextSize() * .42f, edge = getTextSize() * .11f, knob = 2 * (half - edge), at = is != s.rtl ? x + chip - edge - knob : x + edge;
                paint.setColor(s.col(is ? R.color.groups_lilac : R.color.groups_switch_off));
                k.drawRect(x, h / 2 - half, x + chip, h / 2 + half, paint);
                paint.setColor(s.col(is ? R.color.groups_night : R.color.groups_white));
                k.drawRect(at, h / 2 - half + edge, at + knob, h / 2 + half - edge, paint);
                return;
            }
            paint.setColor(ink);
            k.drawRoundRect(x, h / 2 - r, x + chip, h / 2 + r, r, r, paint);
            Paint p = letterPaint();
            p.setColor(fill);
            k.drawText(letter, x + (chip - p.measureText(letter)) / 2, h / 2 - (p.ascent() + p.descent()) / 2, p);
        }

        private void slab(float w, float h, float e, float in) {
            float top = s.rtl ? 0 : e, bottom = s.rtl ? e : 0;
            shape.moveTo(top + in, in);
            shape.lineTo(w - bottom - in, in);
            shape.lineTo(w - top - in, h - in);
            shape.lineTo(bottom + in, h - in);
            shape.close();
        }
    }

    /** A row's ground: its own colour, lighter under a finger, lilac while it has the focus */
    static final class Ground extends android.graphics.drawable.StateListDrawable implements PadFocus.OwnRing {
        Ground(Context c) {
            addState(new int[] {android.R.attr.state_focused}, new android.graphics.drawable.ColorDrawable(c.getColor(R.color.groups_lilac)));
            addState(new int[] {android.R.attr.state_pressed}, new android.graphics.drawable.ColorDrawable(c.getColor(R.color.groups_row_on)));
            addState(new int[0], new android.graphics.drawable.ColorDrawable(c.getColor(R.color.groups_row)));
        }
    }

    /** A switch: a square knob in its track; the two change places when it is on, and both turn over on a lilac row */
    static final class Track extends android.graphics.drawable.Drawable {
        private final Paint paint = new Paint();
        private final int w, h, edge, on, off, night, white;

        Track(Context c) {
            w = Ui.dp(c, 42); h = Ui.dp(c, 22); edge = Ui.dp(c, 3);
            on = c.getColor(R.color.groups_lilac); off = c.getColor(R.color.groups_switch_off);
            night = c.getColor(R.color.groups_night); white = c.getColor(R.color.groups_white);
        }

        @Override public int getIntrinsicWidth() { return w; }
        @Override public int getIntrinsicHeight() { return h; }
        @Override public boolean isStateful() { return true; }
        @Override protected boolean onStateChange(int[] state) { invalidateSelf(); return true; }

        @Override public void draw(Canvas k) {
            boolean checked = has(android.R.attr.state_checked), focused = has(android.R.attr.state_focused);
            android.graphics.Rect b = getBounds();
            float top = b.exactCenterY() - h / 2f, knob = h - 2 * edge;
            boolean right = checked != (getLayoutDirection() == View.LAYOUT_DIRECTION_RTL);
            float x = right ? b.right - edge - knob : b.left + edge;
            paint.setColor(checked ? focused ? night : on : off);
            k.drawRect(b.left, top, b.right, top + h, paint);
            paint.setColor(checked ? focused ? on : night : white);
            k.drawRect(x, top + edge, x + knob, top + edge + knob, paint);
        }

        private boolean has(int state) {
            for (int s : getState()) if (s == state) return true;
            return false;
        }

        @Override public void setAlpha(int a) { paint.setAlpha(a); }
        @Override public void setColorFilter(android.graphics.ColorFilter f) { paint.setColorFilter(f); }
        @Override public int getOpacity() { return android.graphics.PixelFormat.TRANSLUCENT; }
    }

    static int mix(int a, int b, float t) { return (int) new android.animation.ArgbEvaluator().evaluate(t, a, b); }

    /** A night bar at the edge of the screen with one leaning end: the foot, its row of buttons (lilac at the start), the corner */
    static final class Lean extends LinearLayout {
        private final Slab s;
        private final int left;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Boolean start;   // true the foot, false its action row, null the corner

        Lean(Slab s, Boolean start, int left) {
            super(s.c);
            this.s = s;
            this.left = left;
            this.start = start;
            setWillNotDraw(false);
        }

        @Override protected void onDraw(Canvas k) {
            float w = getWidth(), h = getHeight(), slant = Math.abs(s.lean) * h, over = s.px(200);
            Path p = new Path();
            if (start == null) { p.moveTo(slant, 0); p.lineTo(w + over, 0); p.lineTo(w + over, h); p.lineTo(0, h); }
            else {
                float end = start ? w - slant : s.px(66) + left;
                p.moveTo(-over, 0);
                p.lineTo(end + slant, 0);
                p.lineTo(end, h);
                p.lineTo(-over, h);
            }
            p.close();
            paint.setColor(s.col(Boolean.FALSE.equals(start) ? R.color.groups_lilac : R.color.groups_night));
            int n = k.save();
            if (s.rtl) k.scale(-1, 1, w / 2, 0);
            k.drawPath(p, paint);
            k.restoreToCount(n);
        }
    }
}
