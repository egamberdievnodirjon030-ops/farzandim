package uz.ihyo.sunnat;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.AlarmManager;
import android.app.AppOpsManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.os.Process;
import android.os.SystemClock;
import android.view.View;
import android.widget.RemoteViews;
import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.content.ContextCompat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Calendar;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TimeZone;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Kun davomidagi eslatmalar: «Hozir nima bilan bandsiz?» savoli, ijtimoiy tarmoqda uzoq qolish, silai rahm, joylar.
 * Matnlar va tanlovlar veb qismdan (JS) tayyor holda keladi; bu yerda vaqti belgilanadi va bildirishnoma chiqariladi.
 * Hech narsa internetga yuborilmaydi.
 */
final class Care {

    /** Google zaxirasiga qo'shilmaydi (res/xml/backup_rules.xml): ichida uy va ishxona manzili bor */
    static final String PREFS = "ihyo_care";
    static final String EXTRA_ROUTE = "care_route";
    static final String ACTION_OPEN = "uz.ihyo.sunnat.OPEN_ROUTE";

    static final String ASK = "uz.ihyo.sunnat.CARE_ASK";
    static final String ANSWER = "uz.ihyo.sunnat.CARE_ANSWER";
    static final String DONE = "uz.ihyo.sunnat.CARE_DONE";
    static final String TICK = "uz.ihyo.sunnat.CARE_TICK";
    static final String SNOOZE = "uz.ihyo.sunnat.CARE_SNOOZE";
    static final String KIN = "uz.ihyo.sunnat.CARE_KIN";
    static final String TALKED = "uz.ihyo.sunnat.CARE_TALKED";

    private static final String CH_ASK = "savol";
    private static final String CH_SOCIAL = "tarmoq";
    private static final String CH_KIN = "rahm";
    private static final String CH_PLACE = "joylar";

    static final int N_ASK = 7301;
    static final int N_SOCIAL = 7302;
    static final int N_KIN = 7303;
    static final int N_PLACE = 7304;

    /** Shundan qisqa tanaffus (xabarga javob, boshqa ilovaga bir qarash) o'tirishni uzmaydi */
    private static final long GAP = 3 * CareLogic.MIN;

    /** Ma'lum ijtimoiy tarmoq ilovalari; manifestdagi <queries> bilan bir xil */
    static final String[] SOCIAL = {
        "com.instagram.android",
        "com.zhiliaoapp.musically",
        "com.ss.android.ugc.trill",
        "com.facebook.katana",
        "com.facebook.lite",
        "org.telegram.messenger",
        "org.telegram.messenger.web",
        "com.google.android.youtube",
        "com.instagram.barcelona",
        "com.twitter.android",
        "com.snapchat.android",
        "com.vkontakte.android",
        "ru.ok.android",
        "video.like",
        "com.pinterest",
        "com.reddit.frontpage",
    };

    private Care() {}

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static JSONObject cfg(Context c) {
        return parse(prefs(c).getString("cfg", "{}"));
    }

    static JSONObject part(JSONObject cfg, String k) {
        JSONObject o = cfg.optJSONObject(k);
        return o == null ? new JSONObject() : o;
    }

    private static JSONObject parse(String s) {
        try {
            return new JSONObject(s);
        } catch (JSONException e) {
            return new JSONObject();
        }
    }

    /** Hammasini qayta rejalash: sozlama o'zgarganda, telefon yonganda, soat o'zgarganda */
    static void sync(Context c) {
        alarms(c);
        Places.sync(c);
    }

    /** Ilovaga qaytilganda: ruxsat telefon sozlamasida berilgan yoki olib qo'yilgan bo'lishi mumkin */
    static void resume(Context c) {
        alarms(c);
        Places.resume(c);
    }

    private static void alarms(Context c) {
        channels(c);
        JSONObject cfg = cfg(c);
        scheduleAsk(c, cfg);
        scheduleKin(c, cfg);
        scheduleTick(c, part(cfg, "social").optBoolean("on") && canUsage(c) ? CareLogic.MIN : 0);
    }

    /* ─────────── «Hozir nima bilan bandsiz?» ─────────── */

