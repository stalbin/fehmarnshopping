# R8 rules for the release build.

# Keep class and method names, so crash reports in Play Console are readable without a mapping file.
# Unused code is still removed and the rest optimized.
-dontobfuscate

# The page calls these through window.FPApp (state, buy, restore, copy, ...).
# The default rules already keep @JavascriptInterface methods; this says so explicitly for our bridge.
-keepclassmembers class io.github.stalbin.fehmarnshopping.MainActivity$Bridge {
    @android.webkit.JavascriptInterface <methods>;
}
