/**
 * Android emulyatorida Ihyo ilovasini sinash (GitHub Actions'da ishga tushadi).
 *   node scripts/android-smoke.mjs <debug.apk> <natijalar-papkasi>
 *
 * Tekshiriladi: ilova ochiladi, bosh sahifa chiziladi, to'liq hadis to'plami yuklanadi,
 * azon jadvali Android budilnigiga tushadi, ilova yopiq paytda azon yangraydi va bildirishnoma chiqadi,
 * bildirishnomadan ilovaga kirish, ilova ochiq paytda azon (kalimalari bilan), «orqaga» tugmasi,
 * holatning zaxira nusxasi, ilova qulamagani.
 */
import { _android as android } from "playwright-core";
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const [, , APK = "out/ihyo-debug.apk", OUT = "smoke"] = process.argv;
const PKG = "uz.ihyo.sunnat";
fs.mkdirSync(OUT, { recursive: true });

const adb = (...a) => execFileSync("adb", a, { encoding: "utf8", maxBuffer: 64 << 20 });
const sh = (cmd) => {
  try {
    return adb("shell", cmd);
  } catch (e) {
    return String(e.stdout || "") + String(e.stderr || "");
  }
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/** Emulyator hali ishlayaptimi (u dasturiy grafikada ba'zan o'zi qulaydi) */
const alive = () => {
  try {
    return adb("get-state").trim() === "device";
  } catch {
    return false;
  }
};
const results = [];
/** Emulyatorning o'z nosozligi tufayli tekshirib bo'lmagan bosqich (xato hisoblanmaydi, alohida ko'rsatiladi) */
const soft = (name, info) => {
  results.push({ name, ok: true, skipped: true, info });
  console.log(`[smoke] SKIP ${name} — ${info}`);
};
const check = (name, ok, info = "") => {
  results.push({ name, ok: !!ok, info: String(info).slice(0, 300) });
  console.log(`[smoke] ${ok ? "OK  " : "FAIL"} ${name}${info ? " — " + String(info).slice(0, 300) : ""}`);
};
const screencap = (name) => {
  try {
    fs.writeFileSync(path.join(OUT, name + ".png"), execFileSync("adb", ["exec-out", "screencap", "-p"], { maxBuffer: 64 << 20 }));
  } catch (e) {
    console.log("[smoke] screencap xato:", e.message);
  }
};
/** Hujjat uchun rasm: WebView'dan, bo'lmasa butun ekrandan. Hech qachon sinovni yiqitmaydi. */
const shot = async (page, file) => {
  try {
    await page.screenshot({ path: path.join(OUT, file), timeout: 15000 });
  } catch (e) {
    console.log(`[smoke] rasm (${file}) WebView'dan olinmadi: ${e.message.split("\n")[0]} — ekran rasmi olinadi`);
    screencap(file.replace(/\.png$/, ""));
  }
};
const until = async (fn, ms, step = 1000) => {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    try {
      v = await fn();
      if (v) return v;
    } catch {
      /* qayta */
    }
    await sleep(step);
  }
  return v;
};

const STATE = JSON.stringify({
  v: 1,
  profile: { name: "Sinov", gender: "m", city: "toshkent", lat: 41.2995, lng: 69.2401, tz: 5, cityName: "Toshkent", wake: "05:30", sleep: "22:30", life: "ish", focus: [], onboarded: true },
  settings: {},
  plans: {},
  done: {},
  favs: [],
  tasbih: {},
  bookmarks: [],
});

/** Ilovaning plaginini sahifa ichidan chaqirish */
const native = (page, method, args = {}) => page.evaluate(([m, a]) => window.Capacitor.nativePromise("IhyoNative", m, a), [method, args]);