    static void scheduleAsk(Context c, JSONObject cfg) {
        JSONObject a = part(cfg, "ask");
        long at = 0;
        if (a.optBoolean("on")) {
            JSONArray items = AdhanScheduler.items(c);
            long[] adhan = new long[items.length()];
            for (int i = 0; i < adhan.length; i++) {
                JSONObject o = items.optJSONObject(i);
                adhan[i] = o == null ? 0 : o.optLong("at");
            }
            at = CareLogic.nextAsk(System.currentTimeMillis(), cfg.optInt("wake", 300), cfg.optInt("sleep", 1350), Math.max(30, a.optInt("every", 120)), TimeZone.getDefault(), adhan);
        }
        alarm(c, ASK, at);
        prefs(c).edit().putLong("nextAsk", at).apply();
    }

    static void ask(Context c) {
        JSONObject a = part(cfg(c), "ask");
        JSONArray sets = a.optJSONArray("sets");
        JSONObject acts = a.optJSONObject("acts");
        if (sets == null || acts == null) return;
        JSONArray ids = sets.optJSONArray(Calendar.getInstance().get(Calendar.HOUR_OF_DAY));
        if (ids == null) return;
        int[] cells = { R.id.care_a1, R.id.care_a2, R.id.care_a3, R.id.care_a4, R.id.care_a5, R.id.care_a6 };
        RemoteViews big = new RemoteViews(c.getPackageName(), R.layout.care_ask);
        for (int i = 0; i < cells.length; i++) {
            String id = ids.optString(i, "");
            JSONObject x = acts.optJSONObject(id);
            if (x == null) {
                big.setViewVisibility(cells[i], View.INVISIBLE);
                continue;
            }
            big.setTextViewText(cells[i], x.optString("t"));
            big.setOnClickPendingIntent(cells[i], broadcast(c, ANSWER, id));
        }
        String q = c.getString(R.string.care_ask);
        NotificationCompat.Builder b = base(c, CH_ASK, q, c.getString(R.string.care_ask_hint), "hozir")
            .setStyle(new NotificationCompat.DecoratedCustomViewStyle())
            .setCustomBigContentView(big)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setTimeoutAfter(Math.max(30, a.optInt("every", 120)) * CareLogic.MIN)
            .addAction(0, c.getString(R.string.care_ask_other), open(c, "hozir"));
        post(c, N_ASK, b);
    }

    /** Tanlangan javobga mos sunnat — o'sha bildirishnomaning o'rnida */
    static void answer(Context c, String act) {
        JSONObject acts = part(cfg(c), "ask").optJSONObject("acts");
        JSONObject x = acts == null ? null : acts.optJSONObject(act);
        JSONArray s = x == null ? null : pick(c, "ask_" + act, x.optJSONArray("p"));
        if (s == null) {
            NotificationManagerCompat.from(c).cancel(N_ASK);
            return;
        }
        log(c, "ask", act);
        NotificationCompat.Builder b = sunnah(c, CH_ASK, x.optString("t") + ": " + s.optString(1), s.optString(2), s.optString(0), N_ASK);
        b.setOnlyAlertOnce(true).setSilent(true);
        post(c, N_ASK, b);
    }

    /* ─────────── Ijtimoiy tarmoq ─────────── */

