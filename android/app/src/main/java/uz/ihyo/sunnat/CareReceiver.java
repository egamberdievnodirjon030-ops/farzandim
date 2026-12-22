package uz.ihyo.sunnat;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import androidx.core.app.NotificationManagerCompat;

/** Eslatmalar budilnigi, bildirishnomadagi tugmalar va telefon qayta yoqilishi */
public class CareReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context c, Intent i) {
        String a = String.valueOf(i.getAction());
        String id = i.getStringExtra("id");
        if (id == null) id = "";
        switch (a) {
            case Care.ASK:
                // ilova ekranda ochiq bo'lsa, savol bosh sahifaning o'zida turibdi
                if (!IhyoNativePlugin.isForeground()) Care.ask(c);
                Care.scheduleAsk(c, Care.cfg(c));
                break;
            case Care.ANSWER:
                Care.answer(c, id);
                break;
            case Care.DONE:
                int k = id.indexOf(':');
                if (k > 0) {
                    NotificationManagerCompat.from(c).cancel(Integer.parseInt(id.substring(0, k)));
                    Care.log(c, "done", id.substring(k + 1));
                }
                break;
            case Care.TICK:
                Care.tick(c);
                break;
            case Care.SNOOZE:
                Care.snooze(c);
                break;
            case Care.KIN:
                Care.kin(c, false);
                Care.scheduleKin(c, Care.cfg(c));
                break;
            case Care.TALKED:
                Care.talked(c, id);
                break;
            case Places.ACTION:
                Places.onEvent(c, i);
                break;
            default:
                // telefon yondi, ilova yangilandi, soat yoki vaqt mintaqasi o'zgardi
                Care.sync(c);
        }
    }
}
