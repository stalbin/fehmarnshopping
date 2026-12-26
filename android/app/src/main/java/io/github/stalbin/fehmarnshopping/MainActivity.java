package io.github.stalbin.fehmarnshopping;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/**
 * One WebView showing the page packed in assets/index.html. The page asks for data.js, which is built
 * from the newest price file (downloaded by {@link Prices}, or the copy packed in the app).
 * Links to other sites open in the phone's browser. The page talks to the app through window.FPApp.
 */
public class MainActivity extends Activity {
    // a reserved, never-resolved host for files served by the app itself (the same one androidx.webkit uses)
    static final String HOST = "appassets.androidplatform.net";
    static final String START = "https://" + HOST + "/index.html";

    private WebView web;
    private Prices prices;
    private Unlock unlock;

    @SuppressLint({"SetJavaScriptEnabled", "JavascriptInterface"})
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        prices = new Prices(this);
        prices.refreshInBackground();

        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.bg));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // basket, filters and language are kept in localStorage
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportMultipleWindows(false);    // target="_blank" links come to shouldOverrideUrlLoading
        web.setWebViewClient(new Client());

        unlock = new Unlock(this, json -> runOnUiThread(() ->
                web.evaluateJavascript("window.fpState&&fpState(" + json + ")", null)));
        web.addJavascriptInterface(new Bridge(), "FPApp");

        setContentView(frame(web));
        if (state != null) web.restoreState(state);
        if (web.getUrl() == null) web.loadUrl(START);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onResume() {
        super.onResume();
        unlock.refresh();                       // a purchase may have finished outside the app
    }

    @Override
    protected void onDestroy() {
        unlock.close();
        web.destroy();
        super.onDestroy();
    }

    /**
     * The page between a green bar under the status bar and a bar over the navigation bar.
     * From Android 15 the app draws behind the system bars, and a WebView ignores padding, so the
     * space is made with two plain views sized from the window insets (the keyboard counts as bottom).
     * Older versions place the window between the bars themselves; the bars then get height 0.
     */
    private View frame(WebView page) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(getColor(R.color.bg));
        View top = new View(this), bottom = new View(this);
        top.setBackgroundColor(getColor(R.color.brand));
        bottom.setBackgroundColor(getColor(R.color.bg));
        root.addView(top, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        root.addView(page, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(bottom, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        if (Build.VERSION.SDK_INT >= 30) {
            boolean night = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
            // getDecorView() first: before setContentView there is no decor view yet, and on Android 11-12
            // getInsetsController() then throws a NullPointerException (later versions create the decor themselves)
            getWindow().getDecorView();
            WindowInsetsController c = getWindow().getInsetsController();
            // white status bar icons on green; dark navigation icons on the light page background
            if (c != null) c.setSystemBarsAppearance(night ? 0 : WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS,
                    WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                android.graphics.Insets ime = insets.getInsets(WindowInsets.Type.ime());
                v.setPadding(bars.left, 0, bars.right, 0);
                top.getLayoutParams().height = bars.top;
                bottom.getLayoutParams().height = Math.max(bars.bottom, ime.bottom);
                top.requestLayout();
                bottom.requestLayout();
                return WindowInsets.CONSUMED;
            });
        }
        return root;
    }

    private class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (HOST.equals(u.getHost())) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE));
            } catch (ActivityNotFoundException ignored) {
            }
            return true;
        }

        // runs on a WebView background thread, so waiting for a download here does not freeze the app
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (!HOST.equals(u.getHost())) return null;   // e.g. Google Fonts: normal network
            String path = u.getPath() == null ? "" : u.getPath();
            try {
                switch (path) {
                    case "/":
                    case "/index.html":
                        return response("text/html", getAssets().open("index.html"));
                    case "/data.js":
                        byte[] js = ("window.FP=" + prices.current() + ";").getBytes(StandardCharsets.UTF_8);
                        return response("application/javascript", new ByteArrayInputStream(js));
                    default:
                        return notFound();
                }
            } catch (Throwable e) {
                // this runs on a WebView thread: anything thrown here (also an Error) would close the app
                return notFound();
            }
        }

        private WebResourceResponse response(String type, InputStream in) {
            WebResourceResponse r = new WebResourceResponse(type, "utf-8", in);
            r.setResponseHeaders(java.util.Collections.singletonMap("Cache-Control", "no-store"));
            return r;
        }

        private WebResourceResponse notFound() {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0]));
        }
    }

    /** window.FPApp in the page. Called on the WebView's JavaBridge thread. */
    private class Bridge {
        @JavascriptInterface
        public String state() {
            return unlock.stateJson();
        }

        @JavascriptInterface
        public void buy() {
            runOnUiThread(() -> unlock.buy());
        }

        @JavascriptInterface
        public void restore() {
            runOnUiThread(() -> unlock.restore());
        }

        @JavascriptInterface
        public void copy(String text) {
            runOnUiThread(() -> {
                ClipboardManager cm = getSystemService(ClipboardManager.class);
                if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Fehmarnshopping", text));
            });
        }
    }
}
