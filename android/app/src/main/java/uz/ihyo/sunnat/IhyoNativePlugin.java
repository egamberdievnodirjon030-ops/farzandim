package uz.ihyo.sunnat;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.Settings;
import android.util.Base64;
import android.view.Window;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Veb qism (JS) bilan Android o'rtasidagi ko'prik */
@CapacitorPlugin(name = "IhyoNative", permissions = { @Permission(alias = "notifications", strings = { Manifest.permission.POST_NOTIFICATIONS }) })
public class IhyoNativePlugin extends Plugin {

    /** Fayl yozish — navbat bilan, bitta oqimda */
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();

    private static IhyoNativePlugin instance;
    private static volatile boolean foreground = false;

    @Override
    public void load() {
        instance = this;
        AdhanService.ensureChannel(getContext());
    }

    @Override
    protected void handleOnResume() {
        foreground = true;
    }

    @Override
    protected void handleOnPause() {
        foreground = false;
    }

    @Override
    protected void handleOnDestroy() {
        foreground = false;
        if (instance == this) instance = null;
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        String p = launchPrayer(intent);
        if (p == null) return;
        intent.removeExtra(AdhanService.EXTRA_PRAYER);
        JSObject d = new JSObject();
        d.put("prayer", p);
        d.put("playing", AdhanService.playing);
        notifyListeners("adhanOpen", d, true);
    }

    /** Budilnik chalindi: ilova ekranda bo'lsa — azonni veb qismga topshiramiz */
    static boolean deliverIfForeground(String prayer) {
        IhyoNativePlugin p = instance;
        if (p == null || !foreground || !p.hasListeners("adhan")) return false;
        JSObject d = new JSObject();
        d.put("prayer", prayer);
        p.notifyListeners("adhan", d);
        return true;
    }

    static boolean isForeground() {
        return foreground;
    }

    static void adhanEnded() {
        IhyoNativePlugin p = instance;
        if (p != null) p.notifyListeners("adhanEnded", new JSObject());
    }

    static File soundFile(Context c, String slot) {
        return new File(c.getFilesDir(), "adhan-" + slot + ".audio");
    }

    private static String launchPrayer(Intent i) {
        if (i == null || !AdhanService.ACTION_OPEN.equals(i.getAction())) return null;
        String p = i.getStringExtra(AdhanService.EXTRA_PRAYER);
        return p == null || p.isEmpty() ? null : p;
    }

    /* ─────────── Azon ─────────── */

    @PluginMethod
    public void scheduleAdhan(PluginCall call) {
        JSArray items = call.getArray("items");
        if (items == null) items = new JSArray();
        AdhanScheduler.save(getContext(), items, call.getDouble("volume", 1.0));
        call.resolve(status());
    }

    @PluginMethod
    public void cancelAdhan(PluginCall call) {
        AdhanScheduler.clear(getContext());
        call.resolve();
    }

    @PluginMethod
    public void saveSound(PluginCall call) {
        String slot = call.getString("slot", "");
        String id = call.getString("id", "");
        String data = call.getString("data", "");
        double gain = call.getDouble("gain", 1.0);
        if (!"main".equals(slot) && !"fajr".equals(slot)) {
            call.reject("slot");
            return;
        }
        final Context c = getContext();
        IO.execute(() -> {
            try {
                byte[] b = Base64.decode(data, Base64.DEFAULT);
                if (b.length < 1000) throw new IOException("empty");
                File tmp = new File(c.getFilesDir(), "adhan-" + slot + ".tmp");
                try (OutputStream o = new FileOutputStream(tmp)) {
                    o.write(b);
                }
                File dst = soundFile(c, slot);
                if (!tmp.renameTo(dst)) throw new IOException("rename");
                AdhanScheduler.prefs(c).edit().putString("sound_" + slot, id).putFloat("gain_" + slot, (float) gain).apply();
                call.resolve();
            } catch (Exception e) {
                call.reject("save", e);
            }
        });
    }

    @PluginMethod
    public void stopAdhan(PluginCall call) {
        AdhanService.stop(getContext());
        call.resolve();
    }

    @PluginMethod
    public void status(PluginCall call) {
        call.resolve(status());
    }

    private JSObject status() {
        Context c = getContext();
        JSObject sounds = new JSObject();
        String main = AdhanScheduler.prefs(c).getString("sound_main", null);
        String fajr = AdhanScheduler.prefs(c).getString("sound_fajr", null);
        if (main != null && soundFile(c, "main").exists()) sounds.put("main", main);
        if (fajr != null && soundFile(c, "fajr").exists()) sounds.put("fajr", fajr);
        JSObject r = new JSObject();
        r.put("sounds", sounds);
        r.put("notifications", notifState());
        r.put("exact", AdhanScheduler.canExact(c));
        PowerManager pm = (PowerManager) c.getSystemService(Context.POWER_SERVICE);
        r.put("battery", pm == null || pm.isIgnoringBatteryOptimizations(c.getPackageName()));
        r.put("scheduled", AdhanScheduler.count(c, System.currentTimeMillis()));
        r.put("next", AdhanScheduler.prefs(c).getLong("next", 0));
        r.put("nextPrayer", AdhanScheduler.prefs(c).getString("nextPrayer", ""));
        r.put("playing", AdhanService.playing);
        r.put("ringing", AdhanService.playing ? AdhanService.ringing : "");
        return r;
    }

