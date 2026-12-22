package uz.ihyo.sunnat;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.location.LocationManager;
import android.net.Uri;
import android.os.Build;
import androidx.core.content.ContextCompat;
import com.google.android.gms.common.ConnectionResult;
import com.google.android.gms.common.GoogleApiAvailability;
import com.google.android.gms.location.Geofence;
import com.google.android.gms.location.GeofencingClient;
import com.google.android.gms.location.GeofencingEvent;
import com.google.android.gms.location.GeofencingRequest;
import com.google.android.gms.location.LocationServices;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Belgilangan joylar (uy, ishxona…). Kuzatuvni tizimning o'zi olib boradi: ilova fonda ishlab turmaydi va yo'lni yozmaydi.
 * Google xizmatlari bo'lmagan telefonda Android'ning o'z yaqinlashish signali ishlatiladi.
 */
final class Places {

    static final String ACTION = "uz.ihyo.sunnat.CARE_PLACE";
    /** Bir joy uchun qayta eslatmaslik muddati (chegarada u yoq-bu yoq yurilganda) */
    private static final long QUIET = 45 * CareLogic.MIN;

    private Places() {}

    static JSONArray list(Context c) {
        try {
            return new JSONArray(Care.prefs(c).getString("places", "[]"));
        } catch (JSONException e) {
            return new JSONArray();
        }
    }

    static boolean has(Context c, String perm) {
        return ContextCompat.checkSelfPermission(c, perm) == PackageManager.PERMISSION_GRANTED;
    }

    /** none — ruxsat yo'q, near — taxminiy, use — faqat ilova ochiqda, always — doim */
    static String access(Context c) {
        if (!has(c, Manifest.permission.ACCESS_FINE_LOCATION)) return has(c, Manifest.permission.ACCESS_COARSE_LOCATION) ? "near" : "none";
        return Build.VERSION.SDK_INT < 29 || has(c, Manifest.permission.ACCESS_BACKGROUND_LOCATION) ? "always" : "use";
    }

    static boolean gpsOn(Context c) {
        LocationManager lm = (LocationManager) c.getSystemService(Context.LOCATION_SERVICE);
        if (lm == null) return false;
        if (Build.VERSION.SDK_INT >= 28) return lm.isLocationEnabled();
        return lm.isProviderEnabled(LocationManager.GPS_PROVIDER) || lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER);
    }

    private static void state(Context c, String s) {
        Care.prefs(c).edit().putString("places_state", s).apply();
    }

    private static PendingIntent pending(Context c, String id) {
        // tizim hodisa ma'lumotini shu so'rovga qo'shadi, shuning uchun o'zgaruvchan bo'lishi shart
        Intent i = new Intent(c, CareReceiver.class).setAction(ACTION).setData(Uri.fromParts("ihyo", "place-" + id, null)).putExtra("id", id);
        return PendingIntent.getBroadcast(c, 0, i, PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0));
    }

    private static boolean google(Context c) {
        return GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(c) == ConnectionResult.SUCCESS;
    }

    private static boolean wanted(Context c) {
        return Care.part(Care.cfg(c), "places").optBoolean("on") && list(c).length() > 0 && "always".equals(access(c));
    }

    /** Kuzatuv kerak bo'lib, ishlamayotgan bo'lsa (yoki aksincha) — tiklash; ishlayotganiga tegilmaydi */
    static void resume(Context c) {
        String s = Care.prefs(c).getString("places_state", "off");
        boolean running = "google".equals(s) || "android".equals(s);
        if (running != wanted(c)) sync(c);
    }

    @SuppressLint("MissingPermission")
    static void sync(Context app) {
        Context c = app.getApplicationContext();
        JSONArray a = list(c);
        boolean on = wanted(c);
        boolean gms = google(c);
        clearSystem(c);
        if (!on) {
            if (gms) LocationServices.getGeofencingClient(c).removeGeofences(pending(c, ""));
            state(c, "off");
            return;
        }
        if (!gms) {
            system(c, a);
            return;
        }
        GeofencingClient g = LocationServices.getGeofencingClient(c);
        List<Geofence> fences = new ArrayList<>();
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o == null) continue;
            fences.add(
                new Geofence.Builder()
                    .setRequestId(o.optString("id"))
                    .setCircularRegion(o.optDouble("lat"), o.optDouble("lng"), (float) Math.max(100, o.optDouble("r", 200)))
                    .setTransitionTypes(Geofence.GEOFENCE_TRANSITION_ENTER)
                    .setExpirationDuration(Geofence.NEVER_EXPIRE)
                    .setNotificationResponsiveness(60_000)
                    .build()
            );
        }
        // boshlanishida ichkarida turgan bo'lsa eslatilmaydi — faqat kirib kelganda
        GeofencingRequest r = new GeofencingRequest.Builder().setInitialTrigger(0).addGeofences(fences).build();
        g.removeGeofences(pending(c, ""))
            .addOnCompleteListener(x ->
                g.addGeofences(r, pending(c, ""))
                    .addOnSuccessListener(v -> state(c, "google"))
                    .addOnFailureListener(e -> system(c, a))
            );
    }

    /** Google xizmatlarisiz yo'l */
    @SuppressLint("MissingPermission")
    private static void system(Context c, JSONArray a) {
        LocationManager lm = (LocationManager) c.getSystemService(Context.LOCATION_SERVICE);
        StringBuilder ids = new StringBuilder();
        try {
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.optJSONObject(i);
                if (o == null) continue;
                lm.addProximityAlert(o.optDouble("lat"), o.optDouble("lng"), (float) Math.max(100, o.optDouble("r", 200)), -1, pending(c, o.optString("id")));
                ids.append(o.optString("id")).append(' ');
            }
            state(c, "android");
        } catch (RuntimeException e) {
            state(c, "error");
        }
        Care.prefs(c).edit().putString("places_sys", ids.toString()).apply();
    }

    private static void clearSystem(Context c) {
        SharedPreferences p = Care.prefs(c);
        String ids = p.getString("places_sys", "");
        if (ids.isEmpty()) return;
        LocationManager lm = (LocationManager) c.getSystemService(Context.LOCATION_SERVICE);
        for (String id : ids.trim().split(" ")) {
            try {
                lm.removeProximityAlert(pending(c, id));
            } catch (RuntimeException ignored) {}
        }
        p.edit().remove("places_sys").apply();
    }

    static void onEvent(Context c, Intent i) {
        String id = i.getStringExtra("id");
        if (id != null && !id.isEmpty()) {
            if (i.getBooleanExtra(LocationManager.KEY_PROXIMITY_ENTERING, false)) enter(c, id);
            return;
        }
        GeofencingEvent e = GeofencingEvent.fromIntent(i);
        if (e == null) return;
        if (e.hasError()) {
            // joylashuv o'chirilganda tizim chegaralarni unutadi; ilova ochilganda yoki telefon yonganda qayta qo'yiladi
            state(c, "error");
            return;
        }
        if (e.getGeofenceTransition() != Geofence.GEOFENCE_TRANSITION_ENTER || e.getTriggeringGeofences() == null) return;
        for (Geofence g : e.getTriggeringGeofences()) enter(c, g.getRequestId());
    }

    private static void enter(Context c, String id) {
        JSONArray a = list(c);
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o == null || !id.equals(o.optString("id"))) continue;
            SharedPreferences p = Care.prefs(c);
            long now = System.currentTimeMillis();
            if (now - p.getLong("in_" + id, 0) < QUIET) return;
            p.edit().putLong("in_" + id, now).apply();
            Care.arrived(c, o.optString("kind"));
            return;
        }
    }
}
