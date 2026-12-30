package dev.nxnative.android;

/** Tools append. Native compilers replace their log only after a successful bind and setup.
 * Older checkpoints have only a start time, with zero for both file measurements. */
final class LogWindow {
    final long start, offset, previousCompiler;

    LogWindow(long start, long offset, long previousCompiler) {
        this.start = start;
        this.offset = Math.max(0, offset);
        this.previousCompiler = previousCompiler;
    }

    // The checkpoint and the reader must agree on which files append and which replace.
    static String tool(String step) { return "gpu".equals(step) ? "pack" : step; }

    static String compiler(String step) {
        return switch (step) {
            case "split" -> "glslc";
            case "gpu" -> "gpu";
            default -> null;
        };
    }
}
