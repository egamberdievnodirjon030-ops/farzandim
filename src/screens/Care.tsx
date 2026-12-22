/** Eslatmalar: savol, ijtimoiy tarmoq, joylar va silai rahm sozlamasi */
import { useEffect, useState } from "preact/hooks";
import type { ComponentChildren } from "preact";
import { kindById, RHYTHMS } from "../data/care";
import { agoText, call, Care, daysAgo, dueKin, talked, useCare, type Place, type SocialApp } from "../lib/care";
import { isNative, Native, type NativeStatus } from "../lib/native";
import { back } from "../lib/router";
import { setState, uid, useStore, type Kin, type State } from "../lib/store";
import { Icon } from "../ui/icons";
import { Seg, Sheet, toast, Toggle } from "../ui/kit";
import { MapPicker } from "../ui/map";

/** Joylar va ijtimoiy tarmoq nazorati faqat Android ilovasida bo'ladi */
const PHONE = import.meta.env.MODE === "android";
const set = (f: (s: State) => void) => setState(f);
const hm = (ms: number) => {
  const m = Math.round(ms / 60000);
  return m < 60 ? `${m} daqiqa` : `${Math.floor(m / 60)} soat${m % 60 ? ` ${m % 60} daqiqa` : ""}`;
};

function Need({ text, btn, onClick }: { text: string; btn: string; onClick: () => void }) {
  return (
    <div class="set-row need">
      <Icon n="info" s={20} />
      <small class="grow">{text}</small>
      <button class="btn sm" onClick={onClick}>
        {btn}
      </button>
    </div>
  );
}

function Head({ icon, title, sub, on, onChange }: { icon: string; title: string; sub: string; on: boolean; onChange: (v: boolean) => void }) {
  return (
    <div class="set-row">
      <div class="li-ic">
        <Icon n={icon} s={20} />
      </div>
      <div class="grow">
        <b>{title}</b>
        <small>{sub}</small>
      </div>
      <Toggle on={on} label={title} onChange={onChange} />
    </div>
  );
}

const Box = ({ children }: { children: ComponentChildren }) => (
  <section class="section" style="margin-top:16px">
    <div class="card" style="padding:4px 16px">{children}</div>
  </section>
);

