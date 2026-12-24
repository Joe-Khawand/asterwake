package dev.nxnative.android;

import java.util.Arrays;

/** The colour rule: the same answers as the design's own version of it, and readable whatever the cover is */
final class GameColoursJvmTest {
    /** Four colours laid out in blocks, and what the design's rule makes of them */
    private static final int[][][] DESIGN = {
        {{0x0, 0x0, 0x0, 0x0}, {0xff300d44, 0xff9240c3, 0xffd190ff, 0xfffbdf0a}},
        {{0xc81e28, 0x2850c8, 0x0, 0x0}, {0xff091c51, 0xff3362e1, 0xff8bafff, 0xffff8a83}},
        {{0xe0c020, 0x208040, 0xf0f0f0, 0x0}, {0xff002b05, 0xff058623, 0xff6be774, 0xfffcd514}},
        {{0x30a0ff, 0xff80a0, 0x101010, 0x0}, {0xff44001b, 0xffc41f5f, 0xfffe85a4, 0xff63b9fe}},
        {{0x7030c0, 0x30c0a0, 0xffd030, 0x0}, {0xff27124b, 0xff7b4bd4, 0xffb79ffd, 0xff14fed4}},
        {{0x603010, 0x604020, 0x90c0f0, 0x203010}, {0xff341b00, 0xff9d5d03, 0xfff99603, 0xff63b9fe}},
    };

    public static void main(String[] args) {
        for (int[][] d : DESIGN) {
            int[] px = new int[64 * 64];
            for (int i = 0; i < px.length; i++) px[i] = 0xff000000 | d[0][((i % 64 >> 4) + (i / 64 >> 5) * 3) & 3];
            int[] got = GameColours.of(px, 64);
            if (!Arrays.equals(got, d[1])) throw new AssertionError(hex(d[0]) + ": " + hex(got) + " instead of " + hex(d[1]));
        }
        for (int r = 0; r < 256; r += 51) for (int g = 0; g < 256; g += 51) for (int b = 0; b < 256; b += 51) {
            int[] c = GameColours.of(new int[] {0xff000000 | r << 16 | g << 8 | b}, 1);
            if (GameColours.contrast(c[0], -1) < 4.5 || GameColours.contrast(c[1], -1) < 4.5 || GameColours.contrast(c[2], c[0]) < 4.5 || GameColours.contrast(c[3], c[0]) < 4.5)
                throw new AssertionError("not readable: " + hex(c));
        }
        System.out.println("GameColoursJvmTest ok");
    }

    private static String hex(int[] c) {
        StringBuilder out = new StringBuilder();
        for (int v : c) out.append(Integer.toHexString(v)).append(' ');
        return out.toString();
    }
}
