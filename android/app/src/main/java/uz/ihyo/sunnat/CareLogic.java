package uz.ihyo.sunnat;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TimeZone;

/** Eslatmalarning hisob-kitobi. Android'ga bog'liq emas — oddiy testlar bilan tekshiriladi. */
final class CareLogic {

    static final long MIN = 60_000L;
    static final long DAY = 24 * 60 * MIN;

    /** Foydalanish hodisalari (UsageEvents.Event bilan bir xil raqamlar) */
    static final int RESUMED = 1;
    static final int PAUSED = 2;
    static final int SCREEN_OFF = 16;
    static final int KEYGUARD = 17;
    static final int STOPPED = 23;
    static final int SHUTDOWN = 26;

    private CareLogic() {}

    static final class Ev {
        final long at;
        final int type;
        final String pkg;

        Ev(long at, int type, String pkg) {
            this.at = at;
            this.type = type;
            this.pkg = pkg;
        }
    }

    /** Uzluksiz o'tirish: orada `gap` dan qisqa tanaffus bo'lsa, davomi hisoblanadi */
    static final class Session {
        long start = 0;
        long end = 0;
        long active = 0;
        /** hozir ochiq turgan ilova (yo'q bo'lsa — null) */
        String now = null;
        /** har ilovaning jami vaqti (`since` dan beri) */
        final Map<String, Long> total = new HashMap<>();

        private void add(String pkg, long from, long to, long gap, long since) {
            if (to <= from) return;
            if (start == 0 || from - end > gap) {
                start = from;
                active = 0;
            }
            active += to - from;
            end = to;
            long f = Math.max(from, since);
            if (to > f) {
                Long was = total.get(pkg);
                total.put(pkg, (was == null ? 0 : was) + to - f);
            }
        }
    }

    static Session session(List<Ev> evs, Set<String> social, long now, long gap, long since) {
        Session s = new Session();
        String fg = null;
        long from = 0;
        for (Ev e : evs) {
            boolean off = e.type == SCREEN_OFF || e.type == KEYGUARD || e.type == SHUTDOWN;
            boolean leave = (e.type == PAUSED || e.type == STOPPED) && e.pkg != null && e.pkg.equals(fg);
            if (e.type == RESUMED || off || leave) {
                if (fg != null && social.contains(fg)) s.add(fg, from, e.at, gap, since);
                fg = e.type == RESUMED ? e.pkg : null;
                from = e.at;
            }
        }
        if (fg != null && social.contains(fg)) {
            s.add(fg, from, now, gap, since);
            s.now = fg;
        } else if (s.start != 0 && now - s.end > gap) {
            s.start = 0;
            s.active = 0;
        }
        return s;
    }

    static long midnight(long at, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz);
        c.setTimeInMillis(at);
        c.set(Calendar.HOUR_OF_DAY, 0);
        c.set(Calendar.MINUTE, 0);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        return c.getTimeInMillis();
    }

    static int minuteOf(long at, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz);
        c.setTimeInMillis(at);
        return c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE);
    }

    /** Mahalliy kunda berilgan daqiqa (kun `plus` kunga surilgan) */
    static long atMinute(long base, int plus, int minute, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz);
        c.setTimeInMillis(midnight(base, tz));
        c.add(Calendar.DAY_OF_MONTH, plus);
        c.add(Calendar.MINUTE, minute);
        return c.getTimeInMillis();
    }

    /** Uyg'oq vaqtning uzunligi, daqiqa (uxlash yarim tundan keyin bo'lishi ham mumkin) */
    static int span(int wake, int sleep) {
        int s = ((sleep - wake) % 1440 + 1440) % 1440;
        return s == 0 ? 1440 : s;
    }

    /** Uyqu vaqtimi */
    static boolean late(int minute, int wake, int sleep) {
        return ((minute - wake) % 1440 + 1440) % 1440 >= span(wake, sleep);
    }

    /**
     * Navbatdagi savol vaqti: uyg'onishdan boshlab har `every` daqiqada, uxlashga 20 daqiqa qolguncha.
     * Azon atrofiga (10 daqiqa oldin — 20 daqiqa keyin) to'g'ri kelsa, namozdan keyinga suriladi.
     */
    static long nextAsk(long now, int wake, int sleep, int every, TimeZone tz, long[] adhan) {
        int span = span(wake, sleep);
        for (int d = -1; d <= 2; d++) {
            for (int k = every; k <= span - 20; k += every) {
                long t = atMinute(now, d, wake + k, tz);
                for (long a : adhan) if (t >= a - 10 * MIN && t < a + 20 * MIN) t = a + 20 * MIN;
                if (t > now + 30_000) return t;
            }
        }
        return 0;
    }

    /** Navbatdagi `minute` vaqti */
    static long nextDaily(long now, int minute, TimeZone tz) {
        long t = atMinute(now, 0, minute, tz);
        return t > now + 30_000 ? t : atMinute(now, 1, minute, tz);
    }

    static int daysBetween(long from, long to, TimeZone tz) {
        return (int) Math.round((midnight(to, tz) - midnight(from, tz)) / (double) DAY);
    }

    /**
     * Kimni eslatish kerak: muddati eng ko'p o'tgan yaqin (hali gaplashilmagan bo'lsa — navbati keldi deb olinadi).
     * Hech kimning vaqti kelmagan bo'lsa -1.
     */
    static int dueKin(long now, long[] last, int[] days, TimeZone tz) {
        int best = -1;
        double top = 0;
        for (int i = 0; i < last.length; i++) {
            double k = last[i] <= 0 ? 1 : daysBetween(last[i], now, tz) / (double) Math.max(1, days[i]);
            if (k >= 1 && k > top) {
                top = k;
                best = i;
            }
        }
        return best;
    }

    static String ago(int days) {
        if (days <= 0) return "bugun";
        if (days == 1) return "kecha";
        if (days < 14) return days + " kun oldin";
        if (days < 60) return days / 7 + " hafta oldin";
        if (days < 365) return days / 30 + " oy oldin";
        return "bir yildan ko\u02BBproq oldin";
    }

    static String length(long ms) {
        long m = Math.max(1, Math.round(ms / (double) MIN));
        if (m < 60) return m + " daqiqa";
        return m / 60 + " soat" + (m % 60 == 0 ? "" : " " + m % 60 + " daqiqa");
    }

    /** Keyingi tekshiruvgacha kutish: ortiqcha uyg'onmasdan, chegaraga yetgan paytni ham o'tkazib yubormaslik */
    static long nextCheck(boolean open, long active, long threshold) {
        long cap = 10 * MIN;
        if (!open) return Math.min(cap, Math.max(MIN, threshold));
        return Math.max(MIN, Math.min(cap, threshold - active + 3_000));
    }

    static List<Ev> list(Object... x) {
        List<Ev> r = new ArrayList<>();
        for (int i = 0; i < x.length; i += 3) r.add(new Ev(((Number) x[i]).longValue(), (Integer) x[i + 1], (String) x[i + 2]));
        return r;
    }
}
