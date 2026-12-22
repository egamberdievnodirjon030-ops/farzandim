import { useEffect, useState } from "preact/hooks";
import { CATEGORIES } from "../data/meta";
import type { CategoryId } from "../data/types";
import { dkey, today } from "../lib/dates";
import { templateDay } from "../lib/planner";
import { go } from "../lib/router";
import { getState, savePlan, setState, useStore } from "../lib/store";
import { LiveArt } from "../live";
import { Scene } from "../scenes";
import { Icon, Logo } from "../ui/icons";
import { Seg } from "../ui/kit";
import { CityList } from "./Settings";

const STEPS = 4;

/** Har qadamning o'z sahnasi */
const Pic = ({ step }: { step: number }) =>
  step === 1 ? <Scene id="home" tod="fajr" key="1" focus={0.75} /> : step === 2 ? <Scene id="masjid" tod="maghrib" key="2" focus={0.75} /> : step === 3 ? <Scene id="day" tod="morning" key="3" focus={0.75} /> : <Scene id="garden" tod="morning" key="4" focus={0.7} />;

export function Onboarding() {
  const [step, setStep] = useState(0);
  const p = useStore((s) => s.profile);
  useEffect(() => window.scrollTo(0, 0), [step]);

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
        <div class="ob-welcome photo shade-b">
          <Scene id="dawn" label="Madinada tong" eager fps={40} />
          <div class="ob-welcome-in on-photo">
            <div class="ob-brand">
              <Logo s={62} />
              <h1>Ihyo</h1>
              <p style="font-size:18px">Sunnatni kundalik hayotga qaytaring</p>
            </div>
            <p class="ar" lang="ar">
              لَقَدْ كَانَ لَكُمْ فِي رَسُولِ اللَّهِ أُسْوَةٌ حَسَنَةٌ
            </p>
            <p class="center" style="font:400 17px/1.5 var(--f-read);margin-top:8px;color:rgba(255,255,255,.94)">
              «Albatta, sizlar uchun Rasulullohda go'zal namuna bor»
              <span class="small" style="display:block;font-family:var(--f-ui);opacity:.8;margin-top:3px">Ahzob surasi, 21-oyat</span>
            </p>
            <button class="btn white block" style="margin-top:28px;min-height:58px;font-size:17px" onClick={() => setStep(1)}>
              Bismillah, boshlaymiz
            </button>
          </div>
        </div>
      </div>
    );

  return (
    <div class="ob">
      <div class="ob-in">
        <div class="ob-pic photo shade-t">
          <Pic step={step} />
          <div class="ob-progress" aria-hidden="true">
            {Array.from({ length: STEPS }, (_, i) => (
              <i key={i} class={i < step ? "on" : ""} />
            ))}
          </div>
        </div>
        <div class="ob-body" key={step}>
        {step === 1 && (
          <>
            <div>
              <h2>Tanishaylik</h2>
              <p class="muted" style="margin-top:6px">Ayrim sunnatlar erkak va ayollar uchun turlicha. To'g'ri tavsiya berish uchun shuni bilishimiz kerak.</p>
            </div>
            <label class="field">
              <span>Ismingiz</span>
              <input
                class="input"
                value={p.name}
                placeholder="Masalan: Abdulloh"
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
                  <div class="grow">
                    <b>{t}</b>
                    <small>{d}</small>
                  </div>
                  {p.gender === v && <Icon n="check" s={20} w={2.6} />}
                </button>
              ))}
            </div>
          </>
        )}

        {step === 2 && (
          <>
            <div>
              <h2>Qayerdasiz?</h2>
              <p class="muted" style="margin-top:6px">
                Namoz vaqtlari shunga qarab hisoblanadi. Tanlangan: <b style="color:var(--text)">{p.cityName}</b>
              </p>
            </div>
            <CityList />
          </>
        )}

        {step === 3 && (
          <>
            <div>
              <h2>Kuningiz qanday o'tadi?</h2>
              <p class="muted" style="margin-top:6px">Birinchi kun rejangizni shu asosda tuzamiz. Keyin xohlagancha o'zgartirasiz.</p>
            </div>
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
          </>
        )}

        {step === 4 && (
          <>
            <div>
              <h2>Nimadan boshlaysiz?</h2>
              <p class="muted" style="margin-top:6px">Yoqqan yo'nalishlarni tanlang, tavsiyalar shunga qarab beriladi. Tanlamasangiz ham bo'ladi.</p>
            </div>
            <div class="pick">
              {CATEGORIES.map((c) => {
                const on = p.focus.includes(c.id);
                return (
                  <button
                    key={c.id}
                    class="cat photo shade-b tap"
                    aria-pressed={on}
                    onClick={() =>
                      setState((s) => {
                        s.profile.focus = on ? s.profile.focus.filter((x) => x !== c.id) : [...s.profile.focus, c.id as CategoryId];
                      })
                    }
                  >
                    <LiveArt k={c.art} still />
                    <span class={`check ${on ? "on" : ""}`}>
                      <Icon n="check" s={15} w={3} />
                    </span>
                    <div class="over" style="text-align:left">
                      <b>{c.name}</b>
                    </div>
                  </button>
                );
              })}
            </div>
          </>
        )}
        </div>

        <div class="ob-foot">
          <button class="btn line" onClick={() => setStep(step - 1)} aria-label="Orqaga">
            <Icon n="chevron-left" s={20} />
          </button>
          {step < STEPS ? (
            <button class="btn grow" onClick={() => setStep(step + 1)}>
              Davom etish
            </button>
          ) : (
            <button class="btn grow" onClick={finish}>
              Kunimni tuzib ber
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
