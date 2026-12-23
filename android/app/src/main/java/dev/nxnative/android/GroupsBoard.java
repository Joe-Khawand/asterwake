package dev.nxnative.android;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.ColorMatrix;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Rect;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.ScrollView;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

/** The leaning slices of {@link GroupsHome}: one open, the others shut to their name. Beside each other on a wide screen, under each other on a phone. */
@SuppressLint("ViewConstructor")
final class GroupsBoard extends Slab.Board {
    static final float SHUT = 132, LAST_SHUT = 330, GAP = 7, PHONE_SHUT = 54, PHONE_GAP = 6, WIDE_START = -40, WIDE_EXTRA = 160;
    private static final int MOVE_MS = 150;
    /** How far a slice's colour goes on past its own edge, where the lean would leave the screen's corner empty */
    private static final float OVER = 240;

    final List<Slice> slices = new ArrayList<>();
    /** Where the slices start and how much room they have together, in design units along their row */
    private final float start, room;
    private ValueAnimator moving;

    GroupsBoard(Slab s, float start, float room) {
        super(s);
        this.start = start;
        this.room = room;
    }

    Slice add(int colour, int ink, String name, String count, Supplier<Drawable> picture) {
        Slice slice = new Slice(s, slices.size(), colour, ink, name, count, picture);
        slices.add(slice);
        addView(slice);
        return slice;
    }

    private float gap() { return s.wide ? GAP : PHONE_GAP; }

    private float shut(int i) { return !s.wide ? PHONE_SHUT : i == slices.size() - 1 && i > 0 ? LAST_SHUT : SHUT; }

    /** How long slice i is when it is the open one */
    float open(int i) {
        float rest = gap() * (slices.size() - 1);
        for (int n = 0; n < slices.size(); n++) if (n != i) rest += shut(n);
        return room - rest;
    }

    /** Opens a slice, whose panel the caller has already filled; the others lose theirs once they are shut */
    void show(int which, boolean animate) {
        if (moving != null) moving.cancel();
        float[] from = new float[slices.size()];
        for (int i = 0; i < from.length; i++) from[i] = slices.get(i).open;
        if (!animate) { settle(which); return; }
        moving = ValueAnimator.ofFloat(0, 1).setDuration(MOVE_MS);
        moving.setInterpolator(new DecelerateInterpolator());
        moving.addUpdateListener(a -> {
            float t = a.getAnimatedFraction();
            for (int i = 0; i < from.length; i++) slices.get(i).open(from[i] + ((i == which ? 1 : 0) - from[i]) * t);
            requestLayout();
        });
        moving.addListener(new AnimatorListenerAdapter() {
            private boolean cancelled;
            @Override public void onAnimationCancel(Animator a) { cancelled = true; }
            @Override public void onAnimationEnd(Animator a) { if (!cancelled) settle(which); }
        });
        moving.start();
    }

    private void settle(int which) {
        for (int i = 0; i < slices.size(); i++) {
            slices.get(i).open(i == which ? 1 : 0);
            if (i != which) slices.get(i).removeAllViews();
        }
        requestLayout();
        invalidate();
    }

    @Override protected void onDetachedFromWindow() {
        if (moving != null) moving.end();
        super.onDetachedFromWindow();
    }

