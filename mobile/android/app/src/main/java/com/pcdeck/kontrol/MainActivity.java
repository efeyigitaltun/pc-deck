package com.pcdeck.kontrol;

import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.WebView;

import androidx.activity.OnBackPressedCallback;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;

import com.getcapacitor.BridgeActivity;

import java.util.Locale;

public class MainActivity extends BridgeActivity {
    private static final int INSET_SCRIPT_RETRIES = 50;
    private OnBackPressedCallback fullscreenBackCallback;
    private DocumentWebChromeClient documentWebChromeClient;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(PcDeckNativePlugin.class);
        super.onCreate(savedInstanceState);
        if (getBridge() != null) {
            documentWebChromeClient = new DocumentWebChromeClient(getBridge());
            getBridge().getWebView().setWebChromeClient(documentWebChromeClient);
        }
        configureEdgeToEdge();
        installWindowInsetsListener();
        fullscreenBackCallback = new OnBackPressedCallback(false) {
            @Override
            public void handleOnBackPressed() {
                if (getBridge() != null) getBridge().triggerJSEvent("pcdeckbackbutton", "window");
            }
        };
        getOnBackPressedDispatcher().addCallback(this, fullscreenBackCallback);
    }

    public void setImmersiveFullscreenEnabled(boolean enabled) {
        if (fullscreenBackCallback != null) fullscreenBackCallback.setEnabled(enabled);
    }

    @Override
    public void onDestroy() {
        if (documentWebChromeClient != null) documentWebChromeClient.cancelPending();
        super.onDestroy();
    }

    private void configureEdgeToEdge() {
        Window window = getWindow();
        WindowCompat.setDecorFitsSystemWindows(window, false);
        window.setStatusBarColor(Color.TRANSPARENT);
        window.setNavigationBarColor(Color.TRANSPARENT);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            WindowManager.LayoutParams attributes = window.getAttributes();
            attributes.layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            window.setAttributes(attributes);
        }
    }

    private void installWindowInsetsListener() {
        if (getBridge() == null || getBridge().getWebView() == null) return;
        WebView webView = getBridge().getWebView();
        ViewCompat.setOnApplyWindowInsetsListener(webView, (view, windowInsets) -> {
            Insets cutout = windowInsets.getInsets(WindowInsetsCompat.Type.displayCutout());
            Insets systemBars = getVisibleSystemBarInsets(windowInsets);
            Insets safeInsets = Insets.of(
                    Math.max(cutout.left, systemBars.left),
                    Math.max(cutout.top, systemBars.top),
                    Math.max(cutout.right, systemBars.right),
                    Math.max(cutout.bottom, systemBars.bottom)
            );
            dispatchInsetsToWebView(safeInsets);
            return windowInsets;
        });
        ViewCompat.requestApplyInsets(webView);
    }

    private Insets getVisibleSystemBarInsets(WindowInsetsCompat windowInsets) {
        int visibleBars = 0;
        int statusBars = WindowInsetsCompat.Type.statusBars();
        int navigationBars = WindowInsetsCompat.Type.navigationBars();
        int captionBar = WindowInsetsCompat.Type.captionBar();
        if (windowInsets.isVisible(statusBars)) visibleBars |= statusBars;
        if (windowInsets.isVisible(navigationBars)) visibleBars |= navigationBars;
        if (windowInsets.isVisible(captionBar)) visibleBars |= captionBar;
        return visibleBars == 0 ? Insets.NONE : windowInsets.getInsets(visibleBars);
    }

    private void dispatchInsetsToWebView(Insets insets) {
        if (getBridge() == null || getBridge().getWebView() == null) return;
        WebView webView = getBridge().getWebView();
        float density = getResources().getDisplayMetrics().density;
        String script = String.format(
                Locale.US,
                "(function(){var root=document.documentElement;if(!root)return false;var s=root.style;"
                        + "s.setProperty('--native-inset-top','%.2fpx');"
                        + "s.setProperty('--native-inset-right','%.2fpx');"
                        + "s.setProperty('--native-inset-bottom','%.2fpx');"
                        + "s.setProperty('--native-inset-left','%.2fpx');"
                        + "window.dispatchEvent(new Event('pcdeckinsetschange'));return true;})()",
                insets.top / density,
                insets.right / density,
                insets.bottom / density,
                insets.left / density
        );
        applyInsetsScript(webView, script, INSET_SCRIPT_RETRIES);
    }

    private void applyInsetsScript(WebView webView, String script, int retriesRemaining) {
        webView.evaluateJavascript(script, result -> {
            String url = webView.getUrl();
            boolean pageLoaded = url != null && !"about:blank".equals(url) && webView.getProgress() >= 100;
            if ((!pageLoaded || "false".equals(result)) && retriesRemaining > 0
                    && !isFinishing() && !isDestroyed()) {
                webView.postDelayed(
                        () -> applyInsetsScript(webView, script, retriesRemaining - 1),
                        100
                );
            }
        });
    }
}
