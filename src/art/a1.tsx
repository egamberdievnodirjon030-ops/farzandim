/** Hadis lavhalari 1/4: tong, poklik, azon va namoz */
import { DARK, FRESH, Jug, Masjid, Moon, Palm, House, HangLamp, Lamp, Sun, Birds, Camel, WARM, Bowl } from "../scenes";
import { A, Ar, Basin, Beads, Book, Cage, Coin, Cushion, Dome, Door, Dots, Drop, Floor, Footprint, G, Gate, Glow, Heart, Hourglass, Land, Leaf, Mat, Miswak, Pour, Sandal, Scales, Scissors, Shield, Spark, Stone, sv, T, Win, Wisp, Waves } from "./kit";
import type { Art } from "./types";

const GR = "#135e48";
const GOLD = "#c9a24d";

export const A1: Record<string, Art> = {
  "uygonish-duosi": {
    bg: "dawn",
    T: 10,
    alt: "Tun yulduzlari so'nib, Madina tepasida quyosh chiqadi va osmonda «Alhamdulillah» yozuvi paydo bo'ladi",
    d: () => (
      <>
        <rect x="-10" y="-10" width="420" height="170" fill="#0d2c33" opacity="0" class="v-sky" />
        <g class="v-sky" opacity="0">
          <Dots n={30} y1={90} />
          <Moon x={330} y={36} r={9} />
        </g>
        <G x={200} y={0}>
          <A c="m2" st={sv({ "--my": "50px" })}>
            <Sun x={0} y={84} r={15} c="#f7c66c" rays />
          </A>
        </G>
        <Land k="dawn" />
        <House x={36} y={124} w={48} h={34} P={WARM} />
        <House x={306} y={126} w={58} h={40} P={WARM} />
        <Palm x={112} y={124} s={0.68} P={WARM} />
        <Palm x={276} y={125} s={0.58} P={WARM} alt />
        <A c="q4">
          <Ar x={200} y={44} t="الْحَمْدُ لِلَّهِ" s={24} c="#8a4f1f" />
        </A>
      </>
    ),
  },
  "uygonish-poklik": {
    bg: "room",
    T: 10,
    alt: "Ko'zadan tog'oraga suv uch marta quyiladi — 1, 2, 3 — shundan keyingina suv idishining qopqog'i ochiladi",
    d: () => (
      <>
        <Win x={330} y={84} w={44} h={58} sky="#f3cfa6">
          <Sun x={330} y={74} r={7} c="#f7c66c" />
        </Win>
        <Floor rug={false} />
        <Basin x={150} y={124} s={1.3} />
        <G x={196} y={60}>
          <A c="v-sway" st={sv({ "--a": "6deg", "--st": "1.6s" })}>
            <Jug x={0} y={0} tilt={-38} c="#b9814f" />
          </A>
        </G>
        <Pour d="M174 52Q160 70 156 106" />
        {[1, 2, 3].map((n, i) => (
          <A key={n} c={`p${i * 2 + 1}`}>
            <circle cx={110 + i * 22} cy={30} r={9} fill={GR} />
            <T x={110 + i * 22} y={34.5} t={String(n)} s={12} c="#fff" />
          </A>
        ))}
        <G x={262} y={124}>
          <path d="M-14 0Q-18 -16 -10 -24H10Q18 -16 14 0Z" fill="#c4865a" />
          <ellipse cx="0" cy="-24" rx="10" ry="3" fill="#7fb7b0" />
        </G>
        <g class="x6">
          <ellipse cx="262" cy="100" rx="12" ry="3.4" fill="#8a603a" />
          <circle cx="262" cy="97" r="2.4" fill="#8a603a" />
        </g>
        <A c="q7">
          <Spark x={262} y={86} s={0.8} />
        </A>
      </>
    ),
  },
  "uygonish-poklik#1": {
    bg: "dawn",
    alt: "Tong derazasi oldida suv tomchilari uch marta sachraydi, qorong'i tutun deraza orqali chiqib ketadi va xona yorishadi",
    d: () => (
      <>
        <rect x="-10" y="-10" width="420" height="170" fill="#e9d3b4" />
        <Win x={200} y={98} w={70} h={86} sky="#f3c9a0">
          <Sun x={200} y={70} r={12} c="#f8cf78" rays />
        </Win>
        <Floor rug={false} />
        <G x={200} y={84}>
          <A c="m4" st={sv({ "--my": "40px", "--mx": "-70px" })}>
            <g class="x7">
              <Wisp x={0} y={0} s={1.3} />
            </g>
          </A>
        </G>
        {[0, 1, 2].map((i) => (
          <G key={i} x={120 + i * 22} y={112}>
            <A c={`p${i * 2 + 1}`}>
              <Drop x={0} y={0} s={1.1} />
              <Drop x={-6} y={-8} s={0.6} />
              <Drop x={6} y={-9} s={0.5} />
            </A>
          </G>
        ))}
        <T x={146} y={140} t="× 3" s={13} c={GR} />
        <Bowl x={300} y={128} s={0.9} />
        <A c="q6">
          <Glow x={200} y={70} r={60} o={0.25} />
        </A>
      </>
    ),
  },
  miswak: {
    bg: "roomN",
    alt: "Tun: deraza ortida hilol, moy chiroq yonib turibdi, mato ustidagi miswak uchida poklik uchqunlari chaqnaydi",
    d: () => (
      <>
        <Win x={90} y={92} w={50} h={64} sky="#0b2a26" frame="#3d5a4c">
          <Dots n={8} seed={5} y0={34} y1={80} />
          <Moon x={98} y={50} r={7} thin />
        </Win>
        <Floor dark rug={false} />
        <Lamp x={320} y={124} s={1.2} />
        <rect x="150" y="118" width="120" height="10" rx="3" fill="#2c4a3e" />
        <Miswak x={206} y={114} len={70} s={1.1} />
        <Spark x={254} y={106} s={0.9} cls="v-pulse" />
        <A c="q3">
          <Spark x={262} y={96} s={0.6} c="#fff4c8" />
        </A>
        <A c="q5">
          <Spark x={246} y={94} s={0.5} c="#fff4c8" />
        </A>
      </>
    ),
  },
  "miswak#1": {
    bg: "day",
    alt: "O'rtada miswak; chap tomonda «poklik» so'zi suv tomchisi bilan, o'ng tomonda «rozilik» so'zi osmondan tushgan nur bilan yonadi",
    d: () => (
      <>
        <A c="q4">
          <path d="M300 -10L270 120H330Z" fill="#ffe3a0" opacity=".35" />
        </A>
        <Land k="green" hills={false} y={128} />
        <Miswak x={200} y={100} len={84} r={-8} s={1.1} />
        <A c="p2">
          <Drop x={100} y={66} s={2.2} />
          <Ar x={100} y={104} t="مَطْهَرَةٌ لِلْفَمِ" s={18} c={GR} />
        </A>
        <A c="p4">
          <Spark x={300} y={58} s={1.8} />
          <Ar x={300} y={104} t="مَرْضَاةٌ لِلرَّبِّ" s={18} c="#8a5a1a" />
        </A>
      </>
    ),
  },
  "miswak#2": {
    bg: "noon",
    T: 10,
    alt: "Besh namoz vaqti yoy bo'ylab — tong, peshin, asr, shom, xufton — har biri oldida navbat bilan miswak paydo bo'ladi",
    d: () => (
      <>
        <path d="M30 128Q200 -10 370 128" fill="none" stroke="#9cc7b8" stroke-width="1.5" stroke-dasharray="3 5" />
        {[
          [56, 92, "#f2a46f", "Bomdod"],
          [120, 46, "#f7d27a", "Peshin"],
          [200, 32, "#f1b860", "Asr"],
          [280, 46, "#e07a5a", "Shom"],
          [344, 92, "#2c5a4a", "Xufton"],
        ].map(([x, y, c, n], i) => (
          <g key={i}>
            <circle cx={x as number} cy={y as number} r={11} fill={c as string} />
            <T x={x as number} y={(y as number) + 26} t={n as string} s={10} c="#4a5f56" />
            <G x={(x as number) + 22} y={(y as number) - 2}>
              <A c={`p${i + 2}`}>
                <Miswak x={0} y={0} len={22} r={-50} s={0.8} />
              </A>
            </G>
          </g>
        ))}
        <Land k="green" hills={false} y={134} />
      </>
    ),
  },
  niyat: {
    bg: "dawn",
    alt: "O'rtada yurak nurlanadi; undan chiqqan nur kitob, non va tangaga yetib, ularning har birini yoritadi — amallar niyatga bog'liq",
    d: () => (
      <>
        <Land k="dawn" />
        <G x={200} y={82}>
          <A c="v-pulse" st={sv({ "--p": 1.12 })}>
            <Glow x={0} y={-2} r={26} c="#ffd98c" o={0.45} cls="" />
            <Heart x={0} y={0} s={2.2} c="#c95a4c" />
          </A>
        </G>
        {[
          [80, 64],
          [200, 30],
          [320, 64],
        ].map(([x, y], i) => (
          <A key={i} c={`q${i * 2 + 2}`}>
            <path d={`M200 82L${x} ${y}`} stroke="#f3c76a" stroke-width="2" stroke-dasharray="2 4" class="v-flow" />
            <Glow x={x} y={y} r={20} o={0.4} cls="" />
          </A>
        ))}
        <Book x={80} y={74} s={0.6} />
        <G x={200} y={36}>
          <circle r="11" fill="#d79a52" />
          <circle r="6" fill="#e8b874" />
        </G>
        <Coin x={320} y={64} r={9} />
      </>
    ),
  },
  "tong-zikrlari": {
    bg: "dawn",
    T: 10,
    alt: "Tong otayotgan uy ustida uch qatlam nur gumbazi — Ixlos, Falaq, Nos — birin-ketin paydo bo'lib, uyni o'rab oladi",
    d: () => (
      <>
        <Sun x={330} y={96} r={12} c="#f7c66c" />
        <Land k="dawn" />
        <House x={170} y={124} w={60} h={40} P={WARM} />
        <Palm x={120} y={124} s={0.55} P={WARM} />
        {["Ixlos", "Falaq", "Nos"].map((n, i) => (
          <A key={n} c={`q${i * 2 + 2}`}>
            <Dome x={200} y={124} r={52 + i * 16} o={0.75 - i * 0.12} />
            <T x={200} y={124 - 54 - i * 16} t={`${n} ×3`} s={10} c="#8a5a1a" />
          </A>
        ))}
      </>
    ),
  },
  "sayyidul-istigfor": {
    bg: "asr",
    T: 12,
    alt: "Osmonda quyosh chapdan o'ngga o'tadi, so'ng oy chiqadi; o'rtadagi jannat darvozasi kunduz ham, kechasi ham nurlanib turadi",
    d: () => (
      <>
        <rect x="-10" y="-10" width="420" height="170" fill="#0c2e2a" opacity="0" class="q5" />
        <g class="v-orb" style={sv({ "transform-origin": "200px 170px", "--s": "12s" })}>
          <circle cx="62" cy="170" r="13" fill="#f7c66c" />
          <Glow x={62} y={170} r={24} c="#f7c66c" o={0.25} cls="" />
          <Moon x={338} y={170} r={10} />
        </g>
        <Land k="sand" />
        <Gate x={200} y={126} w={46} h={70} />
        <Palm x={140} y={126} s={0.6} P={FRESH} />
        <Palm x={262} y={126} s={0.55} P={FRESH} alt />
        <Spark x={186} y={84} s={0.7} />
        <Spark x={214} y={78} s={0.6} d={-1} />
      </>
    ),
  },
  bismillahillaziy: {
    bg: "day",
    alt: "«Bismillah» yozilgan nurli qalqon oldiga qorong'i tutunlar yaqinlashadi-yu, unga tegib eriydi; «×3»",
    d: () => (
      <>
        <Land k="green" />
        <House x={250} y={124} w={56} h={36} P={FRESH} />
        <Glow x={200} y={80} r={44} o={0.25} />
        <Shield x={200} y={96} s={1.8} />
        <Ar x={200} y={84} t="بِسْمِ اللَّهِ" s={11} c="#f3d27e" />
        {[
          [-130, 0, 70],
          [120, -20, 300],
          [-110, -40, 100],
        ].map(([mx, my, x], i) => (
          <G key={i} x={x < 200 ? 164 : 236} y={78 + i * 10}>
            <A c={`m${i * 2 + 1}`} st={sv({ "--mx": `${mx}px`, "--my": `${my}px` })}>
              <g class={`x${i * 2 + 2}`}>
                <Wisp x={0} y={0} s={0.8} />
              </g>
            </A>
          </G>
        ))}
        <T x={200} y={142} t="tong va kech · ×3" s={11} c={GR} />
      </>
    ),
  },
  "tahlil-100": {
    bg: "day",
    T: 11,
    alt: "Qafas eshigi ochiq: o'nta qush birin-ketin uchib chiqib, ozodlikka ketadi; yonida «100» soni porlaydi",
    d: () => (
      <>
        <Land k="green" />
        <Cage x={110} y={124} s={1.2} />
        {Array.from({ length: 10 }, (_, i) => (
          <G key={i} x={150} y={92}>
            <g class="v-float" style={sv({ "--f": "4.5s", "animation-delay": `${-i * 0.45}s`, "--rise": `${-60 - (i % 3) * 14}px`, "--fx": `${120 + (i % 4) * 40}px`, "--o": 1 })}>
              <path d="M-6 0q3 -4 6 0q3 -4 6 0" stroke="#4b6b60" stroke-width="1.8" fill="none" stroke-linecap="round" class="a-wing" />
            </g>
          </G>
        ))}
        <G x={300} y={92}>
          <A c="v-pulse">
            <circle r="26" fill={GR} />
            <T x={0} y={7} t="100" s={20} c="#fff" />
          </A>
        </G>
        <T x={300} y={140} t="10 qul ozod" s={11} c={GR} />
      </>
    ),
  },
  "erta-boshlash": {
    bg: "dawn",
    alt: "Tong: quyosh endi ko'tarilmoqda, karvon erta yo'lga chiqadi, xurmozor ustida baraka uchqunlari yonadi",
    d: () => (
      <>
        <Sun x={300} y={100} r={18} c="#f7c66c" rays />
        <Land k="dawn" />
        <Palm x={40} y={124} s={0.75} P={WARM} dates />
        <Palm x={78} y={126} s={0.6} P={WARM} alt dates />
        <g class="v-walk" style={sv({ "--w": "16s", "--x0": "-40px", "--x1": "420px" })}>
          <Camel x={0} y={130} s={0.7} walk />
          <Camel x={-46} y={130} s={0.6} walk saddle="#8a5a32" />
        </g>
        {[60, 120, 180, 240].map((x, i) => (
          <A key={x} c={`q${i + 2}`}>
            <Spark x={x} y={40 + (i % 2) * 14} s={0.7} />
          </A>
        ))}
        <Birds x={150} y={40} />
      </>
    ),
  },
  "bomdoddan-keyin-otirish": {
    bg: "masjid",
    T: 12,
    alt: "Masjid ichi: joynamoz ustida tasbeh; ravoqli derazadan quyosh asta-sekin yuqoriga ko'tariladi",
    d: () => (
      <>
        <Win x={200} y={100} w={80} h={88} sky="#f1c9a0">
          <G x={200} y={0}>
            <g class="v-rise" style={sv({ "--ry": "60px" })}>
              <Sun x={0} y={52} r={13} c="#f7c66c" rays />
            </g>
          </G>
          <path d="M160 100Q200 88 240 100Z" fill="#d9b48b" />
        </Win>
        <HangLamp x={90} y={0} len={30} />
        <HangLamp x={310} y={0} len={30} d={-1} />
        <Floor rug={false} />
        <Mat x={200} y={140} w={110} />
        <Beads x={232} y={124} r={7} n={33} spin={false} />
      </>
    ),
  },
  "zuho-namozi": {
    bg: "noon",
    T: 11,
    alt: "360 ta nuqta — tana bo'g'inlari — birin-ketin yonadi; so'ng zuho quyoshi ostida joynamoz paydo bo'lib, barcha nuqtalar birdan nurlanadi",
    d: () => (
      <>
        <Sun x={300} y={34} r={13} c="#f7d27a" rays />
        <Land k="green" hills={false} y={128} />
        <g>
          {Array.from({ length: 60 }, (_, i) => {
            const x = 40 + (i % 15) * 14;
            const y = 40 + Math.floor(i / 15) * 14;
            return <circle key={i} cx={x} cy={y} r="3.2" fill={GOLD} class={`q${1 + Math.floor(i / 12)}`} />;
          })}
        </g>
        <T x={138} y={110} t="har bo'g'in uchun sadaqa" s={11} c="#4a5f56" />
        <A c="p6">
          <Mat x={320} y={128} w={84} />
          <T x={320} y={96} t="2 rakat" s={14} c={GR} />
        </A>
        <A c="q7">
          <rect x="30" y="30" width="210" height="64" rx="10" fill="#ffe3a0" opacity=".35" />
        </A>
      </>
    ),
  },
  "zuho-namozi#1": {
    bg: "gold",
    alt: "Uch vasiyat birin-ketin paydo bo'ladi: oyda uch kun ro'za (taqvim), ikki rakat zuho (quyosh ostidagi joynamoz) va uxlashdan oldin vitr (hilol)",
    d: () => (
      <>
        <G x={80} y={74}>
          <A c="p1">
            <rect x="-30" y="-30" width="60" height="56" rx="8" fill="#fff" />
            <rect x="-30" y="-30" width="60" height="14" rx="6" fill={GR} />
            {[13, 14, 15].map((d, i) => (
              <g key={d}>
                <circle cx={-16 + i * 16} cy={6} r="7" fill="#f3d27e" />
                <T x={-16 + i * 16} y={9.5} t={String(d)} s={9} c="#6b4a1c" />
              </g>
            ))}
          </A>
        </G>
        <T x={80} y={128} t="3 kun ro'za" s={11} c={GR} />
        <G x={200} y={92}>
          <A c="p3">
            <Sun x={0} y={-44} r={10} c="#f7c66c" rays />
            <Mat x={0} y={8} w={70} />
          </A>
        </G>
        <T x={200} y={128} t="2 rakat zuho" s={11} c={GR} />
        <G x={320} y={74}>
          <A c="p5">
            <circle r="28" fill="#0e3a2e" />
            <Moon x={0} y={0} r={11} thin />
            <circle cx="16" cy="-14" r="1.2" fill="#fff" />
          </A>
        </G>
        <T x={320} y={128} t="uxlashdan oldin vitr" s={11} c={GR} />
      </>
    ),
  },
  tahajjud: {
    bg: "night",
    T: 12,
    alt: "Tun yoyi uchga bo'lingan; oy yoy bo'ylab suzadi, tunning so'nggi uchdan biri oltinrang yonadi va uyning bitta derazasida chiroq yoqiladi",
    d: () => (
      <>
        <Dots n={34} y1={100} />
        <path d="M30 120Q200 -20 370 120" fill="none" stroke="#2d5b4c" stroke-width="5" stroke-linecap="round" />
        <path d="M273 40Q330 70 370 120" fill="none" stroke="#f3c76a" stroke-width="5" stroke-linecap="round" class="v-glow" />
        <g class="v-orb" style={sv({ "transform-origin": "200px 196px", "--s": "24s" })}>
          <Moon x={30} y={196} r={8} />
        </g>
        <T x={330} y={58} t="⅓" s={14} c="#f3c76a" />
        <Land k="night" />
        <House x={170} y={126} w={64} h={40} P={DARK} />
        <A c="q5">
          <rect x="208" y="96" width="8" height="7" rx="1" fill="#f3c76a" />
          <Glow x={212} y={99} r={14} c="#f3c76a" o={0.3} />
        </A>
      </>
    ),
  },
  "tahajjud#1": {
    bg: "night",
    T: 10,
    alt: "Tunning oxirida osmondan yumshoq nur tushadi; yolg'iz yongan derazadan duo uchqunlari ko'tariladi va nurga qo'shiladi",
    d: () => (
      <>
        <Dots n={40} y1={110} />
        <A c="q2">
          <path d="M170 -10L230 -10L268 120L132 120Z" fill="#ffe7a8" opacity=".16" />
          <path d="M190 -10L210 -10L226 120L174 120Z" fill="#fff2c6" opacity=".18" />
        </A>
        <Land k="night" />
        <House x={60} y={126} w={50} h={34} P={DARK} />
        <House x={300} y={126} w={54} h={36} P={DARK} />
        <House x={170} y={126} w={60} h={40} P={DARK} lit />
        {Array.from({ length: 7 }, (_, i) => (
          <G key={i} x={204 + (i % 3) * 6 - 6} y={96}>
            <g class="v-float" style={sv({ "--f": "3.6s", "animation-delay": `${-i * 0.5}s`, "--rise": "-90px", "--fx": `${(i % 3) * 6 - 6}px` })}>
              <circle r="2" fill="#ffe7a8" />
            </g>
          </G>
        ))}
        <A c="q5">
          <T x={200} y={146} t="Kim duo qiladi — ijobat qilay" s={10.5} c="#f3d27e" />
        </A>
      </>
    ),
  },
  "sunnatga-muvofiq-tahorat": {
    bg: "day",
    T: 10,
    alt: "Ko'zadan suv quyiladi, tahoratdan so'ng joynamoz paydo bo'ladi va uning ustidagi qorong'i dog'lar — gunohlar — nurga aylanib yo'qoladi",
    d: () => (
      <>
        <Land k="green" hills={false} y={128} />
        <Basin x={90} y={128} s={1.2} />
        <G x={128} y={70}>
          <A c="v-sway" st={sv({ "--a": "5deg", "--st": "1.8s" })}>
            <Jug x={0} y={0} tilt={-38} />
          </A>
        </G>
        <Pour d="M106 62Q94 82 92 112" />
        <A c="p3">
          <Mat x={270} y={132} w={120} />
        </A>
        {[
          [236, 60],
          [270, 48],
          [306, 62],
          [252, 82],
          [290, 84],
        ].map(([x, y], i) => (
          <g key={i}>
            <circle cx={x} cy={y} r="6" fill="#3b3a44" class={`x${4 + (i % 3)}`} />
            <A c={`q${5 + (i % 3)}`}>
              <Spark x={x} y={y} s={0.8} />
            </A>
          </g>
        ))}
      </>
    ),
  },
  "sunnatga-muvofiq-tahorat#1": {
    bg: "green",
    alt: "Ariqdagi suv toshlar orasidagi har bir bo'shliqqa to'liq yetib boradi — tahoratni mukammal qilish",
    d: () => (
      <>
        <Land k="green" y={120} />
        <path d="M-10 128Q100 118 200 126T410 124V150H-10Z" fill="#8fc4bd" />
        <path d="M-10 128Q100 118 200 126T410 124" stroke="#d9efe9" stroke-width="2" fill="none" class="v-flow" />
        {[40, 90, 140, 190, 240, 290, 340].map((x, i) => (
          <g key={x}>
            <Stone x={x} y={136 + (i % 2) * 4} s={1.3} c="#a59a8a" />
            <A c={`q${i + 1}`}>
              <path d={`M${x + 12} 132q5 4 10 0`} stroke="#e6f6f2" stroke-width="2" fill="none" />
              <Spark x={x + 16} y={124} s={0.45} c="#ffffff" />
            </A>
          </g>
        ))}
        <G x={60} y={74}>
          <A c="v-sway" st={sv({ "--a": "4deg" })}>
            <Jug x={0} y={0} tilt={-30} />
          </A>
        </G>
        <Pour d="M40 66Q30 90 30 118" />
        <T x={250} y={52} t="har bir oraliqqa suv yetsin" s={12} c={GR} />
      </>
    ),
  },
  "suvni-tejash": {
    bg: "room",
    T: 10,
    alt: "Kichik idish — bir mudd — chiziqqacha suvga to'ladi va bir tomchi ham to'kilmaydi; yonida kattaroq so' idishi",
    d: () => (
      <>
        <Floor rug={false} />
        <G x={150} y={80}>
          <A c="v-sway" st={sv({ "--a": "4deg", "--st": "1.8s" })}>
            <Jug x={0} y={0} tilt={-36} />
          </A>
        </G>
        <Pour d="M130 72Q122 90 122 104" w={2} />
        <G x={120} y={124}>
          <path d="M-18 0L-22 -22H22L18 0Z" fill="#fff" opacity=".6" stroke="#b9a17c" stroke-width="1.5" />
          <g class="v-fill">
            <path d="M-17.6 0L-20.4 -16H20.4L17.6 0Z" fill="#7fc0cf" />
          </g>
          <path d="M-24 -16H24" stroke="#c95a4c" stroke-width="1.2" stroke-dasharray="3 2" />
        </G>
        <T x={120} y={142} t="1 mudd" s={12} c={GR} />
        <G x={270} y={124}>
          <path d="M-34 0L-40 -40H40L34 0Z" fill="#fff" opacity=".6" stroke="#b9a17c" stroke-width="1.5" />
          <path d="M-35 -6L-38 -30H38L35 -6Z" fill="#7fc0cf" opacity=".35" />
        </G>
        <T x={270} y={142} t="1 so' = 4 mudd" s={12} c={GR} />
      </>
    ),
  },
  "tahorat-duosi": {
    bg: "gold",
    T: 11,
    alt: "Jannatning sakkiz darvozasi qatorda turibdi; ularning eshiklari birin-ketin ochilib, ichidan nur taraladi",
    d: () => (
      <>
        <Land k="sand" hills={false} y={128} />
        {Array.from({ length: 8 }, (_, i) => {
          const x = 36 + i * 47;
          return (
            <g key={i}>
              <Door x={x} y={128} w={30} h={64} c="#9a6a3c" frame={GOLD} cls="v-door" st={sv({ "--hinge": "0% 50%", "animation-delay": `${i * 0.5}s` })} />
              <T x={x} y={50} t={String(i + 1)} s={11} c="#8a5a1a" />
            </g>
          );
        })}
        <Ar x={200} y={28} t="أَشْهَدُ أَنْ لَا إِلَهَ إِلَّا اللَّهُ" s={16} c={GR} />
      </>
    ),
  },
  "tahiyyatul-vuzu": {
    bg: "green",
    T: 10,
    alt: "Jannat bog'idagi oltin yo'lda kovush izlari birin-ketin paydo bo'ladi, har qadamdan tovush halqalari taraladi",
    d: () => (
      <>
        <Land k="green" />
        <path d="M60 150Q160 120 220 100T380 70" stroke="#f1d58e" stroke-width="16" fill="none" stroke-linecap="round" />
        {Array.from({ length: 6 }, (_, i) => {
          const x = 90 + i * 48;
          const y = 136 - i * 12;
          return (
            <A key={i} c={`q${i + 1}`}>
              <Sandal x={x} y={y} s={0.7} flip={i % 2 === 1} />
              <circle cx={x} cy={y - 8} r="10" fill="none" stroke={GOLD} stroke-width="1.4" class="v-ring" style={sv({ "animation-delay": `${i * 0.4}s` })} />
            </A>
          );
        })}
        <Palm x={40} y={124} s={0.7} P={FRESH} dates />
        <Palm x={360} y={70} s={0.5} P={FRESH} alt dates />
        <Glow x={380} y={60} r={30} o={0.35} />
      </>
    ),
  },
  "hojatxona-odobi": {
    bg: "day",
    alt: "Eshik ostonasida duo nuri yonib turadi; ikki qorong'i tutun yaqinlashib, nurdan qaytib ketadi",
    d: () => (
      <>
        <Land k="green" hills={false} y={128} />
        <rect x="150" y="60" width="100" height="68" fill="#e8d5b4" />
        <Door x={200} y={128} w={34} h={56} />
        <Glow x={200} y={110} r={34} o={0.35} />
        <A c="q2">
          <Ar x={200} y={46} t="أَعُوذُ بِكَ" s={20} c={GR} />
        </A>
        <G x={120} y={100}>
          <g class="v-bob" style={sv({ "--b": "-6px" })}>
            <Wisp x={0} y={0} />
          </g>
        </G>
        <G x={290} y={90}>
          <g class="v-bob" style={sv({ "--b": "6px", "--bt": "1.8s" })}>
            <Wisp x={0} y={0} s={0.8} />
          </g>
        </G>
        <path d="M140 96q8 -8 14 0M262 88q-8 -8 -14 0" stroke="#f3c76a" stroke-width="2" fill="none" class="v-blink" />
      </>
    ),
  },
  "hojatxona-odobi#1": {
    bg: "day",
    alt: "Eshik ochilib, tashqaridagi yorug' kunga chiqiladi va «G'ufronaka» yozuvi paydo bo'ladi",
    d: () => (
      <>
        <Land k="green" y={128} />
        <rect x="130" y="54" width="140" height="74" fill="#e8d5b4" />
        <Door x={200} y={128} w={40} h={64} cls="v-door" st={sv({ "--hinge": "100% 50%" })} light="#fff6d6" />
        <A c="q4">
          <Glow x={200} y={100} r={40} o={0.4} cls="" />
          <Ar x={200} y={36} t="غُفْرَانَكَ" s={26} c={GR} />
        </A>
        <Palm x={80} y={124} s={0.6} P={FRESH} />
        <Palm x={330} y={124} s={0.55} P={FRESH} alt />
      </>
    ),
  },
  fitrat: {
    bg: "green",
    T: 10,
    alt: "Besh gulbargli gul ochiladi: har gulbarg birin-ketin paydo bo'lib, 1 dan 5 gacha raqamlanadi — fitrat beshtadir",
    d: () => (
      <>
        <Land k="green" hills={false} y={132} />
        <path d="M200 132V92" stroke="#5f8f4a" stroke-width="3" />
        <Leaf x={200} y={120} s={1.4} r={-60} />
        <Leaf x={200} y={112} s={1.2} r={60} />
        {[0, 72, 144, 216, 288].map((a, i) => (
          <G key={a} x={200} y={62}>
            <G r={a}>
              <A c={`p${i + 1}`}>
                <ellipse cx="0" cy="-20" rx="11" ry="18" fill="#f2b8a0" />
                <T x={0} y={-16} t={String(i + 1)} s={11} c="#8a4a3a" />
              </A>
            </G>
          </G>
        ))}
        <circle cx="200" cy="62" r="9" fill="#e3b24d" />
        <A c="q7">
          <Spark x={244} y={30} s={0.8} />
          <Spark x={156} y={36} s={0.6} />
        </A>
      </>
    ),
  },
  "fitrat#1": {
    bg: "night",
    T: 12,
    alt: "Qirq kecha: halqadagi qirqta nuqta oy bilan birga birin-ketin to'ladi, o'rtada qaychi — muddat qirq kechadan oshmasin",
    d: () => (
      <>
        <Dots n={20} y1={60} />
        {Array.from({ length: 40 }, (_, i) => {
          const a = (i / 40) * Math.PI * 2 - Math.PI / 2;
          return <circle key={i} cx={200 + Math.cos(a) * 52} cy={76 + Math.sin(a) * 52} r="3" fill="#f3c76a" class={`q${1 + Math.floor(i / 6)}`} />;
        })}
        <circle cx="200" cy="76" r="52" fill="none" stroke="#2d5b4c" stroke-width="1" />
        <g class="v-orb" style={sv({ "transform-origin": "200px 76px", "--s": "9s" })}>
          <Moon x={200} y={24} r={6} />
        </g>
        <Scissors x={196} y={70} s={1.3} c="#e8e1d0" />
        <T x={200} y={98} t="40" s={16} c="#f3d27e" />
      </>
    ),
  },
  soqol: {
    bg: "day",
    alt: "Chapda xurmo daraxti o'z holicha baland o'sadi, o'ngda qaychi pastak butani tekis qisqartiradi — qo'yish va qisqartirish",
    d: () => (
      <>
        <Land k="green" />
        <G x={110} y={126}>
          <A c="v-grow">
            <Palm x={0} y={0} s={0.8} P={FRESH} />
          </A>
        </G>
        <T x={110} y={146} t="qo'yinglar" s={12} c={GR} />
        <G x={290} y={124}>
          <rect x="-40" y="-14" width="80" height="14" rx="6" fill="#4f8a5a" />
          <g class="x3">
            <path d="M-38 -14q6 -10 12 0q6 -10 12 0q6 -10 12 0q6 -10 12 0q6 -10 12 0q6 -10 12 0q6 -10 12 0" fill="#5f9a6a" />
          </g>
        </G>
        <G x={250} y={96}>
          <A c="m2" st={sv({ "--mx": "0px", "--my": "-20px" })}>
            <g class="v-walk" style={sv({ "--w": "3s", "--x0": "0px", "--x1": "70px" })}>
              <Scissors x={0} y={0} s={1.2} />
            </g>
          </A>
        </G>
        <T x={290} y={146} t="qisqartiringlar" s={12} c={GR} />
      </>
    ),
  },
  "azonga-javob": {
    bg: "masjid",
    alt: "Masjid tomidan azon to'lqinlari taraladi, pastdagi yurak ularga javob qaytaradi va tepada shafoat yulduzi yonadi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Masjid x={120} y={128} s={0.6} P={FRESH} />
        <Waves x={120} y={80} c={GR} r={12} />
        <Waves x={120} y={80} c={GR} r={12} dir={-1} />
        <G x={300} y={100}>
          <A c="v-pulse">
            <Heart x={0} y={0} s={2} c="#c95a4c" />
          </A>
        </G>
        <Waves x={300} y={98} c="#c95a4c" r={10} dir={-1} />
        <A c="p5">
          <Spark x={300} y={40} s={2} />
          <Glow x={300} y={40} r={24} o={0.3} />
        </A>
      </>
    ),
  },
  "azonga-javob#1": {
    bg: "masjid",
    alt: "Chapda masjiddan, o'ngda uy derazasidan bir xil ovoz to'lqinlari ko'zgudagidek bir vaqtda taraladi — muazzin aytganini aytish",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Masjid x={90} y={128} s={0.5} P={FRESH} />
        <House x={280} y={128} w={64} h={44} P={FRESH} />
        <Waves x={140} y={84} c={GR} r={11} />
        <Waves x={278} y={100} c="#c9822d" r={11} dir={-1} />
        {["الله أكبر", "أشهد أن لا إله إلا الله", "حي على الصلاة"].map((t, i) => (
          <A key={i} c={`q${i * 2 + 1}`}>
            <A c={i < 2 ? `x${i * 2 + 3}` : ""}>
              <Ar x={200} y={36} t={t} s={17} c={GR} />
            </A>
          </A>
        ))}
      </>
    ),
  },
  "azon-iqoma-orasi": {
    bg: "masjid",
    T: 10,
    alt: "Azon va iqoma orasidagi vaqt chizig'i yonadi; shu orada ko'tarilgan duolar yuqoriga chiqib boradi va hech biri qaytmaydi",
    d: () => (
      <>
        <Floor rug={false} />
        <Mat x={200} y={140} w={100} />
        <path d="M60 104H340" stroke="#cfdcd2" stroke-width="6" stroke-linecap="round" />
        <path d="M60 104H340" stroke={GOLD} stroke-width="6" stroke-linecap="round" class="v-draw" style={sv({ "--len": 280 })} />
        <circle cx="60" cy="104" r="9" fill={GR} />
        <circle cx="340" cy="104" r="9" fill={GR} />
        <T x={60} y={88} t="Azon" s={12} c={GR} />
        <T x={340} y={88} t="Iqoma" s={12} c={GR} />
        {Array.from({ length: 9 }, (_, i) => (
          <G key={i} x={100 + i * 25} y={96}>
            <g class="v-float" style={sv({ "--f": "3.4s", "animation-delay": `${-i * 0.37}s`, "--rise": "-80px" })}>
              <Spark x={0} y={0} s={0.5} cls="" />
            </g>
          </G>
        ))}
      </>
    ),
  },
  "masjidga-piyoda": {
    bg: "day",
    T: 10,
    alt: "Uydan masjidgacha yo'l: har bir qadam izida navbat bilan bir qorong'i dog' o'chadi, keyingisida bir yulduz yuqoriga ko'tariladi",
    d: () => (
      <>
        <Land k="green" />
        <House x={14} y={124} w={50} h={36} P={FRESH} />
        <Masjid x={340} y={124} s={0.42} P={FRESH} />
        <path d="M70 130Q200 118 300 126" stroke="#e8d9b8" stroke-width="10" fill="none" stroke-linecap="round" />
        {Array.from({ length: 8 }, (_, i) => {
          const x = 84 + i * 28;
          const y = 129 - Math.sin(i / 3) * 3;
          const odd = i % 2 === 1;
          return (
            <g key={i}>
              <A c={`q${Math.min(7, i + 1)}`}>
                <Footprint x={x} y={y} s={0.9} flip={odd} c="#a88c64" />
              </A>
              {odd ? (
                <G x={x} y={y - 18}>
                  <A c={`q${Math.min(7, i + 1)}`}>
                    <g class="v-float" style={sv({ "--rise": "-50px", "--f": "3s", "animation-delay": `${-i * 0.3}s` })}>
                      <Spark x={0} y={0} s={0.7} cls="" />
                    </g>
                  </A>
                </G>
              ) : (
                <circle cx={x} cy={y - 18} r="5" fill="#3b3a44" class={`x${Math.min(7, i + 1)}`} />
              )}
            </g>
          );
        })}
      </>
    ),
  },
  "namozga-xotirjam": {
    bg: "day",
    T: 14,
    alt: "Masjid tomon yo'lda izlar sekin va bir tekis paydo bo'ladi, shabada barg uchiradi, qum soati shoshmasdan oqadi",
    d: () => (
      <>
        <Land k="green" />
        <Masjid x={300} y={124} s={0.5} P={FRESH} />
        <path d="M30 140Q150 128 250 126" stroke="#e8d9b8" stroke-width="10" fill="none" stroke-linecap="round" />
        {Array.from({ length: 7 }, (_, i) => (
          <A key={i} c={`q${i + 1}`}>
            <Footprint x={48 + i * 30} y={138 - i * 2} s={0.8} flip={i % 2 === 1} c="#a88c64" />
          </A>
        ))}
        <Hourglass x={60} y={96} s={0.9} />
        <G x={120} y={40}>
          <g class="v-walk" style={sv({ "--w": "14s", "--x0": "-40px", "--x1": "280px" })}>
            <g class="v-bob" style={sv({ "--b": "10px", "--bt": "2.2s" })}>
              <Leaf x={0} y={0} s={0.8} r={70} />
            </g>
          </g>
        </G>
        <T x={180} y={30} t="sokinlik va viqor" s={13} c={GR} />
      </>
    ),
  },
  "masjidga-kirish": {
    bg: "masjid",
    T: 10,
    alt: "Masjid eshigi oldida avval o'ng iz paydo bo'ladi; eshik ochilib, rahmat nuri va «rahmatingning eshiklari» yozuvi chiqadi",
    d: () => (
      <>
        <rect x="100" y="40" width="200" height="88" fill="#e9dcc0" />
        <path d="M100 40h200" stroke="#c9ab80" stroke-width="4" />
        <Land k="sand" hills={false} y={128} />
        <Door x={200} y={128} w={46} h={74} c="#7a5434" cls="v-door" st={sv({ "--hinge": "0% 50%" })} light="#fff0c4" />
        <A c="q2">
          <Footprint x={210} y={142} s={1.1} c={GR} />
          <T x={232} y={146} t="o'ng" s={10} c={GR} />
        </A>
        <A c="q4">
          <Footprint x={190} y={146} s={1.1} flip c="#a88c64" />
        </A>
        <A c="q5">
          <Glow x={200} y={84} r={48} o={0.35} cls="" />
          <Ar x={200} y={28} t="افْتَحْ لِي أَبْوَابَ رَحْمَتِكَ" s={16} c={GR} />
        </A>
      </>
    ),
  },
  "tahiyyatul-masjid": {
    bg: "masjid",
    alt: "Masjid ichida avval joynamoz «2 rakat» bilan yonadi, shundan keyingina o'tirish uchun ko'rpacha paydo bo'ladi",
    d: () => (
      <>
        <Win x={110} y={96} w={40} h={56} sky="#dff0ea" />
        <Win x={290} y={96} w={40} h={56} sky="#dff0ea" />
        <HangLamp x={200} y={0} len={26} />
        <Floor rug={false} />
        <A c="p1">
          <Mat x={170} y={140} w={90} />
          <T x={170} y={110} t="1 · 2 rakat" s={13} c={GR} />
        </A>
        <A c="p5">
          <Cushion x={290} y={138} w={40} c="#8a5a32" />
          <T x={290} y={110} t="2 · so'ng o'tirish" s={12} c="#8a5a32" />
        </A>
      </>
    ),
  },
  "jamoat-bomdod-xufton": {
    bg: "night",
    T: 11,
    alt: "Masjid ustida tun: «Xufton jamoat bilan» chizig'i tunning yarmigacha, «Bomdod ham» chizig'i esa butun tun bo'ylab to'ladi",
    d: () => (
      <>
        <Dots n={30} y1={70} />
        <Moon x={58} y={100} r={9} />
        <Land k="night" y={132} hills={false} />
        <Masjid x={200} y={132} s={0.5} P={DARK} />
        <HangLamp x={170} y={98} len={4} />
        <HangLamp x={230} y={98} len={4} d={-0.8} />
        <T x={40} y={36} t="Xufton" s={11} c="#f3d27e" a="start" />
        <rect x="100" y="28" width="200" height="8" rx="4" fill="#1d4a3c" />
        <T x={310} y={36} t="½ kecha" s={10} c="#f3d27e" a="start" />
        <T x={40} y={60} t="+ Bomdod" s={11} c="#f3d27e" a="start" />
        <rect x="100" y="52" width="200" height="8" rx="4" fill="#1d4a3c" />
        <path d="M104 56H296" stroke="#f3c76a" stroke-width="8" stroke-linecap="round" class="v-draw" style={sv({ "--len": 192 })} />
        <path d="M104 32H196" stroke="#f3c76a" stroke-width="8" stroke-linecap="round" class="v-draw" style={sv({ "--len": 92 })} />
        <T x={310} y={60} t="butun kecha" s={10} c="#f3d27e" a="start" />
      </>
    ),
  },
  "sunnat-ratiba": {
    bg: "gold",
    T: 12,
    alt: "Jannatda uy g'isht-g'isht qurilmoqda: o'n ikki g'isht birin-ketin qo'yilib, ustiga oltin gumbaz chiqadi",
    d: () => (
      <>
        <Land k="sand" hills={false} y={128} />
        {Array.from({ length: 12 }, (_, i) => {
          const row = Math.floor(i / 4);
          const col = i % 4;
          return (
            <G key={i} x={158 + col * 22 + (row % 2 ? 0 : 0)} y={124 - row * 14}>
              <A c="m1" st={sv({ "--my": "-60px", "--mx": "0px", "animation-delay": `${i * 0.35}s` })}>
                <rect x="0" y="-13" width="20" height="12" rx="1.5" fill="#e8cf9c" stroke="#c9a77a" />
              </A>
            </G>
          );
        })}
        <A c="p7">
          <path d="M160 82A40 40 0 0 1 244 82Z" fill={GOLD} />
          <Glow x={202} y={70} r={60} o={0.3} cls="" />
        </A>
        <T x={80} y={70} t="12 rakat" s={14} c={GR} />
        <T x={330} y={70} t="jannatda uy" s={13} c="#8a5a1a" />
      </>
    ),
  },
  "sunnat-ratiba#1": {
    bg: "day",
    T: 10,
    alt: "Kun chizig'ida: bomdoddan oldin 2, peshindan oldin 4 va keyin 2, shomdan keyin 2, xuftondan keyin 2 — jami 12 munchoq idishga tushadi",
    d: () => (
      <>
        <path d="M30 60H370" stroke="#b8d5c8" stroke-width="3" stroke-linecap="round" />
        {(
          [
            [50, "Bomdod", 2, 0],
            [150, "Peshin", 4, 2],
            [250, "Shom", 0, 2],
            [340, "Xufton", 0, 2],
          ] as [number, string, number, number][]
        ).map(([x, n, b, a], i) => (
          <g key={i}>
            <circle cx={x as number} cy={60} r="6" fill={GR} />
            <T x={x as number} y={44} t={n as string} s={11} c={GR} />
            {b ? <T x={(x as number) - 16} y={84} t={`${b}`} s={14} c="#c9822d" /> : null}
            {a ? <T x={(x as number) + 16} y={84} t={`${a}`} s={14} c="#c9822d" /> : null}
          </g>
        ))}
        <G x={200} y={142}>
          <path d="M-26 0Q-30 -26 -18 -32H18Q30 -26 26 0Z" fill="#fff" opacity=".7" stroke="#b9a17c" />
          {Array.from({ length: 12 }, (_, i) => (
            <circle key={i} cx={-15 + (i % 4) * 10} cy={-6 - Math.floor(i / 4) * 8} r="3.6" fill="#c9822d" class={`p${1 + Math.floor(i / 2)}`} />
          ))}
        </G>
        <T x={260} y={130} t="= 12" s={16} c={GR} />
      </>
    ),
  },
  "bomdod-sunnati": {
    bg: "dawn",
    T: 10,
    alt: "Tarozining bir pallasida tangalar, xazina va olam, ikkinchisida bomdodning ikki rakati — ikki nur; tarozi nurlar tomonga og'adi",
    d: () => (
      <>
        <Land k="dawn" />
        <Sun x={340} y={106} r={10} c="#f7c66c" />
        <Scales
          x={200}
          y={130}
          s={1.25}
          tilt={-12}
          left={
            <g>
              <circle cx="0" cy="-12" r="9" fill="#7fb7b0" />
              <path d="M-9 -12h18M0 -21v18" stroke="#fff" stroke-width=".8" opacity=".7" />
              <Coin x={-12} y={-3} r={4} />
              <Coin x={11} y={-3} r={4} />
            </g>
          }
          right={
            <g>
              <Glow x={0} y={-8} r={14} o={0.5} cls="" />
              <Spark x={-5} y={-7} s={0.9} cls="" />
              <Spark x={6} y={-7} s={0.9} cls="" />
            </g>
          }
        />
        <T x={92} y={52} t="dunyo" s={12} c="#8a5a1a" />
        <T x={312} y={52} t="2 rakat" s={12} c={GR} />
      </>
    ),
  },
  "bomdod-sunnati#1": {
    bg: "dawn",
    T: 10,
    alt: "Ketma-ket yetti tong: har kun ufqdan quyosh chiqadi va har birida ikki rakat belgisi albatta yonadi — hech biri qoldirilmaydi",
    d: () => (
      <>
        <Land k="dawn" hills={false} y={110} />
        {Array.from({ length: 7 }, (_, i) => {
          const x = 40 + i * 53;
          return (
            <g key={i}>
              <G x={x} y={110}>
                <A c={`m${i + 1}`} st={sv({ "--my": "18px" })}>
                  <path d="M-14 0A14 14 0 0 1 14 0Z" fill="#f7c66c" />
                </A>
              </G>
              <A c={`p${i + 1}`}>
                <circle cx={x - 6} cy={128} r="4" fill={GR} />
                <circle cx={x + 6} cy={128} r="4" fill={GR} />
              </A>
              <T x={x} y={146} t={["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"][i]} s={10} c="#8a5a1a" />
            </g>
          );
        })}
      </>
    ),
  },
  "namozdan-keyingi-zikr": {
    bg: "masjid",
    T: 12,
    alt: "Tasbeh halqasi uch rangda to'ladi — 33 subhanalloh, 33 alhamdulillah, 33 Allohu akbar — va yuzinchi munchoq oltin bo'lib yonadi",
    d: () => (
      <>
        <Floor rug={false} />
        {Array.from({ length: 99 }, (_, i) => {
          const a = (i / 100) * Math.PI * 2 - Math.PI / 2;
          const c = i < 33 ? "#1d7a57" : i < 66 ? "#3a8fb7" : "#c9822d";
          return <circle key={i} cx={200 + Math.cos(a) * 54} cy={72 + Math.sin(a) * 54} r="2.6" fill={c} class={`q${1 + Math.floor(i / 17)}`} />;
        })}
        <A c="p7">
          <circle cx={200} cy={18} r="5" fill="#f3c76a" />
          <Glow x={200} y={18} r={12} o={0.5} cls="" />
        </A>
        <T x={200} y={66} t="33 · 33 · 33" s={15} c={GR} />
        <T x={200} y={86} t="+ 1 = 100" s={13} c="#c9822d" />
        <T x={70} y={54} t="Subhanalloh" s={10} c="#1d7a57" />
        <T x={330} y={54} t="Alhamdulillah" s={10} c="#3a8fb7" />
        <T x={200} y={146} t="Allohu akbar" s={10} c="#c9822d" />
      </>
    ),
  },
  "namozdan-keyingi-zikr#1": {
    bg: "masjid",
    alt: "Namozdan so'ng uch marta «Astag'firulloh» to'lqini, so'ng ravoq ichida «As-Salom» yozuvi tinch nur bilan yonadi",
    d: () => (
      <>
        <Floor rug={false} />
        <Mat x={200} y={140} w={110} />
        {[0, 1, 2].map((i) => (
          <A key={i} c={`p${i + 1}`}>
            <T x={80 + i * 120} y={26} t="Astag'firulloh" s={11} c="#4a5f56" />
          </A>
        ))}
        <A c="q5">
          <path d="M156 116V84A44 44 0 0 1 244 84V116" fill="#fff6d6" stroke={GOLD} stroke-width="3" />
          <Glow x={200} y={92} r={42} o={0.3} cls="" />
          <Ar x={200} y={102} t="أَنْتَ السَّلَامُ" s={20} c={GR} />
        </A>
      </>
    ),
  },
  "oyatal-kursi-namozdan-keyin": {
    bg: "gold",
    T: 11,
    alt: "Joynamozdan jannat darvozasigacha yo'l; har farz namozidan keyin yo'lning bir bo'lagi yonadi — beshta chiroq va darvoza nurlanadi",
    d: () => (
      <>
        <Land k="sand" hills={false} y={128} />
        <Mat x={50} y={136} w={70} />
        <path d="M80 126Q200 110 320 120" stroke="#ead7ad" stroke-width="8" fill="none" stroke-linecap="round" />
        {[0, 1, 2, 3, 4].map((i) => (
          <A key={i} c={`p${i + 1}`}>
            <Glow x={104 + i * 46} y={118 - i * 1.5} r={10} o={0.5} cls="" />
            <circle cx={104 + i * 46} cy={118 - i * 1.5} r="4" fill="#f3c76a" />
          </A>
        ))}
        <Gate x={350} y={126} w={40} h={66} />
        <A c="q6">
          <Ar x={200} y={44} t="آيَةُ الْكُرْسِيِّ" s={22} c={GR} />
        </A>
      </>
    ),
  },
  "sunnatni-uyda": {
    bg: "dusk",
    T: 10,
    alt: "Shom: oldinda uy ichida joynamoz, uyning derazalaridan nur taralib butun uy yorishadi; uzoqda masjid",
    d: () => (
      <>
        <Land k="dusk" />
        <Masjid x={330} y={118} s={0.3} P={WARM} />
        <rect x="90" y="54" width="150" height="72" fill="#e2b48c" />
        <rect x="90" y="50" width="150" height="6" rx="2" fill="#c99a72" />
        <rect x="104" y="64" width="122" height="62" fill="#5a3a26" />
        <A c="q2">
          <rect x="104" y="64" width="122" height="62" fill="#f6d28a" />
        </A>
        <A c="p3">
          <Mat x={165} y={124} w={80} />
        </A>
        <A c="q4">
          <Glow x={165} y={96} r={80} o={0.25} cls="" />
        </A>
        <Palm x={60} y={124} s={0.6} P={WARM} />
      </>
    ),
  },
  vitr: {
    bg: "night",
    T: 10,
    alt: "Kecha: qatordagi juft chiroqlar yonadi, eng oxirida bitta — toq — chiroq hammasidan yorqin yonadi",
    d: () => (
      <>
        <Dots n={30} y1={80} />
        <Moon x={60} y={30} r={9} />
        <Land k="night" hills={false} y={128} />
        {Array.from({ length: 7 }, (_, i) => {
          const last = i === 6;
          const x = 60 + i * 46;
          return (
            <G key={i} x={x} y={120}>
              <A c={`p${i + 1}`}>
                <Lamp x={10} y={0} s={last ? 1.15 : 0.7} glow={last ? 1.6 : 0.8} />
              </A>
              {i < 6 && i % 2 === 1 ? <path d={`M${-30} 10h36`} stroke="#2d5b4c" stroke-width="2" /> : null}
            </G>
          );
        })}
        <T x={336} y={146} t="vitr — toq" s={11} c="#f3d27e" />
      </>
    ),
  },
  "sajdada-duo": {
    bg: "masjid",
    T: 10,
    alt: "Joynamozning sajda joyi nurlanadi; yuqoridan nur ustuni tushadi va pastdan ko'plab duo uchqunlari unga qarab ko'tariladi",
    d: () => (
      <>
        <A c="q2">
          <path d="M180 -10H220L236 128H164Z" fill="#ffe7a8" opacity=".35" />
        </A>
        <Floor rug={false} />
        <Mat x={200} y={142} w={130} />
        <Glow x={200} y={126} r={16} o={0.6} />
        {Array.from({ length: 10 }, (_, i) => (
          <G key={i} x={186 + (i % 5) * 7} y={120}>
            <g class="v-float" style={sv({ "--f": "3s", "animation-delay": `${-i * 0.3}s`, "--rise": "-110px" })}>
              <circle r="1.8" fill="#f3c76a" />
            </g>
          </G>
        ))}
        <T x={300} y={60} t="eng yaqin holat" s={12} c={GR} />
      </>
    ),
  },
  salovat: {
    bg: "masjid",
    T: 9,
    alt: "Bitta salovat nuri osmonga ko'tariladi, javobiga o'nta rahmat nuri yomg'irdek yog'iladi — 1 ga 10",
    d: () => (
      <>
        <Floor rug={false} />
        <G x={200} y={118}>
          <A c="m1" st={sv({ "--my": "0px" })}>
            <g class="x3">
              <Spark x={0} y={0} s={1.4} cls="" />
            </g>
          </A>
        </G>
        <G x={200} y={30}>
          <A c="p2">
            <Spark x={0} y={0} s={1.4} cls="" />
          </A>
        </G>
        <T x={120} y={100} t="1" s={22} c={GR} />
        <T x={286} y={100} t="10" s={22} c="#c9822d" />
        {Array.from({ length: 10 }, (_, i) => (
          <G key={i} x={130 + i * 15} y={40}>
            <A c="q4">
              <g class="v-fall" style={sv({ "--f": "2.4s", "animation-delay": `${-i * 0.24}s`, "--fall": "80px" })}>
                <Spark x={0} y={0} s={0.6} c="#f3c76a" cls="" />
              </g>
            </A>
          </G>
        ))}
      </>
    ),
  },
};
