import { useEffect, useState } from "preact/hooks";
import { isNative } from "../lib/native";
import { CITIES } from "../data/cities";
import { SUNNAHS } from "../data/index";
import { today } from "../lib/dates";
import { fmtHijri, hijri } from "../lib/dates";
import { METHODS, PRAYER_NAMES, fmt, methodHint, type PrayerKey } from "../lib/prayer";
import { timesFor } from "../lib/planner";
import { back } from "../lib/router";
import { defaultState, getState, parseState, replaceState, setState, useStore, type State } from "../lib/store";
import { Icon } from "../ui/icons";
import { Seg, Sheet, toast, Toggle } from "../ui/kit";
import { toggleSound } from "../ui/sound";
import { AdhanSettings } from "../ui/adhan";
import { ADHAN_SOURCE } from "../data/adhan";

export function locate(onDone?: () => void) {
  if (!navigator.geolocation) return toast("Joylashuvni aniqlab bo'lmadi");
  navigator.geolocation.getCurrentPosition(
    (p) => {
      const lat = +p.coords.latitude.toFixed(4);
      const lng = +p.coords.longitude.toFixed(4);
      const tz = -new Date().getTimezoneOffset() / 60;
      setState((s) => {
        Object.assign(s.profile, { lat, lng, tz, city: "gps", cityName: "Joriy joylashuv" });
      });
      toast("Joylashuv aniqlandi");
      onDone?.();
    },
    () => toast("Ruxsat berilmadi — shaharni ro'yxatdan tanlang"),
    { timeout: 10000, maximumAge: 3600000 },
  );
}

export function pickCity(id: string) {
  const c = CITIES.find((x) => x.id === id);
  if (!c) return;
  setState((s) => {
    Object.assign(s.profile, { city: c.id, cityName: c.name, lat: c.lat, lng: c.lng, tz: c.tz });
  });
}

