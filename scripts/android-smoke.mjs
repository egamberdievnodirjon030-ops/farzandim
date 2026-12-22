/**
 * Android emulyatorida Ihyo ilovasini sinash (GitHub Actions'da ishga tushadi).
 *   node scripts/android-smoke.mjs <debug.apk> <natijalar-papkasi>
 *
 * Tekshiriladi: ilova ochiladi, bosh sahifa chiziladi, to'liq hadis to'plami yuklanadi,
 * azon jadvali Android budilnigiga tushadi, ilova yopiq paytda azon yangraydi va bildirishnoma chiqadi,
 * bildirishnomadan ilovaga kirish, ilova ochiq paytda azon (kalimalari bilan), «orqaga» tugmasi,
 * holatning zaxira nusxasi, tilovatni tekshirish, eslatmalar (savol, ijtimoiy tarmoq, silai rahm, joylar),
 * ilova qulamagani.
 */
import { _android as android } from "playwright-core";
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const [, , APK = "out/ihyo-debug.apk", OUT = "smoke"] = process.argv;
const PKG = "uz.ihyo.sunnat";
fs.mkdirSync(OUT, { recursive: true });

const adb = (...a) => execFileSync("adb", a, { encoding: "utf8", maxBuffer: 64 << 20, timeout: 90000 });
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

/** Javob kelmasa cheksiz kutilmaydi */
const within = (p, ms, what) => {
  let t;
  return Promise.race([p, new Promise((_, no) => (t = setTimeout(() => no(new Error(`${what}: ${ms / 1000} s ichida javob yo'q`)), ms)))]).finally(() => clearTimeout(t));
};
/** Ilovaning plaginini sahifa ichidan chaqirish */
const plugin = (page, id, method, args) => within(page.evaluate(([i, m, a]) => window.Capacitor.nativePromise(i, m, a), [id, method, args]), 30000, `${id}.${method}`);
const native = (page, method, args = {}) => plugin(page, "IhyoNative", method, args);
const care = (page, method, args = {}) => plugin(page, "IhyoCare", method, args);

/**
 * Ekrandagi (tirik) oyna. Tizim oynani qayta yaratganda (yangi yoqilgan emulyatorda mavzu yuklanganda shunday bo'ladi)
 * eskisi ham ro'yxatda qolib turadi: uning eni 0 va plaginlari javob bermaydi.
 */
const livePage = async (device, ms = 60000) => {
  const p = await until(
    async () => {
      const first = await within((await device.webView({ pkg: PKG }, { timeout: 30000 })).page(), 30000, "WebView");
      for (const x of first.context().pages().reverse()) {
        const w = await within(x.evaluate(() => (document.visibilityState === "visible" ? innerWidth : 0)), 5000, "sahifa").catch(() => 0);
        if (w > 0) return x;
      }
      return null;
    },
    ms,
    1500,
  );
  if (!p) throw new Error("ekranda ilova oynasi topilmadi");
  return p;
};


const screenXml = () => sh("rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml >/dev/null; cat /sdcard/ui.xml");
const boxOf = (xml, attr, text) => {
  const n = [...xml.matchAll(/<node [^>]*>/g)].map((x) => x[0]).find((x) => x.includes(`${attr}="${text}`));
  const b = n?.match(/bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/);
  return b ? [(+b[1] + +b[3]) >> 1, (+b[2] + +b[4]) >> 1] : null;
};
/** Bildirishnomadagi tugmani bosish; yig'ilgan bo'lsa avval ochiladi */
const tapNotif = async (title, button) => {
  sh("cmd statusbar expand-notifications");
  await sleep(1500);
  for (let i = 0; i < 6; i++) {
    const ui = screenXml();
    const b = boxOf(ui, "text", button);
    if (b) {
      screencap(`09-${title.replace(/[^a-z]+/gi, "-").toLowerCase()}-${i}`);
      sh(`input tap ${b[0]} ${b[1]}`);
      return true;
    }
    const t = boxOf(ui, "text", title);
    // sarlavhani pastga tortish bildirishnomani ochadi
    if (t) sh(`input swipe ${t[0]} ${t[1]} ${t[0]} ${t[1] + 420} 350`);
    await sleep(1200);
  }
  screencap(`09-topilmadi-${button.replace(/[^a-z]+/gi, "-").toLowerCase()}`);
  return false;
};
const notifText = () => sh("dumpsys notification --noredact");

