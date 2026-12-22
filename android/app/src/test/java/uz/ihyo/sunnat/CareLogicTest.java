package uz.ihyo.sunnat;

import static org.junit.Assert.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TimeZone;
import org.junit.Test;

public class CareLogicTest {

    private static final TimeZone TZ = TimeZone.getTimeZone("Asia/Tashkent");
    private static final long M = CareLogic.MIN;
    /** 2026-12-22 00:00 Toshkent */
    private static final long D0 = 1797879600000L;
    private static final Set<String> SOC = new HashSet<>(Arrays.asList("insta", "tiktok"));
    private static final long[] NONE = {};

    private static long at(int h, int m) {
        return D0 + (h * 60L + m) * M;
    }

    private static CareLogic.Session s(long now, Object... ev) {
        return CareLogic.session(CareLogic.list(ev), SOC, now, 3 * M, D0);
    }

    @Test
    public void midnightIsLocal() {
        assertEquals(D0, CareLogic.midnight(at(13, 7), TZ));
        assertEquals(13 * 60 + 7, CareLogic.minuteOf(at(13, 7), TZ));
    }

    @Test
    public void oneAppOpen() {
        CareLogic.Session x = s(at(10, 32), at(10, 0), 1, "insta");
        assertEquals(32 * M, x.active);
        assertEquals("insta", x.now);
        assertEquals(at(10, 0), x.start);
    }

    @Test
    public void switchingBetweenSocialAppsContinues() {
        CareLogic.Session x = s(at(10, 40), at(10, 0), 1, "insta", at(10, 20), 2, "insta", at(10, 20), 1, "home", at(10, 21), 1, "tiktok");
        assertEquals(39 * M, x.active);
        assertEquals("tiktok", x.now);
        assertEquals(at(10, 0), x.start);
        assertEquals(20 * M, (long) x.total.get("insta"));
        assertEquals(19 * M, (long) x.total.get("tiktok"));
    }

    @Test
    public void longBreakStartsNewSession() {
        CareLogic.Session x = s(at(10, 40), at(10, 0), 1, "insta", at(10, 20), 1, "work", at(10, 30), 1, "insta");
        assertEquals(10 * M, x.active);
        assertEquals(at(10, 30), x.start);
        assertEquals(30 * M, (long) x.total.get("insta"));
    }

    @Test
    public void screenOffStopsCounting() {
        CareLogic.Session x = s(at(11, 0), at(10, 0), 1, "insta", at(10, 5), 16, null);
        assertNull(x.now);
        assertEquals(0, x.active);
        assertEquals(5 * M, (long) x.total.get("insta"));
        // ekran yonib, ilova o'zi davom etsa — yangi RESUMED keladi
        x = s(at(10, 10), at(10, 0), 1, "insta", at(10, 5), 16, null, at(10, 6), 1, "insta");
        assertEquals(9 * M, x.active);
    }

    @Test
    public void activitiesInsideOneApp() {
        // yangi oyna RESUMED, keyin eskisi STOPPED: ilova ochiqligicha qoladi, lekin eski PAUSED yopib qo'ymasin
        CareLogic.Session x = s(at(10, 30), at(10, 0), 1, "insta", at(10, 10), 2, "insta", at(10, 10), 1, "insta");
        assertEquals(30 * M, x.active);
        assertEquals("insta", x.now);
    }

    @Test
    public void otherAppsDoNotCount() {
        CareLogic.Session x = s(at(12, 0), at(10, 0), 1, "work");
        assertNull(x.now);
        assertEquals(0, x.active);
        assertTrue(x.total.isEmpty());
        assertEquals(0, CareLogic.session(Collections.<CareLogic.Ev>emptyList(), SOC, at(1, 0), 3 * M, D0).active);
    }

    @Test
    public void todayTotalStartsAtMidnight() {
        CareLogic.Session x = s(at(0, 20), at(0, 0) - 30 * M, 1, "insta");
        assertEquals(50 * M, x.active);
        assertEquals(20 * M, (long) x.total.get("insta"));
    }

