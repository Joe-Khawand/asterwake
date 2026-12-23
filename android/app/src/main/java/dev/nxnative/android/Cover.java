package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.LayerDrawable;
import android.view.Gravity;
import android.widget.TextView;

/** One game in an open group of {@link GroupsHome}: a leaning slab whose picture and name stand upright. As a line ("Getting ready") it has the picture on one
 *  side, coloured as far as the work has come, and the words beside it. */
@SuppressLint({"ViewConstructor", "AppCompatCustomView"})
final class Cover extends TextView implements PadFocus.OwnRing {
    private static final ColorFilter OTHERS = Slab.tint(.3f, .9f), WAITING = Slab.tint(1, .6f), JOB = Slab.tint(1, .45f);
    private static final float RING = 6, THIN_RING = 3;

    final GroupsHome.Item item;
    private final Slab s;
    private final boolean line;
    private final int pictureWidth;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    /** Its share of the row, moving to the chosen game */
    float weight = 1;
    boolean chosen, thin;
    /** What the corner tag says, and how much of the work is done (0 to 1; below 0 when nothing runs) */
    private String tag = "";
    private float done = -1;

    Cover(Slab s, GroupsHome.Item item, float textSize, float pictureWidth) {
        super(s.c);
        this.s = s;
        this.item = item;
        this.line = pictureWidth > 0;
        this.pictureWidth = s.px(pictureWidth);
        s.style(this, textSize, s.col(R.color.groups_white), Slab.BOLD);
        setGravity((line ? Gravity.CENTER_VERTICAL : Gravity.BOTTOM) | Gravity.START);
        setTextAlignment(TEXT_ALIGNMENT_VIEW_START);   // a Latin name in an Arabic list too
        setMaxLines(line ? 3 : 2);
        setEllipsize(android.text.TextUtils.TruncateAt.END);
        setLineSpacing(0, .95f);
        setText(item.name);
        if (line) setPaddingRelative(this.pictureWidth + s.px(s.wide ? 26 : 14), 0, s.px(s.wide ? 12 : 26), 0);
        else setPaddingRelative(s.px(14), 0, s.px(12), s.px(9));
        setDefaultFocusHighlightEnabled(false);
    }

    void say(CharSequence words, String tag, float done, String spoken) {
        if (line && !words.toString().contentEquals(getText())) setText(words);
        setContentDescription(spoken);
        if (tag.equals(this.tag) && done == this.done) return;
        this.tag = tag;
        this.done = done;
        invalidate();
    }

    private Drawable picture() {
        Drawable d = item.tile == null ? null : item.tile.getBackground();
        return d instanceof Ui.CoverDrawable || d instanceof LayerDrawable ? d : null;
    }

    @Override protected void onDraw(Canvas k) {
        int w = getWidth(), h = getHeight(), left = line && s.rtl ? w - pictureWidth : 0, right = line && !s.rtl ? pictureWidth : w;
        k.drawColor(s.col(chosen && line ? R.color.groups_row_on : R.color.groups_row));
        if (line) {
            draw(k, left, right, h, left, right, JOB);
            if (done > 0) {
                float edge = s.rtl ? right - (right - left) * done : left + (right - left) * done;
                draw(k, left, right, h, s.rtl ? edge : left, s.rtl ? right : edge, null);
                paint.setColor(s.col(R.color.groups_white));
                k.drawRect(edge - s.px(5), 0, edge, h, paint);
            }
        } else {
            draw(k, 0, w, h, 0, w, item.ready() ? chosen ? null : OTHERS : WAITING);
            shade(k, w, h);
        }
        int n = k.save();
        float text = getLayout() == null ? 0 : getLayout().getHeight();
        s.upright(k, w / 2f, line ? h / 2f : h - getPaddingBottom() - text / 2);
        super.onDraw(k);
        k.restoreToCount(n);
        if (!line && !tag.isEmpty()) tag(k, w);
        if (chosen) {
            float ring = s.px(thin ? THIN_RING : RING);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(ring);
            paint.setColor(s.col(R.color.groups_white));
            k.drawRect(ring / 2, ring / 2, w - ring / 2, h - ring / 2, paint);
            paint.setStyle(Paint.Style.FILL);
        }
    }

    /** The game's picture over left to right, shown between from and to */
    private void draw(Canvas k, int left, int right, int h, float from, float to, ColorFilter filter) {
        int n = k.save();
        k.clipRect(from, 0, to, h);
        s.upright(k, (left + right) / 2f, h / 2f);
        int more = (int) Math.ceil(Math.abs(s.lean) * (s.wide ? h : right - left) / 2);
        Drawable d = picture();
        if (d != null) {
            d.setBounds(left - (s.wide ? more : 0), s.wide ? 0 : -more, right + (s.wide ? more : 0), h + (s.wide ? 0 : more));
            d.setColorFilter(filter);
            d.draw(k);
            d.setColorFilter(null);
        } else {
            paint.setColorFilter(filter);
            paint.setColor(s.col(GroupsHome.COLOURS[Math.floorMod(item.name.hashCode(), GroupsHome.COLOURS.length)]));
            k.drawRect(left - more, -more, right + more, h + more, paint);
            paint.setColor(s.col(R.color.groups_white));
            paint.setTypeface(Slab.face(s.c, Slab.HEAVY));
            paint.setTextSize(Math.min(h * .6f, (right - left) * .7f));
            paint.setTextAlign(Paint.Align.CENTER);
            String first = item.name.isEmpty() ? "?" : item.name.substring(0, item.name.offsetByCodePoints(0, 1)).toUpperCase(java.util.Locale.ROOT);
            k.drawText(first, (left + right) / 2f, h / 2f - (paint.ascent() + paint.descent()) / 2 - (line ? 0 : h * .08f), paint);
            paint.setTextAlign(Paint.Align.LEFT);
            paint.setColorFilter(null);
        }
        k.restoreToCount(n);
    }

    /** Dark behind the name, so it reads on every picture */
    private void shade(Canvas k, int w, int h) {
        float top = h - (getLayout() == null ? 0 : getLayout().getHeight()) - s.px(43);
        int night = s.col(R.color.groups_night);
        paint.setShader(new LinearGradient(0, top, 0, h, night & 0xFFFFFF, night, Shader.TileMode.CLAMP));
        k.drawRect(0, top, w, h, paint);
        paint.setShader(null);
    }

    private void tag(Canvas k, int w) {
        paint.setTypeface(Slab.face(s.c, Slab.BOLD));
        paint.setTextSize(Math.min(s.px(28), getTextSize()));
        float words = paint.measureText(tag), wide = words + s.px(32), high = paint.descent() - paint.ascent() + s.px(8), x = s.rtl ? w - wide : 0;
        paint.setColor(s.col(R.color.groups_night));
        k.drawRect(x, 0, x + wide, high, paint);
        int n = k.save();
        s.upright(k, x + wide / 2, high / 2);
        paint.setColor(s.col(R.color.groups_lilac));
        k.drawText(tag, x + s.px(s.rtl ? 14 : 18), high / 2 - (paint.ascent() + paint.descent()) / 2, paint);
        k.restoreToCount(n);
    }
}
