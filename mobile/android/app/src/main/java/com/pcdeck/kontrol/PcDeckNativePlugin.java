package com.pcdeck.kontrol;

import android.app.Activity;
import android.content.Context;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.view.Window;
import android.view.WindowManager;

import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.activity.result.ActivityResult;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.ActivityCallback;

import org.json.JSONObject;

import java.io.IOException;
import java.io.OutputStream;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

@CapacitorPlugin(name = "PcDeckNative")
public class PcDeckNativePlugin extends Plugin {
    private static final int DISCOVERY_PORT = 45890;
    private static final int MAX_PACKET_SIZE = 1024;

    @PluginMethod
    public void notificationCapabilities(PluginCall call) {
        JSObject result = new JSObject();
        result.put("sdk", android.os.Build.VERSION.SDK_INT);
        call.resolve(result);
    }

    @PluginMethod
    public void scheduleLegacyPomodoro(PluginCall call) {
        if (android.os.Build.VERSION.SDK_INT >= 26) { call.reject("Eski Android bildirimi gerekli değil."); return; }
        Long at = call.getLong("at");
        if (at == null || at <= System.currentTimeMillis() || at > System.currentTimeMillis() + 121L * 60 * 1000) {
            call.reject("Bildirim zamanı geçersiz."); return;
        }
        try {
            android.app.AlarmManager alarm = (android.app.AlarmManager) getContext().getSystemService(Context.ALARM_SERVICE);
            alarm.setExactAndAllowWhileIdle(android.app.AlarmManager.RTC_WAKEUP, at,
                PomodoroNotificationReceiver.pending(getContext(), call.getString("body", "Süre doldu."), call.getBoolean("muted", false)));
            call.resolve();
        } catch (Exception error) { call.reject("Bildirim planlanamadı."); }
    }

    @PluginMethod
    public void cancelLegacyPomodoro(PluginCall call) {
        try {
            android.app.AlarmManager alarm = (android.app.AlarmManager) getContext().getSystemService(Context.ALARM_SERVICE);
            alarm.cancel(PomodoroNotificationReceiver.pending(getContext(), "", true));
            androidx.core.app.NotificationManagerCompat.from(getContext()).cancel(17002);
            call.resolve();
        } catch (Exception error) { call.reject("Bildirim iptal edilemedi."); }
    }

