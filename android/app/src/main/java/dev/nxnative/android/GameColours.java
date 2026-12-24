package dev.nxnative.android;

/** The colours a game brings along: any cover in, four readable colours out, by one rule for every game. All in OKLCH, where a step in lightness looks the same in every hue. */
final class GameColours {
    /** Asterwake's own purple, for a cover without colour */
    private static final int OWN = 310;
    /** The least contrast words need on these colours */
    private static final double READ = 4.6;
    private static final int BINS = 36, WHITE = 0xffffffff;

    private GameColours() {}

    /** Dark, full, bright and a second bright colour of a square picture's pixels. The middle counts most: that is where a cover's hero is. */
    static int[] of(int[] argb, int side) {
        double[] bins = new double[BINS], lch = new double[3];
        double all = 0;
        for (int i = 0; i < argb.length; i++) {
            toLch(argb[i], lch);
            if (lch[1] < .05 || lch[0] < .2 || lch[0] > .97) continue;
            double x = (i % side + .5) / side - .5, y = (i / side + .5) / side - .45, weight = lch[1] * Math.exp(-(x * x + y * y) * 9);
            bins[(int) (lch[2] / 10) % BINS] += weight;
            all += weight;
        }
        double[] soft = new double[BINS];
        for (int i = 0; i < BINS; i++) soft[i] = bins[i] + .6 * (bins[(i + 1) % BINS] + bins[(i + BINS - 1) % BINS]);
        int first = all / argb.length > .004 ? best(soft, -1) : -1, main = first < 0 ? OWN : first * 10 + 5;
        int next = first < 0 ? -1 : best(soft, main), second = next >= 0 && soft[next] > soft[first] * .06 ? next * 10 + 5 : (main + 150) % 360;
        int hue = main > 70 && main < 115 ? 62 : main;   // dark yellow looks like mud: amber instead
        int dark = toRgb(.25, .1, hue);
        double light = .54;
        int full = toRgb(light, .2, hue);
        while (contrast(full, WHITE) < READ) full = toRgb(light -= .01, .2, hue);
        return new int[] {dark, full, vivid(hue, dark), vivid(second, dark)};
    }

    /** The strongest hue, or the strongest one well away from a given hue */
    private static int best(double[] soft, int from) {
        int best = -1;
        for (int i = 0; i < BINS; i++) {
            if (from >= 0 && Math.abs((i * 10 + 5 - from + 540) % 360 - 180) < 50) continue;
            if (soft[i] > (best < 0 ? 0 : soft[best])) best = i;
        }
        return best;
    }

    /** The most colourful light tone of a hue that can be read on the dark one */
    private static int vivid(int hue, int dark) {
        int top = WHITE;
        double most = 0;
        double[] lch = new double[3];
        for (double l = .76; l < .91; l += .01) {
            int c = toRgb(l, .19, hue);
            toLch(c, lch);
            if (lch[1] > most && contrast(c, dark) >= READ + 1) { top = c; most = lch[1]; }
        }
        return top;
    }

    static double contrast(int a, int b) {
        double x = light(a), y = light(b);
        return (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
    }

    private static double light(int c) { return .2126 * linear(c >> 16 & 255) + .7152 * linear(c >> 8 & 255) + .0722 * linear(c & 255); }

    private static double linear(int v) {
        double c = v / 255.;
        return c <= .04045 ? c / 12.92 : Math.pow((c + .055) / 1.055, 2.4);
    }

    private static void toLch(int c, double[] out) {
        double r = linear(c >> 16 & 255), g = linear(c >> 8 & 255), b = linear(c & 255);
        double l = Math.cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b), m = Math.cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b), s = Math.cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b);
        double x = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, y = .0259040371 * l + .7827717662 * m - .808675766 * s;
        out[0] = .2104542553 * l + .793617785 * m - .0040720468 * s;
        out[1] = Math.hypot(x, y);
        out[2] = (Math.toDegrees(Math.atan2(y, x)) + 360) % 360;
    }

    /** Less colourful until the screen can show it */
    private static int toRgb(double light, double colour, int hue) {
        for (;; colour -= .004) {
            double a = Math.max(colour, 0) * Math.cos(Math.toRadians(hue)), b = Math.max(colour, 0) * Math.sin(Math.toRadians(hue));
            double l = cube(light + .3963377774 * a + .2158037573 * b), m = cube(light - .1055613458 * a - .0638541728 * b), s = cube(light - .0894841775 * a - 1.291485548 * b);
            double red = 4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, green = -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, blue = -.0041960863 * l - .7034186147 * m + 1.707614701 * s;
            if (colour <= 0 || shown(red) && shown(green) && shown(blue)) return 0xff000000 | screen(red) << 16 | screen(green) << 8 | screen(blue);
        }
    }

    private static double cube(double v) { return v * v * v; }

    private static boolean shown(double v) { return v >= -.0005 && v <= 1.0005; }

    private static int screen(double v) {
        v = Math.min(1, Math.max(0, v));
        return (int) Math.round((v <= .0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - .055) * 255);
    }
}
