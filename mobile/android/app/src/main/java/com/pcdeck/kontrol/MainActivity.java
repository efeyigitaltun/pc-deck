package com.pcdeck.kontrol;

import android.os.Bundle;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(PcDeckNativePlugin.class);
        super.onCreate(savedInstanceState);
    }
}