    @Test
    public void askEveryTwoHoursWhileAwake() {
        int wake = 5 * 60;
        int sleep = 22 * 60 + 30;
        assertEquals(at(7, 0), CareLogic.nextAsk(at(2, 0), wake, sleep, 120, TZ, NONE));
        assertEquals(at(9, 0), CareLogic.nextAsk(at(7, 0), wake, sleep, 120, TZ, NONE));
        assertEquals(at(21, 0), CareLogic.nextAsk(at(19, 30), wake, sleep, 120, TZ, NONE));
        assertEquals(at(24 + 7, 0), CareLogic.nextAsk(at(21, 0), wake, sleep, 120, TZ, NONE));
        assertEquals(at(22, 0), CareLogic.nextAsk(at(21, 0), wake, sleep, 60, TZ, NONE));
    }

    @Test
    public void askWhenSleepIsAfterMidnight() {
        assertEquals(at(24, 0), CareLogic.nextAsk(at(23, 0), 8 * 60, 60, 60, TZ, NONE));
        assertEquals(at(0, 0), CareLogic.nextAsk(D0 - 10 * M, 8 * 60, 60, 60, TZ, NONE));
        assertEquals(at(9, 0), CareLogic.nextAsk(at(0, 30), 8 * 60, 60, 60, TZ, NONE));
    }

    @Test
    public void askAvoidsAdhan() {
        long[] adhan = { at(13, 5) };
        assertEquals(at(13, 25), CareLogic.nextAsk(at(12, 0), 5 * 60, 22 * 60, 60, TZ, adhan));
        // surilgan savol berilgach, o'sha zahoti takrorlanmaydi
        assertEquals(at(14, 0), CareLogic.nextAsk(at(13, 25), 5 * 60, 22 * 60, 60, TZ, adhan));
    }

    @Test
    public void lateHours() {
        assertTrue(CareLogic.late(23 * 60, 5 * 60, 22 * 60));
        assertTrue(CareLogic.late(3 * 60, 5 * 60, 22 * 60));
        assertFalse(CareLogic.late(12 * 60, 5 * 60, 22 * 60));
        assertFalse(CareLogic.late(30, 8 * 60, 60));
    }

    @Test
    public void kinMostOverdueFirst() {
        long now = at(18, 0);
        long day = CareLogic.DAY;
        assertEquals(-1, CareLogic.dueKin(now, new long[] {}, new int[] {}, TZ));
        assertEquals(-1, CareLogic.dueKin(now, new long[] { now - 3 * day }, new int[] { 7 }, TZ));
        assertEquals(1, CareLogic.dueKin(now, new long[] { now - 8 * day, now - 70 * day }, new int[] { 7, 30 }, TZ));
        assertEquals(0, CareLogic.dueKin(now, new long[] { 0, now - day }, new int[] { 30, 7 }, TZ));
        // kecha kechqurun gaplashilgan, har kuni: bugun ertaroq ham navbati keladi
        assertEquals(0, CareLogic.dueKin(at(18, 0), new long[] { at(21, 0) - day }, new int[] { 1 }, TZ));
    }

    @Test
    public void checksAreNeitherLateNorFrequent() {
        assertEquals(10 * M, CareLogic.nextCheck(false, 0, 30 * M));
        assertEquals(10 * M, CareLogic.nextCheck(true, 5 * M, 30 * M));
        assertEquals(4 * M + 3000, CareLogic.nextCheck(true, 26 * M, 30 * M));
        assertEquals(M, CareLogic.nextCheck(true, 30 * M, 30 * M));
    }

    @Test
    public void words() {
        assertEquals("35 daqiqa", CareLogic.length(35 * M));
        assertEquals("1 soat 20 daqiqa", CareLogic.length(80 * M));
        assertEquals("2 soat", CareLogic.length(120 * M));
        assertEquals("kecha", CareLogic.ago(1));
        assertEquals("3 hafta oldin", CareLogic.ago(22));
        assertEquals("2 oy oldin", CareLogic.ago(65));
    }
}