export function Settings() {
  const st = useStore((s) => s);
  const [cityOpen, setCityOpen] = useState(false);
  const [offOpen, setOffOpen] = useState(false);
  const [licOpen, setLicOpen] = useState(false);
  const p = st.profile;
  const se = st.settings;
  const set = (f: (s: State) => void) => setState(f);
  const t = timesFor(today(), st);

  const exportData = () => {
    const blob = new Blob([JSON.stringify(getState(), null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `ihyo-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
  const importData = () => {
    const i = document.createElement("input");
    i.type = "file";
    i.accept = "application/json,.json";
    i.onchange = async () => {
      try {
        const txt = await i.files?.[0]?.text();
        const s = JSON.parse(txt || "") as State;
        if (!s || s.v !== 1 || !s.profile) throw new Error("bad");
        replaceState(parseState(txt || ""));
        toast("Ma'lumotlar tiklandi");
      } catch {
        toast("Fayl mos emas");
      }
    };
    i.click();
  };

  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => back("bugun")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Sozlamalar</h1>
      </div>

      <section class="section" style="margin-top:8px">
        <h2 class="sub-h">Profil</h2>
        <div class="card" style="padding:4px 16px">
          <label class="set-row">
            <div class="grow">
              <b>Ismingiz</b>
            </div>
            <input
              class="input"
              style="width:52%;height:44px"
              value={p.name}
              placeholder="Ism"
              onInput={(e) =>
                set((s) => {
                  s.profile.name = (e.target as HTMLInputElement).value;
                })
              }
            />
          </label>
          <div class="set-row">
            <div class="grow">
              <b>Jins</b>
              <small>Ayrim sunnatlar (juma g'usli, masjidga jamoat) shunga qarab ko'rsatiladi</small>
            </div>
          </div>
          <div style="padding-bottom:14px">
            <Seg
              value={p.gender}
              options={[
                ["m", "Erkak"],
                ["f", "Ayol"],
              ]}
              onChange={(v) =>
                set((s) => {
                  s.profile.gender = v;
                })
              }
            />
          </div>
          <div class="set-row">
            <div class="grow">
              <b>Kun tartibi</b>
              <small>Namunaviy kun shu asosda tuziladi</small>
            </div>
          </div>
          <div class="row" style="padding-bottom:14px">
            <label class="field grow">
              <span>Uyg'onish</span>
              <input
                class="input"
                type="time"
                value={p.wake}
                onInput={(e) =>
                  set((s) => {
                    s.profile.wake = (e.target as HTMLInputElement).value || s.profile.wake;
                  })
                }
              />
            </label>
            <label class="field grow">
              <span>Uxlash</span>
              <input
                class="input"
                type="time"
                value={p.sleep}
                onInput={(e) =>
                  set((s) => {
                    s.profile.sleep = (e.target as HTMLInputElement).value || s.profile.sleep;
                  })
                }
              />
            </label>
          </div>
          <div style="padding-bottom:14px">
            <Seg
              value={p.life}
              options={[
                ["ish", "Ishlayman"],
                ["oqish", "O'qiyman"],
                ["uy", "Uydaman"],
              ]}
              onChange={(v) =>
                set((s) => {
                  s.profile.life = v;
                })
              }
            />
          </div>
        </div>
      </section>

      <section class="section">
        <h2 class="sub-h">Namoz vaqtlari</h2>
        <div class="card" style="padding:4px 16px">
          <button class="set-row" onClick={() => setCityOpen(true)}>
            <div class="li-ic">
              <Icon n="pin" s={19} />
            </div>
            <div class="grow">
              <b>{p.cityName}</b>
              <small>
                {p.lat.toFixed(2)}°, {p.lng.toFixed(2)}° · UTC{p.tz >= 0 ? "+" : ""}
                {p.tz}
              </small>
            </div>
            <Icon n="chevron-right" s={18} class="faint" />
          </button>
          <div class="set-row" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px">
            {(Object.keys(t) as PrayerKey[]).map((k) => (
              <div key={k} class="center" style="padding:8px 4px;border-radius:12px;background:var(--surface-2)">
                <div class="small faint">
                  {k === "sunrise" ? "Quyosh" : PRAYER_NAMES[k]}
                </div>
                <b style="font-variant-numeric:tabular-nums">{fmt(t[k])}</b>
              </div>
            ))}
          </div>
          <label class="set-row">
            <div class="grow">
              <b>Hisob usuli</b>
              <small>{methodHint(se.method)}</small>
            </div>
            <select
              class="input"
              style="width:52%;height:44px"
              value={se.method}
              onChange={(e) =>
                set((s) => {
                  s.settings.method = (e.target as HTMLSelectElement).value;
                })
              }
            >
              {METHODS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
          <div class="set-row">
            <div class="grow">
              <b>Asr</b>
            </div>
            <div style="width:58%">
              <Seg
                value={se.asr}
                options={[
                  ["hanafi", "Hanafiy"],
                  ["shafii", "Shofeiy"],
                ]}
                onChange={(v) =>
                  set((s) => {
                    s.settings.asr = v;
                  })
                }
              />
            </div>
          </div>
          <button class="set-row" onClick={() => setOffOpen(true)}>
            <div class="grow">
              <b>Daqiqa tuzatishlari</b>
              <small>Mahalliy taqvimga moslash uchun</small>
            </div>
            <Icon n="chevron-right" s={18} class="faint" />
          </button>
          <div class="set-row">
            <div class="grow">
              <b>Rejada namoz vaqtlari</b>
              <small>Kun tartibida ko'rsatish</small>
            </div>
            <Toggle
              on={se.showPrayers}
              label="Rejada namoz vaqtlari"
              onChange={(v) =>
                set((s) => {
                  s.settings.showPrayers = v;
                })
              }
            />
          </div>
        </div>
        <p class="small faint" style="margin:10px 4px 0">
          Vaqtlar astronomik hisoblanadi va taxminiydir. Masjidingiz yoki rasmiy taqvim bilan solishtirib, kerak bo'lsa daqiqa tuzatishini kiriting.
        </p>
      </section>

      <section class="section">
        <h2 class="sub-h">Kun davomida</h2>
        <div class="card" style="padding:4px 16px">
          <a class="set-row" href="#eslatmalar">
            <div class="li-ic">
              <Icon n="clock" s={19} />
            </div>
            <div class="grow">
              <b>Eslatmalar</b>
              <small>«Hozir nima bilan bandsiz?», ijtimoiy tarmoq, uy va ishxona, silai rahm</small>
            </div>
            <Icon n="chevron-right" s={18} class="faint" />
          </a>
        </div>
      </section>

      <section class="section" id="azon">
        <h2 class="sub-h">Azon</h2>
        <div class="card" style="padding:4px 16px">
          <AdhanSettings />
        </div>
        <p class="small faint" style="margin:10px 4px 0">
          {isNative
            ? "Azon namoz vaqti kirishi bilan ilova yopiq yoki telefon qulflangan bo'lsa ham yangraydi (telefon ovozsiz rejimda bo'lsa — faqat bildirishnoma). "
            : "Azon ilova ochiq (yoki fonda yonib) turganda namoz vaqti kirishi bilan yangraydi. "}
          Yozuvlar ochiq to'plamdan ({ADHAN_SOURCE}) eshittiriladi va bir marta eshitilgach qurilmada saqlanadi.
        </p>
      </section>

      <section class="section">
        <h2 class="sub-h">Hijriy taqvim</h2>
        <div class="card" style="padding:4px 16px">
          <div class="set-row">
            <div class="grow">
              <b>{fmtHijri(hijri(today(), se.hijriAdjust))}</b>
              <small>Hilol ko'rinishiga qarab ±1⁠–⁠2 kun farq bo'lishi mumkin</small>
            </div>
            <div class="row" style="gap:6px">
              <button
                class="icon-btn"
                aria-label="Bir kun orqaga"
                onClick={() =>
                  set((s) => {
                    s.settings.hijriAdjust = Math.max(-2, s.settings.hijriAdjust - 1);
                  })
                }
              >
                <Icon n="minus" s={18} />
              </button>
              <b style="width:26px;text-align:center">{se.hijriAdjust > 0 ? `+${se.hijriAdjust}` : se.hijriAdjust}</b>
              <button
                class="icon-btn"
                aria-label="Bir kun oldinga"
                onClick={() =>
                  set((s) => {
                    s.settings.hijriAdjust = Math.min(2, s.settings.hijriAdjust + 1);
                  })
                }
              >
                <Icon n="plus" s={18} />
              </button>
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <h2 class="sub-h">Ko'rinish</h2>
        <div class="card" style="padding:4px 16px">
          <div class="set-row">
            <div class="grow">
              <b>Mavzu</b>
            </div>
            <div style="width:62%">
              <Seg
                value={se.theme}
                options={[
                  ["auto", "Avto"],
                  ["light", "Kunduz"],
                  ["dark", "Tun"],
                ]}
                onChange={(v) =>
                  set((s) => {
                    s.settings.theme = v;
                  })
                }
              />
            </div>
          </div>
          <div class="set-row">
            <div class="grow">
              <b>Arabcha matn o'lchami</b>
              <p class="ar" style="font-size:var(--ar-size);line-height:1.6">
                بِسْمِ اللَّهِ
              </p>
            </div>
            <input
              type="range"
              min="20"
              max="38"
              step="1"
              style="width:40%"
              value={se.arSize}
              aria-label="Arabcha matn o'lchami"
              onInput={(e) =>
                set((s) => {
                  s.settings.arSize = +(e.target as HTMLInputElement).value;
                })
              }
            />
          </div>
          <div class="set-row">
            <div class="grow">
              <b>Transliteratsiya</b>
              <small>Duolarning lotincha o'qilishi</small>
            </div>
            <Toggle
              on={se.translit}
              label="Transliteratsiya"
              onChange={(v) =>
                set((s) => {
                  s.settings.translit = v;
                })
              }
            />
          </div>
          <div class="set-row">
            <div class="grow">
              <b>Animatsiya va tebranish</b>
              <small>Sahnalardagi harakat</small>
            </div>
            <Toggle
              on={se.motion}
              label="Animatsiya"
              onChange={(v) =>
                set((s) => {
                  s.settings.motion = v;
                })
              }
            />
          </div>
          <div class="set-row">
            <div class="grow">
              <b>Tabiat ovozlari</b>
              <small>Sahnaga va vaqtga mos: shabada, qushlar, musichalar, tungi chigirtkalar, ariq suvi</small>
            </div>
            <Toggle on={se.sound} label="Tabiat ovozlari" onChange={(v) => toggleSound(v)} />
          </div>
          {se.sound && (
            <div class="set-row">
              <div class="grow">
                <b>Ovoz balandligi</b>
              </div>
              <div style="width:58%">
                <Seg
                  value={se.soundVol <= 0.4 ? 0.35 : se.soundVol >= 0.9 ? 1 : 0.65}
                  options={[
                    [0.35, "Past"],
                    [0.65, "O'rta"],
                    [1, "Baland"],
                  ]}
                  onChange={(v) =>
                    set((s) => {
                      s.settings.soundVol = v;
                    })
                  }
                />
              </div>
            </div>
          )}
          <p class="small faint" style="padding:2px 0 14px;line-height:1.5;border-bottom:1px solid var(--line)">
            Ovozlar qurilmaning o'zida hosil qilinadi, internet kerak emas. Musiqa va qo'ng'iroq ovozlari qo'shilmagan: «Qo'ng'iroq — shaytonning sozidir» (Muslim, 2114).
          </p>
          <div class="set-row">
            <div class="grow">
              <b>Hadis tarjimasi</b>
              <small>To'liq to'plamlar uchun</small>
            </div>
            <div style="width:50%">
              <Seg
                value={se.hadithLang}
                options={[
                  ["rus", "Ruscha"],
                  ["eng", "Inglizcha"],
                ]}
                onChange={(v) =>
                  set((s) => {
                    s.settings.hadithLang = v;
                  })
                }
              />
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <h2 class="sub-h">Ma'lumotlar</h2>
        <div class="card" style="padding:4px 16px">
          <button class="set-row" onClick={exportData}>
            <Icon n="download" s={20} />
            <div class="grow">
              <b>Zaxira nusxa olish</b>
              <small>Reja va natijalar JSON faylga</small>
            </div>
          </button>
          <button class="set-row" onClick={importData}>
            <Icon n="upload" s={20} />
            <div class="grow">
              <b>Zaxiradan tiklash</b>
            </div>
          </button>
          <button
            class="set-row"
            style="color:var(--danger)"
            onClick={() => {
              if (confirm("Barcha reja va natijalar o'chirilsinmi? Buni qaytarib bo'lmaydi.")) {
                replaceState(defaultState());
                location.hash = "#boshlash";
              }
            }}
          >
            <Icon n="trash" s={20} />
            <div class="grow">
              <b>Hammasini o'chirish</b>
            </div>
          </button>
        </div>
        <p class="small faint" style="margin:10px 4px 0">
          {isNative
            ? "Ma'lumotlaringiz shu telefonda saqlanadi, bizda server yo'q. Telefonning Google zaxirasi yoqilgan bo'lsa, reja, natijalar va yaqinlaringiz ro'yxatining nusxasi o'z hisobingizda turadi (uy va ishxona joyi unga kirmaydi)."
            : "Barcha ma'lumotlaringiz faqat shu qurilmada saqlanadi. Hech qayerga yuborilmaydi."}
        </p>
      </section>

      <section class="section">
        <h2 class="sub-h">Ilova haqida</h2>
        <div class="card">
          <h3 class="display" style="font-size:22px">Ihyo — sunnatga amal qiling</h3>
          <p class="small muted" style="margin-top:6px">
            Rasululloh (s.a.v.) sunnatlarini kundalik hayotga olib kirish uchun. {SUNNAHS.length} ta amaliy sunnat — har biri sahih yoki hasan dalil, oson bajarish yo'li va siyratdan lavha bilan.
          </p>
          <div style="margin-top:10px">
            <div class="note" style="--nc:var(--gold)">
              <Icon n="sparkle" s={22} />
              <b>Lavhalar</b>
              <p>Madina ko'rinishlari va hadis lavhalari ilova uchun maxsus uch o'lchamda yasalgan. Odam va payg'ambarlar tasvirlanmagan.</p>
            </div>
            <div class="note">
              <Icon n="quran" s={22} />
              <b>Mushaf</b>
              <p>
                Qur'on matni va shrifti: Qirol Fahd nomidagi Mushaf nashr etish majmuasi (Madina), Hafs rivoyati, 604 sahifalik nashr; raqamli matn «quran.ws» ochiq to'plamidan (CC BY 4.0), hech bir harfi o'zgartirilmagan. Ilova ichida saqlanadi, internet
                kerak emas.
              </p>
            </div>
            {import.meta.env.MODE !== "single" && (
              <div class="note">
                <Icon n="mic" s={22} />
                <b>Tilovatni tekshirish</b>
                <p>
                  Tilovat «Tilawa» ochiq dasturi (MIT) bilan telefonning o'zida tahlil qilinadi: ovoz yozib olinmaydi va hech qayerga yuborilmaydi. Tilovat matni — Tanzil loyihasi (tanzil.net). Dastur yanglishishi mumkin, u ustoz o'rnini bosmaydi.{" "}
                  <button class="link" onClick={() => setLicOpen(true)}>
                    Litsenziyalar
                  </button>
                </p>
              </div>
            )}
            <div class="note">
              <Icon n="book" s={22} />
              <b>Manbalar</b>
              <p>
                Hadis raqamlari: Buxoriy va boshqa sunanlar — sunnah.com raqamlashi; Muslim — Muhammad Fuod Abdulboqiy. Arabcha matnlar ochiq «hadith-api» bazasi bilan avtomatik solishtirilgan. Daraja — imomlar (Termiziy, Albaniy
                va b.) hukmiga ko'ra. Shariy masalalarda o'z mazhabingiz olimlariga murojaat qiling.
              </p>
            </div>
          </div>
        </div>
      </section>

      {cityOpen && <CitySheet onClose={() => setCityOpen(false)} />}
      {offOpen && <OffsetSheet onClose={() => setOffOpen(false)} />}
      {licOpen && <Licenses onClose={() => setLicOpen(false)} />}
    </div>
  );
}

function Licenses({ onClose }: { onClose: () => void }) {
  const [t, setT] = useState("");
  useEffect(() => {
    void import("../data/licenses.txt?raw").then((m) => setT(m.default));
  }, []);
  return (
    <Sheet title="Litsenziyalar" icon="book" onClose={onClose}>
      <pre class="lic">{t}</pre>
    </Sheet>
  );
}

export function CityList({ onPick }: { onPick?: () => void }) {
  const cur = useStore((s) => s.profile.city);
  const [q, setQ] = useState("");
  const list = CITIES.filter((c) => c.name.toLowerCase().replace(/[ʻʼ']/g, "").includes(q.toLowerCase().replace(/[ʻʼ']/g, "")));
  return (
    <div>
      <button class="btn line block" style="margin-bottom:12px" onClick={() => locate(onPick)}>
        <Icon n="location" s={18} /> Joylashuvni aniqlash
      </button>
      <div class="search" style="margin-bottom:8px">
        <Icon n="search" s={18} />
        <input class="input" placeholder="Shahar" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} />
      </div>
      {list.map((c) => (
        <button
          key={c.id}
          class="set-row"
          onClick={() => {
            pickCity(c.id);
            onPick?.();
          }}
        >
          <div class="grow">
            <b>{c.name}</b>
            <small>UTC{c.tz >= 0 ? "+" : ""}
              {c.tz}</small>
          </div>
          {cur === c.id && <Icon n="check" s={20} w={2.4} class="" />}
        </button>
      ))}
    </div>
  );
}

function CitySheet({ onClose }: { onClose: () => void }) {
  return (
    <Sheet title="Shahar" icon="pin" onClose={onClose}>
      <CityList onPick={onClose} />
    </Sheet>
  );
}

function OffsetSheet({ onClose }: { onClose: () => void }) {
  const off = useStore((s) => s.settings.offsets);
  const keys: PrayerKey[] = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"];
  const ch = (k: PrayerKey, d: number) =>
    setState((s) => {
      s.settings.offsets[k] = Math.max(-30, Math.min(30, (s.settings.offsets[k] || 0) + d));
    });
  return (
    <Sheet title="Daqiqa tuzatishlari" icon="clock" onClose={onClose}>
      {keys.map((k) => (
        <div key={k} class="set-row">
          <div class="grow">
            <b>{PRAYER_NAMES[k]}</b>
          </div>
          <button class="icon-btn" onClick={() => ch(k, -1)} aria-label="−1 daqiqa">
            <Icon n="minus" s={18} />
          </button>
          <b style="width:40px;text-align:center">{(off[k] || 0) > 0 ? `+${off[k]}` : off[k] || 0}</b>
          <button class="icon-btn" onClick={() => ch(k, 1)} aria-label="+1 daqiqa">
            <Icon n="plus" s={18} />
          </button>
        </div>
      ))}
    </Sheet>
  );
}
