import { useState } from "preact/hooks";
import { CATEGORIES } from "../data/meta";
import type { CategoryId } from "../data/types";
import { dkey, today } from "../lib/dates";
import { templateDay } from "../lib/planner";
import { go } from "../lib/router";
import { getState, savePlan, setState, useStore } from "../lib/store";
import { Scene } from "../scenes";
import { Icon, Logo } from "../ui/icons";
import { Seg } from "../ui/kit";
import { CityList } from "./Settings";

const STEPS = 4;

export function Onboarding() {
  const [step, setStep] = useState(0);
  const p = useStore((s) => s.profile);

  const finish = () => {
    setState((s) => {
      s.profile.onboarded = true;
    });
    const dk = dkey(today());
    if (!(getState().plans[dk] || []).length) savePlan(dk, templateDay(getState()));
    go("bugun");
  };

  if (step === 0)
    return (
      <div class="ob">
        <div class="ob-welcome">
          <Scene id="dawn" top={30} />
          <div class="ob-logo">
            <Logo s={60} />
          </div>
          <div class="ob-welcome-in">
            <h1>Ihyo</h1>
            <p style="font-size:19px;font-weight:600;margin-top:8px;opacity:.92">Sunnatni kundalik hayotga qaytaring</p>
            <div style="margin:26px 0 8px;padding:18px;border-radius:22px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12)">
              <p class="ar" lang="ar">
                لَقَدْ كَانَ لَكُمْ فِي رَسُولِ اللَّهِ أُسْوَةٌ حَسَنَةٌ
              </p>
              <p class="small" style="opacity:.85;text-align:center;margin-top:4px">
                «Albatta, sizlar uchun Rasulullohda go'zal namuna bor» — Ahzob surasi, 21
              </p>
            </div>
            <div class="col" style="gap:10px;margin-top:18px">
              <div class="row small" style="gap:10px;opacity:.9">
                <Icon n="calendar" s={18} /> Kuningizni rejalang — har ishga mos sunnat topiladi
              </div>
              <div class="row small" style="gap:10px;opacity:.9">
                <Icon n="leaf" s={18} /> Eng oson bajarish yo'li va sahih dalil
              </div>
              <div class="row small" style="gap:10px;opacity:.9">
                <Icon n="lamp" s={18} /> Har kuni bir chiroq — odat shakllanguncha
              </div>
            </div>
            <button class="btn white block" style="margin-top:24px;height:56px;font-size:16px" onClick={() => setStep(1)}>
              Bismillah, boshlaymiz <Icon n="arrow-right" s={19} />
            </button>
          </div>
        </div>
      </div>
    );

  return (
    <div class="ob">
      <div class="ob-in">
        <div class="ob-progress" aria-hidden="true">
          {Array.from({ length: STEPS }, (_, i) => (
            <i key={i} class={i < step ? "on" : ""} />
          ))}
        </div>

        {step === 1 && (
          <div class="col" style="gap:18px;animation:rise .5s var(--ease) both" key={1}>
            <h2>Tanishaylik</h2>
            <p class="muted">Ilova sizga ism bilan murojaat qiladi. Jins esa ayrim sunnatlarni to'g'ri ko'rsatish uchun kerak (masalan, juma g'usli va masjidga jamoat bilan borish).</p>
            <label class="field">
              <span>Ismingiz</span>
              <input
                class="input"
                value={p.name}
                placeholder="Masalan: Abdulloh"
                autoFocus
                onInput={(e) =>
                  setState((s) => {
                    s.profile.name = (e.target as HTMLInputElement).value;
                  })
                }
              />
            </label>
            <div class="col" style="gap:10px">
              {(
                [
                  ["m", "Erkak", "Aka, uka, ota"],
                  ["f", "Ayol", "Opa, singil, ona"],
                ] as ["m" | "f", string, string][]
              ).map(([v, t, d]) => (
                <button
                  key={v}
                  class={`choice ${p.gender === v ? "on" : ""}`}
                  onClick={() =>
                    setState((s) => {
                      s.profile.gender = v;
                    })
                  }
                >
                  <div class="li-ic">
                    <Icon n="users" s={21} />
                  </div>
                  <div class="grow">
                    <b>{t}</b>
                    <small>{d}</small>
                  </div>
                  {p.gender === v && <Icon n="check" s={20} w={2.6} />}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === 2 && (
          <div class="col" style="gap:14px;animation:rise .5s var(--ease) both" key={2}>
            <h2>Qayerdasiz?</h2>
            <p class="muted">Namoz vaqtlari va kun rejasi shunga qarab hisoblanadi. Hozir: <b>{p.cityName}</b></p>
            <CityList />
          </div>
        )}

        {step === 3 && (
          <div class="col" style="gap:16px;animation:rise .5s var(--ease) both" key={3}>
            <h2>Kuningiz qanday o'tadi?</h2>
            <p class="muted">Shu asosda birinchi «namunaviy kun» tuziladi — keyin xohlaganingizcha o'zgartirasiz.</p>
            <div class="row">
              <label class="field grow">
                <span>Odatda uyg'onaman</span>
                <input
                  class="input"
                  type="time"
                  value={p.wake}
                  onInput={(e) =>
                    setState((s) => {
                      s.profile.wake = (e.target as HTMLInputElement).value || s.profile.wake;
                    })
                  }
                />
              </label>
              <label class="field grow">
                <span>Uxlayman</span>
                <input
                  class="input"
                  type="time"
                  value={p.sleep}
                  onInput={(e) =>
                    setState((s) => {
                      s.profile.sleep = (e.target as HTMLInputElement).value || s.profile.sleep;
                    })
                  }
                />
              </label>
            </div>
            <div class="field">
              <span>Kunduzi asosan</span>
              <Seg
                value={p.life}
                options={[
                  ["ish", "Ishlayman"],
                  ["oqish", "O'qiyman"],
                  ["uy", "Uydaman"],
                ]}
                onChange={(v) =>
                  setState((s) => {
                    s.profile.life = v;
                  })
                }
              />
            </div>
          </div>
        )}

        {step === 4 && (
          <div class="col" style="gap:14px;animation:rise .5s var(--ease) both" key={4}>
            <h2>Nimadan boshlaysiz?</h2>
            <p class="muted">Qaysi yo'nalishlarni birinchi tiriltirmoqchisiz? Tavsiyalar shunga qarab beriladi. (Ixtiyoriy)</p>
            <div class="chips" style="flex-wrap:wrap;overflow:visible;margin:0;padding:0">
              {CATEGORIES.map((c) => {
                const on = p.focus.includes(c.id);
                return (
                  <button
                    key={c.id}
                    class={`chip ${on ? "on" : ""}`}
                    onClick={() =>
                      setState((s) => {
                        s.profile.focus = on ? s.profile.focus.filter((x) => x !== c.id) : [...s.profile.focus, c.id as CategoryId];
                      })
                    }
                  >
                    <Icon n={c.icon} s={15} /> {c.name}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <div class="ob-foot">
          <button class="btn ghost" onClick={() => setStep(step - 1)} aria-label="Orqaga">
            <Icon n="chevron-left" s={20} />
          </button>
          {step < STEPS ? (
            <button class="btn grow" onClick={() => setStep(step + 1)}>
              Davom etish <Icon n="arrow-right" s={18} />
            </button>
          ) : (
            <button class="btn grow" onClick={finish}>
              <Icon n="check" s={18} w={2.4} /> Kunimni tuzib ber
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
