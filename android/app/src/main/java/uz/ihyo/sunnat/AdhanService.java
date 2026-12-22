package uz.ihyo.sunnat;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;
import java.io.File;

/**
 * Azonni yangratuvchi xizmat: ilova yopiq yoki telefon qulflangan bo'lsa ham ishlaydi.
 * Ekranda «Bomdod azoni · 05:42» bildirishnomasi va «To'xtatish» tugmasi turadi.
 * Telefon ovozsiz (yoki tebranish) rejimida bo'lsa — azon yangramaydi, faqat bildirishnoma chiqadi.
 */
public class AdhanService extends Service implements MediaPlayer.OnCompletionListener, MediaPlayer.OnErrorListener {

    static final String CHANNEL = "adhan";
    static final String ACTION_PLAY = "uz.ihyo.sunnat.ADHAN_PLAY";
    static final String ACTION_STOP = "uz.ihyo.sunnat.ADHAN_STOP";
    static final String ACTION_OPEN = "uz.ihyo.sunnat.OPEN_ADHAN";
    static final String EXTRA_PRAYER = "adhan_prayer";
    private static final int NOTIF_ID = 7101;

    static volatile boolean playing = false;
    /** hozir qaysi namoz azoni yangrayapti */
    static volatile String ringing = "";

    private MediaPlayer mp;
    private AudioManager am;
    private AudioFocusRequest focus;
    private String prayer = "";
    private String title = "";
    private String body = "";

    static void start(Context c, String prayer, String title, String body) {
        Intent i = new Intent(c, AdhanService.class)
            .setAction(ACTION_PLAY)
            .putExtra("prayer", prayer)
            .putExtra("title", title)
            .putExtra("body", body);
        try {
            ContextCompat.startForegroundService(c, i);
        } catch (RuntimeException e) {
            // Tizim xizmatni boshlashga ruxsat bermadi — hech bo'lmasa bildirishnoma
            ensureChannel(c);
            post(c, notification(c, prayer, title, body, false));
        }
    }

