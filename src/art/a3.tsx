/** Hadis lavhalari 3/4: uy, uyqu, muomala va oila */
import { WARM, FRESH, DUSK, DARK, Moon, Sun, Palm, House, Masjid, Lamp, Bowl, Jug, Tree, Uhud } from "../scenes";
import { A, Ar, Beads, Bed, Book, Bread, Bubble, Check, Cloth, Coin, Cushion, Date1, Dome, Door, Dots, Drop, Flame, Flower, Floor, Footprint, G, Gift, Glow, Heart, Land, Leaf, Miswak, Num, Pill, Pot, Q, Rise, Road, Sandal, Sandals, Shield, Skin, Spark, Sprout, Stone, sv, T, Thorn, Waves, Win, Wisp } from "./kit";
import type { Art } from "./types";

const GR = "#135e48";
const GOLD = "#c9a24d";
const BROWN = "#8a4f1f";
const LIGHT = "#f3d27e";

/** O'chiq moy chiroq */
const LampOff = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-23 -7Q-14 -1 0 -1Q14 -1 18 -8Q16 -15 4 -16Q-8 -16 -16 -12L-23 -11Z" fill="#6e5a46" />
    <path d="M17 -9q7-2 6-9" stroke="#6e5a46" stroke-width="2.6" fill="none" stroke-linecap="round" />
    <path d="M-21 -13q-2 -6 2 -10" stroke="#8a8f8c" stroke-width="1.2" fill="none" opacity=".6" />
  </g>
);
/** Supurgi */
const Broom = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 -56V-14" stroke="#8a6440" stroke-width="3" stroke-linecap="round" />
    <path d="M-10 0L-5 -16H5L10 0Z" fill="#d8b56a" />
    <path d="M-6 -2L-3 -14M0 -1V-14M6 -2L3 -14" stroke="#b8923f" stroke-width="1" />
    <path d="M-5 -14H5" stroke="#8a6440" stroke-width="2.4" />
  </g>
);
/** Yozuvli o'ram (xabar) */
const Note = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x="-20" y="-26" width="40" height="30" rx="2" fill="#f4e6c4" />
    <path d="M-14 -19h26M-14 -13h22M-14 -7h26" stroke="#8a6a3e" stroke-width="1.2" opacity=".7" />
    <rect x="-23" y="-29" width="46" height="5" rx="2.5" fill="#d9c08f" />
    <rect x="-23" y="1" width="46" height="5" rx="2.5" fill="#d9c08f" />
  </g>
);
/** Qorong'i bulut (yomon tush, g'am) */
const DarkCloud = ({ x, y, s = 1, c = "#3b3f48" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M-26 0a10 10 0 0 1 6-14a13 13 0 0 1 24-6a11 11 0 0 1 18 6a9 9 0 0 1 4 14Z" fill={c} opacity=".9" />
);
/** Ikki uy va oradagi yo'lak */
const TwoHouses = ({ lit }: { lit?: boolean }) => (
  <>
    <Land k="sand" y={128} />
    <House x={22} y={128} w={84} h={52} P={WARM} lit={lit} />
    <House x={294} y={128} w={84} h={52} P={WARM} lit={lit} />
    <path d="M104 124Q200 110 296 124" stroke="#c9ab80" stroke-width="1.6" fill="none" stroke-dasharray="3 5" />
  </>
);

export const A3: Record<string, Art> = {
  surma: {
    bg: "day",
    T: 10,
    alt: "Ismid toshi va surmadon yonida uzoq manzara ustidagi tuman tarqalib, Uhud tog'i va xurmolar ravshan ko'rinadi",
    d: () => (
      <>
        <g transform="translate(250 0)">
          <Uhud P={FRESH} />
        </g>
        <Land k="green" y={128} />
        <Palm x={250} y={128} s={0.7} P={FRESH} />
        <Palm x={330} y={130} s={0.6} P={FRESH} alt />
        <g class="x3">
          <rect x="190" y="0" width="220" height="150" fill="#eef3ee" opacity=".82" />
        </g>
        <Q s={3}>
          <Spark x={240} y={40} s={0.8} />
          <Spark x={330} y={56} s={0.6} d={-1} />
        </Q>
        <g transform="translate(96 128)">
          <path d="M-14 0Q-18 -16 -8 -26H8Q18 -16 14 0Z" fill="#3d4f5a" />
          <rect x="-7" y="-32" width="14" height="6" rx="2" fill="#c9a24d" />
          <path d="M4 -32L12 -58" stroke="#c9a24d" stroke-width="2.4" stroke-linecap="round" />
          <circle cx="12.5" cy="-59" r="2.4" fill="#c9a24d" />
        </g>
        <g transform="translate(140 128)">
          <path d="M-10 0L-12 -8L-4 -16L8 -14L12 -4L6 0Z" fill="#2c3238" />
          <path d="M-4 -16L0 -6L8 -14M0 -6L-12 -8" stroke="#56606a" stroke-width="1" fill="none" />
        </g>
        <Q s={1}>
          <T x={116} y={40} t="ismid" s={13} c={GR} />
        </Q>
        <Q s={4}>
          <T x={292} y={146} t="ko'zni ravshan qiladi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "uyga-kirish": {
    bg: "dusk",
    T: 10,
    alt: "Shom: uy eshigida «Bismillah» yozuvi yonadi; eshik oldida poylab turgan tutunlar «na tunash joyi, na kechki ovqat bor» deb ortga qaytib ketadi",
    d: () => (
      <>
        <Land k="dusk" y={128} />
        <House x={170} y={128} w={140} h={74} P={DUSK} lit />
        <Q s={1} p>
          <Ar x={224} y={44} t="بِسْمِ اللَّهِ" s={22} c="#fff4d6" />
        </Q>
        <Q s={1}>
          <Glow x={212} y={108} r={26} o={0.4} />
        </Q>
        <g class="x3">
          <G x={140} y={120}>
            <A c="v-bob">
              <Wisp x={0} y={0} s={1.1} />
            </A>
          </G>
          <G x={112} y={104}>
            <A c="v-bob" st={sv({ "animation-delay": "-1s" })}>
              <Wisp x={0} y={0} s={0.9} />
            </A>
          </G>
        </g>
        <G x={40} y={92}>
          <A c="m3" st={sv({ "--mx": "90px", "--my": "24px" })}>
            <g class="x6">
              <Wisp x={0} y={0} s={0.9} />
              <Wisp x={24} y={14} s={0.75} />
            </g>
          </A>
        </G>
        <Q s={4}>
          <T x={70} y={44} t="na tunash joyi," s={11} c="#fff4d6" />
          <T x={70} y={60} t="na kechki ovqat" s={11} c="#fff4d6" />
        </Q>
      </>
    ),
  },
  "uyga-kirish#1": {
    bg: "asr",
    T: 10,
    alt: "Uy eshigi ochiladi va «Assalamu alaykum» salomi muborak nur bo'lib ichkariga suzib kiradi, uy yorishadi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Palm x={60} y={128} s={0.75} P={WARM} />
        <House x={190} y={128} w={130} h={74} P={WARM} />
        <Door x={234} y={128} w={30} h={46} cls="v-door" />
        <G x={234} y={88}>
          <A c="m2" st={sv({ "--mx": "-120px", "--my": "-40px" })}>
            <g class="x5">
              <Bubble x={0} y={0} w={118} h={28} ar="السَّلَامُ عَلَيْكُمْ" s={12} />
            </g>
          </A>
        </G>
        <Q s={5}>
          <Glow x={255} y={84} r={56} o={0.3} />
          <Spark x={210} y={64} s={0.8} />
          <Spark x={300} y={70} s={0.6} d={-1} />
        </Q>
        <Q s={5}>
          <T x={255} y={36} t="muborak va pokiza salom" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "uyga-kirib-miswak": {
    bg: "room",
    T: 9,
    alt: "Xona ichi: eshik ochilib tashqaridan yorug' tushadi, tokchadagi miswak birinchi bo'lib yorishib chaqnaydi",
    d: () => (
      <>
        <Floor rug={false} />
        <Door x={80} y={118} w={44} h={76} light="#fff1cc" cls="v-door" />
        <rect x="190" y="62" width="150" height="6" rx="2" fill="#b98a5a" />
        <Q s={2}>
          <Glow x={262} y={52} r={30} o={0.35} />
        </Q>
        <Miswak x={262} y={58} len={60} />
        <Q s={2}>
          <Spark x={298} y={50} s={0.8} />
        </Q>
        <Jug x={210} y={62} s={0.6} />
        <Q s={3}>
          <T x={265} y={100} t="avvalo — miswak" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "uydan-chiqish-duosi": {
    bg: "dawn",
    T: 11,
    alt: "Uydan yo'lga chiqishda tavakkul duosi aytiladi: yo'l ustida «hidoyat», «kifoya», «himoya» belgilari paydo bo'ladi, tutunlar uzoqlashadi",
    d: () => (
      <>
        <Land k="dawn" y={124} />
        <Road top={98} x0={250} w0={8} w1={160} c="#efdcbc" />
        <House x={20} y={124} w={96} h={62} P={WARM} />
        <Door x={52} y={124} w={22} h={32} cls="v-door" />
        <Q s={1}>
          <Ar x={200} y={30} t="بِسْمِ اللَّهِ تَوَكَّلْتُ عَلَى اللَّهِ" s={17} c={BROWN} />
        </Q>
        {(
          [
            [178, 70, "hidoyat", 2],
            [258, 62, "kifoya", 3],
            [338, 70, "himoya", 4],
          ] as [number, number, string, number][]
        ).map(([x, y, t, s]) => (
          <Q key={t} s={s} p>
            <circle cx={x} cy={y} r={13} fill="#fff" opacity=".85" />
            {s === 2 && <Spark x={x} y={y} s={1} />}
            {s === 3 && <Check x={x} y={y} r={9} />}
            {s === 4 && <Shield x={x} y={y + 6} s={0.42} />}
            <T x={x} y={y + 26} t={t} s={10} c={GR} />
          </Q>
        ))}
        <G x={360} y={120}>
          <A c="m5" st={sv({ "--mx": "-200px", "--my": "-10px" })}>
            <g class="x7">
              <Wisp x={0} y={0} s={0.8} />
              <Wisp x={18} y={-10} s={0.6} />
            </g>
          </A>
        </G>
      </>
    ),
  },
  "uy-yumushiga-yordam": {
    bg: "room",
    T: 11,
    alt: "Uy ichida supurgi supuradi, qozon qaynaydi, kovush tikiladi; derazadan azon to'lqini eshitilgach, supurgi chetga qo'yiladi — namoz vaqti",
    d: () => (
      <>
        <Win x={320} y={80} w={66} h={66} sky="#e6efe6">
          <Masjid x={320} y={80} s={0.26} P={FRESH} />
        </Win>
        <Floor rug={false} />
        <g class="x5">
          <g class="v-swing" style={sv({ "transform-origin": "110px 70px", "--a0": "-14deg", "--a1": "14deg" })}>
            <Broom x={110} y={132} s={1.1} />
          </g>
          <circle cx="94" cy="138" r="1.4" fill="#a8916c" />
          <circle cx="128" cy="140" r="1.2" fill="#a8916c" />
        </g>
        <Q s={5}>
          <G x={42} y={130} r={-12}>
            <Broom x={0} y={0} s={1.1} />
          </G>
        </Q>
        <Pot x={196} y={132} s={0.9} steam />
        <Sandal x={254} y={136} s={1.3} />
        <path d="M262 122l8 -10" stroke="#8a8f8c" stroke-width="1.2" />
        <Q s={1}>
          <T x={150} y={40} t="ahlining xizmatida" s={13} c={GR} />
        </Q>
        <Q s={5}>
          <Waves x={350} y={60} c={GR} r={8} />
          <T x={320} y={26} t="namoz vaqti — namozga" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "eshik-idishlarni-yopish": {
    bg: "roomN",
    T: 11,
    alt: "Tun: navbat bilan chiroq o'chadi, eshik yopiladi, mesh og'zi bog'lanadi va taom ustiga yopqich yopiladi — to'rt raqam birin-ketin yonadi",
    d: () => (
      <>
        <Floor dark rug={false} />
        <g class="x5">
          <Glow x={200} y={80} r={170} c="#ffd98c" o={0.08} cls="" />
        </g>
        <g class="x2">
          <Lamp x={80} y={118} s={1.1} />
        </g>
        <Q s={2}>
          <LampOff x={80} y={118} s={1.1} />
        </Q>
        <Door x={170} y={118} w={36} h={60} c="#5a4030" frame="#3d5a4c" light="#ffe3a0" />
        <g class="x3">
          <path d="M152 118V76A18 18 0 0 1 188 76V118Z" fill="#ffe3a0" opacity=".9" />
        </g>
        <g class="x4">
          <Skin x={250} y={118} s={1} />
        </g>
        <Q s={4}>
          <Skin x={250} y={118} s={1} tied />
        </Q>
        <Bowl x={326} y={120} s={0.9} />
        <G x={326} y={104}>
          <A c="m5" st={sv({ "--my": "-30px" })}>
            <path d="M-24 0Q0 -16 24 0Z" fill="#c9a24d" />
            <circle cx="0" cy="-9" r="2.4" fill="#8a6440" />
          </A>
        </G>
        {[80, 170, 250, 326].map((x, i) => (
          <Q key={x} s={i + 2} p>
            <Num x={x - (i === 0 ? 18 : 0)} y={36} n={i + 1} r={9} c={GOLD} tc="#10221c" />
          </Q>
        ))}
      </>
    ),
  },
  "yotish-sunnati": {
    bg: "roomN",
    T: 11,
    alt: "Tun: tahorat ko'zasi, so'ng to'shakning o'ng tomonidagi yostiq yorishadi; «Bismika Allohumma amutu va ahya» duosi so'nggi so'z bo'lib yoziladi",
    d: () => (
      <>
        <Win x={330} y={84} w={44} h={58} sky="#0b2a26" frame="#3d5a4c">
          <Moon x={336} y={50} r={7} thin />
        </Win>
        <Floor dark rug={false} />
        <Bed x={190} y={130} w={190} dark />
        <G x={60} y={128}>
          <A c="m1" st={sv({ "--my": "-20px" })}>
            <Jug x={0} y={0} s={0.9} c="#9a6b42" />
            <Drop x={14} y={-4} s={0.7} />
          </A>
        </G>
        <Q s={1}>
          <T x={60} y={78} t="tahorat" s={10} c={LIGHT} />
        </Q>
        <Q s={3}>
          <Glow x={268} y={112} r={24} o={0.4} />
          <T x={268} y={86} t="o'ng yonbosh" s={10} c={LIGHT} />
        </Q>
        <Q s={5} p>
          <Ar x={170} y={44} t="بِاسْمِكَ اللَّهُمَّ أَمُوتُ وَأَحْيَا" s={18} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "toshakni-qoqish": {
    bg: "roomN",
    T: 9,
    alt: "Yotishdan oldin to'shak qoqiladi: to'shak silkinib, ustidagi chang va xas-xashaklar uchib ketadi, so'ng toza to'shak ustida nur chaqnaydi",
    d: () => (
      <>
        <Floor dark rug={false} />
        <Lamp x={360} y={118} s={0.9} />
        <g class="x4">
          <A c="v-shake" st={sv({ "--sh": "3px" })}>
            <Bed x={190} y={128} w={200} dark />
          </A>
        </g>
        <Q s={4}>
          <Bed x={190} y={128} w={200} dark />
          <Spark x={150} y={100} s={0.8} c="#fff4c8" />
          <Spark x={232} y={96} s={0.6} c="#fff4c8" d={-1} />
        </Q>
        <Q s={1} h={4}>
          {[110, 150, 190, 230, 260].map((x, i) => (
            <circle key={x} cx={x} cy={102} r="1.8" fill="#9aa39f" class="v-float" style={sv({ "animation-delay": `${-i * 0.5}s`, "--f": "1.8s", "--rise": "-30px", "--fx": `${(i - 2) * 8}px` })} />
          ))}
          <Leaf x={140} y={104} r={40} c="#7a6a4a" />
          <Leaf x={238} y={104} r={-30} c="#7a6a4a" />
        </Q>
        <Q s={2}>
          <T x={190} y={42} t="to'shakni qoqing" s={13} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "muavvizat-puflash": {
    bg: "roomN",
    T: 11,
    alt: "Tunda to'shak ustiga uchta nur halqasi — «Ixlos», «Falaq», «Nos» — birin-ketin tushib, uni o'rab oladi; uch marta",
    d: () => (
      <>
        <Floor dark rug={false} />
        <Bed x={200} y={130} w={200} dark />
        {(
          [
            ["الإخلاص", 1, 70],
            ["الفلق", 3, 88],
            ["الناس", 5, 106],
          ] as [string, number, number][]
        ).map(([t, s, r]) => (
          <G key={t} x={200} y={118}>
            <A c={`m${s}`} st={sv({ "--my": "-40px" })}>
              <ellipse cx="0" cy="0" rx={r} ry={r * 0.22} fill="none" stroke={LIGHT} stroke-width="2" opacity=".8" />
            </A>
          </G>
        ))}
        {(
          [
            ["الإخلاص", 1, 110],
            ["الفلق", 3, 200],
            ["الناس", 5, 290],
          ] as [string, number, number][]
        ).map(([t, s, x]) => (
          <Q key={t} s={s} p>
            <Pill x={x} y={34} w={76} h={24} ar={t} s={11} c="#1d3b31" tc={LIGHT} />
          </Q>
        ))}
        <Q s={7} p>
          <T x={350} y={80} t="×3" s={20} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "oyatal-kursi-uyqu": {
    bg: "predawn",
    T: 12,
    alt: "Tun bo'yi to'shak ustida nurli muhofiz gumbazi turadi; tutunlar unga yaqinlasha olmay qaytadi, osmon tongga qadar yorishadi",
    d: () => (
      <>
        <g class="v-sky">
          <rect x="-10" y="-10" width="420" height="170" fill="#04161c" />
          <Dots n={30} y1={80} />
        </g>
        <Floor dark rug={false} />
        <Bed x={200} y={130} w={180} dark />
        <Q s={1}>
          <Ar x={200} y={30} t="آيَةُ الْكُرْسِيِّ" s={20} c={LIGHT} />
        </Q>
        <Q s={2} p>
          <Dome x={200} y={130} r={96} c={LIGHT} o={0.9} />
        </Q>
        {[
          [44, 80, 1],
          [356, 70, -1],
        ].map(([x, y, d], i) => (
          <Q key={i} s={3} h={6}>
            <A c="v-swing" st={sv({ "transform-origin": `${x}px ${y + 60}px`, "--a0": "0deg", "--a1": `${d * 6}deg`, "--st": "1.4s" })}>
              <Wisp x={x} y={y} s={0.9} />
            </A>
          </Q>
        ))}
        <Q s={6}>
          <T x={200} y={52} t="tong otguncha muhofiz" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "fotima-tasbehi": {
    bg: "roomN",
    T: 11,
    alt: "Tasbeh halqasi uch rangda to'ladi: 34 takbir, 33 tasbeh, 33 hamd — so'ng «xizmatkordan yaxshiroq» yozuvi",
    d: () => {
      const segs: [number, number, string, string, number][] = [
        [0, 34, "#e3b24d", "Allohu akbar · 34", 1],
        [34, 67, "#6fb48f", "Subhanalloh · 33", 3],
        [67, 100, "#7fb7d0", "Alhamdulillah · 33", 5],
      ];
      return (
        <>
          <Floor dark rug={false} />
          <Beads x={200} y={74} r={44} n={100} c="#4d5f57" spin={false} />
          {segs.map(([a, b, c, t, s], k) => (
            <Q key={k} s={s}>
              {Array.from({ length: b - a }, (_, j) => {
                const i = a + j;
                const ang = (i / 100) * Math.PI * 2 - Math.PI / 2;
                return <circle key={i} cx={(200 + Math.cos(ang) * 44).toFixed(1)} cy={(74 + Math.sin(ang) * 44).toFixed(1)} r="2.2" fill={c} />;
              })}
              <T x={[70, 330, 200][k]} y={[50, 50, 142][k]} t={t} s={10.5} c={c} />
            </Q>
          ))}
          <Q s={7} p>
            <T x={200} y={78} t="xizmatkordan" s={11} c={LIGHT} />
            <T x={200} y={92} t="yaxshiroq" s={11} c={LIGHT} />
          </Q>
        </>
      );
    },
  },
  "baqara-oxiri": {
    bg: "night",
    T: 10,
    alt: "Tun: Baqara surasining so'nggi ikki oyati ikki nurli satr bo'lib yonadi va uy ustiga yopinchiq kabi yoyiladi — kifoya qiladi",
    d: () => (
      <>
        <Dots n={34} y1={70} />
        <Moon x={350} y={30} r={8} />
        <Land k="night" y={130} />
        <House x={150} y={130} w={100} h={56} P={DARK} lit />
        <Q s={1} p>
          <Pill x={200} y={24} w={170} h={22} ar="آمَنَ الرَّسُولُ" s={11} c="#1d4a3c" tc={LIGHT} />
        </Q>
        <Q s={2} p>
          <Pill x={200} y={50} w={170} h={22} ar="لَا يُكَلِّفُ اللَّهُ نَفْسًا" s={11} c="#1d4a3c" tc={LIGHT} />
        </Q>
        <Q s={4}>
          <path d="M120 76Q200 56 280 76L270 84Q200 66 130 84Z" fill={LIGHT} opacity=".55" />
          <Dome x={200} y={130} r={84} c={LIGHT} o={0.7} />
        </Q>
        <Q s={5}>
          <T x={330} y={110} t="kifoya qiladi" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  "mulk-surasi": {
    bg: "night",
    T: 11,
    alt: "Tun osmonida «Tabarak» yozuvi atrofida o'ttizta yulduz halqasi birin-ketin yonadi — o'ttiz oyatli sura shafoat qiladi",
    d: () => (
      <>
        <Land k="night" y={134} hills={false} />
        {Array.from({ length: 30 }, (_, i) => {
          const a = (i / 30) * Math.PI * 2 - Math.PI / 2;
          return (
            <g key={i}>
              <circle cx={(200 + Math.cos(a) * 92).toFixed(1)} cy={(70 + Math.sin(a) * 50).toFixed(1)} r="1.6" fill="#2d5b4c" />
              <Q s={1 + Math.floor(i / 5)}>
                <Spark x={+(200 + Math.cos(a) * 92).toFixed(1)} y={+(70 + Math.sin(a) * 50).toFixed(1)} s={0.5} c="#fff4c8" d={-i * 0.2} />
              </Q>
            </g>
          );
        })}
        <Ar x={200} y={80} t="تَبَارَكَ" s={30} c={LIGHT} />
        <Q s={7} p>
          <Pill x={200} y={140} w={120} h={18} t="30 oyat — shafoat" s={10} c={LIGHT} tc="#0b2a22" />
        </Q>
      </>
    ),
  },
  "erta-uxlash": {
    bg: "night",
    T: 10,
    alt: "Xuftondan so'ng uy oldidagi suhbat pufakchalari so'nadi, deraza chirog'i o'chadi va osmonda yulduzlar yorishadi — erta uyqu",
    d: () => (
      <>
        <Dots n={36} y1={80} />
        <Moon x={60} y={34} r={9} thin />
        <Land k="night" y={130} />
        <Masjid x={330} y={130} s={0.3} P={DARK} />
        <House x={130} y={130} w={110} h={60} P={DARK} />
        <g class="x5">
          <rect x="191.6" y="86.8" width="13.2" height="10.2" rx="1" fill="#f3c76a" />
          <Glow x={198} y={92} r={18} c="#f3c76a" o={0.3} />
        </g>
        <Q s={1} h={4}>
          <Bubble x={110} y={70} w={44} h={18} t="…" s={14} c="#1d4a3c" tc={LIGHT} tail="br" />
        </Q>
        <Q s={2} h={4}>
          <Bubble x={262} y={60} w={44} h={18} t="…" s={14} c="#1d4a3c" tc={LIGHT} tail="bl" />
        </Q>
        <Q s={5}>
          <T x={200} y={146} t="xuftondan keyin — erta uyqu" s={11} c={LIGHT} />
        </Q>
      </>
    ),
  },
  qaylula: {
    bg: "noon",
    T: 9,
    alt: "Juma kuni peshindan so'ng: tik turgan quyosh ostida xurmo soyasida ko'rpacha — qisqa qaylula",
    d: () => (
      <>
        <Sun x={200} y={20} r={13} c="#f7d27a" rays />
        <Land k="sand" y={130} />
        <Masjid x={340} y={130} s={0.3} P={WARM} />
        <ellipse cx="150" cy="134" rx="66" ry="9" fill="#5a7a5a" opacity=".22" />
        <Palm x={150} y={132} s={0.95} P={WARM} />
        <Cushion x={170} y={136} w={44} c="#1d7a57" />
        <Q s={1}>
          {["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"].map((d, i) => (
            <g key={d}>
              <rect x={264 + i * 18} y={12} width={16} height={15} rx={4} fill={i === 4 ? GR : "#fff"} opacity={i === 4 ? 1 : 0.7} />
              <T x={272 + i * 18} y={23} t={d} s={7} c={i === 4 ? "#fff" : "#7e918a"} />
            </g>
          ))}
        </Q>
        <Q s={3}>
          <T x={292} y={52} t="jumadan keyin" s={11} c={GR} />
          <T x={292} y={68} t="qaylula" s={13} c={BROWN} />
        </Q>
      </>
    ),
  },
  "tush-odobi": {
    bg: "night",
    T: 11,
    alt: "Tun: to'shak ustidan yaxshi tush nurli pufak bo'lib ko'tariladi; qo'rqinchli tush qorong'i bulut bo'lib chap tomonga suriladi va panoh so'ralgach tarqab ketadi",
    d: () => (
      <>
        <Dots n={30} y1={70} />
        <Floor dark rug={false} />
        <Bed x={200} y={130} w={170} dark />
        <G x={270} y={100}>
          <A c="m1" st={sv({ "--my": "40px" })}>
            <circle cx="0" cy="-36" r="22" fill="#fff4c8" opacity=".22" />
            <Spark x={-6} y={-40} s={0.8} c="#fff4c8" />
            <Spark x={8} y={-30} s={0.5} c="#fff4c8" />
          </A>
        </G>
        <Q s={1}>
          <T x={300} y={30} t="yaxshi tush — Allohdan" s={10.5} c={LIGHT} />
        </Q>
        <G x={70} y={70}>
          <A c="m3" st={sv({ "--mx": "70px" })}>
            <g class="x6">
              <DarkCloud x={0} y={0} s={1.2} />
            </g>
          </A>
        </G>
        <Q s={4} p>
          <Shield x={130} y={98} s={0.7} />
        </Q>
        <Q s={4}>
          <Ar x={92} y={30} t="أَعُوذُ بِاللَّهِ" s={16} c={LIGHT} />
        </Q>
        <Q s={6}>
          <T x={70} y={146} t="zarar bermaydi" s={10} c={LIGHT} />
        </Q>
      </>
    ),
  },
  tabassum: {
    bg: "day",
    T: 9,
    alt: "Keng dalada mayda bir gul ochilib nur sochadi; atrofida yorug' halqa kengayadi — yaxshilikning kichigi yo'q",
    d: () => (
      <>
        <Land k="green" y={124} />
        {Array.from({ length: 22 }, (_, i) => (
          <path key={i} d={`M${12 + i * 18} 138q2 -8 0 -12M${18 + i * 18} 140q-2 -7 1 -10`} stroke="#8fb58a" stroke-width="1.4" fill="none" />
        ))}
        <Q s={2}>
          <Glow x={200} y={110} r={34} o={0.35} />
        </Q>
        <Q s={1} p>
          <Flower x={200} y={132} s={1} />
        </Q>
        <Q s={3}>
          <g transform="translate(200 110)">
            <circle r="16" fill="none" stroke="#f3c76a" stroke-width="2" class="v-ring" style={sv({ "--rs": 3.4 })} />
          </g>
        </Q>
        <Q s={4}>
          <T x={200} y={40} t="yaxshilikdan hech narsani" s={12} c={GR} />
          <T x={200} y={58} t="kichik sanama" s={14} c={BROWN} />
        </Q>
      </>
    ),
  },
  "tabassum#1": {
    bg: "day",
    T: 10,
    alt: "Iliq tabassum yoyi chiziladi, undan oltin tanga ajralib sadaqa qutisiga tushadi, quti nurlanadi — tabassum sadaqadir",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        <path d="M150 52Q200 92 250 52" stroke="#e3a43a" stroke-width="6" fill="none" stroke-linecap="round" class="v-draw" style={sv({ "--len": 130 })} />
        <G x={200} y={118}>
          <A c="m4" st={sv({ "--my": "-46px" })}>
            <Coin x={0} y={0} r={7} />
          </A>
        </G>
        <g transform="translate(200 132)">
          <rect x="-26" y="-20" width="52" height="22" rx="3" fill={GR} />
          <rect x="-10" y="-22" width="20" height="3" rx="1.5" fill="#0b3a2c" />
        </g>
        <Q s={5}>
          <Glow x={200} y={116} r={30} o={0.35} />
        </Q>
        <Q s={5}>
          <T x={320} y={60} t="tabassum —" s={12} c={GR} />
          <T x={320} y={78} t="sadaqa" s={15} c={BROWN} />
        </Q>
      </>
    ),
  },
  "salomni-yoyish": {
    bg: "asr",
    T: 11,
    alt: "Bir qator uylar: «Assalamu alaykum» pufagi uydan uyga sakrab boradi, har bir uy ustida yurak paydo bo'ladi — salom muhabbatni yoyadi",
    d: () => {
      const xs = [40, 130, 220, 310];
      return (
        <>
          <Land k="sand" y={128} />
          {xs.map((x, i) => (
            <g key={x}>
              <House x={x} y={128} w={62} h={40} P={WARM} />
              <Q s={i + 2} p>
                <Heart x={x + 31} y={74} s={1} />
              </Q>
              <Q s={i + 1} h={i < 3 ? i + 2 : undefined}>
                <Bubble x={x + 31} y={46} w={96} h={24} ar="السَّلَامُ عَلَيْكُمْ" s={10} />
              </Q>
            </g>
          ))}
          <Q s={6}>
            <T x={200} y={146} t="salomni yoyinglar" s={12} c={GR} />
          </Q>
        </>
      );
    },
  },
  "salomni-yoyish#1": {
    bg: "masjid",
    T: 11,
    alt: "Uch salom pufagi ketma-ket chiqadi: «Assalamu alaykum» — 10, «…va rohmatulloh» — 20, «…va barokatuh» — 30 savob",
    d: () => (
      <>
        <Floor rug={false} />
        {(
          [
            ["السَّلَامُ عَلَيْكُمْ", "10", 1],
            ["… وَرَحْمَةُ اللَّهِ", "20", 3],
            ["… وَبَرَكَاتُهُ", "30", 5],
          ] as [string, string, number][]
        ).map(([a, n, s], i) => (
          <g key={n}>
            <Q s={s} p>
              <Bubble x={150} y={30 + i * 34} w={170} h={26} ar={a} s={11} tail="r" />
            </Q>
            <Q s={s + 1} p>
              <circle cx={290} cy={30 + i * 34} r={14} fill={[GR, "#1d7a57", GOLD][i]} />
              <T x={290} y={35 + i * 34} t={n} s={13} c="#fff" />
            </Q>
          </g>
        ))}
        <Q s={7}>
          <T x={350} y={140} t="savob" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  musofaha: {
    bg: "day",
    T: 10,
    alt: "Ikki nurli chiroq bir-biriga yaqinlashib uchrashadi; yonma-yon turganlarida ulardan qorong'i yaproqlar to'kilib ketadi — ajralishdan oldin kechiriladi",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        <G x={180} y={84}>
          <A c="m1" st={sv({ "--mx": "-110px" })}>
            <circle r="16" fill="#ffe3a0" opacity=".5" />
            <circle r="9" fill="#f3c76a" />
          </A>
        </G>
        <G x={220} y={84}>
          <A c="m1" st={sv({ "--mx": "110px" })}>
            <circle r="16" fill="#ffe3a0" opacity=".5" />
            <circle r="9" fill="#f3c76a" />
          </A>
        </G>
        <Q s={3} h={6}>
          {[170, 186, 204, 222, 232].map((x, i) => (
            <G key={x} x={x} y={92}>
              <g class="v-fall" style={sv({ "--f": "1.8s", "--fall": "34px", "--fx": `${(i - 2) * 6}px`, "animation-delay": `${-i * 0.35}s` })}>
                <Leaf x={0} y={0} s={0.7} r={i * 40} c="#4a4440" />
              </g>
            </G>
          ))}
        </Q>
        <Q s={3}>
          <Glow x={200} y={84} r={34} o={0.3} />
        </Q>
        <Q s={5}>
          <T x={200} y={40} t="ajralishdan oldin kechiriladi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "yaxshi-soz": {
    bg: "day",
    T: 10,
    alt: "Ikki yo'l: chapda ichida gul bor yaxshi so'z pufagi ochiladi; o'ngda tikanli so'z pufagi o'chib, o'rnida osuda oy — sukut",
    d: () => (
      <>
        <Land k="green" y={130} hills={false} />
        <Q s={1} p>
          <g transform="translate(120 70)">
            <rect x="-50" y="-26" width="100" height="52" rx="26" fill="#fff" />
            <path d="M-12 25l-6 12 18 -12z" fill="#fff" />
            <Flower x={-14} y={16} s={0.9} />
            <Flower x={14} y={16} s={0.9} c="#f6d0b8" />
          </g>
        </Q>
        <Q s={1}>
          <T x={120} y={128} t="yaxshi so'z" s={12} c={GR} />
        </Q>
        <g class="x3">
          <g transform="translate(280 70)">
            <path d="M-46 0l8 -14 8 6 6 -16 8 10 10 -12 4 14 12 -6 -2 16 12 4 -12 8 6 12 -14 -2 -4 14 -10 -10 -8 12 -6 -12 -14 6 2 -14 -12 -4Z" fill="#6b5a5a" opacity=".8" />
          </g>
        </g>
        <Q s={3} p>
          <g transform="translate(280 70)">
            <circle r="26" fill="#1d4a3c" />
            <Moon x={0} y={0} r={11} thin />
          </g>
        </Q>
        <Q s={3}>
          <T x={280} y={128} t="yoki sukut" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "yaxshi-soz#1": {
    bg: "day",
    T: 9,
    alt: "Yaxshi so'z pufagidan nurli tanga ajralib, pastdagi sadaqa qutisiga tushadi — yaxshi so'z sadaqadir",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        <Q s={1} p>
          <Bubble x={150} y={42} w={130} h={30} t="yaxshi so'z" s={13} />
        </Q>
        <G x={250} y={118}>
          <A c="m3" st={sv({ "--mx": "-100px", "--my": "-70px" })}>
            <Coin x={0} y={0} r={7} />
          </A>
        </G>
        <g transform="translate(250 132)">
          <rect x="-26" y="-20" width="52" height="22" rx="3" fill={GR} />
          <rect x="-10" y="-22" width="20" height="3" rx="1.5" fill="#0b3a2c" />
        </g>
        <Q s={4}>
          <Glow x={250} y={116} r={28} o={0.35} />
          <T x={250} y={80} t="sadaqa" s={14} c={BROWN} />
        </Q>
      </>
    ),
  },
  "keraksizni-tark": {
    bg: "masjid",
    T: 10,
    alt: "Stol atrofidagi chalkash gap pufaklari va keraksiz narsalar birin-ketin yo'qoladi, o'rtadagi kitob esa tiniq nur bilan qoladi",
    d: () => (
      <>
        <Floor rug={false} />
        <rect x="140" y="104" width="120" height="10" rx="3" fill="#b98a5a" />
        <path d="M150 114V140M250 114V140" stroke="#8a6440" stroke-width="4" />
        <Book x={200} y={104} s={1.1} />
        {(
          [
            [80, 50, "~?~"],
            [310, 44, "…!"],
            [96, 94, "#?"],
            [320, 96, "~~"],
          ] as [number, number, string][]
        ).map(([x, y, t], i) => (
          <g key={i} class={`x${i + 2}`}>
            <Bubble x={x} y={y} w={52} h={22} t={t} s={11} c="#e9e1d4" tc="#8a7f72" tail={x < 200 ? "br" : "bl"} />
          </g>
        ))}
        <Q s={6}>
          <Glow x={200} y={92} r={36} o={0.35} />
          <T x={200} y={32} t="o'ziga aloqasi yo'q narsani tark etish" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "keraksizni-tark#1": {
    bg: "masjid",
    T: 10,
    alt: "Kelgan xabar o'rami ustidan chiroq nuri o'tib tekshiradi; savol belgisi o'rnini tasdiq belgisi egallaydi — aniqlab, tekshiringlar",
    d: () => (
      <>
        <Floor rug={false} />
        <G x={200} y={110}>
          <A c="m1" st={sv({ "--mx": "-160px" })}>
            <Note x={0} y={0} s={1.6} />
          </A>
        </G>
        <Q s={2} h={5}>
          <g class="v-walk" style={sv({ "--w": "2.4s", "--x0": "-40px", "--x1": "40px" })}>
            <path d="M200 40L178 110H222Z" fill="#ffe7a8" opacity=".45" />
            <circle cx="200" cy="40" r="5" fill="#f3c76a" />
          </g>
        </Q>
        <Q s={2} h={5}>
          <T x={300} y={84} t="?" s={34} c="#b8553f" />
        </Q>
        <Q s={5} p>
          <Check x={300} y={72} r={16} />
        </Q>
        <Q s={5}>
          <T x={200} y={30} t="aniqlab, tekshiringlar" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "yoldan-ozor-olish": {
    bg: "day",
    T: 11,
    alt: "Iymon daraxti shoxlari birin-ketin yonadi — eng yuqorida «La ilaha illalloh»; pastda yo'l ustidagi tosh chetga olinadi — iymonning eng quyi shoxi",
    d: () => (
      <>
        <Land k="green" y={120} hills={false} />
        <Road top={112} x0={200} w0={30} w1={170} c="#eadbbd" />
        <path d="M200 112V54M200 92L160 74M200 92L240 74M200 76L170 58M200 76L230 58M200 64L186 44M200 64L214 44" stroke="#7a5a3c" stroke-width="3" stroke-linecap="round" />
        {(
          [
            [160, 72],
            [240, 72],
            [170, 56],
            [230, 56],
            [186, 42],
            [214, 42],
          ] as [number, number][]
        ).map(([x, y], i) => (
          <Q key={i} s={Math.floor(i / 2) + 1} p>
            <circle cx={x} cy={y} r={8} fill="#6fae74" />
          </Q>
        ))}
        <Q s={4} p>
          <circle cx="200" cy="30" r="11" fill={GOLD} />
          <Spark x={200} y={30} s={0.8} c="#fff" />
        </Q>
        <Q s={4}>
          <Ar x={300} y={34} t="لَا إِلَٰهَ إِلَّا اللَّهُ" s={15} c={GR} />
        </Q>
        <g class="x6">
          <Stone x={200} y={136} s={1.6} />
        </g>
        <G x={340} y={140}>
          <A c="m6" st={sv({ "--mx": "-140px", "--my": "-4px" })}>
            <Stone x={0} y={0} s={1.6} />
          </A>
        </G>
        <Q s={6}>
          <T x={90} y={140} t="yo'ldan ozorni olish" s={10} c={GR} />
        </Q>
      </>
    ),
  },
  "yoldan-ozor-olish#1": {
    bg: "day",
    T: 10,
    alt: "Yo'l o'rtasida tikanli shox yotibdi; u yo'l chetiga olinadi, yo'l ochiladi va osmondan mag'firat nuri tushadi",
    d: () => (
      <>
        <Land k="green" y={112} hills={false} />
        <Road top={100} x0={200} w0={20} w1={180} c="#eadbbd" />
        {[0, 1, 2, 3].map((i) => (
          <Footprint key={i} x={190 + (i % 2) * 18} y={146 - i * 10} s={0.9 - i * 0.1} flip={i % 2 === 1} />
        ))}
        <g class="x3">
          <Thorn x={200} y={124} s={1.6} />
        </g>
        <Q s={3}>
          <Thorn x={350} y={116} s={1.2} />
        </Q>
        <Q s={4}>
          <path d="M170 -10L230 -10L250 120L150 120Z" fill="#ffe7a8" opacity=".25" />
          <Spark x={200} y={60} s={1} />
        </Q>
        <Q s={5}>
          <T x={200} y={32} t="Alloh qadrladi va mag'firat qildi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "bemor-ziyorati": {
    bg: "green",
    T: 11,
    alt: "Bir uydan bemorning uyiga borgan yo'l bo'ylab mevali daraxtlar birin-ketin o'sadi va mevalari yonadi — jannat mevazori",
    d: () => (
      <>
        <Land k="green" y={126} />
        <House x={14} y={126} w={60} h={40} P={FRESH} />
        <House x={326} y={126} w={60} h={40} P={FRESH} lit />
        <path d="M74 122Q200 104 326 122" stroke="#c9b48a" stroke-width="5" fill="none" stroke-linecap="round" />
        {[120, 170, 220, 270].map((x, i) => (
          <Q key={x} s={i + 1} p>
            <Tree x={x} y={116 - (i === 1 || i === 2 ? 4 : 0)} s={0.55} P={FRESH} />
            <circle cx={x - 6} cy={88} r="2.6" fill="#d0645a" />
            <circle cx={x + 7} cy={84} r="2.6" fill="#e3a43a" />
          </Q>
        ))}
        <Q s={5}>
          <T x={200} y={32} t="qaytgunicha jannat mevazorida" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "bemor-ziyorati#1": {
    bg: "masjid",
    T: 11,
    alt: "So'ligan gul yonida yetti duo nuqtasi birin-ketin yonadi; yettinchisida gul tiklanib, yaproqlari yashnaydi — shifo",
    d: () => (
      <>
        <Floor rug={false} />
        <g transform="translate(200 118)">
          <path d="M-22 0L-18 -18H18L22 0Z" fill="#b98a5a" />
        </g>
        <g class="x7">
          <G x={200} y={100} r={50}>
            <Flower x={0} y={0} s={1.6} c="#c9b2a6" core="#b8a17a" />
          </G>
        </g>
        <Q s={7} p>
          <Flower x={200} y={100} s={1.6} />
          <Spark x={226} y={54} s={0.7} />
        </Q>
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <g key={i}>
            <circle cx={110 + i * 30} cy={22} r={6} fill="#fff" opacity=".8" />
            <Q s={i + 1}>
              <circle cx={110 + i * 30} cy={22} r={6} fill={GR} />
            </Q>
          </g>
        ))}
        <Q s={1}>
          <Ar x={200} y={140} t="أَسْأَلُ اللَّهَ الْعَظِيمَ أَنْ يَشْفِيَكَ" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "aksirish-odobi": {
    bg: "room",
    T: 11,
    alt: "Ikki ko'rpacha o'rtasida uch pufak navbat bilan chiqadi: «Alhamdulillah», javoban «Yarhamukalloh», so'ng «Yahdikumulloh»",
    d: () => (
      <>
        <Floor rug={false} />
        <Cushion x={90} y={132} w={50} c="#1d7a57" />
        <Cushion x={310} y={132} w={50} c="#b8553f" />
        <Q s={1} p>
          <Bubble x={130} y={32} w={130} h={26} ar="الْحَمْدُ لِلَّهِ" s={11} tail="bl" />
        </Q>
        <Q s={3} p>
          <Bubble x={270} y={66} w={130} h={26} ar="يَرْحَمُكَ اللَّهُ" s={11} tail="br" />
        </Q>
        <Q s={5} p>
          <Bubble x={140} y={100} w={190} h={26} ar="يَهْدِيكُمُ اللَّهُ وَيُصْلِحُ بَالَكُمْ" s={10} tail="bl" />
        </Q>
      </>
    ),
  },
  "esnash-odobi": {
    bg: "room",
    T: 9,
    alt: "Og'zi ochiq ko'zaga tutun yaqinlashadi; ko'za og'zi o'z vaqtida yopiladi va tutun ichkariga kira olmay qaytadi",
    d: () => (
      <>
        <Floor rug={false} />
        <Jug x={220} y={128} s={2} c="#b9814f" />
        <G x={220} y={62}>
          <A c="m2" st={sv({ "--my": "-30px", "--mx": "-30px" })}>
            <ellipse cx="0" cy="0" rx="15" ry="4" fill="#8a603a" />
            <circle cx="0" cy="-4" r="3" fill="#8a603a" />
          </A>
        </G>
        <A c="v-swing" st={sv({ "transform-origin": "120px 60px", "--a0": "0deg", "--a1": "-8deg", "--st": "1.8s" })}>
          <g class="x5">
            <Wisp x={120} y={60} s={1} />
          </g>
        </A>
        <Q s={3}>
          <T x={110} y={110} t="og'izni to'sing" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  hadya: {
    bg: "asr",
    T: 10,
    alt: "Bir uydan ikkinchisiga hadya qutisi yetib boradi; ikki uy orasida yurak paydo bo'ladi — hadya muhabbat keltiradi",
    d: () => (
      <>
        <TwoHouses lit />
        <G x={276} y={118}>
          <A c="m2" st={sv({ "--mx": "-170px" })}>
            <Gift x={0} y={0} s={1} />
          </A>
        </G>
        <Q s={4} p>
          <Heart x={200} y={72} s={1.8} />
        </Q>
        <Q s={4}>
          <T x={200} y={36} t="hadya — o'zaro muhabbat" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "hadya#1": {
    bg: "asr",
    T: 11,
    alt: "Ikki uy orasida hadya bir tomonga boradi, so'ng javob hadyasi qaytib keladi; ikki tomonda yuraklar paydo bo'ladi",
    d: () => (
      <>
        <TwoHouses />
        <G x={270} y={118}>
          <A c="m1" st={sv({ "--mx": "-160px" })}>
            <g class="x3">
              <Gift x={0} y={0} s={0.9} />
            </g>
          </A>
        </G>
        <Q s={2} p>
          <Heart x={336} y={58} s={1.1} />
        </Q>
        <G x={130} y={118}>
          <A c="m4" st={sv({ "--mx": "160px" })}>
            <g class="x6">
              <Gift x={0} y={0} s={0.9} c="#b8553f" />
            </g>
          </A>
        </G>
        <Q s={5} p>
          <Heart x={64} y={58} s={1.1} />
        </Q>
        <Q s={5}>
          <T x={200} y={40} t="qabul qilish va javob qaytarish" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "qoshni-haqqi": {
    bg: "asr",
    T: 10,
    alt: "Yonma-yon ikki uy orasidagi yo'lak nur bilan to'lqinlanadi; osmondan nur tushib, qo'shni haqqi qayta-qayta eslatiladi",
    d: () => (
      <>
        <TwoHouses lit />
        <path d="M104 124Q200 110 296 124" stroke={GOLD} stroke-width="3" fill="none" class="v-draw" style={sv({ "--len": 200 })} />
        {[1, 2, 3].map((s) => (
          <Q key={s} s={s * 2 - 1}>
            <Spark x={150 + s * 25} y={50 + (s % 2) * 12} s={0.7} />
          </Q>
        ))}
        <Q s={4} p>
          <Heart x={64} y={58} s={1} />
          <Heart x={336} y={58} s={1} />
        </Q>
        <Q s={5}>
          <T x={200} y={36} t="qo'shni haqqi" s={14} c={GR} />
        </Q>
      </>
    ),
  },
  "qoshni-haqqi#1": {
    bg: "asr",
    T: 11,
    alt: "Qozonga ko'zadan qo'shimcha suv quyiladi, sho'rva ko'payadi; bir kosa sho'rva qo'shni uyiga yetib boradi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <House x={300} y={128} w={84} h={52} P={WARM} lit />
        <Pot x={120} y={128} s={1.3} steam />
        <Q s={1} h={3}>
          <G x={166} y={72}>
            <Jug x={0} y={0} s={0.9} tilt={-38} c="#b9814f" />
          </G>
          <path d="M148 52Q138 64 134 90" stroke="#7fc0cf" stroke-width="2.6" fill="none" stroke-linecap="round" class="v-pour" />
        </Q>
        <Q s={2}>
          <T x={120} y={146} t="suvini ko'proq qil" s={10} c={BROWN} />
        </Q>
        <G x={300} y={120}>
          <A c="m4" st={sv({ "--mx": "-130px" })}>
            <Bowl x={0} y={0} s={0.6} steam />
          </A>
        </G>
        <Q s={5} p>
          <Heart x={342} y={58} s={1.1} />
        </Q>
        <Q s={5}>
          <T x={220} y={40} t="qo'shnilardan xabar ol" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "gazabni-yutish": {
    bg: "green",
    T: 10,
    alt: "Lovullab turgan katta olov asta kichrayib, chiroq ichidagi sokin piltaga aylanadi — haqiqiy kuchli o'zini tuta oladi",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        <g class="x5">
          <G x={200} y={122}>
            <g class="v-shrink" style={sv({ "--k": 0.18 })}>
              <Flame x={0} y={0} s={2.6} c="#d9503a" c2="#f08a3c" />
            </g>
          </G>
        </g>
        <Q s={5} p>
          <Lamp x={218} y={128} s={1.5} />
        </Q>
        <Q s={5}>
          <T x={200} y={36} t="haqiqiy kuchli —" s={12} c={GR} />
          <T x={200} y={54} t="g'azabda o'zini tutgan" s={13} c={BROWN} />
        </Q>
      </>
    ),
  },
  "gazabni-yutish#1": {
    bg: "green",
    T: 11,
    alt: "Uch pog'ona: olov tik turgan holatdan o'tirishga, so'ng yonboshlashga tushgan sari kichrayib, so'nib boradi",
    d: () => (
      <>
        <Land k="green" y={132} hills={false} />
        <path d="M60 132V60H150V92H240V116H340V132Z" fill="#e9dcc0" />
        <path d="M60 60H150V92H240V116H340" stroke="#c9b48a" stroke-width="2" fill="none" />
        <Q s={1} h={3}>
          <Flame x={105} y={60} s={1.6} c="#d9503a" c2="#f08a3c" />
        </Q>
        <Q s={3} h={5}>
          <Flame x={195} y={92} s={1} />
        </Q>
        <Q s={5}>
          <Flame x={290} y={116} s={0.5} c="#f3c76a" c2="#fff4c8" />
        </Q>
        <Q s={1}>
          <T x={105} y={140} t="turgan bo'lsa" s={9.5} c={GR} />
        </Q>
        <Q s={3}>
          <T x={195} y={140} t="o'tirsin" s={9.5} c={GR} />
        </Q>
        <Q s={5}>
          <T x={290} y={140} t="yonboshlasin" s={9.5} c={GR} />
        </Q>
      </>
    ),
  },
  "gaybona-duo": {
    bg: "night",
    T: 11,
    alt: "Tun: bir uydan uzoqdagi boshqa uyga duo nuri yetib boradi, u yerdan esa «Omin, senga ham» aks-sadosi nur bo'lib qaytadi",
    d: () => (
      <>
        <Dots n={30} y1={70} />
        <Land k="night" y={128} />
        <House x={30} y={128} w={70} h={44} P={DARK} lit />
        <House x={310} y={128} w={60} h={38} P={DARK} />
        <path d="M80 70Q200 0 330 80" stroke="#2d5b4c" stroke-width="2" fill="none" stroke-dasharray="3 5" />
        <G x={330} y={80}>
          <A c="m2" st={sv({ "--mx": "-250px", "--my": "-10px" })}>
            <g class="x4">
              <circle r="7" fill="#f3c76a" />
              <circle r="13" fill="#f3c76a" opacity=".3" />
            </g>
          </A>
        </G>
        <Q s={3}>
          <Glow x={340} y={100} r={28} c="#f3c76a" o={0.3} />
        </Q>
        <G x={80} y={70}>
          <A c="m5" st={sv({ "--mx": "250px", "--my": "10px" })}>
            <circle r="6" fill="#fff4c8" />
            <circle r="12" fill="#fff4c8" opacity=".3" />
          </A>
        </G>
        <Q s={4} p>
          <Bubble x={300} y={40} w={150} h={24} t="Omin, senga ham!" s={10.5} c="#1d4a3c" tc={LIGHT} />
        </Q>
      </>
    ),
  },
  "rahmat-aytish": {
    bg: "asr",
    T: 10,
    alt: "Yaxshilik ko'rgan uydan minnatdorchilik yuragi qo'shniga boradi, so'ng undan nur yuqoriga — Allohga shukr bo'lib ko'tariladi",
    d: () => (
      <>
        <TwoHouses />
        <G x={330} y={66}>
          <A c="m2" st={sv({ "--mx": "-260px" })}>
            <Heart x={0} y={0} s={1.4} />
          </A>
        </G>
        <Q s={4}>
          <path d="M330 56V20" stroke={GOLD} stroke-width="2" stroke-dasharray="3 4" class="v-flow" />
          <Spark x={330} y={16} s={1} />
        </Q>
        <Q s={2}>
          <T x={200} y={100} t="rahmat!" s={13} c={GR} />
        </Q>
        <Q s={5}>
          <T x={200} y={36} t="odamlarga shukr — Allohga shukr" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "rahmat-aytish#1": {
    bg: "gold",
    T: 10,
    alt: "Uch pog'onali shohsupa: «Jazakallohu xoyran» pufagi eng yuqori pog'onaga ko'tariladi va yulduz yonadi — maqtovning eng yuqorisi",
    d: () => (
      <>
        <Land k="sand" y={132} hills={false} />
        <path d="M110 132V112H170V94H230V112H290V132Z" fill="#e3c597" />
        <path d="M170 94H230" stroke={GOLD} stroke-width="3" />
        <T x={140} y={126} t="3" s={11} c="#a07a4a" />
        <T x={200} y={112} t="1" s={11} c="#a07a4a" />
        <T x={260} y={126} t="2" s={11} c="#a07a4a" />
        <G x={200} y={72}>
          <A c="m2" st={sv({ "--my": "50px" })}>
            <Bubble x={0} y={0} w={150} h={30} ar="جَزَاكَ اللَّهُ خَيْرًا" s={12} />
          </A>
        </G>
        <Q s={4} p>
          <Spark x={200} y={30} s={1.4} />
        </Q>
        <Q s={4}>
          <T x={330} y={50} t="maqtovning" s={11} c={GR} />
          <T x={330} y={66} t="eng yuqorisi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "kattaga-hurmat": {
    bg: "green",
    T: 10,
    alt: "Keksa xurmo daraxti yosh nihol ustiga soya tashlab, uni panohiga oladi; nihol esa unga ta'zim qilgandek egiladi — kichikka rahm, kattaga hurmat",
    d: () => (
      <>
        <Land k="green" y={128} />
        <Palm x={150} y={128} s={1.05} P={FRESH} dates />
        <Q s={1}>
          <ellipse cx="236" cy="132" rx="40" ry="6" fill="#5a7a5a" opacity=".2" />
        </Q>
        <G x={240} y={128}>
          <g class="v-bend" style={sv({ "--a": "-10deg", "--st": "3.6s" })}>
            <Sprout x={0} y={0} s={1.6} />
          </g>
        </G>
        <Q s={2}>
          <T x={240} y={146} t="kichikka rahm" s={10} c={GR} />
        </Q>
        <Q s={3}>
          <T x={110} y={146} t="kattaga hurmat" s={10} c={GR} />
        </Q>
        <Q s={4} p>
          <Heart x={196} y={52} s={1.2} />
        </Q>
      </>
    ),
  },
  "majlis-kafforati": {
    bg: "room",
    T: 11,
    alt: "Majlis ko'rpachalari ustida chalkash gap chiziqlari; turishdan oldin «Subhanaka Allohumma va bihamdika» duosi chiqib, chiziqlar birin-ketin o'chadi",
    d: () => (
      <>
        <Floor rug={false} />
        {[
          [80, 134, "#1d7a57"],
          [160, 140, "#b8553f"],
          [240, 140, "#c9a24d"],
          [320, 134, "#2f6f8f"],
        ].map(([x, y, c]) => (
          <Cushion key={x as number} x={x as number} y={y as number} w={40} c={c as string} />
        ))}
        {[
          [90, 92],
          [170, 76],
          [250, 86],
          [320, 70],
        ].map(([x, y], i) => (
          <g key={i} class={`x${i + 4}`}>
            <path d={`M${x - 20} ${y}q6 -10 12 0t12 0t12 0`} stroke="#8a7f72" stroke-width="2" fill="none" />
            <path d={`M${x - 16} ${y + 8}q5 -6 10 0t10 0`} stroke="#8a7f72" stroke-width="1.6" fill="none" />
          </g>
        ))}
        <Q s={3} p>
          <Bubble x={200} y={28} w={220} h={28} ar="سُبْحَانَكَ اللَّهُمَّ وَبِحَمْدِكَ" s={12} />
        </Q>
        <Q s={7}>
          <T x={200} y={112} t="majlis xatolari kechiriladi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  shivirlashmaslik: {
    bg: "room",
    T: 10,
    alt: "Uch ko'rpacha: ikkitasi orasidagi pichir-pichir pufagi o'chib, o'rnida uchalasini qamragan umumiy suhbat pufagi paydo bo'ladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cushion x={110} y={134} w={46} c="#1d7a57" />
        <Cushion x={190} y={134} w={46} c="#b8553f" />
        <Cushion x={300} y={134} w={46} c="#c9a24d" />
        <g class="x3">
          <Bubble x={150} y={90} w={56} h={20} t="psss…" s={10} c="#e9e1d4" tc="#8a7f72" />
          <path d="M300 104q-6 -6 0 -12" stroke="#8a7f72" stroke-width="1.6" fill="none" />
          <T x={300} y={84} t="?" s={14} c="#8a7f72" />
        </g>
        <Q s={3} p>
          <Bubble x={205} y={70} w={240} h={30} t="hammaga ochiq suhbat" s={12} />
        </Q>
        <Q s={4} p>
          <Heart x={300} y={104} s={1} />
        </Q>
      </>
    ),
  },
  "oilaga-yaxshilik": {
    bg: "asr",
    T: 10,
    alt: "Nur sochayotgan uy eshigi oldida turli o'lchamdagi oila kovushlari turibdi; uydan yuraklar ko'tariladi — eng yaxshingiz ahliga eng yaxshingiz",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <House x={120} y={128} w={160} h={78} P={WARM} lit door={false} />
        <Door x={176} y={128} w={30} h={44} light="#fff1cc" />
        <Glow x={176} y={110} r={30} o={0.35} />
        <Sandals x={216} y={136} s={1} />
        <Sandals x={240} y={136} s={0.8} c="#b8553f" />
        <Sandals x={260} y={136} s={0.6} c="#1d7a57" />
        <Sandals x={140} y={136} s={0.9} c="#6b4a30" />
        {[1, 2, 3].map((s) => (
          <G key={s} x={150 + s * 25} y={46}>
            <A c={`m${s * 2}`} st={sv({ "--my": "20px" })}>
              <Heart x={0} y={0} s={0.9} />
            </A>
          </G>
        ))}
        <Q s={6}>
          <T x={200} y={26} t="ahliga eng yaxshisi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "oilaga-nafaqa": {
    bg: "asr",
    T: 10,
    alt: "Tanga va non uyga kirib boradi; savob niyati bilan qilingan bu sarf uy ustida sadaqa nuriga aylanadi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <House x={210} y={128} w={140} h={70} P={WARM} lit />
        <G x={250} y={118}>
          <A c="m1" st={sv({ "--mx": "-200px" })}>
            <Coin x={0} y={0} r={7} />
          </A>
        </G>
        <G x={262} y={124}>
          <A c="m2" st={sv({ "--mx": "-200px" })}>
            <Bread x={0} y={0} s={1} />
          </A>
        </G>
        <Q s={4}>
          <Rise x={280} y={52} n={5} h={30} w={30} />
          <Glow x={280} y={80} r={60} o={0.25} />
        </Q>
        <Q s={4}>
          <T x={100} y={40} t="ahliga sarf —" s={12} c={GR} />
          <T x={100} y={58} t="sadaqa" s={15} c={BROWN} />
        </Q>
      </>
    ),
  },
  "oilaga-nafaqa#1": {
    bg: "room",
    T: 9,
    alt: "Bitta xurmo likopchaga qo'yiladi va ustida oltin yulduz chaqnaydi — hatto bir luqma uchun ham ajr",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={200} />
        <ellipse cx="200" cy="122" rx="30" ry="8" fill="#c49a6c" />
        <ellipse cx="200" cy="120" rx="24" ry="5.6" fill="#e3c597" />
        <G x={200} y={116}>
          <A c="m2" st={sv({ "--mx": "120px", "--my": "-50px" })}>
            <Date1 x={0} y={0} s={2.2} />
          </A>
        </G>
        <Q s={4} p>
          <Spark x={200} y={70} s={1.6} />
        </Q>
        <Q s={4}>
          <T x={200} y={36} t="hatto bir luqma uchun ham ajr" s={12} c={GR} />
        </Q>
      </>
    ),
  },
};
