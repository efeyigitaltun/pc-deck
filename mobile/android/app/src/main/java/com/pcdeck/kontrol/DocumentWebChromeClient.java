package com.pcdeck.kontrol;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.webkit.ValueCallback;
import android.webkit.WebView;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeWebChromeClient;

/** Use the Storage Access Framework for icons, preserving Capacitor's other handlers. */
public final class DocumentWebChromeClient extends BridgeWebChromeClient {
    private final ActivityResultLauncher<Intent> documentLauncher;
    private ValueCallback<Uri[]> pendingCallback;

    public DocumentWebChromeClient(Bridge bridge) {
        super(bridge);
        documentLauncher = bridge.registerForActivityResult(
                new ActivityResultContracts.StartActivityForResult(), result -> {
                    ValueCallback<Uri[]> callback = pendingCallback;
                    pendingCallback = null;
                    if (callback == null) return;
                    Intent data = result.getData();
                    Uri uri = data == null ? null : data.getData();
                    if (result.getResultCode() != Activity.RESULT_OK || uri == null) {
                        callback.onReceiveValue(null);
                    } else {
                        callback.onReceiveValue(new Uri[] { uri });
                    }
                });
    }

    @Override
    public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
        boolean imageRequest = false;
        for (String type : params.getAcceptTypes()) {
            if (type != null && type.contains("image/")) imageRequest = true;
        }
        if (!imageRequest) return super.onShowFileChooser(view, callback, params);
        cancelPending();
        pendingCallback = callback;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("image/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[] { "image/png", "image/webp", "image/jpeg" });
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            documentLauncher.launch(Intent.createChooser(intent, "İkon seç · Dosyalar / Galeri"));
        } catch (ActivityNotFoundException error) {
            cancelPending();
        }
        return true;
    }

    public void cancelPending() {
        ValueCallback<Uri[]> callback = pendingCallback;
        pendingCallback = null;
        if (callback != null) callback.onReceiveValue(null);
    }
}