    @PluginMethod
    public void openNotificationSettings(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            try {
                Intent intent;
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
                    intent = new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS);
                    intent.putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, getContext().getPackageName());
                } else {
                    intent = new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
                    intent.setData(Uri.parse("package:" + getContext().getPackageName()));
                }
                getActivity().startActivity(intent);
                call.resolve();
            } catch (Exception error) {
                call.reject("Bildirim ayarları açılamadı.");
            }
        });
    }

    @PluginMethod
    public void readClipboard(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            try {
                ClipboardManager clipboard = (ClipboardManager) getContext().getSystemService(Context.CLIPBOARD_SERVICE);
                ClipData clip = clipboard == null ? null : clipboard.getPrimaryClip();
                CharSequence value = clip != null && clip.getItemCount() > 0 ? clip.getItemAt(0).getText() : null;
                String text = value == null ? "" : value.toString();
                if (text.codePointCount(0, text.length()) > 32768 || text.indexOf('\0') >= 0) {
                    call.reject("Pano metni en fazla 32768 karakter olmalı.");
                    return;
                }
                JSObject response = new JSObject();
                response.put("text", text);
                call.resolve(response);
            } catch (Exception error) {
                call.reject("Cihaz panosu okunamadı.");
            }
        });
    }

    @PluginMethod
    public void writeClipboard(PluginCall call) {
        String text = call.getString("text");
        if (text == null || text.codePointCount(0, text.length()) > 32768 || text.indexOf('\0') >= 0) {
            call.reject("Pano metni en fazla 32768 karakter olmalı.");
            return;
        }
        getActivity().runOnUiThread(() -> {
            try {
                ClipboardManager clipboard = (ClipboardManager) getContext().getSystemService(Context.CLIPBOARD_SERVICE);
                if (clipboard == null) { call.reject("Cihaz panosu kullanılamıyor."); return; }
                clipboard.setPrimaryClip(ClipData.newPlainText("PC Kontrol", text));
                call.resolve();
            } catch (Exception error) {
                call.reject("Cihaz panosuna yazılamadı.");
            }
        });
    }

    @PluginMethod
    public void saveDeckProfile(PluginCall call) {
        String content = call.getString("content");
        if (content == null || content.getBytes(StandardCharsets.UTF_8).length > 9000000) {
            call.reject("Profil dosyası en fazla 9 MB olmalı.");
            return;
        }
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/json");
        intent.putExtra(Intent.EXTRA_TITLE, "pc-deck-profile.json");
        startActivityForResult(call, intent, "profileFileCreated");
    }

    @ActivityCallback
    private void profileFileCreated(PluginCall call, ActivityResult result) {
        if (call == null) return;
        Intent data = result.getData();
        Uri uri = data == null ? null : data.getData();
        if (result.getResultCode() != Activity.RESULT_OK || uri == null) {
            JSObject response = new JSObject();
            response.put("saved", false);
            call.resolve(response);
            return;
        }
        new Thread(() -> {
            try (OutputStream output = getContext().getContentResolver().openOutputStream(uri, "wt")) {
                if (output == null) throw new IOException("Dosya açılamadı.");
                String content = call.getString("content", "");
                output.write(content.getBytes(StandardCharsets.UTF_8));
                JSObject response = new JSObject();
                response.put("saved", true);
                call.resolve(response);
            } catch (Exception error) {
                call.reject("Profil dosyası kaydedilemedi.", error);
            }
        }, "pc-deck-profile-export").start();
    }

    @PluginMethod
    public void discover(PluginCall call) {
        Integer requestedTimeout = call.getInt("timeoutMs");
        int timeoutMs = requestedTimeout == null ? 3000 : Math.max(500, Math.min(10000, requestedTimeout));
        new Thread(() -> performDiscovery(call, timeoutMs), "pc-deck-udp-discovery").start();
    }

    private void performDiscovery(PluginCall call, int timeoutMs) {
        DatagramSocket socket = null;
        WifiManager.MulticastLock multicastLock = null;
        try {
            Context context = getContext().getApplicationContext();
            WifiManager wifiManager = (WifiManager) context.getSystemService(Context.WIFI_SERVICE);
            if (wifiManager != null) {
                multicastLock = wifiManager.createMulticastLock("pc-deck-discovery");
                multicastLock.setReferenceCounted(false);
                multicastLock.acquire();
            }

            socket = new DatagramSocket(null);
            socket.setReuseAddress(true);
            socket.bind(new InetSocketAddress(0));
            socket.setBroadcast(true);

            byte[] request = "{\"service\":\"pc-deck\",\"type\":\"discover\"}"
                    .getBytes(StandardCharsets.UTF_8);
            DatagramPacket query = new DatagramPacket(
                    request,
                    request.length,
                    InetAddress.getByName("255.255.255.255"),
                    DISCOVERY_PORT
            );
            socket.send(query);

            long deadline = System.currentTimeMillis() + timeoutMs;
            Map<String, JSObject> discovered = new LinkedHashMap<>();
            byte[] buffer = new byte[MAX_PACKET_SIZE];
            while (System.currentTimeMillis() < deadline) {
                int remainingMs = (int) Math.max(1, Math.min(400, deadline - System.currentTimeMillis()));
                socket.setSoTimeout(remainingMs);
                DatagramPacket response = new DatagramPacket(buffer, buffer.length);
                try {
                    socket.receive(response);
                } catch (SocketTimeoutException timeout) {
                    continue;
                }
                JSONObject payload;
                try {
                    payload = new JSONObject(
                            new String(response.getData(), response.getOffset(), response.getLength(), StandardCharsets.UTF_8)
                    );
                } catch (org.json.JSONException invalidPacket) {
                    continue;
                }
                String type = payload.optString("type", "");
                if (!"pc-deck".equals(payload.optString("service", ""))
                        || !("response".equals(type) || "announce".equals(type))) {
                    continue;
                }

                String ip = payload.optString("ip", "");
                int port = payload.optInt("port", 0);
                if (ip.isEmpty() || port < 1 || port > 65535) continue;
                JSObject pc = new JSObject();
                pc.put("service", "pc-deck");
                pc.put("name", payload.optString("name", ip));
                pc.put("ip", ip);
                pc.put("port", port);
                pc.put("version", payload.optString("version", ""));
                discovered.put(ip + ":" + port, pc);
            }

            JSArray pcs = new JSArray();
            for (JSObject pc : discovered.values()) pcs.put(pc);
            JSObject result = new JSObject();
            result.put("pcs", pcs);
            call.resolve(result);
        } catch (Exception error) {
            call.reject("Yerel ağ bilgisayar keşfi başarısız oldu.", error);
        } finally {
            if (socket != null) socket.close();
            if (multicastLock != null && multicastLock.isHeld()) multicastLock.release();
        }
    }

    @PluginMethod
    public void setOrientation(PluginCall call) {
        String orientation = call.getString("orientation");
        int requestedOrientation;
        if ("landscape".equals(orientation)) {
            requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
        } else if ("portrait".equals(orientation)) {
            requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT;
        } else if ("unspecified".equals(orientation)) {
            requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
        } else {
            call.reject("Yön landscape, portrait veya unspecified olmalıdır.");
            return;
        }

        Activity activity = getActivity();
        if (activity == null) {
            call.reject("Android etkinliği kullanılabilir değil.");
            return;
        }
        activity.runOnUiThread(() -> {
            activity.setRequestedOrientation(requestedOrientation);
            call.resolve();
        });
    }

    @PluginMethod
    public void setImmersiveMode(PluginCall call) {
        boolean enabled = Boolean.TRUE.equals(call.getBoolean("enabled"));
        Activity activity = getActivity();
        if (activity == null) {
            call.reject("Android etkinliği kullanılabilir değil.");
            return;
        }
        activity.runOnUiThread(() -> {
            Window window = activity.getWindow();
            WindowInsetsControllerCompat controller = WindowCompat.getInsetsController(window, window.getDecorView());
            controller.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            if (enabled) {
                controller.hide(WindowInsetsCompat.Type.systemBars());
            } else {
                controller.show(WindowInsetsCompat.Type.systemBars());
            }
            if (activity instanceof MainActivity) {
                ((MainActivity) activity).setImmersiveFullscreenEnabled(enabled);
            }
            call.resolve();
        });
    }

    @PluginMethod
    public void setKeepScreenOn(PluginCall call) {
        boolean enabled = Boolean.TRUE.equals(call.getBoolean("enabled"));
        Activity activity = getActivity();
        if (activity == null) {
            call.reject("Android etkinliği kullanılabilir değil.");
            return;
        }
        activity.runOnUiThread(() -> {
            Window window = activity.getWindow();
            if (enabled) {
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            } else {
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }
            call.resolve();
        });
    }
}