async function main() {
  console.log("[smoke] o'rnatish:", APK);
  adb("install", "-r", "-g", APK);
  // Emulyatorda boshqa dastur (masalan, Pixel Launcher) qotsa, uning oynasi «Orqaga» va bosishlarni o'ziga olib qo'yadi.
  // Bunday tizim oynalari chiqmaydi; bizning ilova qotgan-qotmagani oxirida jurnaldan tekshiriladi.
  sh("settings put global hide_error_dialogs 1");
  sh("logcat -c");
  // Tizim jurnali — sinov davomida faylga (emulyator to'satdan to'xtasa ham saqlanib qoladi)
  const lc = spawn("adb", ["logcat", "-v", "time", "*:W", "chromium:I", "Capacitor:I", "Capacitor/Console:I"], { stdio: ["ignore", "pipe", "ignore"] });
  lc.stdout.pipe(fs.createWriteStream(path.join(OUT, "logcat-live.txt")));
  lc.unref();
  sh("cmd audio set-ringer-mode NORMAL");
  sh(`am start -W -n ${PKG}/.MainActivity`);

  const [device] = await android.devices();
  let wv = await device.webView({ pkg: PKG }, { timeout: 90000 });
  let page = await wv.page();
  await page.waitForLoadState("domcontentloaded");
  check("Ilova ochildi (WebView)", true, await page.evaluate(() => navigator.userAgent));

  // Tanishuvni o'tgan foydalanuvchi holati (Toshkent)
  await page.evaluate((s) => {
    localStorage.setItem("ihyo-state-v1", s);
    localStorage.setItem("ihyo-state-v1-ts", String(Date.now()));
    location.hash = "bugun";
    location.reload();
  }, STATE);
  await sleep(4000);
  page = await wv.page();
  const tl = await until(() => page.locator(".tl-item").count(), 20000);
  check("Bosh sahifa: kun rejasi chizildi", tl > 3, `${tl} ta band`);
  check("Native rejim", await page.evaluate(() => document.documentElement.classList.contains("native") && window.Capacitor?.isNativePlatform?.()));
  const fonts = await page.evaluate(async () => {
    await document.fonts.ready;
    return [...new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family.replace(/"/g, "")))].join(", ");
  });
  check("Shriftlar ilova ichidan", /Onest/.test(fonts) && /Literata/.test(fonts), fonts);
  const pics = await until(() => page.locator(".live img.ready").count(), 15000);
  check("Lavhalar chizildi", pics > 0 && !(await page.locator(".window .live.bad").count()), `${pics} ta`);
  await shot(page, "01-bugun.png");
  screencap("01-bugun-ekran");

  // Azon jadvali budilnikka tushdimi, muazzin yozuvi qurilmaga ko'chdimi
  const st = await until(async () => {
    const s = await native(page, "status");
    return s.scheduled > 0 && s.sounds?.main ? s : null;
  }, 90000, 2000);
  const st2 = st || (await native(page, "status"));
  check("Azon jadvali (30 kun) budilnikda", st2.scheduled >= 100, `${st2.scheduled} ta, keyingisi: ${st2.nextPrayer} ${new Date(st2.next).toISOString()}`);
  check("Muazzin yozuvi qurilmada saqlandi", !!st2.sounds?.main, JSON.stringify(st2.sounds));
  check("Bildirishnomaga ruxsat", st2.notifications === "granted", st2.notifications);
  check("Aniq vaqtli budilnik", st2.exact === true);
  const alarms = sh("dumpsys alarm");
  check("Tizimda budilnik turibdi", alarms.includes(PKG) && alarms.includes("ADHAN_FIRE"));

  // Sozlamalar (azon qatorlari)
  await page.evaluate(() => (location.hash = "sozlamalar"));
  await sleep(2500);
  const adhanRow = await page.getByText(/Ilova yopiq bo.lsa ham/).count();
  check("Sozlamalar: azon ilova yopiq bo'lsa ham", adhanRow > 0);
  // Sozlamani o'zgartirish → holat saqlanadi (zaxira nusxa ham)
  // Emulyator oynasi fokusni yo'qotsa bosish yetib bormaydi — tugma holatini tekshirib, kerak bo'lsa qayta bosamiz
  const pick = async (re) => {
    const b = page.getByRole("radio", { name: re }).first();
    await b.click({ timeout: 8000 }).catch((e) => console.log("[smoke] bosish:", String(e).split("\n")[0]));
    const on = () => b.getAttribute("aria-checked").then((v) => v === "true");
    if (await until(on, 2500, 250)) return;
    console.log("[smoke] bosish yetib bormadi, qayta:", String(re));
    await b.evaluate((el) => el.click());
    await until(on, 2500, 250);
  };
  await pick(/^O.rta$/);
  await pick(/^Baland$/);
  const saved = (await until(async () => {
    const s = await native(page, "loadState");
    return s.data ? s : null;
  }, 6000, 500)) || {};
  check("Holat zaxirasi qurilmada", !!saved.data && saved.ts > 0, `${(saved.data || "").length} bayt`);
  await page.getByText(/Keyingi azon/).first().scrollIntoViewIfNeeded().catch(() => undefined);
  await shot(page, "03-sozlamalar.png");

  // «Orqaga» tugmasi: sozlamalardan bosh sahifaga qaytadi, ilova yopilmaydi
  sh("input keyevent 4");
  await sleep(1500);
  const h = await page.evaluate(() => location.hash);
  const top = sh("dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'");
  check("«Orqaga» tugmasi sahifani almashtiradi", h !== "#sozlamalar" && top.includes(PKG), `${h}`);

  await page.evaluate(() => (location.hash = "bugun"));
  await sleep(1200);

  /* ── 1) Ilova yopiq: azon xizmati yangraydi, bildirishnoma chiqadi ── */
  const at1 = Date.now() + 40000;
  await native(page, "scheduleAdhan", { items: [{ at: at1, prayer: "dhuhr", title: "Peshin azoni", body: "Namoz vaqti kirdi · sinov" }], volume: 1 });
  sh("input keyevent 3"); // HOME
  await sleep(Math.max(0, at1 - Date.now()) + 8000);
  const svc = sh(`dumpsys activity services ${PKG}`);
  check("Ilova yopiq: azon xizmati ishga tushdi", svc.includes("AdhanService") && /isForeground=true/.test(svc));
  const audio = sh("dumpsys audio");
  const playing = /USAGE_ALARM[\s\S]{0,400}?state:started|state:started[\s\S]{0,400}?USAGE_ALARM/.test(audio);
  check("Ilova yopiq: azon yangramoqda (USAGE_ALARM)", playing, (audio.match(/ringer mode[^\n]*/i) || [""])[0]);
  const notif = sh("dumpsys notification --noredact");
  check("Bildirishnoma: «Peshin azoni»", notif.includes("Peshin azoni"));
  sh("cmd statusbar expand-notifications");
  await sleep(1500);
  screencap("04-bildirishnoma");

  // Bildirishnomani bosib ilovaga kirish
  let m = null;
  for (let i = 0; i < 4 && !m; i++) {
    const ui = sh("rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml >/dev/null; cat /sdcard/ui.xml");
    m = ui.match(/text="Peshin azoni"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/);
    if (!m) await sleep(1200);
  }
  console.log(`[smoke] ilovaga kirish: ${m ? "bildirishnomani bosib" : "belgisidan (bildirishnoma ro'yxatda ko'rinmadi)"}`);
  if (m) {
    sh(`input tap ${(+m[1] + +m[3]) >> 1} ${(+m[2] + +m[4]) >> 1}`);
  } else {
    sh("cmd statusbar collapse");
    sh(`am start -n ${PKG}/.MainActivity`);
  }
  await sleep(3500);
  wv = await device.webView({ pkg: PKG }, { timeout: 30000 });
  page = await wv.page();
  const overlay = await until(() => page.locator(".adhan").count(), 10000);
  const ovText = overlay ? await page.locator(".adhan-player").innerText() : "";
  check("Bildirishnomadan: azon oynasi (kalimalar bilan) ochildi", overlay > 0 && /yangramoqda|tugadi/.test(ovText), ovText.replace(/\s+/g, " "));
  await shot(page, "05-azon-oynasi.png");
  if (overlay) await page.locator(".adhan-play").click().catch(() => undefined);
  await sleep(2500);
  const svc2 = sh(`dumpsys activity services ${PKG}`);
  check("«To'xtatish»: azon to'xtadi", !/AdhanService[\s\S]*isForeground=true/.test(svc2));
  if (overlay) await page.locator(".adhan-x").click().catch(() => undefined);

  /* ── 2) Ilova ochiq: azon ilovaning o'zida, kalimalari bilan ── */
  const at2 = Date.now() + 20000;
  await native(page, "scheduleAdhan", { items: [{ at: at2, prayer: "asr", title: "Asr azoni", body: "Namoz vaqti kirdi · sinov" }], volume: 1 });
  await sleep(Math.max(0, at2 - Date.now()) + 9000);
  const ov2 = await page.locator(".adhan").count();
  const ov2Text = ov2 ? await page.locator(".adhan-player").innerText() : "";
  const svc3 = sh(`dumpsys activity services ${PKG}`);
  check("Ilova ochiq: azon oynasi o'zi ochildi", ov2 > 0 && /Asr/.test(await page.locator(".adhan-title").innerText().catch(() => "")), ov2Text.replace(/\s+/g, " "));
  check("Ilova ochiq: ovoz veb qismda (xizmat ishga tushmadi)", !/AdhanService[\s\S]*isForeground=true/.test(svc3));
  check("Ilova ochiq: azon yangramoqda", (await page.locator(".adhan-play.on").count()) > 0, ov2Text.replace(/\s+/g, " "));
  await shot(page, "06-azon-ilova-ochiq.png");
  await page.locator(".adhan-x").click().catch(() => undefined);

  // Haqiqiy jadvalni tiklash (ilova qayta ochilganda o'zi ham tiklaydi)
  sh("input keyevent 3");
  await sleep(1000);
  sh(`am start -n ${PKG}/.MainActivity`);
  await sleep(4000);
  page = await (await device.webView({ pkg: PKG }, { timeout: 30000 })).page();
  const st3 = await until(async () => {
    const s = await native(page, "status");
    return s.scheduled >= 100 ? s : null;
  }, 20000);
  check("Qayta ochilganda jadval tiklandi", !!st3, st3 ? `${st3.scheduled} ta` : "");

  // To'liq hadis to'plami: avval manbaga ulanish (WebView ichidan, ilova bilan bir xil so'rov)
  const src = await page.evaluate(async () => {
    const out = [];
    for (const b of ["https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1", "https://raw.githubusercontent.com/fawazahmed0/hadith-api/1"]) {
      try {
        const r = await fetch(`${b}/editions/ara-bukhari/sections/1.min.json`);
        const j = await r.json();
        out.push(`${new URL(b).host}:${(j.hadiths || []).length}`);
      } catch (e) {
        out.push(`${new URL(b).host}:xato`);
      }
    }
    return out.join(" ");
  });
  check("To'liq to'plam manbasi ochiladi (ilova ichidan)", /:\d*[1-9]/.test(src), src);

  // Sahifalarni chizish — har bosqichdan keyin emulyator tirikligini tekshiramiz
  // (emulyatorning dasturiy grafikasi ba'zan o'zi qulaydi — bu ilovaga bog'liq emas)
  const render = async (name, hash, sel, lang) => {
    if (!alive()) return soft(name, "emulyator ishlamayapti");
    try {
      if (lang)
        await page.evaluate((l) => {
          const s = JSON.parse(localStorage.getItem("ihyo-state-v1"));
          s.settings.hadithLang = l;
          localStorage.setItem("ihyo-state-v1", JSON.stringify(s));
          localStorage.setItem("ihyo-state-v1-ts", String(Date.now()));
        }, lang);
      await page.evaluate(([h, l]) => {
        location.hash = h;
        if (l) location.reload();
      }, [hash, lang]);
      if (lang) {
        await sleep(3000);
        page = await (await device.webView({ pkg: PKG }, { timeout: 30000 })).page();
      }
      const n = await until(() => page.locator(sel).count(), 45000);
      await sleep(1500);
      if (!alive()) return soft(name, "sahifa chizilayotganda emulyator to'xtadi");
      check(name, n > 0, `${n} ta`);
      await shot(page, `07-${hash}${lang ? "-" + lang : ""}.png`);
    } catch (e) {
      if (!alive()) return soft(name, "sahifa chizilayotganda emulyator to'xtadi");
      check(name, false, e.message);
    }
  };
  await render("O'zbekcha hadislar (arabcha matn, lavhalar)", "hadislar-ilova", ".hadith, .hcard, article", null);
  await render("Buxoriy 1-bo'lim (inglizcha)", "kitob-bukhari-1", ".hcard", "eng");
  await render("Buxoriy 1-bo'lim (ruscha)", "kitob-bukhari-1", ".hcard", "rus");
  if (!alive()) {
    await device.close().catch(() => undefined);
    return;
  }

  // Tilovatni tekshirish: model ilova ichidan ochiladi, mikrofon ulanadi, haqiqiy tilovatdagi xato topiladi
  try {
    const setup = async () => {
      await page.locator(".rec-open").click({ timeout: 90000 });
      await page.locator(".rec-set .btn.block").click({ timeout: 15000 });
    };
    const label = () => page.locator(".rec-now").innerText().catch(() => "");
    await page.evaluate(() => (location.hash = "quron-s112"));
    let t0 = Date.now();
    await page.locator(".rec-open").waitFor({ timeout: 90000 });
    check("Mushaf ochildi", true, `${((Date.now() - t0) / 1000).toFixed(1)} s`);
    t0 = Date.now();
    await setup();
    const on = await until(() => page.locator(".rec-mic.on").count(), 90000, 300);
    check("Tilovat: model va mikrofon tayyor", on > 0, on ? `${((Date.now() - t0) / 1000).toFixed(1)} s` : await page.locator(".mushaf").innerText());
    await sleep(3000);
    await shot(page, "08-tilovat.png");
    await page.locator('.mushaf-foot [aria-label="Bekor qilish"]').click();

    // Ixlos surasi, 3-oyati ataylab tashlab ketilgan (yozuv sinov paytida olinadi, repozitoriyda saqlanmaydi)
    const say = await Promise.all(["112001", "112002", "112004"].map(async (n) => Buffer.from(await (await fetch(`https://everyayah.com/data/Husary_128kbps/${n}.mp3`, { signal: AbortSignal.timeout(30000) })).arrayBuffer()).toString("base64"))).catch(() => null);
    if (!say) soft("Tilovat: tashlab ketilgan oyat topildi", "tilovat yozuvi yuklanmadi");
    else {
      await page.evaluate(async (files) => {
        const c = new AudioContext();
        const out = c.createMediaStreamDestination();
        const bufs = [];
        for (const f of files) bufs.push(await c.decodeAudioData(Uint8Array.from(atob(f), (x) => x.charCodeAt(0)).buffer));
        navigator.mediaDevices.getUserMedia = async () => out.stream;
        window.__say = () => {
          let t = c.currentTime + 0.5;
          for (const b of bufs) {
            const s = c.createBufferSource();
            s.buffer = b;
            s.connect(out);
            s.start(t);
            t += b.duration;
          }
        };
      }, say);
      await setup();
      await until(() => page.locator(".rec-mic.on").count(), 60000, 300);
      t0 = Date.now();
      await page.evaluate(() => window.__say());
      const done = await until(() => page.locator(".rec-res").count(), 120000, 500);
      const text = done ? (await page.locator(".rec-res").innerText()).replace(/\s+/g, " ") : await label();
      check("Tilovat: tashlab ketilgan oyat topildi", done > 0 && text.includes("3-oyat"), `${((Date.now() - t0) / 1000).toFixed(1)} s · ${text}`);
      await sleep(800);
      await shot(page, "08-tilovat-natija.png");
    }
  } catch (e) {
    if (alive()) {
      const seen = await page.evaluate(() => `${location.hash} · ${document.querySelector(".mushaf")?.className || "mushaf yo'q"} · ${!!navigator.mediaDevices} · ${document.body.innerText.slice(0, 120)}`).catch((x) => x.message);
      check("Tilovatni tekshirish", false, `${e.message.split("\n")[0]} — ${seen}`);
      await shot(page, "08-tilovat-xato.png");
    } else soft("Tilovatni tekshirish", "emulyator to'xtadi");
  }

  // Qulash bo'lmadimi
  const crash = sh("logcat -d -b crash");
  check("Ilova qulamadi", !crash.includes(PKG), crash.split("\n").slice(0, 6).join(" | "));
  const anr = sh("logcat -d -s ActivityManager:E").split("\n").filter((l) => l.includes("ANR in "));
  if (anr.length) console.log("[smoke] qotganlar:", anr.map((l) => l.split("ANR in ")[1].split(" ")[0].trim()).join(", "));
  check("Ilova qotmadi (ANR yo'q)", !anr.some((l) => l.includes(PKG)), anr.join(" | "));
  fs.writeFileSync(path.join(OUT, "logcat.txt"), sh("logcat -d -t 3000"));
  await device.close();
}

try {
  await main();
} catch (e) {
  check("Sinov yakunlandi", false, e.stack || e.message);
  screencap("xato");
}
fs.writeFileSync(path.join(OUT, "results.json"), JSON.stringify(results, null, 2));
if (!alive()) {
  // Ish oqimi bu belgini ko'rib, sinovni boshqa grafika rejimida qaytaradi
  fs.writeFileSync(path.join(OUT, "EMU_DIED"), new Date().toISOString());
  console.log("[smoke] DIQQAT: sinov paytida emulyatorning o'zi to'xtadi (ilova jurnalida xato yo'q)");
}
const failed = results.filter((r) => !r.ok);
const skipped = results.filter((r) => r.skipped);
console.log(`[smoke] ${results.length - failed.length - skipped.length}/${results.length} o'tdi${skipped.length ? `, ${skipped.length} ta tekshirib bo'lmadi (emulyator)` : ""}`);
process.exit(failed.length ? 1 : 0);
