/** Bosh sahifadagi «Bir kun» kartochkasi: kun qayerda to'xtagan bo'lsa, o'sha sahna ko'rinadi */
import { useStore } from "../lib/store";
import { LiveArt } from "../live";
import { Stage } from "../ui/stage";
import { ctxOf } from "./index";
import { route } from "./story";

export function KunCard() {
  const st = useStore((s) => s);
  const { at, runs } = st.kun;
  const steps = route(ctxOf(st));
  const i = steps.findIndex((s) => s.id === at);
  const going = i > 0;
  const end = at === "yakun";
  const s = going ? steps[i] : steps[0];
  const who = st.profile.gender === "m" ? "Bir mo'minning kuni" : "Bir mo'minaning kuni";
  return (
    <Stage class="bleed">
      <LiveArt k={going ? s.k : "bomdod-sunnati"} tall fps={40} />
      <div class="stage-t">
        <h3>{who}</h3>
        <p>{going ? `Siz «${s.title}» sahnasida to'xtagansiz. Kun davom etadi.` : end ? "Kun yakunlandi. Xulosasini ko'ring yoki yangisini boshlang." : runs ? "Yangi kun, yangi tanlovlar. Bu safar boshqacha yashab ko'ring." : "Uyg'onishdan uxlashgacha: tahorat, masjid yo'li, savdo, qo'shni. Hammasini o'z qo'lingiz bilan bajarasiz."}</p>
        {going && (
          <div class="kun-meter" style="margin:12px 0 0">
            <i style={`width:${(i / (steps.length - 1)) * 100}%`} />
          </div>
        )}
        <a class="btn block light" href="#bir-kun" style="margin-top:14px">
          {going ? "Davom ettirish" : end ? "Xulosani ko'rish" : "Kunni boshlash"}
        </a>
      </div>
    </Stage>
  );
}
