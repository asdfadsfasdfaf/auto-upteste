package com.restumbled.mobile073;
/** Builder must call this once from the verified application lifecycle.
 * Do not replace the Scopely application or Unity activity blindly. */
public final class NativeBootstrap {
    private static boolean loaded;
    private static native boolean nativeReady();
    private NativeBootstrap() {}
    public static synchronized boolean load() {
        if (loaded) return true;
        try {
            System.loadLibrary("sgdashmobile");
            loaded = nativeReady();
        } catch (LinkageError | SecurityException e) {
            android.util.Log.e("ReStumbled073", "Native bootstrap failed", e);
        }
        return loaded;
    }
}