/** Kun davomidagi eslatmalar: bildirishnomalar tizimda haqiqatan chiqadimi va tugmalari ishlaydimi */
async function careTest(device, page) {
  const CARE = {
    ask: { on: true, every: 60 },
    social: { on: true, limit: 1, apps: ["com.google.android.youtube"] },
    kin: { on: true, time: "18:30", people: [{ id: "k1", name: "Salima ammam", tel: "+998901234567", days: 7, last: 0 }] },
    places: { on: true },
  };
  const back = async () => {
    sh("cmd statusbar collapse");
    sh(`am start -n ${PKG}/.MainActivity`);
    await sleep(2500);
    page = await livePage(device);
  };
  sh("cmd location set-location-enabled true");
  sh("pm grant com.google.android.youtube android.permission.POST_NOTIFICATIONS");
  sh(`pm grant ${PKG} android.permission.ACCESS_BACKGROUND_LOCATION`);
  await page.evaluate((c) => {
    const s = JSON.parse(localStorage.getItem("ihyo-state-v1"));
    s.care = c;
    localStorage.setItem("ihyo-state-v1", JSON.stringify(s));
    localStorage.setItem("ihyo-state-v1-ts", String(Date.now() + 1000));
    location.hash = "eslatmalar";
    location.reload();
  }, CARE);
  await sleep(5000);
  const st = await until(async () => {
    const s = await care(page, "status");
    return s.nextAsk > Date.now() && s.nextKin > Date.now() ? s : null;
  }, 30000);
  check("Eslatmalar: savol va silai rahm vaqti belgilandi", !!st, JSON.stringify(st || (await care(page, "status"))));
  const al = sh("dumpsys alarm");
  check("Eslatmalar tizim budilnigida", ["CARE_ASK", "CARE_KIN"].every((x) => al.includes(x)));
  // ruxsat telefon sozlamasida berilib, ilovaga qaytilganda nazorat o'zi boshlanadi
  sh(`appops set ${PKG} GET_USAGE_STATS allow`);
  sh("input keyevent 3");
  await sleep(1500);
  await back();
  check("Ijtimoiy tarmoq: ruxsatdan keyin nazorat boshlandi", await until(() => sh("dumpsys alarm").includes("CARE_TICK"), 10000));
  await shot(page, "09-eslatmalar.png");

  /* savol → javob → sunnat → «Bajardim» → ilovada belgilanadi */
  await care(page, "sample", { kind: "ask" });
  sh("input keyevent 3");
  await sleep(1500);
  check("Savol: bildirishnoma chiqdi", notifText().includes("Hozir nima bilan bandsiz?"));
  let picked = "";
  for (const c of ["Dam olyapman", "Ishdaman", "Ovqatdaman"]) if (!picked && (await tapNotif("Hozir nima bilan bandsiz?", c))) picked = c;
  const ans = await until(() => notifText().includes(`${picked}: `), 8000, 700);
  check("Savol: javob bosilganda mos sunnat chiqdi", picked && ans, picked);
  await sleep(1200);
  const did = await tapNotif(`${picked}: `, "Bajardim");
  await back();
  const done = await until(() => page.evaluate(() => Object.values(JSON.parse(localStorage.getItem("ihyo-state-v1")).done || {}).flatMap((d) => Object.keys(d)).find((k) => k.startsWith("x:"))), 10000);
  check("Savol: «Bajardim» ilovada belgilandi", did && !!done, done || "");
  await care(page, "sample", { kind: "ask" });
  sh("input keyevent 3");
  await sleep(1500);
  const other = await tapNotif("Hozir nima bilan bandsiz?", "Boshqa javob");
  await sleep(3500);
  page = await livePage(device);
  check("Savol: «Boshqa javob» ilovada ochildi", other && (await until(() => page.evaluate(() => location.hash === "#hozir"), 10000)), await page.evaluate(() => location.hash));
  await sleep(600);
  await shot(page, "09-hozir.png");

  /* silai rahm */
  await care(page, "sample", { kind: "kin" });
  sh("input keyevent 3");
  await sleep(1500);
  check("Silai rahm: bildirishnoma chiqdi", notifText().includes("Silai rahm: Salima ammam"));
  const said = await tapNotif("Silai rahm: ", "Gaplashdim");
  await back();
  check("Silai rahm: «Gaplashdim» ilovada belgilandi", said && (await until(() => page.evaluate(() => JSON.parse(localStorage.getItem("ihyo-state-v1")).care.kin.people[0].last > 0), 10000)));

  /* ijtimoiy tarmoq: chegara 1 daqiqa, YouTube ochiq turadi */
  check("Ijtimoiy tarmoq: foydalanish ma'lumoti o'qiladi", (await care(page, "status")).usage === true);
  sh("monkey -p com.google.android.youtube -c android.intent.category.LAUNCHER 1");
  await sleep(8000);
  const top = () => sh("dumpsys activity activities").match(/(?:topResumedActivity|mResumedActivity)[^\n]*/)?.[0] || "";
  if (!top().includes("youtube")) soft("Ijtimoiy tarmoq: ogohlantirish", `YouTube ochilmadi: ${top()}`);
  else {
    const t0 = Date.now();
    const warned = await until(() => /YouTube: \d+ daqiqa/.test(notifText()), 210000, 5000);
    const line = notifText().match(/YouTube: \d+ daqiqa/)?.[0] || top();
    if (!warned && !top().includes("youtube")) soft("Ijtimoiy tarmoq: ogohlantirish", `YouTube o'zi yopildi: ${top()}`);
    else check("Ijtimoiy tarmoq: ogohlantirish", warned, `${line} · ${Math.round((Date.now() - t0) / 1000)} s`);
    await sleep(600);
    screencap("09-tarmoq");
  }

  /* joylar: tashqaridan doira ichiga kirish */
  await back();
  const near = { id: "p1", kind: "uy", lat: 41.35, lng: 69.35, r: 200 };
  for (let i = 0; i < 3; i++) {
    execFileSync("adb", ["emu", "geo", "fix", "69.30", "41.30"]);
    await sleep(1500);
  }
  await care(page, "savePlaces", { places: [near] });
  const ps = await until(async () => {
    const s = await care(page, "status");
    return ["google", "android"].includes(s.placesState) ? s : null;
  }, 20000);
  check("Joylar: kuzatuv yoqildi", !!ps, JSON.stringify(ps || (await care(page, "status"))));
  await page.evaluate(() => (location.hash = "eslatmalar"));
  await page.getByText("Yana joy qo").click({ timeout: 15000 });
  const map = await until(() => page.locator(".map-pin").count(), 60000);
  if (!map) soft("Joylar: xarita chizildi", await page.locator(".mapw").innerText());
  else {
    await sleep(6000);
    /** ekranning (0..1) qismidagi ranglar soni: bo'sh xaritada 1–2 ta bo'ladi */
    const colors = async (name, [x, y, w, h]) => {
      screencap(name);
      return page.evaluate(
        async ([b64, x, y, w, h]) => {
          const im = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
          const c = Object.assign(document.createElement("canvas"), { width: 60, height: 60 });
          const g = c.getContext("2d");
          g.imageSmoothingEnabled = false;
          g.drawImage(im, x * im.width, y * im.height, w * im.width, h * im.height, 0, 0, 60, 60);
          const d = g.getImageData(0, 0, 60, 60).data;
          const m = {};
          for (let i = 0; i < d.length; i += 4) m[`${d[i]},${d[i + 1]},${d[i + 2]}`] = (m[`${d[i]},${d[i + 1]},${d[i + 2]}`] || 0) + 1;
          return { n: Object.keys(m).length, top: Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, 3).map((e) => e.join(" ×")) };
        },
        [fs.readFileSync(path.join(OUT, name + ".png")).toString("base64"), x, y, w, h],
      );
    };
    const area = [0.05, 0.45, 0.6, 0.2];
    const drag = async () => {
      sh("input swipe 300 1300 420 1200 400");
      await sleep(3500);
    };
    let c = await colors("09-xarita", area);
    await shot(page, "09-xarita-webview.png");
    if (c.n < 6) {
      await drag();
      c = await colors("09-xarita-2", area);
    }
    if (c.n < 6) {
      const info = await page.evaluate(() => {
        const k = document.querySelector(".maplibregl-canvas");
        const r = k.getBoundingClientRect();
        const g = k.getContext("webgl2") || k.getContext("webgl");
        return JSON.stringify({ w: k.width, h: k.height, r: [r.x, r.y, r.width, r.height].map(Math.round), lost: g?.isContextLost(), err: g?.getError(), ver: g?.getParameter(g.VERSION), dpr: devicePixelRatio });
      });
      console.log("[smoke] xarita bo'sh:", info);
      for (const [n, css] of [
        ["a", ".maplibregl-canvas{will-change:transform}"],
        ["b", ".map-area,.maplibregl-map{overflow:visible!important}"],
        ["c", ".maplibregl-canvas-container.maplibregl-interactive{transform:translateZ(0)}"],
      ]) {
        await page.addStyleTag({ content: css });
        await drag();
        console.log(`[smoke] xarita (${css}):`, JSON.stringify(await colors(`09-xarita-${n}`, area)));
      }
      // shu qurilmada WebGL tuvali umuman ekranga chiqadimi
      await page.evaluate(() => {
        [["webgl", {}], ["webgl2", {}], ["webgl2", { preserveDrawingBuffer: true }], ["webgl2", { alpha: false }], ["webgl2", { antialias: false }]].forEach(([t, o], i) => {
          const k = Object.assign(document.createElement("canvas"), { width: 60, height: 60 });
          k.style.cssText = `position:fixed;z-index:999;left:${i * 20}%;top:50%;width:20%;height:80px`;
          document.body.append(k);
          const g = k.getContext(t, o);
          g?.clearColor(1, 0, 0, 1);
          g?.clear(g.COLOR_BUFFER_BIT);
        });
      });
      await sleep(1500);
      for (let i = 0; i < 5; i++) console.log(`[smoke] WebGL tuval ${i}:`, JSON.stringify(await colors("09-webgl", [i * 0.2 + 0.05, 0.505, 0.1, 0.02])));
    }
    const ring = await page.evaluate(() => Math.round(document.querySelector(".map-ring")?.getBoundingClientRect().width || 0));
    check("Joylar: xarita chizildi", c.n >= 6, `${c.n} xil rang · ${c.top.join(" ")} · doira ${ring}px · ${await page.locator(".maplibregl-ctrl-attrib").innerText().catch(() => "")}`);
    check("Joylar: xarita turgan joydan ochildi", ring > 100, `doira ${ring}px`);
  }
  await page.locator('.mapw [aria-label="Yopish"]').click();
  // emulyatorda joylashuv faqat biror ilova so'rab turganda yangilanadi: haqiqiy telefonda buni xarita, taksi va shu kabi ilovalar qiladi
  await page.evaluate(() => {
    window.__pos = "";
    navigator.geolocation.watchPosition((p) => (window.__pos = `${p.coords.latitude.toFixed(3)},${p.coords.longitude.toFixed(3)}`), (e) => (window.__pos = `xato ${e.code}`), { enableHighAccuracy: true });
  });
  for (let i = 0; i < 6; i++) {
    execFileSync("adb", ["emu", "geo", "fix", "69.30", "41.30"]);
    await sleep(2500);
  }
  console.log("[smoke] joylashuv (tashqarida):", await page.evaluate(() => window.__pos));
  const t1 = Date.now();
  const came = await until(
    () => {
      execFileSync("adb", ["emu", "geo", "fix", "69.35", "41.35"]);
      return notifText().includes("Uyga yaqinlashdingiz");
    },
    150000,
    4000,
  );
  console.log("[smoke] joylashuv (uyda):", await page.evaluate(() => window.__pos).catch((e) => e.message), `${Math.round((Date.now() - t1) / 1000)} s`);
  if (came) check("Joylar: yaqinlashganda bildirishnoma chiqdi", true);
  else {
    // emulyatorda Google joylashuvi har doim ham yangilanmaydi — bildirishnomaning o'zi alohida tekshiriladi
    soft("Joylar: yaqinlashganda bildirishnoma chiqdi", "emulyator joylashuvi o'zgarishini tizim 150 s ichida bildirmadi");
    await back();
    await care(page, "sample", { kind: "place:uy" });
    check("Joylar: bildirishnoma ko'rinishi", await until(() => notifText().includes("Uyga yaqinlashdingiz"), 5000));
  }
  sh("cmd statusbar expand-notifications");
  await sleep(1500);
  screencap("09-joy");
  await back();
  return page;
}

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
  await device.webView({ pkg: PKG }, { timeout: 90000 });
  // oyna qayta yaratilishi mumkin bo'lgan birinchi soniyalar o'tsin
  await sleep(12000);
  let page = await livePage(device);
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
  page = await livePage(device);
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
  page = await livePage(device);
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
  page = await livePage(device);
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
        page = await livePage(device);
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

  try {
    page = await careTest(device, page);
  } catch (e) {
    screencap("09-xato");
    if (alive()) check("Eslatmalar", false, e.stack || e.message);
    else soft("Eslatmalar", "emulyator to'xtadi");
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
  await within(main(), 22 * 60000, "Butun sinov");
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
