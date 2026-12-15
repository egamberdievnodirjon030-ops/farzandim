package uz.ihyo.sunnat;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Azon jadvali: veb qism (JS) keyingi 30 kunning namoz vaqtlarini yuboradi,
 * bu yerda ular saqlanadi va har safar faqat eng yaqini Android budilnigiga qo'yiladi.
 * Budilnik chalingach — keyingisi qo'yiladi (zanjir). Telefon qayta yoqilganda ham tiklanadi.
 */
public final class AdhanScheduler {

    static final String PREFS = "ihyo_adhan";
    static final String ACTION_FIRE = "uz.ihyo.sunnat.ADHAN_FIRE";
    private static final int RC_ALARM = 7001;

    private AdhanScheduler() {}

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static void save(Context c, JSONArray items, double volume) {
        prefs(c).edit().putString("items", items.toString()).putFloat("volume", (float) volume).apply();
        scheduleNext(c);
    }

    static void clear(Context c) {
        prefs(c).edit().remove("items").remove("next").remove("nextPrayer").apply();
        alarms(c).cancel(intent(c, null));
    }

    static float volume(Context c) {
        return prefs(c).getFloat("volume", 1f);
    }

    static JSONArray items(Context c) {
        try {
            return new JSONArray(prefs(c).getString("items", "[]"));
        } catch (JSONException e) {
            return new JSONArray();
        }
    }

    /** `after` dan keyingi eng yaqin azon */
    static JSONObject next(Context c, long after) {
        JSONArray a = items(c);
        JSONObject best = null;
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o == null) continue;
            long at = o.optLong("at");
            if (at > after && (best == null || at < best.optLong("at"))) best = o;
        }
        return best;
    }

    static int count(Context c, long after) {
        JSONArray a = items(c);
        int n = 0;
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o != null && o.optLong("at") > after) n++;
        }
        return n;
    }

    static boolean canExact(Context c) {
        if (Build.VERSION.SDK_INT >= 31) return alarms(c).canScheduleExactAlarms();
        return true;
    }

    static void scheduleNext(Context c) {
        AlarmManager am = alarms(c);
        JSONObject n = next(c, System.currentTimeMillis() + 5000);
        if (n == null) {
            am.cancel(intent(c, null));
            prefs(c).edit().remove("next").remove("nextPrayer").apply();
            return;
        }
        long at = n.optLong("at");
        PendingIntent pi = intent(c, n);
        try {
            if (canExact(c)) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
        } catch (SecurityException e) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
        }
        prefs(c).edit().putLong("next", at).putString("nextPrayer", n.optString("prayer")).apply();
    }

    private static AlarmManager alarms(Context c) {
        return (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
    }

    private static PendingIntent intent(Context c, JSONObject item) {
        Intent i = new Intent(c, AdhanReceiver.class).setAction(ACTION_FIRE);
        if (item != null) {
            i.putExtra("at", item.optLong("at"));
            i.putExtra("prayer", item.optString("prayer"));
            i.putExtra("title", item.optString("title"));
            i.putExtra("body", item.optString("body"));
        }
        return PendingIntent.getBroadcast(c, RC_ALARM, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }
}