    @Override protected void onMeasure(int ws, int hs) {
        int w = MeasureSpec.getSize(ws), h = MeasureSpec.getSize(hs);
        setMeasuredDimension(w, h);
        for (int i = 0; i < slices.size(); i++) {
            Slice slice = slices.get(i);
            slice.full = s.px(open(i));
            int now = Math.round(s.px(shut(i)) + (slice.full - s.px(shut(i))) * slice.open);
            slice.measure(MeasureSpec.makeMeasureSpec(s.wide ? now : w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(s.wide ? h : now, MeasureSpec.EXACTLY));
        }
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int at = s.px(start), w = r - l;
        for (Slice slice : slices) {
            int sw = slice.getMeasuredWidth(), sh = slice.getMeasuredHeight();
            if (s.wide) {
                int x = s.rtl ? w - at - sw : at;
                slice.layout(x, 0, x + sw, sh);
            } else slice.layout(0, at, sw, at + sh);
            at += (s.wide ? sw : sh) + s.px(gap());
        }
    }

    /** One group */
    final class Slice extends FrameLayout {
        private final int index, colour, ink;
        private final Supplier<Drawable> picture;
        private final Slab.Label name, count;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        /** 0 shut, 1 open; and how long its panel is once it is open */
        private float open;
        int full;

        Slice(Slab s, int index, int colour, int ink, String name, String count, Supplier<Drawable> picture) {
            super(s.c);
            this.index = index;
            this.colour = colour;
            this.ink = ink;
            this.picture = picture;
            setWillNotDraw(false);
            setClipChildren(false);
            setClickable(true);
            setFocusable(false);
            this.name = label(name, s.wide ? 34 : 28, Slab.BOLD);
            this.count = label(count, s.wide ? 52 : 32, Slab.HEAVY);
            fit();
        }

        /** Drawn by the slice itself, so that it can fade; never part of the view tree */
        private Slab.Label label(String text, float size, int weight) {
            Slab.Label l = new Slab.Label(s, text, size, ink, weight);
            l.setGravity(android.view.Gravity.CENTER);
            return l;
        }

        /** A long name gets smaller until its longest word fits the narrow column */
        private void fit() {
            if (!s.wide) { name.setMaxLines(1); lay(name, WRAP); lay(count, WRAP); return; }
            name.setMaxLines(3);
            float widest = s.px(SHUT - 16);
            for (String word : name.getText().toString().split("\\s+"))
                while (name.getPaint().measureText(word) > widest && name.getTextSize() > s.px(18)) name.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, name.getTextSize() * .94f);
            lay(name, s.px(SHUT - 8));
            lay(count, s.px(SHUT));
        }

        private static final int WRAP = -1;

        private void lay(View v, int width) {
            int any = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED);
            v.measure(width == WRAP ? any : MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY), any);
            v.layout(0, 0, v.getMeasuredWidth(), v.getMeasuredHeight());
        }

        private void open(float o) {
            open = o;
            setClickable(o < 1);
            invalidate();
        }

        @Override protected void onMeasure(int ws, int hs) {
            setMeasuredDimension(MeasureSpec.getSize(ws), MeasureSpec.getSize(hs));
            int w = s.wide ? full : MeasureSpec.getSize(ws), h = s.wide ? MeasureSpec.getSize(hs) : full;
            for (int i = 0; i < getChildCount(); i++) getChildAt(i).measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                int x = s.rtl ? r - l - v.getMeasuredWidth() : 0;
                v.layout(x, 0, x + v.getMeasuredWidth(), v.getMeasuredHeight());
            }
        }

        @Override protected void onDraw(Canvas k) {
            int w = getWidth(), h = getHeight(), over = s.px(OVER);
            boolean first = index == 0, last = index == slices.size() - 1, left = s.rtl ? last : first, right = s.rtl ? first : last;
            paint.setAlpha(255);
            paint.setColor(Slab.mix(colour, s.col(R.color.groups_panel), open));
            if (s.wide) k.drawRect(left ? -over : 0, 0, right ? w + over : w, h, paint);
            else k.drawRect(0, 0, w, last ? h + over : h, paint);
            if (open >= 1) return;
            int n = k.saveLayerAlpha(left && s.wide ? -over : 0, 0, right && s.wide ? w + over : w, h, Math.round(255 * (1 - open)));
            if (s.wide) shutWide(k, w, h, right || left ? over : 0); else shutPhone(k, w);
            k.restoreToCount(n);
        }

        private void shutWide(Canvas k, int w, int h, int over) {
            int col = s.px(SHUT), x = s.rtl ? w - col : 0;
            if (picture.get() != null) picture(k, picture.get(), x, col, h, over);
            draw(k, count, x, s.px(30));
            draw(k, name, x + s.px(4), s.px(30 + 56));
        }

        private void shutPhone(Canvas k, int w) {
            int h = s.px(PHONE_SHUT), pad = s.px(20);
            draw(k, name, s.rtl ? w - pad - name.getWidth() : pad, (h - name.getHeight()) / 2f);
            draw(k, count, s.rtl ? pad : w - pad - count.getWidth(), (h - count.getHeight()) / 2f);
        }

        private void draw(Canvas k, View v, float x, float y) {
            int n = k.save();
            k.translate(x, y);
            v.draw(k);
            k.restoreToCount(n);
        }

        /** The group's first game, faint and in the group's colour, coming in below the name */
        private void picture(Canvas k, Drawable picture, int x, int col, int h, int over) {
            float top = s.px(230), from = s.px(480), side = h - top;
            Paint layer = new Paint();
            layer.setAlpha(140);
            layer.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.MULTIPLY));
            boolean last = index == slices.size() - 1;
            float l = last && s.rtl ? -over : x, r = last && !s.rtl ? getWidth() + over : x + col;
            int n = k.saveLayer(l, top, r, h, layer);
            int in = k.save();
            float middle = last ? (l + r) / 2 : x + col / 2f;
            s.upright(k, middle, top + side / 2);
            ColorMatrix grey = new ColorMatrix();
            grey.setSaturation(0);
            picture.setBounds(Math.round(middle - side / 2), Math.round(top), Math.round(middle + side / 2), h);
            picture.setColorFilter(new ColorMatrixColorFilter(grey));
            picture.draw(k);
            picture.setColorFilter(null);
            k.restoreToCount(in);
            Paint fade = new Paint();
            fade.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));
            fade.setShader(new LinearGradient(0, top, 0, from, 0, 0xFF000000, Shader.TileMode.CLAMP));
            k.drawRect(l, top, r, h, fade);
            k.restoreToCount(n);
        }

        @Override protected void dispatchDraw(Canvas k) {
            if (open <= 0) return;
            if (open >= 1) { super.dispatchDraw(k); star(k); return; }
            int n = k.saveLayerAlpha(0, 0, getWidth(), getHeight(), Math.round(255 * open));
            super.dispatchDraw(k);
            k.restoreToCount(n);
        }

        /** Asterwake's star, on the edge the slice opened along */
        private void star(Canvas k) {
            if (index == 0) return;
            float trail = s.px(230), size = s.px(15), x = s.wide ? s.rtl ? getWidth() + s.px(GAP / 2) : -s.px(GAP / 2) : s.rtl ? s.px(56) : getWidth() - s.px(56), y = s.wide ? s.px(540) : -s.px(PHONE_GAP / 2);
            int lilac = s.col(R.color.groups_lilac);
            float back = s.rtl ? -trail : trail;
            paint.setShader(s.wide ? new LinearGradient(0, y - trail, 0, y, lilac & 0xFFFFFF, lilac, Shader.TileMode.CLAMP) : new LinearGradient(x - back, 0, x, 0, lilac & 0xFFFFFF, lilac, Shader.TileMode.CLAMP));
            float half = s.px(5) / 2f;
            if (s.wide) k.drawRect(x - half, y - trail, x + half, y, paint);
            else k.drawRect(Math.min(x - back, x), y - half, Math.max(x - back, x), y + half, paint);
            paint.setShader(null);
            paint.setColor(s.col(R.color.groups_white));
            int n = k.save();
            s.upright(k, x, y);
            k.drawPath(GroupsBoard.star(x, y, size), paint);
            k.restoreToCount(n);
        }
    }

    static Path star(float x, float y, float size) {
        Path p = new Path();
        float in = size * .16f;
        p.moveTo(x, y - size);
        p.quadTo(x + in, y - in, x + size, y);
        p.quadTo(x + in, y + in, x, y + size);
        p.quadTo(x - in, y + in, x - size, y);
        p.quadTo(x - in, y - in, x, y - size);
        p.close();
        return p;
    }

    /** Starts the list as far down as it was under this key, and remembers where it goes. Set before the first drawing, so that nothing jumps. */
    static void keepScroll(ScrollView scroll, Map<String, Integer> kept, String key) {
        int down = kept.getOrDefault(key, 0);
        scroll.setOnScrollChangeListener((v, x, y, ox, oy) -> kept.put(key, y));
        if (down > 0) scroll.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            @Override public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
                v.removeOnLayoutChangeListener(this);
                v.scrollTo(0, down);
                View f = v.findFocus();
                if (f != null) f.requestRectangleOnScreen(new Rect(0, 0, f.getWidth(), f.getHeight()), true);   // a controller's game stays in sight
            }
        });
    }

    /** Covers in rows. The chosen one is wider than the others of its row, and grows into it. */
    static final class Grid extends ViewGroup {
        final List<List<Cover>> rows;
        private final int gap, rowHeight;
        private final float grow, widest;
        private ValueAnimator moving;

        /** @param widest the most a cover may be wide, as a share of its height; 0 for no limit */
        Grid(Slab s, List<List<Cover>> rows, float rowHeight, float grow, float widest) {
            super(s.c);
            this.rows = rows;
            this.gap = s.px(GAP);
            this.rowHeight = s.px(rowHeight);
            this.grow = grow;
            this.widest = widest;
            for (List<Cover> row : rows) for (Cover c : row) addView(c);
        }

        void choose(Cover which, boolean animate) {
            if (moving != null) moving.end();
            List<Cover> all = new ArrayList<>();
            for (List<Cover> row : rows) all.addAll(row);
            float[] from = new float[all.size()];
            for (int i = 0; i < from.length; i++) {
                from[i] = all.get(i).weight;
                all.get(i).chosen = all.get(i) == which;
                all.get(i).invalidate();
            }
            moving = ValueAnimator.ofFloat(0, 1).setDuration(animate ? MOVE_MS : 0);
            moving.setInterpolator(new DecelerateInterpolator());
            moving.addUpdateListener(a -> {
                for (int i = 0; i < from.length; i++) all.get(i).weight = from[i] + ((all.get(i) == which ? grow : 1) - from[i]) * a.getAnimatedFraction();
                requestLayout();
            });
            moving.start();
            if (!animate) moving.end();
        }

        @Override protected void onDetachedFromWindow() {
            if (moving != null) moving.end();
            super.onDetachedFromWindow();
        }

        @Override protected void onMeasure(int ws, int hs) {
            int w = MeasureSpec.getSize(ws);
            setMeasuredDimension(w, rows.size() * (rowHeight + gap) - gap);
            for (List<Cover> row : rows) {
                float all = 0;
                for (Cover c : row) all += c.weight;
                float room = w - gap * (row.size() - 1), used = widest > 0 ? Math.min(room, all / grow * widest * rowHeight) : room;
                float at = 0;
                int from = 0;
                for (Cover c : row) {
                    at += used * c.weight / all;
                    int to = Math.round(at);
                    c.measure(MeasureSpec.makeMeasureSpec(to - from, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(rowHeight, MeasureSpec.EXACTLY));
                    from = to;
                }
            }
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            boolean rtl = getResources().getConfiguration().getLayoutDirection() == View.LAYOUT_DIRECTION_RTL;
            int y = 0;
            for (List<Cover> row : rows) {
                int x = rtl ? r - l : 0;
                for (Cover c : row) {
                    int w = c.getMeasuredWidth();
                    if (rtl) x -= w;
                    c.layout(x, y, x + w, y + rowHeight);
                    x += rtl ? -gap : w + gap;
                }
                y += rowHeight + gap;
            }
        }
    }
}