    static void stop(Context c) {
        if (!playing) return;
        c.startService(new Intent(c, AdhanService.class).setAction(ACTION_STOP));
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null || ACTION_STOP.equals(intent.getAction())) {
            finish(true);
            return START_NOT_STICKY;
        }
        releasePlayer();
        prayer = str(intent.getStringExtra("prayer"));
        title = str(intent.getStringExtra("title"));
        body = str(intent.getStringExtra("body"));
        ensureChannel(this);
        try {
            ServiceCompat.startForeground(
                this,
                NOTIF_ID,
                notification(this, prayer, title, body, true),
                Build.VERSION.SDK_INT >= 29 ? ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK : 0
            );
        } catch (RuntimeException e) {
            post(this, notification(this, prayer, title, body, false));
            stopSelf();
            return START_NOT_STICKY;
        }
        play();
        return START_NOT_STICKY;
    }

    private void play() {
        am = (AudioManager) getSystemService(AUDIO_SERVICE);
        // Ovozsiz / tebranish rejimi — foydalanuvchi tinchlikni tanlagan: faqat bildirishnoma
        if (am != null && am.getRingerMode() != AudioManager.RINGER_MODE_NORMAL) {
            finish(false);
            return;
        }
        String slot = "fajr".equals(prayer) ? "fajr" : "main";
        File f = IhyoNativePlugin.soundFile(this, slot);
        if (!f.exists() || f.length() < 1000) {
            slot = "main";
            f = IhyoNativePlugin.soundFile(this, slot);
        }
        float vol = AdhanScheduler.volume(this) * AdhanScheduler.prefs(this).getFloat("gain_" + slot, 1f);
        vol = Math.max(0.05f, Math.min(1f, vol));
        try {
            mp = new MediaPlayer();
            mp.setAudioAttributes(
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build()
            );
            mp.setWakeMode(getApplicationContext(), PowerManager.PARTIAL_WAKE_LOCK);
            if (f.exists() && f.length() >= 1000) {
                mp.setDataSource(f.getAbsolutePath());
            } else {
                // Azon yozuvi hali yuklab olinmagan — tizim ovozi
                Uri u = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
                mp.setDataSource(this, u);
            }
            mp.setVolume(vol, vol);
            mp.setOnCompletionListener(this);
            mp.setOnErrorListener(this);
            mp.setOnPreparedListener(p -> {
                requestFocus();
                p.start();
                ringing = prayer;
                playing = true;
            });
            mp.prepareAsync();
        } catch (Exception e) {
            finish(false);
        }
    }

    private void requestFocus() {
        if (am == null) return;
        AudioAttributes aa = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
        if (Build.VERSION.SDK_INT >= 26) {
            focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(aa).build();
            am.requestAudioFocus(focus);
        } else {
            am.requestAudioFocus(null, AudioManager.STREAM_ALARM, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT);
        }
    }

    private void abandonFocus() {
        if (am == null) return;
        if (Build.VERSION.SDK_INT >= 26) {
            if (focus != null) am.abandonAudioFocusRequest(focus);
        } else {
            am.abandonAudioFocus(null);
        }
        focus = null;
    }

    @Override
    public void onCompletion(MediaPlayer p) {
        finish(false);
    }

    @Override
    public boolean onError(MediaPlayer p, int what, int extra) {
        finish(false);
        return true;
    }

    private void releasePlayer() {
        playing = false;
        if (mp != null) {
            try {
                mp.stop();
            } catch (Exception ignored) {}
            mp.release();
            mp = null;
        }
        abandonFocus();
    }

    /** Ijro tugadi: «To'xtatish» bosilgan bo'lsa bildirishnoma yopiladi, aks holda oddiy eslatma bo'lib qoladi */
    private void finish(boolean byUser) {
        releasePlayer();
        if (byUser || prayer.isEmpty()) {
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE);
        } else {
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_DETACH);
            post(this, notification(this, prayer, title, body, false));
        }
        IhyoNativePlugin.adhanEnded();
        stopSelf();
    }

    @Override
    public void onDestroy() {
        releasePlayer();
        super.onDestroy();
    }

    /* ─────────── Bildirishnoma ─────────── */

    static void ensureChannel(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null || nm.getNotificationChannel(CHANNEL) != null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL, c.getString(R.string.adhan_channel), NotificationManager.IMPORTANCE_HIGH);
        ch.setDescription(c.getString(R.string.adhan_channel_desc));
        // Ovozni MediaPlayer o'zi chaladi
        ch.setSound(null, null);
        ch.enableVibration(true);
        ch.setVibrationPattern(new long[] { 0, 300, 200, 300 });
        ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(ch);
    }

    static Notification notification(Context c, String prayer, String title, String body, boolean active) {
        prayer = str(prayer);
        title = str(title);
        body = str(body);
        Intent open = new Intent(c, MainActivity.class)
            .setAction(ACTION_OPEN)
            .putExtra(EXTRA_PRAYER, prayer)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pOpen = PendingIntent.getActivity(c, 7201, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        NotificationCompat.Builder b = new NotificationCompat.Builder(c, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_ihyo)
            .setColor(0xFF0F4C3A)
            .setContentTitle(title.isEmpty() ? c.getString(R.string.adhan_channel) : title)
            .setContentText(body)
            .setContentIntent(pOpen)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setShowWhen(true)
            .setOngoing(active)
            .setAutoCancel(!active)
            .setOnlyAlertOnce(true);
        if (active) {
            Intent stop = new Intent(c, AdhanService.class).setAction(ACTION_STOP);
            PendingIntent pStop = PendingIntent.getService(c, 7202, stop, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            b.addAction(0, c.getString(R.string.adhan_stop), pStop);
            b.setDeleteIntent(pStop);
        }
        return b.build();
    }

    @SuppressLint("MissingPermission")
    static void post(Context c, Notification n) {
        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(c, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        NotificationManagerCompat.from(c).notify(NOTIF_ID, n);
    }

    private static String str(String s) {
        return s == null ? "" : s;
    }
}
