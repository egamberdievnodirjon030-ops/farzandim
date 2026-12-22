/** «Hozir nima bilan bandsiz?» — javobga mos sunnat */
import { ANSWERS, answerAct, answerName, answersAt, mine } from "../data/care";
import { byId } from "../data/index";
import { dkey, today } from "../lib/dates";
import { back, go, sunnahHref } from "../lib/router";
import { useStore } from "../lib/store";
import { Icon } from "../ui/icons";
import { SunnahRow } from "../ui/timeline";
import { NowCard } from "./Today";

const hour = () => new Date().getHours();

/** Oltita ehtimoli ko'p javob (bosh sahifada) */
export function AskChips() {
  const life = useStore((s) => s.profile.life);
  const h = hour();
  return (
    <div class="asks">
      {answersAt(h, life).map((id) => (
        <a key={id} class="tap" href={`#hozir-${id}`}>
          <Icon n={answerAct(id, h).icon} s={21} />
          {answerName[id]}
        </a>
      ))}
    </div>
  );
}

export function Now({ act }: { act?: string }) {
  const { life, gender } = useStore((s) => s.profile);
  const h = hour();
  const a = act && answerName[act] ? answerAct(act, h) : null;
  const dk = dkey(today());
  if (!a) {
    const likely = answersAt(h, life);
    const all = [...likely, ...ANSWERS.map(([id]) => id).filter((id) => !likely.includes(id))];
    return (
      <div class="page">
        <div class="topbar">
          <button class="icon-btn" onClick={() => back("bugun")} aria-label="Orqaga">
            <Icon n="chevron-left" s={20} />
          </button>
          <h1>Hozir nima bilan bandsiz?</h1>
        </div>
        <p class="muted">Tanlang, shu ishning sunnatini ko'rsataman.</p>
        <div class="asks" style="margin-top:16px">
          {all.map((id) => (
            <a key={id} class="tap" href={`#hozir-${id}`}>
              <Icon n={answerAct(id, h).icon} s={21} />
              {answerName[id]}
            </a>
          ))}
        </div>
      </div>
    );
  }
  const list = mine(a.sunnahs, gender, h);
  // har kuni boshqasi birinchi turadi
  const first = new Date().getDate() % list.length;
  const order = [...list.slice(first), ...list.slice(0, first)];
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => back("bugun")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>{answerName[act!]}</h1>
        <button class="btn sm ghost" onClick={() => go("hozir")}>
          Boshqa ish
        </button>
      </div>
      <NowCard sid={order[0]} dk={dk} k={`x:${order[0]}`} href={sunnahHref(order[0])} />
      {byId[order[0]].tip && <p class="lead" style="margin-top:18px">{byId[order[0]].tip}</p>}
      {order.length > 1 && (
        <section class="section">
          <div class="section-h">
            <h2>Shu paytda yana</h2>
          </div>
          <div class="card" style="padding:5px 16px">
            {order.slice(1).map((s) => (
              <SunnahRow key={s} sid={s} dk={dk} k={`x:${s}`} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