    private String notifState() {
        boolean enabled = NotificationManagerCompat.from(getContext()).areNotificationsEnabled();
        if (Build.VERSION.SDK_INT < 33) return enabled ? "granted" : "denied";
        PermissionState s = getPermissionState("notifications");
        if (s == PermissionState.GRANTED) return enabled ? "granted" : "denied";
        return s == null ? "prompt" : s.toString();
    }

    @PluginMethod
    public void requestNotifications(PluginCall call) {
        if (Build.VERSION.SDK_INT < 33 || getPermissionState("notifications") == PermissionState.GRANTED) {
            call.resolve(status());
            return;
        }
        requestPermissionForAlias("notifications", call, "notificationsCallback");
    }

    @PermissionCallback
    private void notificationsCallback(PluginCall call) {
        call.resolve(status());
    }

    @PluginMethod
    public void openNotificationSettings(PluginCall call) {
        Context c = getContext();
        Intent i;
        if (Build.VERSION.SDK_INT >= 26) {
            i = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, c.getPackageName());
        } else {
            i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + c.getPackageName()));
        }
        try {
            getActivity().startActivity(i);
        } catch (ActivityNotFoundException e) {
            getActivity().startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + c.getPackageName())));
        }
        call.resolve();
    }

    @PluginMethod
    public void requestBattery(PluginCall call) {
        Activity a = getActivity();
        try {
            a.startActivity(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + a.getPackageName())));
        } catch (ActivityNotFoundException e) {
            try {
                a.startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            } catch (ActivityNotFoundException ignored) {}
        }
        call.resolve();
    }

    @PluginMethod
    public void consumeLaunch(PluginCall call) {
        JSObject r = new JSObject();
        Intent i = getActivity().getIntent();
        String p = launchPrayer(i);
        if (p != null) {
            r.put("prayer", p);
            r.put("playing", AdhanService.playing);
            i.removeExtra(AdhanService.EXTRA_PRAYER);
        }
        call.resolve(r);
    }

    /* ─────────── Boshqa ─────────── */

    @PluginMethod
    public void share(PluginCall call) {
        String title = call.getString("title", "");
        String text = call.getString("text", "");
        Intent send = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text).putExtra(Intent.EXTRA_SUBJECT, title);
        getActivity().startActivity(Intent.createChooser(send, title));
        call.resolve();
    }

    @PluginMethod
    public void setTheme(PluginCall call) {
        boolean dark = Boolean.TRUE.equals(call.getBoolean("dark", false));
        // surat ustida soat va batareya belgilari oq bo'ladi (kunduzgi mavzuda ham)
        boolean lightIcons = Boolean.TRUE.equals(call.getBoolean("lightIcons", dark));
        String color = call.getString("color", dark ? "#0b100e" : "#f3f5f2");
        getActivity().runOnUiThread(() -> {
            Window w = getActivity().getWindow();
            try {
                w.getDecorView().setBackgroundColor(Color.parseColor(color));
            } catch (IllegalArgumentException ignored) {}
            WindowInsetsControllerCompat ic = WindowCompat.getInsetsController(w, w.getDecorView());
            ic.setAppearanceLightStatusBars(!lightIcons);
            ic.setAppearanceLightNavigationBars(!dark);
        });
        call.resolve();
    }

    /** Mushaf o'qilayotganda ekran o'chmaydi */
    @PluginMethod
    public void keepAwake(PluginCall call) {
        boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
        getActivity().runOnUiThread(() -> {
            Window w = getActivity().getWindow();
            if (on) w.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else w.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        });
        call.resolve();
    }

    /** Holatning zaxira nusxasi (WebView xotirasi ilova to'satdan yopilganda oxirgi o'zgarishlarni yo'qotishi mumkin) */
    @PluginMethod
    public void saveState(PluginCall call) {
        String data = call.getString("data", "");
        long ts = call.getLong("ts", 0L);
        final Context c = getContext();
        IO.execute(() -> {
            try {
                File tmp = new File(c.getFilesDir(), "state.tmp");
                try (OutputStream o = new FileOutputStream(tmp)) {
                    o.write(data.getBytes(StandardCharsets.UTF_8));
                }
                if (!tmp.renameTo(new File(c.getFilesDir(), "state.json"))) throw new IOException("rename");
                AdhanScheduler.prefs(c).edit().putLong("state_ts", ts).commit();
                call.resolve();
            } catch (Exception e) {
                call.reject("save", e);
            }
        });
    }

    @PluginMethod
    public void loadState(PluginCall call) {
        JSObject r = new JSObject();
        File f = new File(getContext().getFilesDir(), "state.json");
        if (f.exists()) {
            try (InputStream in = new FileInputStream(f)) {
                byte[] b = new byte[(int) f.length()];
                int off = 0;
                while (off < b.length) {
                    int n = in.read(b, off, b.length - off);
                    if (n < 0) break;
                    off += n;
                }
                r.put("data", new String(b, 0, off, StandardCharsets.UTF_8));
                r.put("ts", AdhanScheduler.prefs(getContext()).getLong("state_ts", 0));
            } catch (IOException ignored) {}
        }
        call.resolve(r);
    }
}
