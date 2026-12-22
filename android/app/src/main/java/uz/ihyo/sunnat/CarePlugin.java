package uz.ihyo.sunnat;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.ContactsContract;
import android.provider.Settings;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.util.Arrays;
import java.util.HashSet;
import org.json.JSONException;

/** Eslatmalar sozlamasi: veb qism (JS) bilan ko'prik */
@CapacitorPlugin(
    name = "IhyoCare",
    permissions = {
        @Permission(alias = "location", strings = { Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION }),
        @Permission(alias = "background", strings = { Manifest.permission.ACCESS_BACKGROUND_LOCATION }),
    }
)
public class CarePlugin extends Plugin {

    private static CarePlugin instance;

    @Override
    public void load() {
        instance = this;
        Care.channels(getContext());
    }

    @Override
    protected void handleOnDestroy() {
        if (instance == this) instance = null;
    }

    @Override
    protected void handleOnResume() {
        super.handleOnResume();
        Care.resume(getContext());
    }

    /** Bildirishnomadagi tugma bosildi — ilova ochiq bo'lsa darhol yangilansin */
    static void changed() {
        CarePlugin p = instance;
        if (p != null) p.notifyListeners("log", new JSObject());
    }

    private static String route(Intent i) {
        if (i == null || !Care.ACTION_OPEN.equals(i.getAction())) return null;
        String r = i.getStringExtra(Care.EXTRA_ROUTE);
        i.removeExtra(Care.EXTRA_ROUTE);
        return r == null || r.isEmpty() ? null : r;
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        String r = route(intent);
        if (r != null) notifyListeners("route", new JSObject().put("route", r), true);
    }

    /** Ilova yopiq paytda to'plangan yozuvlar va qaysi sahifa so'ralgani */
    @PluginMethod
    public void take(PluginCall call) {
        JSObject r = new JSObject();
        String p = route(getActivity().getIntent());
        if (p != null) r.put("route", p);
        try {
            r.put("log", new JSArray(Care.takeLog(getContext())));
        } catch (JSONException e) {
            r.put("log", new JSArray());
        }
        call.resolve(r);
    }

    @PluginMethod
    public void setCare(PluginCall call) {
        Care.prefs(getContext()).edit().putString("cfg", call.getString("cfg", "{}")).apply();
        Care.sync(getContext());
        call.resolve();
    }

    @PluginMethod
    public void savePlaces(PluginCall call) {
        JSArray a = call.getArray("places");
        Care.prefs(getContext()).edit().putString("places", a == null ? "[]" : a.toString()).apply();
        Places.sync(getContext());
        call.resolve();
    }

    @PluginMethod
    public void status(PluginCall call) {
        call.resolve(status());
    }

    private JSObject status() {
        JSObject r = new JSObject();
        r.put("usage", Care.canUsage(getContext()));
        r.put("location", Places.access(getContext()));
        r.put("gps", Places.gpsOn(getContext()));
        r.put("places", Places.list(getContext()));
        r.put("placesState", Care.prefs(getContext()).getString("places_state", "off"));
        r.put("nextAsk", Care.prefs(getContext()).getLong("nextAsk", 0));
        r.put("nextKin", Care.prefs(getContext()).getLong("nextKin", 0));
        return r;
    }

    /** O'rnatilgan ijtimoiy tarmoq ilovalari va bugun ularda o'tgan vaqt */
    @PluginMethod
    public void apps(PluginCall call) {
        JSArray list = new JSArray();
        CareLogic.Session s = Care.canUsage(getContext()) ? Care.usage(getContext(), new HashSet<>(Arrays.asList(Care.SOCIAL)), System.currentTimeMillis()) : null;
        PackageManager pm = getContext().getPackageManager();
        for (String pkg : Care.SOCIAL) {
            if (pm.getLaunchIntentForPackage(pkg) == null) continue;
            Long t = s == null ? null : s.total.get(pkg);
            list.put(new JSObject().put("pkg", pkg).put("name", Care.label(getContext(), pkg)).put("today", t == null ? 0 : t));
        }
        call.resolve(new JSObject().put("apps", list));
    }

    @PluginMethod
    public void requestLocation(PluginCall call) {
        String has = Places.access(getContext());
        if ("always".equals(has)) call.resolve(status());
        else if ("use".equals(has)) requestPermissionForAlias("background", call, "locationCallback");
        else requestPermissionForAlias("location", call, "locationCallback");
    }

    @PermissionCallback
    private void locationCallback(PluginCall call) {
        Places.sync(getContext());
        call.resolve(status());
    }

    @PluginMethod
    public void openSettings(PluginCall call) {
        String what = call.getString("what", "");
        Uri self = Uri.parse("package:" + getContext().getPackageName());
        Intent[] tries;
        if ("usage".equals(what)) tries = new Intent[] { new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, self), new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS) };
        else if ("gps".equals(what)) tries = new Intent[] { new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS) };
        else tries = new Intent[] { new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, self) };
        for (Intent i : tries) {
            try {
                getActivity().startActivity(i);
                call.resolve();
                return;
            } catch (ActivityNotFoundException | SecurityException ignored) {}
        }
        call.reject("settings");
    }

    /** Kontaktlar ro'yxatiga ruxsat so'ralmaydi: tizim oynasidan faqat tanlangan bitta odam olinadi */
    @PluginMethod
    public void pickContact(PluginCall call) {
        try {
            startActivityForResult(call, new Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI), "contactResult");
        } catch (ActivityNotFoundException e) {
            call.reject("contacts");
        }
    }

    @ActivityCallback
    private void contactResult(PluginCall call, ActivityResult result) {
        if (call == null) return;
        JSObject r = new JSObject();
        Uri u = result.getResultCode() == Activity.RESULT_OK && result.getData() != null ? result.getData().getData() : null;
        if (u != null) {
            String[] cols = { ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER };
            try (Cursor q = getContext().getContentResolver().query(u, cols, null, null, null)) {
                if (q != null && q.moveToFirst()) r.put("name", q.getString(0)).put("tel", q.getString(1));
            } catch (SecurityException ignored) {}
        }
        call.resolve(r);
    }

    @PluginMethod
    public void dial(PluginCall call) {
        try {
            getActivity().startActivity(new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", call.getString("tel", ""), null)));
            call.resolve();
        } catch (ActivityNotFoundException e) {
            call.reject("dial");
        }
    }

    /** «Namuna»: bildirishnoma qanday ko'rinishini hozir ko'rsatish */
    @PluginMethod
    public void sample(PluginCall call) {
        String kind = call.getString("kind", "");
        if ("ask".equals(kind)) Care.ask(getContext());
        else if ("kin".equals(kind)) Care.kin(getContext(), true);
        else if (kind != null && kind.startsWith("place:")) Care.arrived(getContext(), kind.substring(6));
        call.resolve();
    }
}
