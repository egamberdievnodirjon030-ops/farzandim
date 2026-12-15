package uz.ihyo.sunnat;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Namoz vaqti kirdi (budilnik) yoki telefon qayta yoqildi / vaqt o'zgardi — jadvalni tiklash */
public class AdhanReceiver extends BroadcastReceiver {

    /** Kechikkan budilnik (masalan, telefon o'chiq edi) shuncha vaqtdan keyin yangramaydi */
    private static final long LATE_LIMIT = 10 * 60 * 1000L;

    @Override
    public void onReceive(Context c, Intent i) {
        if (AdhanScheduler.ACTION_FIRE.equals(i.getAction())) {
            long at = i.getLongExtra("at", 0);
            String prayer = i.getStringExtra("prayer");
            long late = System.currentTimeMillis() - at;
            if (prayer != null && !prayer.isEmpty() && late > -60000 && late < LATE_LIMIT) {
                // Ilova ekranda ochiq bo'lsa — azon ilovaning o'zida, kalimalari bilan yangraydi
                if (!IhyoNativePlugin.deliverIfForeground(prayer)) {
                    AdhanService.start(c, prayer, i.getStringExtra("title"), i.getStringExtra("body"));
                }
            }
        }
        AdhanScheduler.scheduleNext(c);
    }
}
