package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.drawable.Drawable;
import android.view.Gravity;
import android.widget.TextView;

/** One game on Home: its picture with the name below it, or (line) a row with the picture at the reading side, filled as far as the work has come, in the game's own colours. */
@SuppressLint({"ViewConstructor", "AppCompatCustomView"})
final class Cover extends TextView implements PadFocus.OwnRing {
    static final float UNDER = 6, RADIUS = 12, NAME = 13, NAME_LINE = 16, LINE = 72, LINE_RADIUS = 14;
    private static final ColorMatrixColorFilter WAITING = new ColorMatrixColorFilter(new float[] {.6f, 0, 0, 0, 0, 0, .6f, 0, 0, 0, 0, 0, .6f, 0, 0, 0, 0, 0, 1, 0});

    final GroupsHome.Item item;
    final boolean line;
    private final Slab s;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path clip = new Path();
    /** What the corner tag says, and how much of the work is done (0 to 1; below 0 when nothing runs) */
    private String tag = "";
    private float done = -1;

    /** @param room what a row keeps free at its end, in design units; below 0: a picture with its name */
    Cover(Slab s, GroupsHome.Item item, float room) {
        super(s.c);
        this.s = s;
        this.item = item;
        line = room >= 0;
        s.style(this, line ? 16 : NAME, 0xffffffff, Slab.BOLD);
        setGravity((line ? Gravity.CENTER_VERTICAL : Gravity.TOP) | Gravity.START);
        setTextAlignment(TEXT_ALIGNMENT_VIEW_START);   // a Latin name in an Arabic list too
        setMaxLines(line ? 3 : 2);
        setEllipsize(android.text.TextUtils.TruncateAt.END);
        if (!line) setLineHeight(Math.round(NAME_LINE * s.unit * s.text));
        setText(item.name);
        if (line) room(room);
        setDefaultFocusHighlightEnabled(false);
        Slab.press(this, .96f);
    }

    /** What a row keeps free at its end, in design units */
    void room(float room) { setPaddingRelative(s.px(LINE + 12), 0, s.px(room), 0); }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        if (!line) setPadding(0, w + s.px(UNDER), 0, 0);
        clip.reset();
        float r = s.px(line ? LINE_RADIUS : RADIUS);
        clip.addRoundRect(0, 0, w, line ? h : w, r, r, Path.Direction.CW);
    }

    void say(CharSequence words, String tag, float done, String spoken) {
        if (line && !words.toString().contentEquals(getText())) setText(words);
        setContentDescription(spoken);
        if (tag.equals(this.tag) && done == this.done) return;
        this.tag = tag;
        this.done = done;
        invalidate();
    }

    @Override protected void onDraw(Canvas k) {
        int w = getWidth(), h = getHeight(), n = k.save();
        k.clipPath(clip);
        if (line) row(k, w, h);
        else {
            picture(k, 0, w, w, item.ready() ? null : WAITING);
            if (!tag.isEmpty()) tag(k, w);
        }
        k.restoreToCount(n);
        super.onDraw(k);
    }

    private void row(Canvas k, int w, int h) {
        int[] own = Look.of(item.id, item.picture());
        k.drawColor(Look.mix(own[1], own[0], .82f));
        if (done > 0) {
            float x = w * done, lean = Skin.LEAN * h / 2;
            Path part = new Path();
            part.moveTo(0, 0);
            part.lineTo(x + lean, 0);
            part.lineTo(x - lean, h);
            part.lineTo(0, h);
            part.close();
            int n = k.save();
            if (s.rtl) k.scale(-1, 1, w / 2f, 0);
            paint.setColor(own[1]);
            k.drawPath(part, paint);
            paint.setColor(own[2]);
            paint.setStrokeWidth(s.px(3));
            k.drawLine(x + lean, 0, x - lean, h, paint);
            k.restoreToCount(n);
        }
        picture(k, s.rtl ? w - s.px(LINE) : 0, s.rtl ? w : s.px(LINE), h, null);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(s.px(3));   // the outer half is cut away
        paint.setColor(Look.part(own[2], .42f));
        k.drawPath(clip, paint);
        paint.setStyle(Paint.Style.FILL);
    }

    private void picture(Canvas k, int left, int right, int h, ColorMatrixColorFilter filter) {
        Drawable d = item.picture();
        if (d != null) {
            int side = Math.min(right - left, h), x = (left + right - side) / 2, y = (h - side) / 2;   // whole and never stretched: a row may be higher than its picture is wide
            d.setBounds(x, y, x + side, y + side);
            d.setColorFilter(filter);
            d.draw(k);
            d.setColorFilter(null);
            return;
        }
        paint.setColor(Look.button());
        k.drawRect(left, 0, right, h, paint);
        paint.setColor(Look.hi());
        paint.setTypeface(Slab.face(s.c, Slab.HEAVY));
        paint.setTextSize((right - left) * .5f);
        paint.setTextAlign(Paint.Align.CENTER);
        String first = item.name.isEmpty() ? "?" : item.name.substring(0, item.name.offsetByCodePoints(0, 1)).toUpperCase(java.util.Locale.ROOT);
        k.drawText(first, (left + right) / 2f, h / 2f - (paint.ascent() + paint.descent()) / 2, paint);
        paint.setTextAlign(Paint.Align.LEFT);
    }

    private void tag(Canvas k, int w) {
        paint.setTypeface(Slab.face(s.c, Slab.BOLD));
        paint.setTextSize(s.px(13) * s.text);
        float wide = paint.measureText(tag) + s.px(16), high = s.px(22) * s.text, x = s.rtl ? w - wide - s.px(6) : s.px(6), y = s.px(6);
        paint.setColor(Look.hi());
        k.drawRoundRect(x, y, x + wide, y + high, s.px(7), s.px(7), paint);
        paint.setColor(Look.deep());
        k.drawText(tag, x + s.px(8), y + high / 2 - (paint.ascent() + paint.descent()) / 2, paint);
    }
}
