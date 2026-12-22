/** Mushafga kirish kartochkasi: sham yorug'idagi ochiq kitob, qolgan joydan davom etadi */
import { useStore } from "../lib/store";
import { dkey, today } from "../lib/dates";
import { LiveArt } from "../live";
import { Icon } from "../ui/icons";
import { SUNNAH_QURAN, SURA, suraAt } from "./names";

export function MushafCard({ sid }: { sid?: string }) {
  const { page, read } = useStore((x) => x.quran);
  const n = read[dkey(today())] || 0;
  const own = sid ? SUNNAH_QURAN[sid] : null;
  const fresh = page === 1 && !Object.keys(read).length;
  const resume = `${SURA[suraAt(page) - 1]} surasi, ${page}-sahifa`;
  return (
    <a href={own ? own[0] : "#quron"} class="pcard tap mushaf-card">
      <div class="photo">
        <LiveArt k="m-mushaf-k" still />
      </div>
      <div class="tx row">
        <div class="grow">
          <h3>{own && own[0] !== "#quron" ? own[1] : fresh ? "Qur'on o'qish" : "Qur'onni davom ettirish"}</h3>
          <p class="muted">{own && own[0] !== "#quron" ? "Mushafni ochib, varaqlab o'qing" : fresh ? "Mushafni ochib, varaqlab o'qing" : n ? `${resume} · bugun ${n} sahifa` : resume}</p>
        </div>
        <Icon n="chevron-right" s={20} class="faint" />
      </div>
    </a>
  );
}