    @SuppressWarnings("deprecation")
    static boolean canUsage(Context c) {
        AppOpsManager ops = (AppOpsManager) c.getSystemService(Context.APP_OPS_SERVICE);
        if (ops == null) return false;
        int m = ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.getPackageName());
        if (m == AppOpsManager.MODE_DEFAULT) return c.checkCallingOrSelfPermission(Manifest.permission.PACKAGE_USAGE_STATS) == PackageManager.PERMISSION_GRANTED;
        return m == AppOpsManager.MODE_ALLOWED;
    }

    static Set<String> chosen(JSONObject social) {
        JSONArray a = social.optJSONArray("apps");
        if (a == null) return new HashSet<>(Arrays.asList(SOCIAL));
        Set<String> r = new HashSet<>();
        for (int i = 0; i < a.length(); i++) r.add(a.optString(i));
        return r;
    }

    static CareLogic.Session usage(Context c, Set<String> apps, long now) {
        long day = CareLogic.midnight(now, TimeZone.getDefault());
        List<CareLogic.Ev> evs = new ArrayList<>();
        UsageStatsManager um = (UsageStatsManager) c.getSystemService(Context.USAGE_STATS_SERVICE);
        UsageEvents q = um == null ? null : um.queryEvents(Math.min(day, now - 6 * 60 * CareLogic.MIN), now);
        UsageEvents.Event e = new UsageEvents.Event();
        while (q != null && q.hasNextEvent()) {
            q.getNextEvent(e);
            int t = e.getEventType();
            if (t == CareLogic.RESUMED || t == CareLogic.PAUSED || t == CareLogic.SCREEN_OFF || t == CareLogic.KEYGUARD || t == CareLogic.STOPPED || t == CareLogic.SHUTDOWN) {
                // STOPPED: ilova ichida oyna almashganda eskisi keyinroq to'xtaydi — ilovadan chiqish deb olinmaydi
                if (t != CareLogic.STOPPED) evs.add(new CareLogic.Ev(e.getTimeStamp(), t, e.getPackageName()));
            }
        }
        return CareLogic.session(evs, apps, now, GAP, day);
    }

    /** Budilnik faqat telefon uyg'oq paytda ishlaydi: ekran o'chiq turganda batareya sarflanmaydi */
    private static void scheduleTick(Context c, long wait) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        PendingIntent pi = broadcast(c, TICK, "");
        am.cancel(pi);
        if (wait <= 0) return;
        long at = SystemClock.elapsedRealtime() + wait;
        try {
            if (AdhanScheduler.canExact(c)) am.setExact(AlarmManager.ELAPSED_REALTIME, at, pi);
            else am.set(AlarmManager.ELAPSED_REALTIME, at, pi);
        } catch (SecurityException e) {
            am.set(AlarmManager.ELAPSED_REALTIME, at, pi);
        }
    }

    static void tick(Context c) {
        JSONObject cfg = cfg(c);
        JSONObject s = part(cfg, "social");
        if (!s.optBoolean("on") || !canUsage(c)) return;
        long limit = Math.max(1, s.optInt("limit", 30)) * CareLogic.MIN;
        PowerManager pm = (PowerManager) c.getSystemService(Context.POWER_SERVICE);
        if (pm != null && !pm.isInteractive()) {
            scheduleTick(c, Math.min(limit, 10 * CareLogic.MIN));
            return;
        }
        long now = System.currentTimeMillis();
        CareLogic.Session x = usage(c, chosen(s), now);
        SharedPreferences p = prefs(c);
        long threshold = p.getLong("soc_start", 0) == x.start ? p.getLong("soc_next", limit) : limit;
        if (x.now != null && x.active >= threshold) {
            warn(c, cfg, x);
            threshold = x.active + limit;
        }
        p.edit().putLong("soc_start", x.start).putLong("soc_next", threshold).putLong("soc_active", x.active).apply();
        scheduleTick(c, CareLogic.nextCheck(x.now != null, x.active, x.now != null ? threshold : limit));
    }

    /** «Yana 10 daqiqa» */
    static void snooze(Context c) {
        NotificationManagerCompat.from(c).cancel(N_SOCIAL);
        SharedPreferences p = prefs(c);
        p.edit().putLong("soc_next", p.getLong("soc_active", 0) + 10 * CareLogic.MIN).apply();
        scheduleTick(c, 9 * CareLogic.MIN);
    }

    private static void warn(Context c, JSONObject cfg, CareLogic.Session x) {
        JSONObject s = part(cfg, "social");
        int m = CareLogic.minuteOf(System.currentTimeMillis(), TimeZone.getDefault());
        JSONArray t = CareLogic.late(m, cfg.optInt("wake", 300), cfg.optInt("sleep", 1350)) ? s.optJSONArray("night") : null;
        if (t == null) t = pick(c, "social", s.optJSONArray("p"));
        if (t == null) return;
        long day = 0;
        for (long v : x.total.values()) day += v;
        String title = label(c, x.now) + ": " + CareLogic.length(x.active);
        String body = t.optString(1) + ". " + t.optString(2) + "\n" + c.getString(R.string.care_total, CareLogic.length(day));
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        NotificationCompat.Builder b = base(c, CH_SOCIAL, title, body, "sunnat-" + t.optString(0))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setTimeoutAfter(10 * CareLogic.MIN)
            .addAction(0, c.getString(R.string.care_leave), PendingIntent.getActivity(c, 7311, home, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE))
            .addAction(0, c.getString(R.string.care_ten), broadcast(c, SNOOZE, ""));
        post(c, N_SOCIAL, b);
    }

    static String label(Context c, String pkg) {
        PackageManager pm = c.getPackageManager();
        try {
            return pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString();
        } catch (PackageManager.NameNotFoundException e) {
            return pkg;
        }
    }

    /* ─────────── Silai rahm ─────────── */

    static void scheduleKin(Context c, JSONObject cfg) {
        JSONObject k = part(cfg, "kin");
        long at = k.optBoolean("on") ? CareLogic.nextDaily(System.currentTimeMillis(), k.optInt("minute", 1110), TimeZone.getDefault()) : 0;
        alarm(c, KIN, at);
        prefs(c).edit().putLong("nextKin", at).apply();
    }

    /** Har kuni bir marta: navbati kelgan bitta yaqin. Ro'yxat bo'sh bo'lsa — yakshanba kunlari umumiy eslatma. */
    static void kin(Context c, boolean sample) {
        JSONObject k = part(cfg(c), "kin");
        JSONArray people = k.optJSONArray("people");
        int n = people == null ? 0 : people.length();
        JSONArray t = pick(c, "kin", k.optJSONArray("p"));
        String line = t == null ? "" : t.optString(2);
        if (n == 0) {
            if (sample || Calendar.getInstance().get(Calendar.DAY_OF_WEEK) == Calendar.SUNDAY) {
                post(c, N_KIN, base(c, CH_KIN, c.getString(R.string.care_kin), c.getString(R.string.care_kin_any) + " " + line, "sunnat-silai-rahm"));
            }
            return;
        }
        JSONObject talked = parse(prefs(c).getString("talked", "{}"));
        long[] last = new long[n];
        int[] days = new int[n];
        for (int i = 0; i < n; i++) {
            JSONObject o = people.optJSONObject(i);
            last[i] = Math.max(o.optLong("last"), talked.optLong(o.optString("id")));
            days[i] = o.optInt("days", 7);
        }
        long now = System.currentTimeMillis();
        int i = CareLogic.dueKin(now, last, days, TimeZone.getDefault());
        if (i < 0 && !sample) return;
        i = Math.max(0, i);
        JSONObject o = people.optJSONObject(i);
        String when = last[i] <= 0
            ? c.getString(R.string.care_kin_first)
            : c.getString(R.string.care_kin_last, CareLogic.ago(CareLogic.daysBetween(last[i], now, TimeZone.getDefault())));
        NotificationCompat.Builder b = base(c, CH_KIN, c.getString(R.string.care_kin) + ": " + o.optString("name"), when + " " + line, "eslatmalar");
        String tel = o.optString("tel", "");
        if (!tel.isEmpty()) {
            Intent dial = new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", tel, null)).setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            b.addAction(0, c.getString(R.string.care_call), PendingIntent.getActivity(c, 7312, dial, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        }
        b.addAction(0, c.getString(R.string.care_talked), broadcast(c, TALKED, o.optString("id")));
        post(c, N_KIN, b);
    }

    static void talked(Context c, String id) {
        NotificationManagerCompat.from(c).cancel(N_KIN);
        JSONObject t = parse(prefs(c).getString("talked", "{}"));
        try {
            t.put(id, System.currentTimeMillis());
        } catch (JSONException ignored) {}
        prefs(c).edit().putString("talked", t.toString()).apply();
        log(c, "kin", id);
    }

    /* ─────────── Joylar ─────────── */

    static void arrived(Context c, String kind) {
        JSONObject kinds = part(cfg(c), "places").optJSONObject("kinds");
        JSONObject x = kinds == null ? null : kinds.optJSONObject(kind);
        JSONArray s = x == null ? null : pick(c, "place_" + kind, x.optJSONArray("p"));
        if (s == null) return;
        post(c, N_PLACE, sunnah(c, CH_PLACE, x.optString("t"), s.optString(1) + ". " + s.optString(2), s.optString(0), N_PLACE).setPriority(NotificationCompat.PRIORITY_HIGH));
    }

    /* ─────────── Umumiy ─────────── */

    /** Navbatdagi matn: har safar boshqasi. Qator: [id, sarlavha, mazmun] yoki yana [dan, gacha) soat bilan */
    private static JSONArray pick(Context c, String key, JSONArray all) {
        JSONArray list = new JSONArray();
        int h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY);
        for (int i = 0; all != null && i < all.length(); i++) {
            JSONArray x = all.optJSONArray(i);
            if (x != null && (x.length() < 5 || (h >= x.optInt(3) && h < x.optInt(4)))) list.put(x);
        }
        if (list.length() == 0) return null;
        int n = prefs(c).getInt("n_" + key, 0);
        prefs(c).edit().putInt("n_" + key, n + 1).apply();
        return list.optJSONArray(n % list.length());
    }

    /** Ilova ochilganda veb qism oladigan yozuvlar (bajarildi, gaplashdim, javob) */
    static synchronized void log(Context c, String kind, String id) {
        try {
            JSONArray a = new JSONArray(prefs(c).getString("log", "[]"));
            if (a.length() > 400) a = new JSONArray();
            a.put(new JSONObject().put("k", kind).put("id", id).put("at", System.currentTimeMillis()));
            prefs(c).edit().putString("log", a.toString()).apply();
        } catch (JSONException ignored) {}
        CarePlugin.changed();
    }

    static synchronized String takeLog(Context c) {
        String s = prefs(c).getString("log", "[]");
        prefs(c).edit().remove("log").apply();
        return s;
    }

    private static void alarm(Context c, String action, long at) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        PendingIntent pi = broadcast(c, action, "");
        am.cancel(pi);
        if (at > 0) am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
    }

    static PendingIntent broadcast(Context c, String action, String id) {
        Intent i = new Intent(c, CareReceiver.class).setAction(action).setData(Uri.fromParts("ihyo", id.isEmpty() ? "-" : id, null)).putExtra("id", id);
        return PendingIntent.getBroadcast(c, 0, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static PendingIntent open(Context c, String route) {
        Intent i = new Intent(c, MainActivity.class)
            .setAction(ACTION_OPEN)
            .setData(Uri.fromParts("ihyo", route, null))
            .putExtra(EXTRA_ROUTE, route)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(c, 0, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static NotificationCompat.Builder base(Context c, String channel, String title, String body, String route) {
        return new NotificationCompat.Builder(c, channel)
            .setSmallIcon(R.drawable.ic_stat_ihyo)
            .setColor(0xFF0F5C45)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(new NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(open(c, route))
            .setAutoCancel(true)
            .setShowWhen(true)
            // qulflangan ekranda joy va yaqinlar nomi ko'rinmaydi
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE);
    }

    private static NotificationCompat.Builder sunnah(Context c, String channel, String title, String body, String sid, int nid) {
        return base(c, channel, title, body, "sunnat-" + sid).addAction(0, c.getString(R.string.care_done), broadcast(c, DONE, nid + ":" + sid));
    }

    static void channels(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null) return;
        channel(nm, CH_ASK, c.getString(R.string.care_ch_ask), NotificationManager.IMPORTANCE_DEFAULT);
        channel(nm, CH_SOCIAL, c.getString(R.string.care_ch_social), NotificationManager.IMPORTANCE_HIGH);
        channel(nm, CH_PLACE, c.getString(R.string.care_ch_place), NotificationManager.IMPORTANCE_HIGH);
        channel(nm, CH_KIN, c.getString(R.string.care_kin), NotificationManager.IMPORTANCE_DEFAULT);
    }

    private static void channel(NotificationManager nm, String id, String name, int level) {
        if (nm.getNotificationChannel(id) == null) nm.createNotificationChannel(new NotificationChannel(id, name, level));
    }

    @SuppressLint("MissingPermission")
    private static void post(Context c, int id, NotificationCompat.Builder b) {
        channels(c);
        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(c, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return;
        NotificationManagerCompat.from(c).notify(id, b.build());
    }
}
