package com.pcdeck.kontrol;

import android.app.Notification;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;

/** Silent-aware scheduler fallback for Android 6 and 7, which have no channels. */
public class PomodoroNotificationReceiver extends BroadcastReceiver {
    static PendingIntent pending(Context context, String body, boolean muted) {
        Intent intent = new Intent(context, PomodoroNotificationReceiver.class);
        intent.putExtra("body", body);
        intent.putExtra("muted", muted);
        return PendingIntent.getBroadcast(context, 17002, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        boolean muted = intent.getBooleanExtra("muted", false);
        PendingIntent open = PendingIntent.getActivity(context, 17002,
            new Intent(context, MainActivity.class), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification notification = new NotificationCompat.Builder(context, "pomodoro")
            .setSmallIcon(R.drawable.ic_stat_pomodoro)
            .setContentTitle("Pomodoro · Süre doldu")
            .setContentText(intent.getStringExtra("body"))
            .setContentIntent(open)
            .setAutoCancel(true)
            .setDefaults(muted ? 0 : Notification.DEFAULT_SOUND | Notification.DEFAULT_VIBRATE)
            .setSilent(muted)
            .build();
        NotificationManagerCompat.from(context).notify(17002, notification);
    }
}
