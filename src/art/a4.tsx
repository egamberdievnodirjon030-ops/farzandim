/** Hadis lavhalari 4/4: oila, safar, mehnat, ilm, juma, ro'za, sadaqa, salomatlik, tabiat va duolar */
import { WARM, FRESH, DUSK, DARK, Moon, Sun, Palm, House, Masjid, Lamp, Bowl, Cup, Jug, Well, Camel, Cat, Bird, Rain, Tree, Target, Arrow, Stall, Rahl } from "../scenes";
import { A, Anvil, Ar, Book, Bottle, Bubble, Cloth, Coin, Comb, Bee, Date1, Dog, Dome, Dots, Drop, Fish, Flame, Flower, Floor, Footprint, G, Gate, Glow, Heart, Hourglass, Key, Land, Leaf, Lock, Mat, Num, Pill, Q, Rise, Road, Sandal, Sandals, Shield, Spark, Sprout, sv, T, Tent, Thorn, Wisp } from "./kit";
import type { Art } from "./types";

const GR = "#135e48";
const GOLD = "#c9a24d";
const BROWN = "#8a4f1f";
const LIGHT = "#f3d27e";
const DAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];

/** Kichik hafta qatori; hl — yoritiladigan kunlar va ularning bosqichi */
const MiniWeek = ({ x, y, hl, w = 24, dark }: { x: number; y: number; hl: [number, number][]; w?: number; dark?: boolean }) => (
  <g>
    {DAYS.map((d, i) => {
      const bx = x - (w * 7 + 18) / 2 + i * (w + 3);
      const h = hl.find(([k]) => k === i);
      return (
        <g key={d}>
          <rect x={bx} y={y} width={w} height={w * 0.86} rx={5} fill={dark ? "#1d4a3c" : "#fff"} opacity={dark ? 1 : 0.75} />
          <T x={bx + w / 2} y={y + w * 0.58} t={d} s={w * 0.36} c={dark ? "#8fb5a6" : "#7e918a"} />
          {h && (
            <Q s={h[1]}>
              <rect x={bx} y={y} width={w} height={w * 0.86} rx={5} fill={dark ? LIGHT : GR} />
              <T x={bx + w / 2} y={y + w * 0.58} t={d} s={w * 0.36} c={dark ? "#0b2a22" : "#fff"} />
            </Q>
          )}
        </g>
      );
    })}
  </g>
);
/** Sigir, qo'chqor, tovuq va tuxum (juma soatlari) */
const Cow = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-20 0V-14Q-22 -26 -10 -26H12Q20 -26 22 -20L30 -22Q34 -20 32 -14L24 -12V0H20V-10H-14V0Z" fill="#8a6a52" />
    <path d="M26 -22l2 -6M31 -21l4 -4" stroke="#e3d6c0" stroke-width="1.6" stroke-linecap="round" />
    <path d="M-6 -24q4 6 10 2" stroke="#f2e8d8" stroke-width="3" fill="none" />
    <path d="M-20 -18q-6 4 -4 12" stroke="#8a6a52" stroke-width="1.6" fill="none" />
  </g>
);
const Ram = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-12 0V-8M8 0V-8" stroke="#5a4a3c" stroke-width="2.4" />
    {[-12, -5, 2, 9].map((cx) => (
      <circle key={cx} cx={cx} cy={-13} r={6} fill="#efe6d4" />
    ))}
    <circle cx="-2" cy="-18" r="7" fill="#f4ecdc" />
    <path d="M12 -16Q20 -18 20 -10Q18 -6 14 -8Z" fill="#5a4a3c" />
    <path d="M14 -18q6 -6 2 -10" stroke="#a88c6c" stroke-width="2.4" fill="none" stroke-linecap="round" />
  </g>
);
const Hen = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-10 -4Q-12 -14 -2 -16Q4 -22 8 -16Q10 -10 6 -4Q0 0 -10 -4Z" fill="#c98a4a" />
    <path d="M-10 -8l-6 -6 2 8z" fill="#a46a32" />
    <path d="M4 -21l2 -3 2 3" fill="#d0645a" />
    <path d="M9 -16l3 1 -3 1z" fill="#e3a43a" />
    <path d="M-2 -3v4M2 -3v4" stroke="#e3a43a" stroke-width="1.2" />
  </g>
);
/** Qimmatbaho tosh */
const Gem = ({ x, y, s = 1, c = "#5fb3a0" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-10 -6L-5 -12H5L10 -6L0 8Z" fill={c} />
    <path d="M-10 -6H10M-5 -12L-2 -6L0 8M5 -12L2 -6" stroke="#fff" stroke-width=".8" opacity=".6" fill="none" />
  </g>
);
/** Tog' (Arafa, Hiro) */
const Mount = ({ x, y, w = 120, h = 60, c = "#c9a27a" }: { x: number; y: number; w?: number; h?: number; c?: string }) => (
  <path d={`M${x - w / 2} ${y}L${x - w * 0.18} ${y - h * 0.8}L${x} ${y - h}L${x + w * 0.22} ${y - h * 0.7}L${x + w / 2} ${y}Z`} fill={c} />
);
/** Qorong'i bulut */
const DarkCloud = ({ x, y, s = 1, c = "#3b3f48" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M-26 0a10 10 0 0 1 6-14a13 13 0 0 1 24-6a11 11 0 0 1 18 6a9 9 0 0 1 4 14Z" fill={c} opacity=".92" />
);
/** Yorug' bulut */
const Cloud2 = ({ x, y, s = 1, c = "#ffffff" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M-26 0a10 10 0 0 1 6-14a13 13 0 0 1 24-6a11 11 0 0 1 18 6a9 9 0 0 1 4 14Z" fill={c} />
);
/** Sadaqa qutisi */
const Box = ({ x, y }: { x: number; y: number }) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x="-24" y="-20" width="48" height="22" rx="3" fill={GR} />
    <rect x="-10" y="-22" width="20" height="3" rx="1.5" fill="#0b3a2c" />
  </g>
);
/** Ip tugun */
const Knot = () => (
  <g fill="none" stroke="#a87b4f" stroke-width="4" stroke-linecap="round">
    <path d="M60 80Q120 80 160 70Q200 50 214 76Q224 100 196 102Q170 100 184 72Q200 44 236 66Q260 80 340 80" />
  </g>
);

export const A4: Record<string, Art> = {
  "bolalarga-mehr": {
    bg: "green",
    T: 10,
    alt: "Daraxt shoxidagi uyada jo'jalar og'iz ochib kutadi; ona qush uchib kelib ularni boqadi, ustida yuraklar paydo bo'ladi — rahm qilmaganga rahm qilinmaydi",
    d: () => (
      <>
        <Land k="green" y={130} />
        <Tree x={180} y={132} s={1.3} P={FRESH} />
        <path d="M200 78Q240 74 266 70" stroke="#7a5a3c" stroke-width="4" stroke-linecap="round" />
        <path d="M236 72Q250 86 270 72Q266 64 240 66Z" fill="#9a7650" />
        {[244, 254, 263].map((x, i) => (
          <g key={x}>
            <circle cx={x} cy={64} r={4.2} fill="#e9c46a" />
            <path d={`M${x - 1} ${60}l1 -5 2 5`} fill="#e3a43a" class="v-bob" style={sv({ "--b": "-2px", "--bt": `${0.4 + i * 0.1}s` })} />
          </g>
        ))}
        <G x={286} y={58}>
          <A c="m2" st={sv({ "--mx": "80px", "--my": "-30px" })}>
            <Bird x={0} y={0} s={1.4} c="#6f7f78" flip />
          </A>
        </G>
        <Q s={4} p>
          <Heart x={254} y={40} s={1.1} />
        </Q>
        <Q s={5}>
          <T x={100} y={34} t="rahm qilmaganga" s={12} c={GR} />
          <T x={100} y={50} t="rahm qilinmaydi" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "bolalarga-salom": {
    bg: "day",
    T: 10,
    alt: "Yo'l bo'yidagi kichkina kovushlar ustidan «Assalamu alaykum» pufagi birin-ketin o'tadi, har birida kichik yulduz chaqnaydi — bolalarga ham salom",
    d: () => (
      <>
        <Land k="green" y={120} hills={false} />
        <Road top={108} x0={200} w0={120} w1={220} c="#eadbbd" />
        {[110, 200, 290].map((x, i) => (
          <g key={x}>
            <Sandals x={x} y={136} s={0.7} c={["#1d7a57", "#b8553f", "#2f6f8f"][i]} />
            <Q s={i * 2 + 1} h={i < 2 ? i * 2 + 3 : undefined}>
              <Bubble x={x} y={90} w={110} h={26} ar="السَّلَامُ عَلَيْكُمْ" s={11} />
            </Q>
            <Q s={i * 2 + 2} p>
              <Spark x={x} y={112} s={0.7} />
            </Q>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={36} t="bolalarga ham salom" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "ota-onaga-yaxshilik": {
    bg: "asr",
    T: 11,
    alt: "Ikki keksa daraxt suv bilan sug'oriladi, ular gullaydi; ularning yonidan jannat darvozasi nur sochib ochiladi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Tree x={90} y={130} s={0.9} c1="#9aae8a" c2="#86997a" P={WARM} />
        <Tree x={170} y={130} s={0.75} c1="#9aae8a" c2="#86997a" P={WARM} />
        <Q s={1} h={4}>
          <G x={140} y={58}>
            <Jug x={0} y={0} s={0.9} tilt={-38} c="#b9814f" />
          </G>
          <path d="M122 36Q116 60 120 96" stroke="#7fc0cf" stroke-width="2.4" fill="none" class="v-pour" />
        </Q>
        {[
          [78, 80, 2],
          [104, 74, 2],
          [160, 86, 3],
          [182, 82, 3],
        ].map(([x, y, s], i) => (
          <Q key={i} s={s} p>
            <Flower x={x} y={y + 22} s={0.8} stem={false} />
          </Q>
        ))}
        <Q s={5}>
          <Gate x={310} y={128} w={46} h={72} />
        </Q>
        <Q s={5}>
          <T x={310} y={146} t="jannat yo'li" s={11} c={GR} />
        </Q>
        <Q s={3}>
          <T x={130} y={146} t="qarigan chog'ida" s={10} c={BROWN} />
        </Q>
      </>
    ),
  },
  "ota-onaga-yaxshilik#1": {
    bg: "green",
    T: 11,
    alt: "To'rtta ustun birin-ketin o'sadi: Ona, Ona, Ona — uchtasi baland, so'ng Ota; har birining ustida yurak",
    d: () => (
      <>
        <Land k="green" y={132} hills={false} />
        {(
          [
            ["Ona", 1, 70],
            ["Ona", 2, 70],
            ["Ona", 3, 70],
            ["Ota", 5, 44],
          ] as [string, number, number][]
        ).map(([t, s, h], i) => {
          const x = 110 + i * 60;
          return (
            <g key={i}>
              <Q s={s}>
                <g class="v-fill">
                  <rect x={x - 16} y={124 - h} width={32} height={h} rx={8} fill={t === "Ona" ? "#1d7a57" : GOLD} />
                </g>
                <T x={x} y={142} t={t} s={11} c={GR} />
              </Q>
              <Q s={s + 1} p>
                <Heart x={x} y={124 - h - 12} s={0.9} />
              </Q>
            </g>
          );
        })}
        <Q s={1}>
          <T x={200} y={20} t="yaxshi muomalaga eng haqli" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "silai-rahm": {
    bg: "green",
    T: 11,
    alt: "Uch qarindosh uyini tok novdasi tutashtirib o'sadi; novdada mevalar pishib, rizq va umr barakasi nur bo'lib yonadi",
    d: () => (
      <>
        <Land k="green" y={128} />
        <House x={20} y={128} w={66} h={42} P={FRESH} />
        <House x={166} y={128} w={66} h={42} P={FRESH} />
        <House x={312} y={128} w={66} h={42} P={FRESH} />
        <path d="M54 82Q120 40 200 82Q280 40 346 82" stroke="#6a9a4f" stroke-width="3.4" fill="none" stroke-linecap="round" class="v-draw" style={sv({ "--len": 340 })} />
        {[
          [100, 62, 3],
          [140, 60, 3],
          [260, 60, 4],
          [300, 62, 4],
        ].map(([x, y, s], i) => (
          <Q key={i} s={s} p>
            <Leaf x={x} y={y} r={-30} c="#6a9a4f" />
            <circle cx={x + 4} cy={y + 6} r={3} fill="#7b4a8f" />
            <circle cx={x + 9} cy={y + 8} r={3} fill="#8a5a9f" />
            <circle cx={x + 6} cy={y + 12} r={3} fill="#7b4a8f" />
          </Q>
        ))}
        <Q s={5} p>
          <Pill x={130} y={26} w={84} h={22} t="keng rizq" s={11} c={GR} tc="#fff" />
        </Q>
        <Q s={6} p>
          <Pill x={270} y={26} w={100} h={22} t="barakali umr" s={11} c={GOLD} tc="#fff" />
        </Q>
      </>
    ),
  },
  "ulovga-minish-duosi": {
    bg: "asr",
    T: 11,
    alt: "Tuya yonida uch so'z birin-ketin paydo bo'ladi: oyoq uzangida «Bismillah», o'tirgach «Alhamdulillah», so'ng «Subhanallazi saxxoro lana haza»",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Camel x={190} y={128} s={1.6} />
        <Q s={1} p>
          <Pill x={80} y={40} w={96} h={26} ar="بِسْمِ اللَّهِ" s={12} />
        </Q>
        <Q s={3} p>
          <Pill x={320} y={40} w={110} h={26} ar="الْحَمْدُ لِلَّهِ" s={12} />
        </Q>
        <Q s={5} p>
          <Pill x={200} y={142} w={220} h={24} ar="سُبْحَانَ الَّذِي سَخَّرَ لَنَا هَٰذَا" s={11} c={GR} tc="#fff" />
        </Q>
      </>
    ),
  },
  "safar-duosi": {
    bg: "dawn",
    T: 11,
    alt: "Tong: uch marta «Allohu akbar» yozuvi chiqadi va karvon uzoq safarga yo'lga tushadi",
    d: () => (
      <>
        <Sun x={330} y={92} r={14} c="#f7c66c" rays />
        <Land k="dawn" y={128} />
        <Palm x={40} y={128} s={0.7} P={WARM} />
        {[1, 2, 3].map((n) => (
          <Q key={n} s={n} p>
            <Pill x={20 + n * 90} y={30} w={84} h={24} ar="اللَّهُ أَكْبَرُ" s={11} c={GR} tc="#fff" />
          </Q>
        ))}
        <Q s={4}>
          <g class="v-walk" style={sv({ "--w": "14s", "--x0": "-60px", "--x1": "260px" })}>
            <Camel x={60} y={128} s={0.8} walk />
            <Camel x={110} y={128} s={0.7} walk saddle="#b8553f" />
          </g>
        </Q>
        <Q s={5}>
          <T x={200} y={60} t="birr va taqvo so'rab" s={11} c={BROWN} />
        </Q>
      </>
    ),
  },
  "payshanba-safar": {
    bg: "asr",
    T: 10,
    alt: "Hafta kunlari orasida payshanba yoritiladi va shu kuni karvon yo'lga chiqadi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <MiniWeek x={200} y={14} hl={[[3, 1]]} w={28} />
        <Q s={2}>
          <g class="v-walk" style={sv({ "--w": "12s", "--x0": "-80px", "--x1": "360px" })}>
            <Camel x={40} y={128} s={0.8} walk />
            <Camel x={90} y={128} s={0.7} walk saddle="#b8553f" />
          </g>
        </Q>
        <Q s={3}>
          <T x={200} y={66} t="payshanba — safar kuni" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "manzilga-tushish": {
    bg: "night",
    T: 10,
    alt: "Tunda yangi manzilda tikilgan chodir ustida himoya gumbazi paydo bo'ladi; atrofdagi tutunlar yaqinlasha olmaydi",
    d: () => (
      <>
        <Dots n={34} y1={70} />
        <Moon x={340} y={30} r={9} />
        <Land k="night" y={128} />
        <Camel x={290} y={128} s={0.7} c="#5a4a3c" saddle="#1d4a3c" />
        <Tent x={180} y={128} s={1.3} c="#6b5a46" c2="#4f4134" />
        <Q s={1}>
          <Ar x={170} y={30} t="أَعُوذُ بِكَلِمَاتِ اللَّهِ التَّامَّاتِ" s={15} c={LIGHT} />
        </Q>
        <Q s={2} p>
          <Dome x={180} y={128} r={80} c={LIGHT} o={0.9} />
        </Q>
        <Q s={3} h={6}>
          <Wisp x={60} y={96} s={0.9} />
          <Wisp x={310} y={70} s={0.8} />
        </Q>
        <Q s={5}>
          <T x={60} y={146} t="hech narsa zarar bermaydi" s={10} c={LIGHT} a="start" />
        </Q>
      </>
    ),
  },
  "safardan-qaytish": {
    bg: "asr",
    T: 11,
    alt: "Safardan qaytgan tuya to'g'ri masjidga keladi; masjid oldida joynamoz yorishadi — avval ikki rakat",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Masjid x={250} y={128} s={0.7} P={WARM} />
        <G x={100} y={128}>
          <A c="m1" st={sv({ "--mx": "-160px" })}>
            <Camel x={0} y={0} s={0.9} />
          </A>
        </G>
        <Q s={3}>
          <Glow x={250} y={132} r={40} o={0.35} />
        </Q>
        <Mat x={250} y={146} w={90} />
        <Q s={4} p>
          <Pill x={250} y={40} w={84} h={24} t="2 rakat" s={12} c={GR} tc="#fff" />
        </Q>
        <Q s={2}>
          <T x={90} y={40} t="avval masjidga" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "baland-past-zikr": {
    bg: "day",
    T: 11,
    alt: "Tuya tepalikka ko'tarilganda «Allohu akbar», cho'qqidan pastga tushganda «Subhanalloh» yozuvi chiqadi",
    d: () => (
      <>
        <Land k="green" y={132} hills={false} />
        <path d="M-10 132L40 132Q120 132 200 66Q280 132 360 132L410 132V160H-10Z" fill="#d9c7a2" />
        <Q s={1} h={2}>
          <Camel x={70} y={132} s={0.8} />
        </Q>
        <Q s={2} h={4}>
          <G x={140} y={108} r={-24}>
            <Camel x={0} y={0} s={0.8} />
          </G>
          <Bubble x={120} y={46} w={104} h={26} ar="اللَّهُ أَكْبَرُ" s={12} />
          <path d="M80 112L120 84" stroke={GR} stroke-width="2" stroke-dasharray="3 3" />
        </Q>
        <Q s={4}>
          <G x={268} y={112} r={22}>
            <Camel x={0} y={0} s={0.8} />
          </G>
          <Bubble x={300} y={46} w={110} h={26} ar="سُبْحَانَ اللَّهِ" s={12} />
          <path d="M280 84L320 112" stroke={GOLD} stroke-width="2" stroke-dasharray="3 3" />
        </Q>
        <T x={100} y={148} t="ko'tarilsa — takbir" s={10} c={GR} />
        <T x={300} y={148} t="tushsa — tasbeh" s={10} c={BROWN} />
      </>
    ),
  },
  "yol-haqqi": {
    bg: "day",
    T: 11,
    alt: "Yo'l bo'ylab besh belgi birin-ketin yonadi: ko'zni tiyish, ozor bermaslik, salomga javob, yaxshilikka buyurish, yomonlikdan qaytarish",
    d: () => (
      <>
        <Land k="green" y={112} hills={false} />
        <path d="M-10 118Q200 104 410 118V160H-10Z" fill="#eadbbd" />
        {(
          [
            [50, "ko'zni tiyish"],
            [125, "ozor bermaslik"],
            [200, "salomga javob"],
            [275, "yaxshilikka"],
            [350, "yomonlikdan"],
          ] as [number, string][]
        ).map(([x, t], i) => (
          <Q key={x} s={i + 1} p>
            <circle cx={x} cy={70} r={20} fill="#fff" />
            {i === 0 && <path d={`M${x - 10} 68q10 9 20 0M${x - 7} 72l-2 4M${x} 74v4M${x + 7} 72l2 4`} stroke={GR} stroke-width="2" fill="none" stroke-linecap="round" />}
            {i === 1 && <Shield x={x} y={76} s={0.5} />}
            {i === 2 && <Bubble x={x} y={68} w={28} h={16} t="…" s={11} c="#e6efe9" />}
            {i === 3 && <Heart x={x} y={72} s={1.1} />}
            {i === 4 && (
              <g>
                <Thorn x={x} y={74} s={0.5} />
                <path d={`M${x - 11} ${59}L${x + 11} ${81}`} stroke="#b8553f" stroke-width="2.4" stroke-linecap="round" />
              </g>
            )}
            <T x={x} y={106} t={t} s={9} c={GR} />
          </Q>
        ))}
        <Q s={6}>
          <T x={200} y={30} t="yo'lning haqqi" s={13} c={BROWN} />
        </Q>
      </>
    ),
  },
  "qol-mehnati": {
    bg: "asr",
    T: 10,
    alt: "Sandon ustida bolg'a urilib uchqunlar sachraydi, sovut halqalari birin-ketin tizilib boradi — o'z qo'l mehnatidan yeyish",
    d: () => (
      <>
        <Floor rug={false} />
        <Anvil x={170} y={118} s={1.6} />
        <g class="v-swing" style={sv({ "transform-origin": "236px 96px", "--a0": "-30deg", "--a1": "6deg", "--st": ".6s" })}>
          <path d="M236 96L196 78" stroke="#8a6440" stroke-width="4" stroke-linecap="round" />
          <rect x="186" y="68" width="14" height="20" rx="2" fill="#5f6663" transform="rotate(24 193 78)" />
        </g>
        {[0, 1, 2].map((i) => (
          <G key={i} x={174 + i * 8} y={84}>
            <g class="v-float" style={sv({ "--f": ".9s", "--rise": "-18px", "--fx": `${(i - 1) * 10}px`, "animation-delay": `${-i * 0.3}s` })}>
              <circle r="1.8" fill="#ffbf47" />
            </g>
          </G>
        ))}
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <Q key={i} s={i + 1}>
            <circle cx={280 + (i % 3) * 16} cy={70 + Math.floor(i / 3) * 14} r={7} fill="none" stroke="#8a9590" stroke-width="2.6" />
          </Q>
        ))}
        <Q s={4}>
          <T x={110} y={36} t="o'z qo'l mehnati —" s={12} c={GR} />
          <T x={110} y={52} t="eng yaxshi taom" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "savdoda-halollik": {
    bg: "asr",
    T: 10,
    alt: "Rasta peshtaxtasida mahsulotning aybi ochiq ko'rsatiladi — kichik yoriq belgilanadi; so'ng savdo ustida baraka uchqunlari ko'payadi",
    d: () => (
      <>
        <Land k="sand" y={132} hills={false} />
        <Stall x={170} y={132} P={WARM} c1="#1d7a57" c2="#f4ead6" scales />
        <g transform="translate(300 132)">
          <path d="M-18 0Q-24 -16 -12 -26H12Q24 -16 18 0Z" fill="#c4865a" />
          <rect x="-12" y="-30" width="24" height="5" rx="2" fill="#9c6232" />
        </g>
        <Q s={2}>
          <path d="M298 112l4 6 -3 5 4 6" stroke="#5a3a20" stroke-width="1.6" fill="none" />
          <circle cx="301" cy="120" r="11" fill="none" stroke="#b8553f" stroke-width="2" stroke-dasharray="3 2" />
        </Q>
        <Q s={3} p>
          <Bubble x={300} y={56} w={110} h={24} t="aybi shu yerda" s={10.5} />
        </Q>
        {[4, 5, 6].map((s, i) => (
          <Q key={s} s={s}>
            <Spark x={130 + i * 40} y={30 + (i % 2) * 10} s={0.8} d={-i * 0.4} />
          </Q>
        ))}
        <Q s={5}>
          <T x={200} y={148} t="rost so'z — savdoga baraka" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "savdoda-halollik#1": {
    bg: "asr",
    T: 10,
    alt: "Don uyumining ustki qatlami ko'tarilib, ostidagi ho'llangan don ochiladi — kim aldasa, u bizdan emas",
    d: () => (
      <>
        <Land k="sand" y={132} hills={false} />
        <path d="M120 132Q200 60 280 132Z" fill="#6f8a8f" />
        <path d="M150 132Q200 96 250 132" fill="#5a7479" />
        <g class="x3">
          <path d="M120 132Q200 60 280 132Q200 112 120 132Z" fill="#e3c37a" />
        </g>
        <Q s={3}>
          <G x={200} y={40}>
            <A c="m3" st={sv({ "--my": "40px" })}>
              <path d="M-46 18Q0 -18 46 18Z" fill="#e3c37a" />
            </A>
          </G>
          {[176, 196, 218].map((x) => (
            <Drop key={x} x={x} y={118} s={0.7} c="#9cc5d0" />
          ))}
        </Q>
        <Q s={5}>
          <T x={200} y={22} t="kim aldasa, u bizdan emas" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "savdoda-yumshoqlik": {
    bg: "masjid",
    T: 10,
    alt: "Qarz o'rami yonida qum soat; muddat nuqtalari qo'shilib uzaytiriladi va ustida yurak paydo bo'ladi — yumshoq kishiga Alloh rahm qilsin",
    d: () => (
      <>
        <Floor rug={false} />
        <g transform="translate(110 110)">
          <rect x="-26" y="-34" width="52" height="40" rx="3" fill="#f4e6c4" />
          <path d="M-18 -24h36M-18 -16h30M-18 -8h36" stroke="#8a6a3e" stroke-width="1.2" opacity=".7" />
          <rect x="-30" y="-38" width="60" height="6" rx="3" fill="#d9c08f" />
          <rect x="-30" y="4" width="60" height="6" rx="3" fill="#d9c08f" />
        </g>
        <Hourglass x={200} y={118} s={1.3} />
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <g key={i}>
            {i < 3 ? (
              <circle cx={250 + i * 18} cy={96} r={5} fill={GR} />
            ) : (
              <Q s={i - 1} p>
                <circle cx={250 + i * 18} cy={96} r={5} fill={GOLD} />
              </Q>
            )}
          </g>
        ))}
        <Q s={2}>
          <T x={304} y={78} t="muddat uzaytirildi" s={10} c={GR} />
        </Q>
        <Q s={6} p>
          <Heart x={200} y={40} s={1.4} />
        </Q>
        <Q s={6}>
          <T x={200} y={146} t="sotishda, olishda, talabda — yumshoqlik" s={10.5} c={GR} />
        </Q>
      </>
    ),
  },
  "ishchi-haqqi": {
    bg: "noon",
    T: 9,
    alt: "Mehnat qurolida ter tomchisi hali qurimay turib, tanga yetib keladi — ishchiga haqini teri qurimasdan bering",
    d: () => (
      <>
        <Sun x={330} y={30} r={12} c="#f7d27a" rays />
        <Land k="sand" y={128} />
        <g transform="translate(150 128)">
          <path d="M-30 0L-24 -22H24L30 0Z" fill="#b98a4a" />
          <path d="M-26 -12H26M-14 -22L-12 0M0 -22V0M14 -22L12 0" stroke="#8a6440" stroke-width="1.1" />
          <path d="M-16 -22Q-16 -34 -4 -36H14" stroke="#8a6440" stroke-width="3" fill="none" />
        </g>
        <G x={160} y={88}>
          <g class="v-shrink" style={sv({ "--k": 0.3, "--o2": "50% 50%" })}>
            <Drop x={0} y={0} s={1.5} c="#8fc4cf" />
          </g>
        </G>
        <G x={196} y={96}>
          <A c="m2" st={sv({ "--mx": "160px", "--my": "-30px" })}>
            <Coin x={0} y={0} r={8} />
          </A>
        </G>
        <Q s={3}>
          <T x={260} y={70} t="teri qurimasdan" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "ilm-yoli": {
    bg: "green",
    T: 11,
    alt: "Ochiq kitobdan boshlangan nurli yo'l izlar bo'ylab cho'zilib jannat darvozasiga yetadi — ilm yo'li jannat yo'lini oson qiladi",
    d: () => (
      <>
        <Land k="green" y={128} />
        <Book x={60} y={120} s={1.2} glow />
        <path d="M90 118Q200 90 300 112" stroke={GOLD} stroke-width="4" fill="none" stroke-linecap="round" class="v-draw" style={sv({ "--len": 220 })} />
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <Q key={i} s={i + 1}>
            <Footprint x={110 + i * 30} y={112 - Math.sin((i / 5) * Math.PI) * 12} s={0.8} flip={i % 2 === 1} />
          </Q>
        ))}
        <Gate x={330} y={128} w={40} h={64} />
        <Q s={6}>
          <T x={200} y={32} t="jannatga yo'l oson bo'ladi" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "ilm-duosi": {
    bg: "masjid",
    T: 10,
    alt: "Kitoblar birin-ketin bir-birining ustiga qo'yilib, ilm minorasi o'sadi; ustida «Robbi zidniy 'ilma» duosi yonadi",
    d: () => (
      <>
        <Floor rug={false} />
        {["#135e48", "#b8553f", "#c9a24d", "#2f6f8f", "#1d7a57"].map((c, i) => (
          <Q key={c} s={i + 1} p>
            <g transform={`translate(${200 + (i % 2 ? 4 : -4)} ${120 - i * 12})`}>
              <rect x="-34" y="-11" width="68" height="11" rx="2" fill={c} />
              <rect x="-30" y="-9" width="60" height="2" fill="#fff" opacity=".35" />
            </g>
          </Q>
        ))}
        <Q s={6}>
          <Glow x={200} y={60} r={40} o={0.3} />
        </Q>
        <Q s={6} p>
          <Ar x={200} y={40} t="رَبِّ زِدْنِي عِلْمًا" s={24} c={GR} />
        </Q>
        <Q s={2}>
          <T x={84} y={70} t="foydali ilm" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  istixora: {
    bg: "night",
    T: 11,
    alt: "Tun: joynamoz oldida yo'l ikkiga ayriladi; ikki rakat va duodan so'ng yo'llardan biri ustiga yo'l ko'rsatuvchi nur tushadi",
    d: () => (
      <>
        <Dots n={30} y1={60} />
        <Land k="night" y={110} hills={false} />
        <path d="M200 150V112L150 84M200 112L250 84" stroke="#2d5b4c" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round" />
        <Mat x={200} y={148} w={90} c="#1d4a3c" c2={LIGHT} />
        <Q s={1}>
          <Pill x={80} y={30} w={90} h={22} t="2 rakat" s={11} c="#1d4a3c" tc={LIGHT} />
        </Q>
        <Q s={2}>
          <Pill x={320} y={30} w={90} h={22} t="istixora duosi" s={10} c="#1d4a3c" tc={LIGHT} />
        </Q>
        <Q s={4}>
          <path d="M226 -10L270 -10L262 86L236 86Z" fill="#ffe7a8" opacity=".25" />
          <path d="M200 112L250 84" stroke={LIGHT} stroke-width="4" stroke-linecap="round" />
          <Spark x={252} y={80} s={1} />
        </Q>
      </>
    ),
  },
  "bosh-vaqt": {
    bg: "green",
    T: 10,
    alt: "Oqib turgan qum soat yonida ikki qimmatbaho tosh — «sog'liq» va «bo'sh vaqt» — yorishadi: ko'pchilik ularning qadriga yetmaydi",
    d: () => (
      <>
        <Land k="green" y={130} hills={false} />
        <Hourglass x={200} y={128} s={2} />
        <Q s={1} p>
          <Gem x={100} y={80} s={2} />
        </Q>
        <Q s={2} p>
          <Gem x={300} y={80} s={2} c="#e3a43a" />
        </Q>
        <Q s={1}>
          <T x={100} y={120} t="sog'liq" s={12} c={GR} />
        </Q>
        <Q s={2}>
          <T x={300} y={120} t="bo'sh vaqt" s={12} c={GR} />
        </Q>
        <Q s={4}>
          <T x={200} y={22} t="ikki ne'mat — qadriga yeting" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "kuchli-mumin": {
    bg: "day",
    T: 9,
    alt: "Shamol esadi: zaif qamish egilib ketadi, mustahkam xurmo esa tik turadi — kuchli mo'min Allohga suyukliroq, ikkisida ham yaxshilik bor",
    d: () => (
      <>
        <Land k="green" y={128} />
        {[30, 60, 90].map((y, i) => (
          <g key={y} class="v-walk" style={sv({ "--w": `${2.6 + i * 0.4}s`, "--x0": "-80px", "--x1": "420px", "animation-delay": `${-i}s` })}>
            <path d={`M0 ${y}q20 -6 40 0t40 0`} stroke="#b5ccc4" stroke-width="2" fill="none" stroke-linecap="round" />
          </g>
        ))}
        <Palm x={150} y={128} s={1} P={FRESH} />
        <g transform="translate(280 128)">
          <g class="v-bend" style={sv({ "--a": "24deg", "--st": "2s" })}>
            <path d="M0 0Q2 -40 4 -70M6 0Q8 -30 14 -54" stroke="#8fae6a" stroke-width="2.6" fill="none" />
            <path d="M4 -70q-6 -6 0 -12q6 6 0 12z" fill="#a88c5c" />
          </g>
        </g>
        <Q s={2}>
          <T x={150} y={146} t="kuchli mo'min" s={11} c={GR} />
          <T x={280} y={146} t="zaif mo'min" s={11} c="#7a6a4a" />
        </Q>
        <Q s={4}>
          <T x={300} y={30} t="ikkisida ham yaxshilik bor" s={10} c={BROWN} />
        </Q>
      </>
    ),
  },
  "kuchli-mumin#1": {
    bg: "day",
    T: 9,
    alt: "Kamondan otilgan o'q nishonga qarab uchadi va nishon markaziga tegadi — kamondan otishni o'rganinglar",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        <Target x={320} y={128} s={1.2} P={FRESH} />
        <path d="M40 60Q60 84 40 108" stroke="#8a6440" stroke-width="4" fill="none" stroke-linecap="round" />
        <path d="M40 60L40 108" stroke="#d5c4a4" stroke-width="1" />
        <Arrow x={70} y={82} />
        <Arrow x={70} y={82} d={-0.9} />
        <Q s={3}>
          <T x={170} y={36} t="kamondan otinglar" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "juma-tayyorgarlik": {
    bg: "masjid",
    T: 11,
    alt: "Juma kuni to'rt odob birin-ketin: g'usl tomchilari, xushbo'ylik, masjidga erta borish va xutbani jim tinglash",
    d: () => (
      <>
        <Floor rug={false} />
        <MiniWeek x={200} y={10} hl={[[4, 1]]} w={22} />
        {(
          [
            [70, "g'usl"],
            [160, "xushbo'ylik"],
            [250, "erta borish"],
            [340, "jim tinglash"],
          ] as [number, string][]
        ).map(([x, t], i) => (
          <Q key={x} s={i + 2} p>
            <circle cx={x} cy={76} r={26} fill="#fff" opacity=".9" />
            {i === 0 && (
              <g>
                <Drop x={x - 8} y={76} s={1} />
                <Drop x={x + 6} y={70} s={1.2} />
                <Drop x={x + 2} y={86} s={0.8} />
              </g>
            )}
            {i === 1 && <Bottle x={x} y={92} s={1} />}
            {i === 2 && (
              <g>
                <Masjid x={x} y={88} s={0.18} P={WARM} />
                <Footprint x={x - 10} y={96} s={0.7} />
                <Footprint x={x + 2} y={92} s={0.7} flip />
              </g>
            )}
            {i === 3 && (
              <g>
                <path d={`M${x - 8} 92V70H${x + 2}V62H${x + 10}V92Z`} fill="#8a6440" />
                <circle cx={x - 14} cy={64} r={6} fill="none" stroke={GR} stroke-width="1.6" />
                <path d={`M${x - 18} 64h8`} stroke={GR} stroke-width="1.6" />
              </g>
            )}
            <T x={x} y={118} t={t} s={10} c={GR} />
          </Q>
        ))}
      </>
    ),
  },
  "juma-tayyorgarlik#1": {
    bg: "gold",
    T: 12,
    alt: "Juma soatlari: birinchi soatda kelgan — tuya, ikkinchisi — sigir, uchinchisi — qo'chqor, to'rtinchisi — tovuq, beshinchisi — tuxum qurbon qilgandek",
    d: () => (
      <>
        <Land k="sand" y={124} hills={false} />
        <path d="M30 132H370" stroke="#c9ab80" stroke-width="2" />
        {[
          [60, <Camel x={60} y={124} s={0.9} />],
          [135, <Cow x={135} y={124} s={1.1} />],
          [205, <Ram x={205} y={124} s={1.2} />],
          [270, <Hen x={270} y={124} s={1.3} />],
          [330, <ellipse cx={330} cy={116} rx={6} ry={8} fill="#f4ecdc" stroke="#d5c4a4" />],
        ].map(([x, el], i) => (
          <g key={i}>
            <Q s={i + 1} p>
              {el}
            </Q>
            <Q s={i + 1}>
              <Num x={x as number} y={142} n={i + 1} r={7} c={i === 0 ? GOLD : GR} />
            </Q>
          </g>
        ))}
        <Q s={1}>
          <T x={200} y={26} t="qanchalik erta — shunchalik katta" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "kahf-surasi": {
    bg: "night",
    T: 11,
    alt: "Ikki juma orasida nur yoyi chiziladi: Kahf surasi o'qilgan kitobdan boshlanib, keyingi jumagacha yoritib turadi",
    d: () => (
      <>
        <Dots n={30} y1={80} />
        <Land k="night" y={130} hills={false} />
        <Q s={1}>
          <Pill x={60} y={110} w={44} h={22} t="Ju" s={11} c={LIGHT} tc="#0b2a22" />
        </Q>
        <Pill x={340} y={110} w={44} h={22} t="Ju" s={11} c="#1d4a3c" tc={LIGHT} />
        <path d="M60 96Q200 -10 340 96" stroke="#f3c76a" stroke-width="5" fill="none" stroke-linecap="round" class="v-draw" style={sv({ "--len": 340 })} />
        <Rahl x={200} y={130} s={1.2} P={DARK} />
        <Q s={1}>
          <Ar x={200} y={84} t="الْكَهْف" s={18} c={LIGHT} />
        </Q>
        <Q s={6}>
          <T x={340} y={138} t="keyingi juma" s={10} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "kahf-surasi#1": {
    bg: "night",
    T: 11,
    alt: "Tog' g'ori og'zida o'nta nur birin-ketin yonadi; tashqaridagi qorong'i tuman ularga yetib kelib tarqab ketadi — o'n oyat himoyasi",
    d: () => (
      <>
        <Dots n={24} y1={50} />
        <path d="M-10 150L40 60L120 30L220 26L320 50L410 120V160H-10Z" fill="#1d3b31" />
        <path d="M150 150Q150 74 200 70Q250 74 250 150Z" fill="#07140f" />
        {Array.from({ length: 10 }, (_, i) => {
          const a = Math.PI + (i * Math.PI) / 9;
          return (
            <Q key={i} s={1 + Math.floor(i / 2)} p>
              <circle cx={+(200 + Math.cos(a) * 66).toFixed(1)} cy={+(140 + Math.sin(a) * 82).toFixed(1)} r={4} fill={LIGHT} />
            </Q>
          );
        })}
        <G x={360} y={100}>
          <A c="m5" st={sv({ "--mx": "50px" })}>
            <g class="x7">
              <DarkCloud x={0} y={0} s={1.3} c="#5b5f66" />
            </g>
          </A>
        </G>
        <Q s={6}>
          <T x={84} y={146} t="o'n oyat — himoya" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "juma-salovat": {
    bg: "masjid",
    T: 10,
    alt: "Juma kuni yerdan ko'plab salovat uchqunlari ko'tarilib, yuqorida yorqin yulduzga qo'shiladi",
    d: () => (
      <>
        <Floor rug={false} />
        <MiniWeek x={200} y={124} hl={[[4, 1]]} w={20} />
        {[80, 140, 200, 260, 320].map((x, i) => (
          <Q key={x} s={i + 1}>
            <Rise x={x} y={110} n={4} h={60} w={20} />
          </Q>
        ))}
        <Q s={5} p>
          <Spark x={200} y={28} s={2} />
        </Q>
        <Q s={2}>
          <Ar x={200} y={72} t="اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ" s={18} c={GR} />
        </Q>
      </>
    ),
  },
  "juma-ijobat-soati": {
    bg: "masjid",
    T: 11,
    alt: "Juma kunining soatlari yoy bo'ylab tizilgan; ulardan biri oltin bo'lib yonadi va joynamoz ustidan duo nuri ko'tariladi — ijobat soati",
    d: () => (
      <>
        <Floor rug={false} />
        {Array.from({ length: 12 }, (_, i) => {
          const a = Math.PI + (i + 0.5) * (Math.PI / 12);
          const x = 200 + Math.cos(a) * 140;
          const y = 118 + Math.sin(a) * 96;
          return <circle key={i} cx={x.toFixed(1)} cy={y.toFixed(1)} r={7} fill={i === 11 ? "#f3d27e" : "#d6e2da"} class={i === 11 ? "v-glow" : undefined} />;
        })}
        <Q s={2}>
          <Rise x={200} y={100} n={5} h={50} w={20} />
        </Q>
        <Mat x={200} y={140} w={110} />
        <Q s={3}>
          <T x={200} y={70} t="bir soat borki —" s={12} c={GR} />
          <T x={200} y={88} t="so'ralgan beriladi" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "juma-ijobat-soati#1": {
    bg: "dusk",
    T: 11,
    alt: "Asrdan keyin quyosh botishga yaqinlashadi; kunning oxirgi soati oltin chiziq bo'lib yonadi — ijobat soatini shu yerda izlang",
    d: () => (
      <>
        <G x={300} y={100}>
          <A c="m1" st={sv({ "--my": "-30px", "--mx": "-40px" })}>
            <Sun x={0} y={0} r={16} c="#f7b46a" rays />
          </A>
        </G>
        <Land k="dusk" y={124} />
        <path d="M40 140H360" stroke="#d6a97f" stroke-width="8" stroke-linecap="round" />
        <path d="M300 140H360" stroke={LIGHT} stroke-width="8" stroke-linecap="round" class="v-glow" />
        <T x={60} y={132} t="asr" s={10} c="#7a3f22" />
        <T x={360} y={132} t="shom" s={10} c="#7a3f22" />
        <Q s={3}>
          <T x={150} y={40} t="asrdan keyingi oxirgi soat" s={12} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "dushanba-payshanba": {
    bg: "dusk",
    T: 11,
    alt: "Hafta qatorida dushanba va payshanba yonadi; ro'zador holda bitilgan amallar kitobi yuqoriga ko'tariladi",
    d: () => (
      <>
        <Land k="dusk" y={128} />
        <MiniWeek x={200} y={14} hl={[[0, 1], [3, 2]]} w={28} />
        <G x={200} y={110}>
          <A c="m3" st={sv({ "--my": "40px" })}>
            <Book x={0} y={0} s={1.3} glow />
          </A>
        </G>
        <Q s={4}>
          <path d="M200 86V46" stroke="#fff4d6" stroke-width="2" stroke-dasharray="3 4" class="v-flow" />
        </Q>
        <Q s={5}>
          <T x={310} y={90} t="amallar ko'rsatiladi" s={11} c="#fff4d6" />
          <T x={90} y={90} t="ro'zador holda" s={11} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "dushanba-payshanba#1": {
    bg: "dusk",
    T: 10,
    alt: "Dushanba yoritiladi; Hiro tog'i g'orida nur paydo bo'ladi — tug'ilgan va vahiy tushgan kun",
    d: () => (
      <>
        <Land k="dusk" y={128} hills={false} />
        <Mount x={210} y={128} w={240} h={96} c="#a9745a" />
        <path d="M236 84Q236 74 246 74Q256 74 256 84Z" fill="#3d2a20" />
        <MiniWeek x={200} y={10} hl={[[0, 1]]} w={24} />
        <Q s={3}>
          <Glow x={246} y={80} r={18} o={0.6} />
          <Spark x={246} y={78} s={0.8} c="#fff4c8" />
        </Q>
        <Q s={4}>
          <T x={84} y={70} t="tug'ilgan kun" s={11} c="#fff4d6" />
          <T x={84} y={88} t="va vahiy kuni" s={11} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "oq-kunlar": {
    bg: "night",
    T: 12,
    alt: "O'n ikki oy halqasi: har oyda uchtadan ro'za nuqtasi yonib, halqa to'ladi — oyda uch kun butun yil ro'zasidek",
    d: () => (
      <>
        <Dots n={24} y1={60} />
        {Array.from({ length: 12 }, (_, i) => {
          const a = (i / 12) * Math.PI * 2 - Math.PI / 2;
          const x = +(200 + Math.cos(a) * 110).toFixed(1);
          const y = +(76 + Math.sin(a) * 56).toFixed(1);
          return (
            <g key={i}>
              <circle cx={x} cy={y} r={9} fill="#1d4a3c" />
              <Q s={1 + Math.floor(i / 2)}>
                <circle cx={x} cy={y} r={9} fill="#fbefc4" />
                <circle cx={x - 3} cy={y} r={1.4} fill="#c9a24d" />
                <circle cx={x} cy={y} r={1.4} fill="#c9a24d" />
                <circle cx={x + 3} cy={y} r={1.4} fill="#c9a24d" />
              </Q>
            </g>
          );
        })}
        <T x={200} y={72} t="3 kun" s={16} c={LIGHT} />
        <Q s={7}>
          <T x={200} y={92} t="= butun yil" s={12} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "oq-kunlar#1": {
    bg: "night",
    T: 10,
    alt: "Tun osmonida uch to'lin oy birin-ketin chiqadi: 13, 14 va 15-kunlar — oq kunlar",
    d: () => (
      <>
        <Dots n={36} y1={100} />
        <Land k="night" y={130} />
        {[13, 14, 15].map((n, i) => (
          <g key={n}>
            <Q s={i * 2 + 1} p>
              <circle cx={110 + i * 90} cy={62} r={26} fill="#fbefc4" opacity=".12" class="a-glow" />
              <circle cx={110 + i * 90} cy={62} r={16} fill="#fbefc4" />
              <circle cx={104 + i * 90} cy={58} r={3} fill="#efe0a8" />
              <circle cx={116 + i * 90} cy={68} r={2.2} fill="#efe0a8" />
            </Q>
            <Q s={i * 2 + 1}>
              <T x={110 + i * 90} y={112} t={String(n)} s={14} c={LIGHT} />
            </Q>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={146} t="oq kunlar" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  saharlik: {
    bg: "predawn",
    T: 10,
    alt: "Saharda chiroq yonida dasturxon: kosa, xurmo va suv; ustida baraka uchqunlari chaqnaydi, ufq asta yorishadi",
    d: () => (
      <>
        <Dots n={30} y1={60} />
        <Floor dark rug={false} />
        <Lamp x={330} y={118} s={1.2} />
        <Cloth x={190} y={126} w={190} c="#2c4a3e" b={GOLD} />
        <Bowl x={170} y={124} s={1} steam />
        <Date1 x={214} y={120} s={1.5} />
        <Date1 x={226} y={123} s={1.5} />
        <Cup x={250} y={128} s={0.9} />
        {[0, 1, 2].map((i) => (
          <Q key={i} s={i * 2 + 2}>
            <Spark x={150 + i * 40} y={84 - (i % 2) * 10} s={0.8} c="#fff4c8" />
          </Q>
        ))}
        <Q s={3}>
          <T x={120} y={40} t="saharlikda baraka bor" s={13} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "iftorni-tezlatish": {
    bg: "dusk",
    T: 10,
    alt: "Quyosh ufq ortiga botishi bilan xurmo darhol likopchadan olinadi — iftorni shoshiltirish yaxshilikdir",
    d: () => (
      <>
        <G x={280} y={112}>
          <A c="v-rise" st={sv({ "--ry": "-40px" })}>
            <Sun x={0} y={0} r={16} c="#f79a5a" />
          </A>
        </G>
        <Land k="dusk" y={118} hills={false} />
        <Cloth x={160} y={134} w={170} c="#f4ead6" />
        <Bowl x={130} y={132} s={0.8} />
        <ellipse cx="190" cy="130" rx="18" ry="4.6" fill="#c49a6c" />
        <Date1 x={184} y={126} s={1.5} />
        <g class="x5">
          <Date1 x={196} y={126} s={1.5} />
        </g>
        <Q s={5} p>
          <Pill x={300} y={40} w={92} h={24} t="darhol!" s={12} c={GR} tc="#fff" />
        </Q>
        <Q s={6}>
          <T x={120} y={40} t="iftorni shoshiltiring" s={12} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "iftorni-tezlatish#1": {
    bg: "dusk",
    T: 11,
    alt: "Iftor tartibi: avval ho'l xurmo, u bo'lmasa quruq xurmo, u ham bo'lmasa bir necha qultum suv",
    d: () => (
      <>
        <Land k="dusk" y={128} hills={false} />
        <Q s={1} p>
          <circle cx={90} cy={80} r={30} fill="#fff4e6" />
          <Date1 x={84} y={80} s={2.4} c="#c2702e" />
          <Date1 x={98} y={86} s={2.2} c="#b2622a" />
          <T x={90} y={130} t="ho'l xurmo" s={11} c="#fff4d6" />
        </Q>
        <Q s={3} p>
          <T x={150} y={86} t="→" s={20} c="#fff4d6" />
          <circle cx={210} cy={80} r={30} fill="#fff4e6" />
          <Date1 x={204} y={80} s={2.4} c="#5a2a12" />
          <Date1 x={218} y={86} s={2.2} c="#6b3316" />
          <T x={210} y={130} t="quruq xurmo" s={11} c="#fff4d6" />
        </Q>
        <Q s={5} p>
          <T x={270} y={86} t="→" s={20} c="#fff4d6" />
          <circle cx={330} cy={80} r={30} fill="#fff4e6" />
          <Cup x={330} y={98} s={1.1} />
          <T x={330} y={130} t="bir qultum suv" s={11} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "iftor-berish": {
    bg: "dusk",
    T: 10,
    alt: "Iftor likopchasi qo'shni uyga yetib boradi; ikki uy ustida bir xil yulduz yonadi — ro'zadorning ajridan hech narsa kamaymaydi",
    d: () => (
      <>
        <Land k="dusk" y={128} />
        <House x={22} y={128} w={84} h={52} P={DUSK} lit />
        <House x={294} y={128} w={84} h={52} P={DUSK} lit />
        <G x={276} y={120}>
          <A c="m2" st={sv({ "--mx": "-170px" })}>
            <Bowl x={0} y={0} s={0.6} steam />
            <Date1 x={12} y={-6} s={1.2} />
          </A>
        </G>
        <Q s={4} p>
          <Spark x={64} y={50} s={1.3} />
          <Spark x={336} y={50} s={1.3} />
        </Q>
        <Q s={4}>
          <T x={200} y={70} t="=" s={22} c="#fff4d6" />
          <T x={200} y={34} t="ajr teng, kamaymaydi" s={12} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "mavsumiy-rozalar": {
    bg: "gold",
    T: 11,
    alt: "Arafot tog'i ustida ikki halqa — o'tgan va kelgusi yil — yorishadi; yonida Ashuro uchun bitta halqa",
    d: () => (
      <>
        <Land k="sand" y={130} hills={false} />
        <Mount x={150} y={130} w={170} h={56} c="#d0ae84" />
        <Q s={1}>
          <T x={150} y={146} t="Arafa" s={11} c={BROWN} />
        </Q>
        <Q s={2} p>
          <circle cx={120} cy={44} r={20} fill="none" stroke={GR} stroke-width="4" />
          <T x={120} y={48} t="o'tgan" s={8.5} c={GR} />
        </Q>
        <Q s={3} p>
          <circle cx={180} cy={44} r={20} fill="none" stroke={GOLD} stroke-width="4" />
          <T x={180} y={48} t="keyingi" s={8.5} c={BROWN} />
        </Q>
        <Q s={5} p>
          <circle cx={320} cy={70} r={20} fill="none" stroke={GR} stroke-width="4" />
          <T x={320} y={74} t="o'tgan" s={8.5} c={GR} />
          <T x={320} y={120} t="Ashuro" s={11} c={BROWN} />
        </Q>
      </>
    ),
  },
  "mavsumiy-rozalar#1": {
    bg: "green",
    T: 11,
    alt: "O'ttiz yashil bo'lak — Ramazon — halqani deyarli to'ldiradi; Shavvolning olti oltin bo'lagi qo'shilib, halqa butun yilga aylanadi",
    d: () => (
      <>
        <Land k="green" y={136} hills={false} />
        {Array.from({ length: 36 }, (_, i) => {
          const a = (i / 36) * Math.PI * 2 - Math.PI / 2;
          const x = +(200 + Math.cos(a) * 52).toFixed(1);
          const y = +(74 + Math.sin(a) * 52).toFixed(1);
          return (
            <g key={i}>
              <circle cx={x} cy={y} r={4} fill="#d6e2da" />
              <Q s={i < 30 ? 1 + Math.floor(i / 8) : 5 + Math.floor((i - 30) / 3)}>
                <circle cx={x} cy={y} r={4} fill={i < 30 ? GR : GOLD} />
              </Q>
            </g>
          );
        })}
        <Q s={1}>
          <T x={80} y={70} t="Ramazon · 30" s={11} c={GR} />
        </Q>
        <Q s={5}>
          <T x={326} y={70} t="+ Shavvol · 6" s={11} c={BROWN} />
        </Q>
        <Q s={7} p>
          <T x={200} y={80} t="butun yil" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "kunlik-sadaqa": {
    bg: "asr",
    T: 10,
    alt: "Yarim xurmo sadaqa qilinadi; olov tillari qalqon ortida chekinib so'nadi — yarim xurmo bilan bo'lsa ham saqlaning",
    d: () => (
      <>
        <Land k="sand" y={130} hills={false} />
        <G x={300} y={130}>
          <g class="v-shrink" style={sv({ "--k": 0.2 })}>
            <Flame x={-14} y={0} s={1.6} c="#d9503a" c2="#f08a3c" />
            <Flame x={14} y={0} s={1.3} c="#d9503a" c2="#f08a3c" />
          </g>
        </G>
        <Q s={2} p>
          <Shield x={230} y={104} s={1.2} />
        </Q>
        <Q s={1} p>
          <g transform="translate(120 96)">
            <path d="M0 -8A10 7 0 0 0 0 8Z" fill="#7b3f1d" />
            <path d="M0 -8V8" stroke="#c98a4a" stroke-width="2" />
          </g>
        </Q>
        <Q s={1}>
          <T x={120} y={60} t="yarim xurmo" s={12} c={BROWN} />
        </Q>
        <Box x={120} y={132} />
        <Q s={4}>
          <T x={200} y={26} t="bo'lsa ham — saqlaydi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "kunlik-sadaqa#1": {
    bg: "asr",
    T: 11,
    alt: "Hamyondan tangalar sadaqaga chiqadi, lekin hamyon to'laligicha qoladi; yonida kamtar nihol zinapoyalardan yuqoriga ko'tariladi — izzat oshadi",
    d: () => (
      <>
        <Land k="sand" y={132} hills={false} />
        <g transform="translate(110 128)">
          <path d="M-26 0Q-34 -26 -12 -34H12Q34 -26 26 0Z" fill="#8a5a32" />
          <path d="M-12 -34Q0 -42 12 -34" stroke="#5a3a20" stroke-width="3" fill="none" />
          <path d="M-10 -30H10" stroke="#d9a93e" stroke-width="2" />
        </g>
        {[1, 2, 3].map((s) => (
          <G key={s} x={110} y={88}>
            <A c={`m${s}`} st={sv({ "--mx": "50px", "--my": "14px" })}>
              <g class={`x${s + 1}`}>
                <Coin x={-60 + s * 16} y={-10} r={6} />
              </g>
            </A>
          </G>
        ))}
        <Q s={4}>
          <T x={110} y={146} t="kamaymaydi" s={11} c={GR} />
        </Q>
        <path d="M220 132V112H260V92H300V72H340V132Z" fill="#e3c597" />
        <Q s={5} h={6}>
          <Sprout x={240} y={112} s={1} />
        </Q>
        <Q s={6}>
          <Sprout x={320} y={72} s={1.4} />
          <Spark x={330} y={30} s={0.8} />
          <T x={300} y={26} t="izzat oshadi" s={11} c={BROWN} />
        </Q>
      </>
    ),
  },
  "hayvonlarga-mehr": {
    bg: "asr",
    T: 11,
    alt: "Quduqdan kovushga suv to'ldirilib, chanqagan itga yetkaziladi; it suv ichadi va ustida mag'firat nuri yonadi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Well x={100} y={128} s={1} P={WARM} />
        <G x={240} y={130}>
          <A c="m2" st={sv({ "--mx": "-120px", "--my": "-20px" })}>
            <Sandal x={0} y={0} s={1.3} />
            <ellipse cx="-2" cy="-12" rx="3" ry="5" fill="#7fc0cf" />
          </A>
        </G>
        <Dog x={300} y={130} s={1.2} />
        <Q s={4} p>
          <Heart x={300} y={72} s={1.2} />
        </Q>
        <Q s={4}>
          <T x={220} y={36} t="Alloh qadrladi va mag'firat qildi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "daraxt-ekish": {
    bg: "green",
    T: 11,
    alt: "Ko'chat o'sib mevali daraxtga aylanadi; qushlar kelib mevasidan yeydi, mushuk soyasida dam oladi — har bir yeyilgan meva sadaqa",
    d: () => (
      <>
        <Land k="green" y={128} />
        <g class="v-grow">
          <Tree x={200} y={130} s={1.2} P={FRESH} />
        </g>
        {[
          [180, 74],
          [214, 66],
          [228, 84],
          [190, 92],
        ].map(([x, y], i) => (
          <Q key={i} s={3}>
            <circle cx={x} cy={y} r={3.4} fill="#d0645a" />
          </Q>
        ))}
        <Q s={4}>
          <Bird x={240} y={60} s={1.1} />
          <Bird x={160} y={70} s={1} flip />
        </Q>
        <Q s={5}>
          <Cat x={280} y={128} s={0.9} />
        </Q>
        <Q s={5}>
          <T x={80} y={40} t="sadaqa bo'ladi" s={13} c={BROWN} />
        </Q>
      </>
    ),
  },
  "ogriqqa-ruqya": {
    bg: "masjid",
    T: 12,
    alt: "Qizil og'riq to'lqini asta tinchlanib iliq nurga aylanadi; yonida uch «Bismillah» va yetti «A'uzu billahi» nuqtasi birin-ketin yonadi",
    d: () => (
      <>
        <Floor rug={false} />
        <g class="x6">
          <g transform="translate(110 76)">
            <circle r="16" fill="#d0645a" opacity=".5" class="v-pulse" style={sv({ "--p": 1.4, "--pt": ".8s" })} />
            <circle r="8" fill="#d0645a" />
          </g>
        </g>
        <Q s={6}>
          <Glow x={110} y={76} r={26} o={0.4} cls="" />
          <circle cx="110" cy="76" r="8" fill="#f3c76a" />
        </Q>
        <T x={290} y={36} t="Bismillah ×3" s={11} c={GR} />
        {[0, 1, 2].map((i) => (
          <g key={i}>
            <circle cx={250 + i * 20} cy={52} r={6} fill="#fff" />
            <Q s={i + 1}>
              <circle cx={250 + i * 20} cy={52} r={6} fill={GR} />
            </Q>
          </g>
        ))}
        <T x={290} y={86} t="A'uzu billahi ×7" s={11} c={GR} />
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <g key={i}>
            <circle cx={230 + i * 20} cy={102} r={6} fill="#fff" />
            <Q s={Math.min(7, 3 + Math.ceil(i / 2))}>
              <circle cx={230 + i * 20} cy={102} r={6} fill={GOLD} />
            </Q>
          </g>
        ))}
      </>
    ),
  },
  davolanish: {
    bg: "green",
    T: 10,
    alt: "Uchta qulf yonida mos kalitlar paydo bo'ladi; kalit tushishi bilan qulflar birin-ketin ochiladi — har dardning davosi bor",
    d: () => (
      <>
        <Land k="green" y={130} hills={false} />
        {[120, 200, 280].map((x, i) => (
          <g key={x}>
            <g class={`x${i * 2 + 2}`}>
              <Lock x={x} y={100} s={2} />
            </g>
            <Q s={i * 2 + 2}>
              <Lock x={x} y={100} s={2} c={GR} open />
            </Q>
            <G x={x - 12} y={116}>
              <A c={`m${i * 2 + 1}`} st={sv({ "--my": "30px" })}>
                <Key x={0} y={0} s={1.1} />
              </A>
            </G>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={36} t="har bir dardning davosi bor" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  sedana: {
    bg: "green",
    T: 10,
    alt: "Moviy-oq sedana guli ochiladi, undan qora urug'lar idishga to'kiladi — o'limdan boshqa har dardga shifo",
    d: () => (
      <>
        <Land k="green" y={130} />
        <Q s={1} p>
          <Flower x={150} y={120} s={2.4} c="#c9d8ef" core="#3d4a6a" />
        </Q>
        <G x={150} y={70}>
          <Q s={2}>
            {[0, 1, 2, 3].map((i) => (
              <g key={i} class="v-fall" style={sv({ "--f": "1.4s", "--fall": "50px", "--fx": `${70 + i * 4}px`, "animation-delay": `${-i * 0.35}s` })}>
                <ellipse cx={0} cy={0} rx="1.6" ry="2.4" fill="#1d1d1d" />
              </g>
            ))}
          </Q>
        </G>
        <g transform="translate(250 130)">
          <path d="M-20 0Q-26 -18 -14 -28H14Q26 -18 20 0Z" fill="#e9dcc0" stroke="#c9ab80" />
          <Q s={3}>
            <ellipse cx="0" cy="-22" rx="12" ry="3" fill="#1d1d1d" />
          </Q>
        </g>
        <Q s={4}>
          <T x={300} y={40} t="har dardga shifo" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  asal: {
    bg: "gold",
    T: 10,
    alt: "Asal mumi kataklari birin-ketin oltin asalga to'ladi, ari atrofda uchadi; yonidagi ko'zachada asal yaltiraydi",
    d: () => (
      <>
        <Land k="sand" y={132} hills={false} />
        <Comb x={110} y={52} cols={5} rows={4} r={11} fill={14} />
        <g class="v-orb" style={sv({ "transform-origin": "300px 74px", "--s": "5s" })}>
          <Bee x={300} y={52} s={1.6} />
        </g>
        <g transform="translate(300 132)">
          <path d="M-20 0Q-26 -20 -14 -30H14Q26 -20 20 0Z" fill="#e9b53f" />
          <rect x="-16" y="-36" width="32" height="7" rx="2" fill="#a46a32" />
          <path d="M-12 -16q12 6 24 0" stroke="#fff" stroke-width="1.4" opacity=".6" fill="none" />
        </g>
        <Q s={6}>
          <T x={300} y={30} t="asal va shirinlik" s={12} c={BROWN} />
        </Q>
      </>
    ),
  },
  "asal#1": {
    bg: "green",
    T: 11,
    alt: "Arilar gullardan uyaga uchib keladi; uyadan uch xil rangdagi asal tomchilari uch idishga tomadi — unda odamlar uchun shifo bor",
    d: () => (
      <>
        <Land k="green" y={130} />
        <Flower x={40} y={130} s={1.2} />
        <Flower x={70} y={134} s={0.9} c="#c9d8ef" />
        <Flower x={360} y={130} s={1.1} c="#f6d0b8" />
        <g transform="translate(200 62)">
          <path d="M-30 0Q-34 -30 0 -36Q34 -30 30 0Q20 10 0 10Q-20 10 -30 0Z" fill="#d9a93e" />
          <path d="M-30 -10H30M-32 -20H32M-26 -30H26" stroke="#b8862a" stroke-width="2" />
          <circle cx="0" cy="0" r="4" fill="#5a3a20" />
        </g>
        {[0, 1, 2].map((i) => (
          <g key={i} class="v-walk" style={sv({ "--w": `${4 + i}s`, "--x0": i % 2 ? "220px" : "-40px", "--x1": "140px", "animation-delay": `${-i * 1.3}s` })}>
            <Bee x={20} y={40 + i * 14} s={1} />
          </g>
        ))}
        {(
          [
            ["#e9b53f", 140],
            ["#b8742a", 200],
            ["#f3d27e", 260],
          ] as [string, number][]
        ).map(([c, x], i) => (
          <g key={c}>
            <Q s={i * 2 + 1}>
              <G x={x} y={86}>
                <g class="v-fall" style={sv({ "--f": "1.4s", "--fall": "22px" })}>
                  <Drop x={0} y={0} s={1} c={c} />
                </g>
              </G>
            </Q>
            <g transform={`translate(${x} 130)`}>
              <path d="M-14 0Q-18 -12 -10 -18H10Q18 -12 14 0Z" fill="#f7f2e6" stroke="#d5c4a4" />
              <Q s={i * 2 + 2}>
                <path d="M-14 -2Q-16 -10 -12 -12H12Q16 -10 14 -2Z" fill={c} />
              </Q>
            </g>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={20} t="unda shifo bor" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "yomgir-duosi": {
    bg: "rain",
    T: 10,
    alt: "Yomg'ir yog'adi, quruq yerda nihollar birin-ketin unib chiqadi; osmonda «Allohumma soyyiban nafi'an» duosi",
    d: () => (
      <>
        <Cloud2 x={120} y={34} s={1.6} c="#eef3f0" />
        <Cloud2 x={290} y={30} s={1.3} c="#eef3f0" />
        <Rain n={40} />
        <Land k="rain" y={124} />
        {[90, 150, 210, 270, 330].map((x, i) => (
          <G key={x} x={x} y={132}>
            <A c={`m${i + 2}`} st={sv({ "--my": "8px" })}>
              <Sprout x={0} y={0} s={0.9} c="#5fa76f" />
            </A>
          </G>
        ))}
        <Q s={1}>
          <Ar x={200} y={70} t="اللَّهُمَّ صَيِّبًا نَافِعًا" s={20} c={GR} />
        </Q>
      </>
    ),
  },
  "yomgir-duosi#1": {
    bg: "rain",
    T: 10,
    alt: "Nurli bulutdan yangi yomg'ir tomchilari yoyilgan matoga tushadi — u Robbisidan yaqinda kelgan",
    d: () => (
      <>
        <Glow x={200} y={44} r={56} c="#fff4c8" o={0.45} cls="" />
        <Cloud2 x={200} y={52} s={1.6} c="#f7f7ef" />
        {[150, 175, 200, 225, 250].map((x, i) => (
          <G key={x} x={x} y={50}>
            <g class="v-fall" style={sv({ "--f": "1.3s", "--fall": "54px", "animation-delay": `${-i * 0.26}s` })}>
              <Drop x={0} y={0} s={0.8} c="#6fb4c8" />
            </g>
          </G>
        ))}
        <Land k="rain" y={124} hills={false} />
        <Cloth x={200} y={122} w={170} />
        <Q s={3}>
          <T x={200} y={146} t="Robbisidan yaqinda kelgan" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "shamol-duosi": {
    bg: "rain",
    T: 9,
    alt: "Kuchli shamol: xurmolar egiladi, shamol chiziqlari o'tadi; uylar ustida himoya qalqoni va xayrini so'rash duosi",
    d: () => (
      <>
        {[24, 50, 76].map((y, i) => (
          <g key={y} class="v-walk" style={sv({ "--w": `${1.8 + i * 0.3}s`, "--x0": "-80px", "--x1": "420px", "animation-delay": `${-i * 0.6}s` })}>
            <path d={`M0 ${y}q20 -6 40 0t40 0`} stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round" opacity=".8" />
          </g>
        ))}
        <Land k="rain" y={128} />
        <House x={170} y={128} w={80} h={48} P={FRESH} />
        {[70, 330].map((x) => (
          <g key={x} transform={`translate(${x} 128)`}>
            <g class="v-bend" style={sv({ "--a": "12deg", "--st": "1.6s" })}>
              <Palm x={0} y={0} s={0.8} P={FRESH} />
            </g>
          </g>
        ))}
        <Q s={2} p>
          <Shield x={210} y={74} s={0.9} />
        </Q>
        <Q s={3}>
          <Ar x={210} y={28} t="اللَّهُمَّ إِنِّي أَسْأَلُكَ خَيْرَهَا" s={15} c={GR} />
        </Q>
      </>
    ),
  },
  "hilol-duosi": {
    bg: "dusk",
    T: 10,
    alt: "Shom osmonida ingichka hilol paydo bo'ladi va nur sochadi; ostida «Allohumma ahlilhu 'alayna bil-yumni val-iman» duosi",
    d: () => (
      <>
        <Land k="dusk" y={128} />
        <Palm x={60} y={128} s={0.8} P={DUSK} />
        <Masjid x={300} y={128} s={0.4} P={DUSK} />
        <Q s={1} p>
          <Glow x={200} y={40} r={22} c="#fff4d6" o={0.35} />
          <Moon x={200} y={40} r={12} thin />
        </Q>
        <Q s={3}>
          <Ar x={200} y={84} t="اللَّهُمَّ أَهِلَّهُ عَلَيْنَا بِالْيُمْنِ وَالْإِيمَانِ" s={15} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "gam-tashvish-duosi": {
    bg: "night",
    T: 10,
    alt: "Qorong'i bulutlar ikki tomonga surilib, ortidan yorug' oy chiqadi; ostida g'am-tashvishdan panoh so'rash duosi",
    d: () => (
      <>
        <Dots n={30} y1={90} />
        <Glow x={200} y={56} r={36} c="#fff4c8" o={0.25} cls="" />
        <Moon x={200} y={56} r={18} />
        <G x={120} y={64}>
          <A c="m2" st={sv({ "--mx": "70px" })}>
            <DarkCloud x={0} y={0} s={1.8} />
          </A>
        </G>
        <G x={290} y={70}>
          <A c="m2" st={sv({ "--mx": "-80px" })}>
            <DarkCloud x={0} y={0} s={1.6} />
          </A>
        </G>
        <Land k="night" y={130} />
        <Q s={4}>
          <Ar x={200} y={118} t="اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْهَمِّ وَالْحَزَنِ" s={14} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "qiyinchilik-duosi": {
    bg: "night",
    T: 10,
    alt: "Chigal tugun nur ta'sirida yechilib, to'g'ri ipga aylanadi; ostida «La ilaha illallohul-'Aziymul-Haliym» duosi",
    d: () => (
      <>
        <Dots n={24} y1={50} />
        <g class="x3">
          <Knot />
        </g>
        <Q s={3}>
          <path d="M60 80H340" stroke="#d9b07a" stroke-width="4" stroke-linecap="round" />
          <Glow x={200} y={80} r={40} c={LIGHT} o={0.25} cls="" />
        </Q>
        <Q s={2}>
          <Spark x={200} y={70} s={1} />
        </Q>
        <Q s={4}>
          <Ar x={200} y={128} t="لَا إِلَٰهَ إِلَّا اللَّهُ الْعَظِيمُ الْحَلِيمُ" s={16} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "yunus-duosi": {
    bg: "sea",
    T: 11,
    alt: "Tun dengizi tubida katta baliq suzadi, uning ichida kichik nur yonadi; yuqorida «La ilaha illa Anta subhanaka» duosi",
    d: () => (
      <>
        <Dots n={20} y1={30} />
        <path d="M-10 40Q50 34 100 40T200 40T300 40T410 40" stroke="#1d5a5a" stroke-width="2" fill="none" />
        <g class="v-bob" style={sv({ "--b": "-4px", "--bt": "3s" })}>
          <Fish x={200} y={96} s={1.4} c="#1f4a50" />
          <Glow x={196} y={96} r={14} c={LIGHT} o={0.5} />
          <circle cx="196" cy="96" r="3" fill="#fff4c8" />
        </g>
        {[0, 1, 2].map((i) => (
          <G key={i} x={260 + i * 10} y={70}>
            <g class="v-float" style={sv({ "--f": "3s", "--rise": "-30px", "animation-delay": `${-i}s` })}>
              <circle r="2" fill="none" stroke="#6fa5a8" />
            </g>
          </G>
        ))}
        <Q s={2}>
          <Ar x={200} y={30} t="لَا إِلَٰهَ إِلَّا أَنْتَ سُبْحَانَكَ" s={17} c={LIGHT} />
        </Q>
        <Q s={4}>
          <T x={200} y={146} t="albatta ijobat qiladi" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "musibat-duosi": {
    bg: "dusk",
    T: 11,
    alt: "Singan ko'za bo'laklari o'rnida gullab turgan o'simlik o'sadi; «Inna lillahi va inna ilayhi roji'un» — undan yaxshirog'i beriladi",
    d: () => (
      <>
        <Land k="dusk" y={128} hills={false} />
        <Q s={1}>
          <Ar x={200} y={30} t="إِنَّا لِلَّهِ وَإِنَّا إِلَيْهِ رَاجِعُونَ" s={17} c="#fff4d6" />
        </Q>
        <g class="x4">
          <path d="M170 128L176 112L188 116Z" fill="#c4865a" />
          <path d="M196 128L204 104L214 110L210 128Z" fill="#b9814f" />
          <path d="M222 128L226 116L236 120Z" fill="#c4865a" />
        </g>
        <Q s={4} p>
          <g transform="translate(200 128)">
            <path d="M-18 0L-14 -16H14L18 0Z" fill="#c4865a" />
          </g>
          <Sprout x={200} y={112} s={1.6} c="#6fae74" />
          <Flower x={190} y={100} s={0.9} stem={false} />
          <Flower x={214} y={94} s={0.8} stem={false} c="#f6d0b8" />
        </Q>
        <Q s={5}>
          <T x={200} y={146} t="undan yaxshirog'i beriladi" s={11} c="#7a3f22" />
        </Q>
      </>
    ),
  },
  "shukr-sajdasi": {
    bg: "masjid",
    T: 10,
    alt: "Xushxabar o'rami uchib keladi va ochiladi; joynamoz nurlanib, ustida shukr yulduzi yonadi",
    d: () => (
      <>
        <Floor rug={false} />
        <G x={120} y={74}>
          <A c="m1" st={sv({ "--mx": "-120px", "--my": "-30px" })}>
            <g transform="translate(-20 -26)">
              <rect width="40" height="30" rx="2" fill="#f4e6c4" />
              <path d="M6 8h28M6 14h22M6 20h28" stroke="#8a6a3e" stroke-width="1.2" opacity=".7" />
            </g>
            <Spark x={18} y={-30} s={0.7} />
          </A>
        </G>
        <Q s={2}>
          <T x={120} y={100} t="xushxabar" s={12} c={GR} />
        </Q>
        <Q s={3}>
          <Glow x={270} y={122} r={46} o={0.35} />
        </Q>
        <Mat x={270} y={142} w={110} />
        <Q s={4} p>
          <Spark x={270} y={62} s={1.6} />
        </Q>
        <Q s={4}>
          <T x={270} y={36} t="shukr sajdasi" s={13} c={GR} />
        </Q>
      </>
    ),
  },
};