export function CareScreen() {
  const c = useStore((s) => s.care);
  const p = useStore((s) => s.profile);
  const [st, setSt, load] = useCare();
  const [sys, setSys] = useState<NativeStatus | null>(null);
  const [apps, setApps] = useState<SocialApp[]>([]);
  const [edit, setEdit] = useState<Place | "new" | null>(null);
  const [person, setPerson] = useState<Kin | "new" | null>(null);
  useEffect(() => {
    if (!isNative) return;
    void Native.status().then(setSys).catch(() => undefined);
    void Care.apps().then((r) => setApps(r.apps)).catch(() => undefined);
  }, [st]);

  const places = st?.places || [];
  const savePlaces = async (list: Place[]) => {
    setEdit(null);
    await Care.savePlaces({ places: list }).catch(() => toast("Joy saqlanmadi"));
    load();
  };
  const askLocation = async () => {
    const was = st?.location;
    const r = await Care.requestLocation().catch(() => null);
    if (r) setSt(r);
    // tizim oynani qayta ko'rsatmasa — ilova sozlamasidan yoqiladi
    if (!r || r.location === was) void Care.openSettings({ what: "app" }).catch(() => undefined);
  };
  const chosen = (pkg: string) => !c.social.apps || c.social.apps.includes(pkg);
  const due = dueKin(c.kin.people).map((x) => x.id);

  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => back("bugun")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Eslatmalar</h1>
      </div>

      {!PHONE && <p class="muted">Bildirishnomalar faqat Android ilovasida keladi. Bu yerda savol va yaqinlaringiz ro'yxati bosh sahifada ko'rinib turadi.</p>}
      {sys && (sys.notifications !== "granted" || !sys.battery) && (
        <Box>
          {sys.notifications !== "granted" && (
            <Need
              text="Eslatmalar kelishi uchun bildirishnomaga ruxsat bering."
              btn="Ruxsat"
              onClick={async () => {
                const r = await Native.requestNotifications().catch(() => null);
                if (r) setSys(r);
                if (r?.notifications !== "granted") void Native.openNotificationSettings().catch(() => undefined);
              }}
            />
          )}
          {!sys.battery && <Need text="Telefon batareya tejash uchun eslatmalarni kechiktirishi mumkin. Ihyo'ni cheklovdan chiqaring." btn="Sozlash" onClick={() => void Native.requestBattery().catch(() => undefined)} />}
        </Box>
      )}

      <Box>
        <Head
          icon="clock"
          title="Hozir nima bilan bandsiz?"
          sub={`${PHONE ? `Kun davomida so'rab turadi (${p.wake}–${p.sleep})` : "Bosh sahifada turadi"}. Javobingizga mos sunnatni ko'rsatadi.`}
          on={c.ask.on}
          onChange={(v) =>
            set((s) => {
              s.care.ask.on = v;
            })
          }
        />
        {c.ask.on && PHONE && (
          <div class="set-row wrap">
            <Seg
              value={c.ask.every}
              options={[
                [60, "1 soatda"],
                [120, "2 soatda"],
              ]}
              onChange={(v) =>
                set((s) => {
                  s.care.ask.every = v;
                })
              }
            />
            <button class="btn sm ghost" onClick={() => void Care.sample({ kind: "ask" })}>
              Namuna
            </button>
          </div>
        )}
      </Box>

      {PHONE && (
        <Box>
          <Head
            icon="phone"
            title="Ijtimoiy tarmoq nazorati"
            sub="Uzoq o'tirib qolsangiz ogohlantiradi va bo'sh vaqt haqidagi sunnatni eslatadi."
            on={c.social.on}
            onChange={(v) =>
              set((s) => {
                s.care.social.on = v;
              })
            }
          />
          {c.social.on && (
            <>
              {st && !st.usage && (
                <Need
                  text="Telefon sozlamasida Ihyo'ga ruxsat bering («Foydalanish ma'lumotlariga kirish»). Ilova faqat qaysi dastur qancha ochiq turganini biladi, ichida nima borligini ko'rmaydi."
                  btn="Ochish"
                  onClick={() => void Care.openSettings({ what: "usage" }).catch(() => undefined)}
                />
              )}
              <div class="set-row wrap">
                <small>Necha daqiqa uzluksiz o'tirilganda</small>
                <Seg
                  value={c.social.limit}
                  options={[
                    [15, "15"],
                    [30, "30"],
                    [45, "45"],
                    [60, "60"],
                  ]}
                  onChange={(v) =>
                    set((s) => {
                      s.care.social.limit = v;
                    })
                  }
                />
              </div>
              {apps.map((a) => (
                <div key={a.pkg} class="set-row">
                  <div class="grow">
                    <b>{a.name}</b>
                    {st?.usage && <small>{a.today >= 30000 ? `Bugun ${hm(a.today)}` : "Bugun ochilmagan"}</small>}
                  </div>
                  <Toggle
                    on={chosen(a.pkg)}
                    label={a.name}
                    onChange={(v) =>
                      set((s) => {
                        const cur = apps.filter((x) => chosen(x.pkg)).map((x) => x.pkg);
                        s.care.social.apps = v ? [...cur, a.pkg] : cur.filter((x) => x !== a.pkg);
                      })
                    }
                  />
                </div>
              ))}
              {st && !apps.length && <p class="small faint" style="padding:6px 0 14px">Telefonda ma'lum ijtimoiy tarmoq ilovalari topilmadi.</p>}
            </>
          )}
        </Box>
      )}

      {PHONE && (
        <Box>
          <Head
            icon="pin"
            title="Uy va ishxona"
            sub="Belgilangan joyga yaqinlashganingizda o'sha joyning sunnatini eslatadi."
            on={c.places.on}
            onChange={(v) =>
              set((s) => {
                s.care.places.on = v;
              })
            }
          />
          {c.places.on && (
            <>
              {st && st.location === "none" && <Need text="Turgan joyingizni bilish uchun joylashuvga ruxsat bering." btn="Ruxsat" onClick={askLocation} />}
              {st && st.location === "near" && <Need text="«Aniq joylashuv»ni yoqing: taxminiy joylashuv bilan uyga yaqinlashganingizni bilib bo'lmaydi." btn="Yoqish" onClick={askLocation} />}
              {st && st.location === "use" && <Need text="Ilova yopiq turganda ham ishlashi uchun keyingi oynada «Doim ruxsat berish»ni tanlang." btn="Ruxsat" onClick={askLocation} />}
              {st && !st.gps && <Need text="Telefonda joylashuv o'chirilgan." btn="Yoqish" onClick={() => void Care.openSettings({ what: "gps" }).catch(() => undefined)} />}
              {places.map((x) => (
                <div key={x.id} class="set-row">
                  <button class="grow pl" onClick={() => setEdit(x)}>
                    <div class="li-ic plain">
                      <Icon n={kindById[x.kind]?.icon || "pin"} s={19} />
                    </div>
                    <div class="grow">
                      <b>{kindById[x.kind]?.title || "Joy"}</b>
                      <small>{x.r} metr yaqinlashganda</small>
                    </div>
                  </button>
                  <button class="btn sm ghost" onClick={() => void Care.sample({ kind: `place:${x.kind}` })}>
                    Namuna
                  </button>
                </div>
              ))}
              <button class="set-row add" onClick={() => setEdit("new")}>
                <div class="li-ic">
                  <Icon n="plus" s={20} />
                </div>
                <b class="grow">{places.length ? "Yana joy qo'shish" : "Xaritada belgilash"}</b>
              </button>
              <p class="small faint" style="padding:4px 0 14px">
                Joylar faqat shu telefonda saqlanadi. Yaqinlashishni telefonning o'zi kuzatadi, shuning uchun eslatma bir necha daqiqa kechikishi mumkin.
              </p>
            </>
          )}
        </Box>
      )}

      <Box>
        <Head
          icon="heart"
          title="Silai rahm"
          sub="Uzoq gaplashmagan qarindoshingizdan hol-ahvol so'rashni eslatadi."
          on={c.kin.on}
          onChange={(v) =>
            set((s) => {
              s.care.kin.on = v;
            })
          }
        />
        {c.kin.on && (
          <>
            {PHONE && (
              <div class="set-row">
                <label class="grow" for="kin-vaqt">
                  <b>Vaqti</b>
                </label>
                <input
                  id="kin-vaqt"
                  class="input"
                  type="time"
                  value={c.kin.time}
                  onInput={(e) =>
                    set((s) => {
                      s.care.kin.time = (e.target as HTMLInputElement).value || s.care.kin.time;
                    })
                  }
                />
                <button class="btn sm ghost" onClick={() => void Care.sample({ kind: "kin" })}>
                  Namuna
                </button>
              </div>
            )}
            {c.kin.people.map((x) => (
              <KinRow key={x.id} p={x} due={due.includes(x.id)} onEdit={() => setPerson(x)} />
            ))}
            <button class="set-row add" onClick={() => setPerson("new")}>
              <div class="li-ic">
                <Icon n="plus" s={20} />
              </div>
              <b class="grow">Yaqinimni qo'shish</b>
            </button>
            {!c.kin.people.length && PHONE && <p class="small faint" style="padding:4px 0 14px">Ro'yxat bo'sh turganda har yakshanba umumiy eslatma keladi.</p>}
          </>
        )}
      </Box>

      {edit && PHONE && (
        <MapPicker
          place={edit === "new" ? undefined : edit}
          locate={!!st && st.location !== "none" && st.gps}
          onClose={() => setEdit(null)}
          onSave={(x) => {
            void savePlaces([...places.filter((y) => y.id !== x.id), x]);
            toast(`${kindById[x.kind].title} belgilandi`);
          }}
          onDelete={edit === "new" ? undefined : () => void savePlaces(places.filter((y) => y.id !== edit.id))}
        />
      )}
      {person && <KinSheet p={person === "new" ? undefined : person} onClose={() => setPerson(null)} />}
    </div>
  );
}

export function KinRow({ p, due, onEdit }: { p: Kin; due: boolean; onEdit?: () => void }) {
  const body = (
    <>
      <b>{p.name}</b>
      <small class={due ? "due" : ""}>{p.last ? `Oxirgi marta ${agoText(daysAgo(p.last))}` : "Hali belgilanmagan"}</small>
    </>
  );
  return (
    <div class="set-row">
      {onEdit ? (
        <button class="grow" style="text-align:left" onClick={onEdit}>
          {body}
        </button>
      ) : (
        <div class="grow">{body}</div>
      )}
      {p.tel && (
        <button class="icon-btn" onClick={() => call(p.tel!)} aria-label={`${p.name}: qo'ng'iroq qilish`}>
          <Icon n="call" s={19} />
        </button>
      )}
      <button
        class={`btn sm ${due ? "" : "line"}`}
        onClick={() => {
          talked(p.id);
          toast("Belgilandi. Alloh qabul qilsin");
        }}
      >
        Gaplashdim
      </button>
    </div>
  );
}

function KinSheet({ p, onClose }: { p?: Kin; onClose: () => void }) {
  const [name, setName] = useState(p?.name || "");
  const [tel, setTel] = useState(p?.tel || "");
  const [days, setDays] = useState(p?.days || 7);
  const save = () => {
    const x: Kin = { id: p?.id || uid(), name: name.trim(), tel: tel.trim() || undefined, days, last: p?.last || 0 };
    set((s) => {
      const l = s.care.kin.people;
      const i = l.findIndex((y) => y.id === x.id);
      if (i >= 0) l[i] = x;
      else l.push(x);
    });
    onClose();
  };
  return (
    <Sheet title={p ? "Yaqinim" : "Yaqinimni qo'shish"} icon="heart" onClose={onClose}>
      {PHONE && isNative && (
        <button
          class="btn line block"
          style="margin-bottom:14px"
          onClick={async () => {
            const r = await Care.pickContact().catch(() => null);
            if (r?.name) setName(r.name);
            if (r?.tel) setTel(r.tel);
          }}
        >
          <Icon n="users" s={18} /> Kontaktlardan tanlash
        </button>
      )}
      <label class="field">
        <span>Kim</span>
        <input class="input" value={name} placeholder="Masalan, ammam" onInput={(e) => setName((e.target as HTMLInputElement).value)} />
      </label>
      <label class="field" style="margin-top:12px">
        <span>Telefon raqami (ixtiyoriy)</span>
        <input class="input" type="tel" inputMode="tel" value={tel} onInput={(e) => setTel((e.target as HTMLInputElement).value)} />
      </label>
      <div class="field" style="margin-top:12px">
        <span>Qancha vaqtda bir gaplashasiz</span>
        <Seg value={days} options={RHYTHMS} onChange={setDays} />
      </div>
      <button class="btn block" style="margin-top:18px" disabled={!name.trim()} onClick={save}>
        Saqlash
      </button>
      {p && (
        <button
          class="btn ghost block"
          style="margin-top:10px;color:var(--danger);background:var(--danger-soft)"
          onClick={() => {
            set((s) => {
              s.care.kin.people = s.care.kin.people.filter((y) => y.id !== p.id);
            });
            onClose();
          }}
        >
          Ro'yxatdan olib tashlash
        </button>
      )}
    </Sheet>
  );
}
