package com.pcdeck.kontrol;

import android.os.Bundle;

import androidx.activity.OnBackPressedCallback;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private OnBackPressedCallback fullscreenBackCallback;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(PcDeckNativePlugin.class);
        super.onCreate(savedInstanceState);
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
}
