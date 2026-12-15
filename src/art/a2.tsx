/** Hadis lavhalari 2/4: zikr, Qur'on, taom, ichimlik va kiyim odobi */
import { WARM, FRESH, DUSK, Moon, Sun, Palm, House, Rahl, Plate, Bowl, Cup, Jug, Garment } from "../scenes";
import { A, Ar, Bottle, Bread, Bubble, Chest, Check, Cloth, CombT, Cushion, Date1, Dome, Dots, Drop, Flower, Floor, G, Gift, Glow, Heart, Key, Land, Mat, Num, Pill, Q, Rise, Sandal, Sandals, Scales, Scent, Shield, Spark, Sprout, Stone, sv, T, Wisp } from "./kit";
import type { Art } from "./types";

const GR = "#135e48";
const GOLD = "#c9a24d";
const BROWN = "#8a4f1f";

/** Kiyim ilgichi: ikki ustun va arqon */
const Line = ({ x0 = 30, x1 = 370, y = 38 }: { x0?: number; x1?: number; y?: number }) => (
  <g>
    <path d={`M${x0} ${y - 6}V132M${x1} ${y - 6}V132`} stroke="#8a6440" stroke-width="3.4" stroke-linecap="round" />
    <path d={`M${x0} ${y}Q200 ${y + 14} ${x1} ${y}`} stroke="#8a6440" stroke-width="1.4" fill="none" />
  </g>
);
/** Bo'sh likopcha */
const Dish = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="0" cy="0" rx="22" ry="6" fill="#c49a6c" />
    <ellipse cx="0" cy="-1.5" rx="17.5" ry="4" fill="#e3c597" />
  </g>
);
/** Non bo'lagi (luqma) */
const Bit = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="0" cy="0" rx="6" ry="3.6" fill="#d79a52" />
    <ellipse cx="-1" cy="-1" rx="3" ry="1.4" fill="#e8b874" />
  </g>
);

export const A2: Record<string, Art> = {
  "istigfor-100": {
    bg: "night",
    T: 11,
    alt: "Tun: qorong'i dog'lar bilan qoplangan lavhadan dog'lar birin-ketin o'chib, o'rnida nur chaqnaydi; «Astag'firulloh» — kuniga yuz marta",
    d: () => (
      <>
        <Dots n={30} y1={70} />
        <Moon x={352} y={28} r={8} thin />
        <Land k="night" y={128} hills={false} />
        <rect x="112" y="26" width="176" height="82" rx="10" fill="#f4ead6" />
        <rect x="112" y="26" width="176" height="82" rx="10" fill="none" stroke={GOLD} stroke-width="2.5" />
        {[0, 1, 2, 3, 4, 5].map((c) => (
          <g key={c}>
            <g class={`x${c + 2}`}>
              {[0, 1, 2].map((r) => (
                <circle key={r} cx={138 + c * 25 + ((c + r) % 2) * 4} cy={46 + r * 21} r={5.5 - ((c * 3 + r) % 3)} fill="#34323c" opacity=".85" />
              ))}
            </g>
            <Q s={c + 2} h={c < 5 ? c + 3 : undefined}>
              <Spark x={140 + c * 25} y={66} s={0.8} />
            </Q>
          </g>
        ))}
        <Q s={7} p>
          <T x={336} y={92} t="×100" s={20} c="#f3d27e" />
        </Q>
        <Q s={7}>
          <Ar x={200} y={76} t="تُوبُوا إِلَى اللَّهِ" s={22} c={GR} />
        </Q>
        <Ar x={200} y={136} t="أَسْتَغْفِرُ اللَّهَ وَأَتُوبُ إِلَيْهِ" s={15} c="#f3d27e" />
      </>
    ),
  },
  "subhanallohi-va-bihamdihi": {
    bg: "noon",
    T: 11,
    alt: "Dengiz sohili: suv yuzidagi qoramtir ko'pik to'lqin kelgan sari birin-ketin yuvilib ketadi — «Subhanallohi va bihamdihi» yuz marta",
    d: () => (
      <>
        <Sun x={340} y={28} r={11} c="#f7d27a" rays />
        <Ar x={160} y={34} t="سُبْحَانَ اللَّهِ وَبِحَمْدِهِ" s={20} c={GR} />
        <path d="M-10 74Q50 68 100 74T200 74T300 74T410 74V160H-10Z" fill="#86bcc6" />
        <path d="M-10 90Q60 84 120 90T240 90T360 90T480 90V160H-10Z" fill="#70a8b5" />
        <g class="v-walk" style={sv({ "--w": "7s", "--x0": "-140px", "--x1": "420px" })}>
          <path d="M0 100q20 -10 40 0q-14 -3 -20 4" stroke="#fff" stroke-width="2.4" fill="none" stroke-linecap="round" opacity=".85" />
        </g>
        {[
          [78, 84],
          [128, 97],
          [184, 82],
          [238, 98],
          [290, 84],
          [338, 96],
        ].map(([x, y], i) => (
          <g key={i}>
            <g class={`x${i + 2}`}>
              <circle cx={x - 6} cy={y} r="5" fill="#7d8783" />
              <circle cx={x + 2} cy={y - 3} r="6" fill="#8a938e" />
              <circle cx={x + 9} cy={y + 1} r="4" fill="#7d8783" />
              <circle cx={x} cy={y + 2} r="4.4" fill="#6f7874" />
            </g>
            <Q s={i + 2} h={i < 5 ? i + 3 : undefined}>
              <Spark x={x + 1} y={y - 2} s={0.7} c="#ffffff" />
            </Q>
          </g>
        ))}
        <path d="M-10 126Q100 118 200 124T410 122V160H-10Z" fill="#f1e4c8" />
        <T x={110} y={145} t="dengiz ko'pigicha bo'lsa ham" s={10} c="#8a6a3e" />
        <Q s={7} p>
          <T x={318} y={147} t="×100" s={18} c={GR} />
        </Q>
      </>
    ),
  },
  "ikki-yengil-kalima": {
    bg: "green",
    T: 10,
    alt: "Ikki kalima nur donalari bo'lib tarozi pallasiga tushadi va palla og'ir bosib pastga engashadi; ustida yurak — Rahmonga suyukli",
    d: () => (
      <>
        <Land k="green" y={130} hills={false} />
        <Q s={1}>
          <Ar x={92} y={40} t="سُبْحَانَ اللَّهِ وَبِحَمْدِهِ" s={14} c={GR} />
        </Q>
        <Q s={2}>
          <Ar x={308} y={40} t="سُبْحَانَ اللَّهِ الْعَظِيمِ" s={14} c={GR} />
        </Q>
        <Scales
          x={200}
          y={130}
          s={1.3}
          tilt={16}
          right={
            <>
              <A c="m1" st={sv({ "--mx": "-119px", "--my": "-36px" })}>
                <circle cx="-5" cy="-4" r="5" fill="#f3c76a" stroke="#c98f22" />
              </A>
              <A c="m2" st={sv({ "--mx": "47px", "--my": "-36px" })}>
                <circle cx="5" cy="-4" r="5" fill="#f3c76a" stroke="#c98f22" />
              </A>
            </>
          }
        />
        <Q s={5} p>
          <Heart x={200} y={30} s={1.3} />
        </Q>
        <Q s={6}>
          <T x={200} y={146} t="tilga yengil · tarozida og'ir · Rahmonga suyukli" s={10} c={GR} />
        </Q>
      </>
    ),
  },
  "la-havla": {
    bg: "gold",
    T: 10,
    alt: "Oltin kalit sandiq qulfiga kiradi, jannat xazinasi sandig'i ochilib nur taraladi — «La havla va la quvvata illa billah»",
    d: () => (
      <>
        <Land k="sand" y={130} hills={false} />
        <Q s={1}>
          <Ar x={200} y={32} t="لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ" s={20} c={GR} />
        </Q>
        <g class="x4">
          <Chest x={200} y={126} s={1.5} />
        </g>
        <Q s={4}>
          <Chest x={200} y={126} s={1.5} open />
        </Q>
        <g class="x4">
          <G x={170} y={104}>
            <A c="m2" st={sv({ "--mx": "-110px", "--my": "-40px" })}>
              <Key x={0} y={0} s={1.2} />
            </A>
          </G>
        </g>
        <Q s={5}>
          <Rise x={200} y={80} n={6} h={44} w={30} />
          <Spark x={170} y={70} s={0.8} />
          <Spark x={232} y={62} s={0.9} d={-1} />
        </Q>
        <Q s={6}>
          <T x={200} y={146} t="jannat xazinalaridan bir xazina" s={11} c="#8a5a32" />
        </Q>
      </>
    ),
  },
  "quron-har-kuni": {
    bg: "masjid",
    T: 11,
    alt: "Hafta kunlari birin-ketin yonadi — har kuni lavh ustidagi mushaf o'qiladi; oxirida mushaf nur gumbazi bo'lib himoya qiladi — shafoatchi",
    d: () => (
      <>
        <Floor rug={false} />
        {["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"].map((d, i) => (
          <g key={d}>
            <rect x={97 + i * 30} y={12} width={26} height={23} rx={6} fill="#ffffff" opacity=".75" />
            <T x={110 + i * 30} y={27} t={d} s={9.4} c="#7e918a" />
            <Q s={i + 1}>
              <rect x={97 + i * 30} y={12} width={26} height={23} rx={6} fill={GR} />
              <T x={110 + i * 30} y={27} t={d} s={9.4} c="#fff" />
            </Q>
          </g>
        ))}
        <Glow x={200} y={78} r={30} o={0.3} />
        <Rahl x={200} y={124} s={1.6} P={WARM} />
        <Rise x={200} y={70} n={5} h={26} w={24} />
        <Q s={7} p>
          <Dome x={200} y={124} r={74} c="#e3b24d" o={0.8} />
        </Q>
        <Q s={7}>
          <T x={330} y={104} t="shafoatchi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "quron-har-kuni#1": {
    bg: "green",
    T: 10,
    alt: "«Alif, Lam, Mim» harflari birin-ketin paydo bo'ladi; har bir harf atrofida o'nta nur chaqnaydi — bir harfga o'n hasana",
    d: () => (
      <>
        <Land k="green" y={134} hills={false} />
        <Q s={1}>
          <T x={200} y={22} t="bir harf — bir hasana — o'n barobar" s={11} c={GR} />
        </Q>
        {(
          [
            ["ا", 290],
            ["ل", 200],
            ["م", 110],
          ] as [string, number][]
        ).map(([l, x], i) => (
          <g key={l}>
            <Q s={i * 2 + 1} p>
              <Ar x={x} y={92} t={l} s={48} c={GR} />
            </Q>
            <Q s={i * 2 + 2}>
              {Array.from({ length: 10 }, (_, k) => {
                const a = (k / 10) * Math.PI * 2;
                return <Spark key={k} x={+(x + Math.cos(a) * 36).toFixed(1)} y={+(72 + Math.sin(a) * 30).toFixed(1)} s={0.42} d={-k * 0.3} />;
              })}
              <T x={x} y={120} t="×10" s={12} c={GOLD} />
            </Q>
          </g>
        ))}
        <Q s={7} p>
          <Pill x={200} y={138} w={92} h={18} t="= 30 hasana" s={10} c={GR} tc="#fff" />
        </Q>
      </>
    ),
  },
  "baqara-uyda": {
    bg: "dusk",
    T: 10,
    alt: "Shom: uy derazasidan Baqara surasi tilovati to'lqin bo'lib taraladi, uy ustida nur gumbazi paydo bo'ladi va qorong'i tutun uydan uzoqlashib qochadi",
    d: () => (
      <>
        <Land k="dusk" y={128} />
        <Q s={1}>
          <Ar x={200} y={34} t="سُورَةُ الْبَقَرَةِ" s={22} c="#fff4d6" />
        </Q>
        <Q s={2}>
          <Dome x={200} y={128} r={74} c="#ffe7a8" o={0.85} />
        </Q>
        <House x={150} y={128} w={100} h={60} P={DUSK} lit />
        <Waves2 />
        <g class="x3">
          <G x={130} y={122}>
            <A c="v-bob">
              <Wisp x={0} y={0} s={1.1} />
            </A>
          </G>
        </g>
        <G x={40} y={110}>
          <A c="m3" st={sv({ "--mx": "90px", "--my": "12px" })}>
            <g class="x6">
              <Wisp x={0} y={0} s={0.9} />
            </g>
          </A>
        </G>
        <Q s={5}>
          <T x={330} y={146} t="shayton qochadi" s={11} c="#7a3f22" />
        </Q>
      </>
    ),
  },
  "doimiy-amal": {
    bg: "green",
    T: 12,
    alt: "Toshga tomchi to'xtovsiz tomib, uni asta o'yadi; yonida nihol kun sayin o'sadi — har kuni bittadan yongan yetti nuqta: oz, lekin doimiy",
    d: () => (
      <>
        <Land k="green" y={128} hills={false} />
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <g key={i}>
            <circle cx={140 + i * 20} cy={22} r={5} fill="#fff" opacity=".8" />
            <Q s={i + 1}>
              <circle cx={140 + i * 20} cy={22} r={5} fill={GR} />
            </Q>
          </g>
        ))}
        <path d="M70 52H150Q158 55 150 62H70Z" fill="#9a9184" />
        <path d="M70 52H150" stroke="#b5ad9f" stroke-width="2" />
        {[0, -0.8].map((d) => (
          <G key={d} x={128} y={66}>
            <g class="v-fall" style={sv({ "--f": "1.6s", "--fall": "40px", "animation-delay": `${d}s` })}>
              <Drop x={0} y={0} s={0.8} />
            </g>
          </G>
        ))}
        <Stone x={128} y={128} s={2.4} />
        <Q s={2}>
          <ellipse cx="128" cy="106" rx="4" ry="1.6" fill="#6f675c" />
        </Q>
        <Q s={4}>
          <ellipse cx="128" cy="106" rx="7" ry="2.4" fill="#6f675c" />
        </Q>
        <Q s={6}>
          <ellipse cx="128" cy="106" rx="10" ry="3.2" fill="#5f574d" />
        </Q>
        <g class="v-grow">
          <Sprout x={276} y={128} s={2.6} />
        </g>
        <T x={200} y={146} t="oz bo'lsa ham — doimiy" s={12} c={GR} />
      </>
    ),
  },
  "bismillah-ong-qol": {
    bg: "room",
    T: 10,
    alt: "Dasturxonda patnis: avval «Bismillah», so'ng «o'ng qo'l bilan», keyin patnisning o'z oldingizdagi qismi yorishadi — uchta odob birin-ketin",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={240} />
        <ellipse cx="200" cy="118" rx="74" ry="17" fill="#c49a6c" />
        <ellipse cx="200" cy="116" rx="66" ry="13" fill="#e3c597" />
        <Bread x={186} y={112} s={1.1} />
        <Date1 x={222} y={108} s={1.3} />
        <Date1 x={232} y={112} s={1.3} />
        <Date1 x={160} y={108} s={1.3} />
        <Q s={5}>
          <path d="M200 116L166 126Q200 133 234 126Z" fill="#f3d27e" opacity=".75" />
          <Spark x={200} y={124} s={0.6} />
        </Q>
        <Q s={1} p>
          <Pill x={94} y={34} w={92} h={24} ar="بِسْمِ اللَّهِ" s={11} />
          <Num x={38} y={34} n={1} r={8} />
        </Q>
        <Q s={3} p>
          <Pill x={210} y={34} w={92} h={24} t="o'ng qo'l bilan" s={10.5} />
          <Num x={154} y={34} n={2} r={8} />
        </Q>
        <Q s={5} p>
          <Pill x={326} y={34} w={92} h={24} t="o'z oldingizdan" s={10.5} />
          <Num x={270} y={34} n={3} r={8} />
        </Q>
      </>
    ),
  },
  "bismillah-ong-qol#1": {
    bg: "room",
    T: 10,
    alt: "Taom boshida zikr unutilgan: likopcha yonida tutun o'tiribdi; «Bismillahi avvalahu va oxirahu» aytilishi bilan tutun qochadi va taom ustida nur chaqnaydi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={200} />
        <Plate x={200} y={122} s={1.8} />
        <g class="x4">
          <G x={250} y={116}>
            <A c="v-bob">
              <Wisp x={0} y={0} s={1.1} />
            </A>
          </G>
        </g>
        <G x={350} y={80}>
          <A c="m4" st={sv({ "--mx": "-96px", "--my": "34px" })}>
            <g class="x6">
              <Wisp x={0} y={0} s={0.8} />
            </g>
          </A>
        </G>
        <Q s={3} p>
          <Bubble x={200} y={42} w={210} h={32} ar="بِسْمِ اللَّهِ أَوَّلَهُ وَآخِرَهُ" s={12} />
        </Q>
        <Q s={5}>
          <Spark x={180} y={96} s={0.8} />
          <Spark x={222} y={92} s={0.6} d={-1} />
          <Glow x={200} y={106} r={30} o={0.25} />
        </Q>
      </>
    ),
  },
  "birga-ovqatlanish": {
    bg: "room",
    T: 10,
    alt: "Bitta qozon atrofida ko'rpachalar ko'payib boradi: 1 → 2 → 4 → 8; taom kamaymaydi, ustida baraka uchqunlari chaqnaydi",
    d: () => {
      const seats: [number, number, number][] = [
        [200, 92, 2],
        [100, 100, 4],
        [300, 100, 4],
        [60, 120, 4],
        [340, 120, 4],
        [112, 136, 3],
        [288, 136, 3],
        [200, 148, 1],
      ];
      const cs = ["#1d7a57", "#b8553f", "#c9a24d", "#2f6f8f"];
      return (
        <>
          <Floor rug={false} />
          {seats
            .filter(([, y]) => y < 110)
            .map(([x, y, s], i) => (
              <Q key={i} s={s} p>
                <Cushion x={x} y={y} w={34} c={cs[i % 4]} />
              </Q>
            ))}
          <Cloth x={200} y={118} w={170} />
          <Bowl x={200} y={120} s={1.3} steam />
          {seats
            .filter(([, y]) => y >= 110)
            .map(([x, y, s], i) => (
              <Q key={i} s={s} p>
                <Cushion x={x} y={y} w={34} c={cs[(i + 1) % 4]} />
              </Q>
            ))}
          {[1, 2, 4, 8].map((n, i) => (
            <Q key={n} s={i + 1} h={i < 3 ? i + 2 : undefined}>
              <T x={356} y={44} t={String(n)} s={30} c={GR} />
            </Q>
          ))}
          <T x={356} y={60} t="kishiga yetadi" s={9} c="#7a6a4a" />
          <T x={44} y={40} t="bir kishilik" s={10} c="#7a6a4a" />
          <T x={44} y={53} t="taom" s={10} c="#7a6a4a" />
          <Q s={5}>
            <Spark x={182} y={84} s={0.7} />
            <Spark x={220} y={78} s={0.9} d={-1.2} />
            <Spark x={200} y={66} s={0.6} d={-2} />
          </Q>
        </>
      );
    },
  },
  "birga-ovqatlanish#1": {
    bg: "room",
    T: 10,
    alt: "Xonada alohida-alohida qo'yilgan kichik kosalar yo'qolib, ko'rpachalar bitta katta dasturxon atrofiga jamlanadi; «Bismillah» va baraka nuri",
    d: () => (
      <>
        <Floor rug={false} />
        <g class="x3">
          {[
            [60, 136],
            [150, 146],
            [256, 144],
            [344, 134],
          ].map(([x, y], i) => (
            <g key={i}>
              <Cushion x={x} y={y + 2} w={28} c="#b8553f" />
              <Bowl x={x + 18} y={y} s={0.45} />
            </g>
          ))}
          <T x={200} y={96} t="alohida-alohida…" s={11} c="#7a6a4a" />
        </g>
        <Q s={3}>
          <Cloth x={200} y={122} w={180} />
          <Bowl x={200} y={124} s={1.4} steam />
        </Q>
        {(
          [
            [200, 92, 0, -40],
            [96, 108, -60, 20],
            [304, 108, 60, 20],
            [124, 142, -40, 10],
            [276, 142, 40, 10],
          ] as [number, number, number, number][]
        ).map(([x, y, mx, my], i) => (
          <G key={i} x={x} y={y}>
            <A c="m3" st={sv({ "--mx": `${mx}px`, "--my": `${my}px` })}>
              <Cushion x={0} y={0} w={32} c={["#1d7a57", "#c9a24d", "#2f6f8f"][i % 3]} />
            </A>
          </G>
        ))}
        <Q s={4} p>
          <Ar x={200} y={44} t="بِسْمِ اللَّهِ" s={24} c={GR} />
        </Q>
        <Q s={5}>
          <Spark x={176} y={88} s={0.8} />
          <Spark x={226} y={82} s={0.7} d={-1} />
          <T x={330} y={44} t="baraka" s={14} c={GOLD} />
        </Q>
      </>
    ),
  },
  "taomni-aybsitmaslik": {
    bg: "room",
    T: 10,
    alt: "Chapdagi yoqqan taom yeyilib, ustida yurak paydo bo'ladi; o'ngdagi yoqmagan kosa ayb aytilmasdan sekin chetga suriladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={280} />
        <Dish x={130} y={122} s={1.5} />
        <g class="x3">
          <Date1 x={118} y={113} s={1.4} />
          <Date1 x={132} y={111} s={1.4} />
        </g>
        <g class="x4">
          <Date1 x={142} y={115} s={1.4} />
          <Date1 x={125} y={107} s={1.3} />
        </g>
        <Q s={5} p>
          <Heart x={130} y={84} s={1.3} />
        </Q>
        <Q s={2}>
          <T x={130} y={62} t="yoqsa — yerdilar" s={11} c={GR} />
        </Q>
        <g class="x3">
          <Bowl x={270} y={124} s={1} />
        </g>
        <G x={326} y={120}>
          <A c="m3" st={sv({ "--mx": "-56px", "--my": "4px" })}>
            <Bowl x={0} y={0} s={0.9} />
          </A>
        </G>
        <Q s={4}>
          <T x={300} y={62} t="yoqmasa — tark qilardilar" s={11} c={GR} />
        </Q>
        <Q s={6}>
          <T x={200} y={26} t="hech qachon aybsitmaganlar" s={13} c={BROWN} />
        </Q>
      </>
    ),
  },
  "luqma-va-barmoq": {
    bg: "room",
    T: 10,
    alt: "Likopchadan bir luqma yerga tushadi, yonida tutun poylab turadi; luqma olinib, tozalanib likopchaga qaytadi, tutun quruq qoladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={170} y={124} w={180} />
        <Plate x={170} y={118} s={1.5} />
        <Q s={1} h={4}>
          <G x={300} y={138}>
            <A c="m1" st={sv({ "--mx": "-110px", "--my": "-26px" })}>
              <Bit x={0} y={0} s={1.3} />
            </A>
          </G>
        </Q>
        <Q s={2} h={4}>
          <circle cx="292" cy="132" r="1.2" fill="#8a7a62" />
          <circle cx="309" cy="134" r="1" fill="#8a7a62" />
          <circle cx="303" cy="130" r=".9" fill="#8a7a62" />
          <G x={338} y={136}>
            <A c="v-bob">
              <Wisp x={0} y={0} s={0.9} />
            </A>
          </G>
        </Q>
        <Q s={4}>
          <G x={196} y={106}>
            <A c="m4" st={sv({ "--mx": "104px", "--my": "32px" })}>
              <Bit x={0} y={0} s={1.3} />
            </A>
          </G>
        </Q>
        <Q s={5}>
          <Spark x={204} y={96} s={0.7} />
        </Q>
        <Q s={5}>
          <T x={300} y={40} t="shaytonga qoldirmang" s={11} c={GR} />
        </Q>
        <Q s={6}>
          <T x={300} y={58} t="baraka qaysi luqmada — bilmaysiz" s={9.5} c="#7a6a4a" />
        </Q>
      </>
    ),
  },
  "luqma-va-barmoq#1": {
    bg: "room",
    T: 9,
    alt: "Deyarli bo'sh likopchada qolgan so'nggi ushoqlar birin-ketin nurlanadi; sochiq esa hali buklangan holda kutib turibdi — baraka oxirgi zarrada ham",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={200} />
        <Dish x={190} y={122} s={2.2} />
        <g transform="translate(300 126)">
          <path d="M-18 0L-14 -8H16L18 0Z" fill="#f7f2e6" stroke="#d5c4a4" />
          <path d="M-12 -4H14" stroke="#c9a24d" stroke-width="1" stroke-dasharray="2 2" />
        </g>
        {[
          [168, 116],
          [182, 112],
          [200, 118],
          [214, 113],
          [192, 120],
          [206, 110],
        ].map(([x, y], i) => (
          <g key={i}>
            <circle cx={x} cy={y} r="1.6" fill="#b97a45" />
            <Q s={i + 1}>
              <circle cx={x} cy={y} r="5" fill="#f3d27e" opacity=".55" />
              <circle cx={x} cy={y} r="1.6" fill="#e3a43a" />
            </Q>
          </g>
        ))}
        <Q s={7} p>
          <Ar x={190} y={64} t="الْبَرَكَةُ" s={30} c={GOLD} />
        </Q>
        <Q s={7}>
          <T x={190} y={84} t="oxirgi zarrada ham bo'lishi mumkin" s={10} c="#7a6a4a" />
        </Q>
      </>
    ),
  },
  "uchdan-bir": {
    bg: "gold",
    T: 10,
    alt: "Idish uch qismga bo'lingan: pastki uchdan biri taom, o'rtasi ichimlik, yuqorisi nafas uchun bo'sh qoladi — ortiqcha to'ldirmaslik",
    d: () => (
      <>
        <Land k="sand" y={136} hills={false} />
        <rect x="160" y="26" width="80" height="104" rx="22" fill="#fffaf0" />
        <Q s={1}>
          <path d="M163 96H237V106Q237 127 216 127H184Q163 127 163 106Z" fill="#c98a4a" />
          <circle cx="182" cy="110" r="2.4" fill="#a46a32" />
          <circle cx="204" cy="116" r="2" fill="#a46a32" />
          <circle cx="220" cy="106" r="2.2" fill="#a46a32" />
        </Q>
        <Q s={3}>
          <rect x="163" y="62" width="74" height="34" fill="#8fc4cf" />
          <path d="M170 70q8 -3 16 0t16 0t16 0t14 0" stroke="#fff" stroke-width="1.2" fill="none" opacity=".7" />
        </Q>
        <Q s={5}>
          <path d="M163 62V50Q163 29 184 29H216Q237 29 237 50V62Z" fill="#eef6f3" />
          <path d="M178 50q6 -8 14 -2t12 -2M196 42q6 -6 12 -1" stroke="#9cc5c0" stroke-width="1.4" fill="none" stroke-linecap="round" />
        </Q>
        <rect x="160" y="26" width="80" height="104" rx="22" fill="none" stroke="#c49a6c" stroke-width="3" />
        <path d="M162 62H238M162 96H238" stroke="#c49a6c" stroke-width="1.4" stroke-dasharray="4 3" />
        <Q s={1}>
          <T x={252} y={116} t="⅓ taom" s={12} c={BROWN} a="start" />
        </Q>
        <Q s={3}>
          <T x={252} y={83} t="⅓ ichimlik" s={12} c="#2f6f8f" a="start" />
        </Q>
        <Q s={5}>
          <T x={252} y={50} t="⅓ nafas" s={12} c={GR} a="start" />
        </Q>
        <Q s={6}>
          <T x={146} y={66} t="bir necha luqma" s={11} c={GR} a="end" />
          <T x={146} y={82} t="kifoya" s={11} c={GR} a="end" />
        </Q>
      </>
    ),
  },
  "suyanmasdan-yeyish": {
    bg: "room",
    T: 9,
    alt: "Dasturxon yonidagi yonboshlab yotish uchun qo'yilgan uzun yostiq yo'qoladi, o'rniga tik o'tirish uchun ko'rpacha paydo bo'ladi — kamtarona o'tirish",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={236} y={126} w={170} />
        <Bowl x={226} y={124} s={1.1} />
        <Bread x={270} y={126} />
        <g class="x3">
          <G x={118} y={116} r={-28}>
            <rect x="-34" y="-11" width="68" height="20" rx="10" fill="#b8553f" />
            <path d="M-26 -2H26" stroke="#f0d59a" stroke-width="1.2" stroke-dasharray="3 3" />
          </G>
        </g>
        <Q s={3} p>
          <Cushion x={124} y={132} w={46} c={GR} />
        </Q>
        <Q s={4}>
          <T x={200} y={34} t="suyanmasdan, kamtarona o'tirib" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "taomdan-keyin-hamd": {
    bg: "room",
    T: 10,
    alt: "Bir luqma non va bir qultum suv: har biridan keyin «Alhamdulillah» pufagi chiqadi, nur yuqoriga ko'tarilib yulduzga aylanadi — Alloh rozi bo'ladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cloth x={200} y={128} w={250} />
        <Bread x={140} y={124} s={1.6} />
        <Cup x={262} y={128} s={1.4} />
        <Q s={1}>
          <T x={140} y={146} t="bir luqma" s={10} c="#7a6a4a" />
          <T x={262} y={146} t="bir qultum" s={10} c="#7a6a4a" />
        </Q>
        <Q s={2} p>
          <Bubble x={140} y={78} w={88} h={26} ar="الْحَمْدُ لِلَّهِ" s={11} />
        </Q>
        <Q s={3}>
          <Rise x={140} y={60} n={3} h={30} />
        </Q>
        <Q s={4} p>
          <Bubble x={262} y={78} w={88} h={26} ar="الْحَمْدُ لِلَّهِ" s={11} />
        </Q>
        <Q s={5}>
          <Rise x={262} y={60} n={3} h={30} />
        </Q>
        <Q s={6} p>
          <Spark x={200} y={24} s={1.6} />
        </Q>
        <Q s={6}>
          <T x={200} y={48} t="Alloh rozi bo'ladi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "taomdan-keyin-hamd#1": {
    bg: "gold",
    T: 10,
    alt: "Bo'shagan likopcha ustida «Alhamdu lillahil-laziy at'amaniy» yozuvi; atrofdagi qorong'i dog'lar birin-ketin so'nib, nurga aylanadi",
    d: () => (
      <>
        <Floor rug={false} />
        <Q s={1}>
          <Ar x={200} y={40} t="الْحَمْدُ لِلَّهِ الَّذِي أَطْعَمَنِي" s={19} c={GR} />
        </Q>
        <Dish x={200} y={128} s={2} />
        {[
          [88, 70],
          [132, 94],
          [170, 64],
          [234, 66],
          [272, 94],
          [314, 70],
        ].map(([x, y], i) => (
          <g key={i}>
            <g class={`x${i + 2}`}>
              <circle cx={x} cy={y} r="7" fill="#3a3640" opacity=".8" />
            </g>
            <Q s={i + 2} h={i < 5 ? i + 3 : undefined}>
              <Spark x={x} y={y} s={0.7} />
            </Q>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={147} t="o'tgan gunohlari kechiriladi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "ichish-odobi": {
    bg: "room",
    T: 11,
    alt: "Katta kosa yonidagi o'lchov uch bosqichda kamayadi — uch nafasda ichish; har nafasda yon tomonga havo chiqadi va bitta foyda yoziladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cup x={200} y={126} s={2.4} />
        <rect x="244" y="74" width="12" height="46" rx="4" fill="#fff" stroke="#c4865a" stroke-width="1.4" />
        <g class="x2">
          <rect x="246" y="76" width="8" height="14" rx="2" fill="#7fb7b0" />
        </g>
        <g class="x4">
          <rect x="246" y="91" width="8" height="13" fill="#7fb7b0" />
        </g>
        <g class="x6">
          <rect x="246" y="105" width="8" height="13" rx="2" fill="#7fb7b0" />
        </g>
        {[1, 2, 3].map((n, i) => (
          <g key={n}>
            <Q s={i * 2 + 2} p>
              <Num x={160 + i * 40} y={30} n={n} r={9} />
            </Q>
            <Q s={i * 2 + 3}>
              <path d={`M150 ${62 + i * 20}q-8 -5 -16 0t-16 0t-16 0`} stroke="#9cc5c0" stroke-width="2" fill="none" stroke-linecap="round" class="v-flow" />
            </Q>
          </g>
        ))}
        <Q s={3}>
          <T x={268} y={64} t="chanqoqni qondiradi" s={10} c={GR} a="start" />
        </Q>
        <Q s={5}>
          <T x={268} y={84} t="xastalikdan saqlaydi" s={10} c={GR} a="start" />
        </Q>
        <Q s={7}>
          <T x={268} y={104} t="yoqimli o'tadi" s={10} c={GR} a="start" />
        </Q>
      </>
    ),
  },
  "ichish-odobi#1": {
    bg: "room",
    T: 9,
    alt: "Nafas kosaga emas, yon tomonga yo'naltiriladi: kosa ichiga ketayotgan havo chizig'i o'chib, o'rniga chetga burilgan chiziq va belgi paydo bo'ladi",
    d: () => (
      <>
        <Floor rug={false} />
        <Cup x={200} y={124} s={2.2} />
        <g class="x3">
          <path d="M104 58Q150 44 186 72" stroke="#c97a6a" stroke-width="2.4" fill="none" stroke-dasharray="5 4" />
          <path d="M186 72l-9 -2 5 -6z" fill="#c97a6a" />
        </g>
        <Q s={3}>
          <path d="M104 58Q130 40 96 30" stroke="#7fb7b0" stroke-width="2.4" fill="none" stroke-dasharray="5 4" class="v-flow" />
          <path d="M96 30l9 0 -4 7z" fill="#7fb7b0" />
        </Q>
        <Q s={4} p>
          <Check x={300} y={56} r={13} />
        </Q>
        <Q s={5}>
          <T x={200} y={146} t="idish ichiga nafas chiqarmang" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "ichish-odobi#2": {
    bg: "room",
    T: 9,
    alt: "Ko'rpacha yonida dasturxon; kosa balanddan pastga tushib o'tirgan joy yoniga qo'yiladi — o'tirib ichish",
    d: () => (
      <>
        <Floor rug={false} />
        <Cushion x={160} y={132} w={50} c={GR} />
        <Cloth x={240} y={130} w={90} />
        <g class="x2">
          <path d="M240 36V96" stroke="#c4865a" stroke-width="1.4" stroke-dasharray="3 4" />
        </g>
        <G x={240} y={128}>
          <A c="m2" st={sv({ "--my": "-74px" })}>
            <Cup x={0} y={0} s={1.4} />
          </A>
        </G>
        <Q s={4} p>
          <Check x={300} y={70} r={12} />
        </Q>
        <Q s={4}>
          <T x={200} y={34} t="o'tirib ichish" s={14} c={GR} />
        </Q>
      </>
    ),
  },
  "soqiy-oxirida": {
    bg: "room",
    T: 11,
    alt: "Ko'za o'ng tomondan boshlab bir qator kosalarni birin-ketin to'ldiradi; eng oxirgi kosa — quyib beruvchining o'ziniki",
    d: () => {
      const xs = [330, 265, 200, 135, 70];
      return (
        <>
          <Floor rug={false} />
          <Cloth x={200} y={130} w={340} />
          {xs.map((x, i) => (
            <g key={x}>
              <Cup x={x} y={128} s={1.2} />
              <ellipse cx={x} cy={104} rx="13" ry="3.6" fill="#8a5a32" />
              <Q s={i + 1}>
                <ellipse cx={x} cy={104} rx="13" ry="3.6" fill="#fbf7ee" />
                <Num x={x} y={142} n={i + 1} r={7} c={i === 4 ? GOLD : GR} />
              </Q>
              <Q s={i + 1} h={i + 2}>
                <G x={x + 26} y={96}>
                  <Jug x={0} y={0} s={0.85} tilt={-38} c="#b9814f" />
                </G>
                <path d={`M${x + 9} 76Q${x + 2} 88 ${x} 102`} stroke="#fbf7ee" stroke-width="2.6" fill="none" stroke-linecap="round" class="v-pour" />
              </Q>
            </g>
          ))}
          <Q s={1}>
            <T x={330} y={40} t="o'ngdan boshlanadi" s={11} c={GR} />
          </Q>
          <Q s={5}>
            <Glow x={70} y={110} r={22} o={0.35} />
            <T x={78} y={56} t="soqiy — eng oxirida" s={11} c={BROWN} />
          </Q>
        </>
      );
    },
  },
  "soqiy-oxirida#1": {
    bg: "room",
    T: 10,
    alt: "Dasturxon atrofidagi ko'rpachalarda kosalar birin-ketin, o'ngga qarab yonadi; quyib beruvchining kosasi eng oxirida",
    d: () => {
      const N = 7;
      const pts = Array.from({ length: N }, (_, k) => {
        const a = Math.PI / 2 + (k * 2 * Math.PI) / N;
        return { k, x: 200 + Math.cos(a) * 140, y: 114 + Math.sin(a) * 30, cx: 200 + Math.cos(a) * 100, cy: 114 + Math.sin(a) * 20 };
      });
      const seat = (p: (typeof pts)[0]) => (
        <g key={p.k}>
          <Cushion x={+p.x.toFixed(1)} y={+p.y.toFixed(1)} w={30} c={p.k ? "#1d7a57" : GOLD} />
          <Cup x={+p.cx.toFixed(1)} y={+p.cy.toFixed(1) + 6} s={0.6} />
          <Q s={p.k ? p.k : 7}>
            <circle cx={+p.cx.toFixed(1)} cy={+p.cy.toFixed(1) - 6} r="9" fill="#f3d27e" opacity=".5" />
            <ellipse cx={+p.cx.toFixed(1)} cy={+p.cy.toFixed(1) - 6} rx="6.6" ry="1.8" fill="#fbf7ee" />
          </Q>
        </g>
      );
      return (
        <>
          <Floor rug={false} />
          {pts.filter((p) => p.y < 114).map(seat)}
          <Cloth x={200} y={116} w={210} />
          <Jug x={200} y={118} s={1.1} />
          {pts.filter((p) => p.y >= 114).map(seat)}
          <path d="M150 138Q90 132 72 112" stroke={GOLD} stroke-width="1.6" fill="none" stroke-dasharray="4 4" class="v-flow" />
          <Q s={1}>
            <T x={200} y={30} t="o'ngdagiga, so'ng uning o'ngidagiga" s={11} c={GR} />
          </Q>
          <Q s={7}>
            <T x={200} y={48} t="soqiy — oxirida" s={10} c={BROWN} />
          </Q>
        </>
      );
    },
  },
  xurmo: {
    bg: "dawn",
    T: 11,
    alt: "Tong: yettita ajva xurmosi yoy bo'ylab birin-ketin paydo bo'ladi, yettinchisi bilan o'rtada himoya qalqoni chiqadi — zahar ham, sehr ham zarar bermaydi",
    d: () => (
      <>
        <Sun x={336} y={76} r={14} c="#f7c66c" rays />
        <Land k="dawn" y={128} />
        <Palm x={58} y={128} s={0.8} P={WARM} dates />
        {Array.from({ length: 7 }, (_, i) => {
          const a = Math.PI + 0.25 + (i * (Math.PI - 0.5)) / 6;
          return (
            <Q key={i} s={i + 1} p>
              <Date1 x={+(200 + Math.cos(a) * 66).toFixed(1)} y={+(92 + Math.sin(a) * 58).toFixed(1)} s={2} />
            </Q>
          );
        })}
        <Q s={7} p>
          <Shield x={200} y={96} s={1.3} />
        </Q>
        <Q s={1}>
          <T x={336} y={110} t="7 ta ajva" s={11} c={BROWN} />
        </Q>
        <Q s={7}>
          <T x={200} y={144} t="zahar ham, sehr ham zarar bermaydi" s={11} c={BROWN} />
        </Q>
      </>
    ),
  },
  "xurmo#1": {
    bg: "asr",
    T: 9,
    alt: "Xurmo daraxti yonidagi uy oldida savat xurmo bilan to'lib boradi, uy derazasi iliq nur bilan yonadi — yonida xurmo bor uy och qolmaydi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <Palm x={340} y={128} s={0.9} P={WARM} dates />
        <House x={90} y={128} w={110} h={64} P={WARM} lit />
        <g transform="translate(250 128)">
          <path d="M-24 -20H24L18 0H-18Z" fill="#b98a4a" />
          <path d="M-22 -14H22M-20 -8H20M-12 -20L-10 0M0 -20V0M12 -20L10 0" stroke="#8a6440" stroke-width="1.1" />
        </g>
        {[
          [236, 106],
          [250, 104],
          [264, 106],
          [243, 100],
          [257, 99],
          [250, 94],
        ].map(([x, y], i) => (
          <Q key={i} s={Math.min(5, Math.floor(i / 1.5) + 1)} p>
            <Date1 x={x} y={y} s={1.5} />
          </Q>
        ))}
        <Q s={5}>
          <Glow x={160} y={84} r={36} o={0.3} />
          <T x={145} y={50} t="och qolmaydi" s={13} c={GR} />
        </Q>
      </>
    ),
  },
  "ongdan-boshlash": {
    bg: "day",
    T: 10,
    alt: "Uch kartochka: poyabzal, soch tarash va poklanish — har birida o'ng tomondagisi birinchi yorishadi",
    d: () => (
      <>
        <Land k="green" y={132} hills={false} />
        {[90, 200, 310].map((x) => (
          <rect key={x} x={x - 48} y={28} width={96} height={86} rx={14} fill="#fff" opacity=".82" />
        ))}
        <Sandal x={78} y={86} s={1.5} c="#b9a58a" flip />
        <Q s={1}>
          <Glow x={104} y={74} r={18} o={0.5} cls="" />
        </Q>
        <Sandal x={102} y={86} s={1.5} />
        <CombT x={200} y={70} s={1.8} />
        <Q s={3}>
          <rect x={200} y={54} width={26} height={28} rx={6} fill="#f3d27e" opacity=".45" />
        </Q>
        <Drop x={296} y={74} s={1.6} c="#b9d4d8" />
        <Q s={5}>
          <Glow x={324} y={72} r={16} o={0.5} cls="" />
        </Q>
        <Drop x={324} y={74} s={1.6} />
        {(
          [
            [90, "poyabzal", 1],
            [200, "soch tarash", 3],
            [310, "poklanish", 5],
          ] as [number, string, number][]
        ).map(([x, t, s]) => (
          <g key={x}>
            <T x={x} y={106} t={t} s={10} c={GR} />
            <Q s={s} p>
              <Pill x={x + 26} y={40} w={34} h={15} t="o'ng" s={8.5} c={GR} tc="#fff" />
            </Q>
          </g>
        ))}
        <Q s={7}>
          <T x={200} y={146} t="barcha yaxshi ishlarda — o'ngdan" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "ongdan-boshlash#1": {
    bg: "room",
    T: 11,
    alt: "Ikki bo'lim: kiyganda avval o'ng kovush, keyin chapi keladi; yechganda avval chap, keyin o'ng kovush chiqariladi",
    d: () => (
      <>
        <Floor rug={false} />
        <path d="M200 20V140" stroke="#c9ab80" stroke-width="1.4" stroke-dasharray="4 4" />
        <T x={110} y={32} t="kiyganda" s={13} c={GR} />
        <T x={110} y={48} t="o'ngdan" s={11} c={GOLD} />
        <T x={290} y={32} t="yechganda" s={13} c={GR} />
        <T x={290} y={48} t="chapdan" s={11} c={GOLD} />
        <G x={126} y={128}>
          <A c="m1" st={sv({ "--my": "-40px" })}>
            <Sandal x={0} y={0} s={1.7} />
          </A>
        </G>
        <G x={94} y={128}>
          <A c="m2" st={sv({ "--my": "-40px" })}>
            <Sandal x={0} y={0} s={1.7} flip />
          </A>
        </G>
        <Q s={1} p>
          <Num x={128} y={74} n={1} r={8} />
        </Q>
        <Q s={2} p>
          <Num x={92} y={74} n={2} r={8} />
        </Q>
        <g class="x4">
          <Sandal x={274} y={128} s={1.7} flip />
        </g>
        <g class="x5">
          <Sandal x={306} y={128} s={1.7} />
        </g>
        <Q s={4} p>
          <Num x={272} y={74} n={1} r={8} c={GOLD} />
        </Q>
        <Q s={5} p>
          <Num x={308} y={74} n={2} r={8} c={GOLD} />
        </Q>
        <T x={92} y={146} t="chap" s={9} c="#7a6a4a" />
        <T x={128} y={146} t="o'ng" s={9} c="#7a6a4a" />
        <T x={272} y={146} t="chap" s={9} c="#7a6a4a" />
        <T x={308} y={146} t="o'ng" s={9} c="#7a6a4a" />
      </>
    ),
  },
  "yangi-kiyim-duosi": {
    bg: "day",
    T: 11,
    alt: "Arqonga yangi salla, ko'ylak va rido birin-ketin ilinadi, har biri nomi bilan ataladi; so'ng «Allohumma lakal-hamd» duosi yoziladi",
    d: () => (
      <>
        <Land k="green" y={132} hills={false} />
        <Line y={36} />
        <Q s={1} p>
          <g transform="translate(100 62)">
            <ellipse cx="0" cy="0" rx="20" ry="11" fill="#fbf7ee" stroke="#d5e2da" />
            <path d="M-18 -3Q0 -10 18 -3M-17 3Q0 -4 17 3" stroke="#d5c9b0" stroke-width="1.4" fill="none" />
            <path d="M14 4q8 6 4 18" stroke="#fbf7ee" stroke-width="5" fill="none" stroke-linecap="round" />
            <path d="M0 -11V-20" stroke="#8a6440" stroke-width="2" />
          </g>
        </Q>
        <Q s={2} p>
          <Garment x={200} y={44} kind={0} />
        </Q>
        <Q s={3} p>
          <Garment x={300} y={40} kind={1} c="#f4ead6" />
        </Q>
        <Q s={1}>
          <T x={100} y={100} t="salla" s={11} c={GR} />
        </Q>
        <Q s={2}>
          <T x={232} y={110} t="ko'ylak" s={11} c={GR} />
        </Q>
        <Q s={3}>
          <T x={300} y={94} t="rido" s={11} c={GR} />
        </Q>
        <Q s={4}>
          <Spark x={172} y={70} s={0.7} />
          <Spark x={330} y={54} s={0.6} d={-1} />
        </Q>
        <Q s={5}>
          <Ar x={200} y={140} t="اللَّهُمَّ لَكَ الْحَمْدُ أَنْتَ كَسَوْتَنِيهِ" s={15} c={GR} />
        </Q>
      </>
    ),
  },
  "oq-kiyim": {
    bg: "noon",
    T: 9,
    alt: "Yorug' kunda arqonda oppoq kiyimlar shabadada tebranadi, ustlarida nur chaqnaydi — kiyimlarning eng yaxshisi oqidir",
    d: () => (
      <>
        <Sun x={350} y={24} r={11} c="#f7d27a" rays />
        <Land k="green" y={132} />
        <Line x0={40} x1={340} y={38} />
        <Garment x={110} y={46} kind={0} />
        <Garment x={190} y={48} kind={2} />
        <Garment x={270} y={46} kind={1} />
        <Q s={2}>
          <Spark x={124} y={66} s={0.7} />
        </Q>
        <Q s={3}>
          <Spark x={200} y={62} s={0.6} />
        </Q>
        <Q s={4}>
          <Spark x={284} y={58} s={0.7} />
        </Q>
        <Q s={5}>
          <T x={200} y={146} t="kiyimlaringizning eng yaxshisi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
  "oq-kiyim#1": {
    bg: "day",
    T: 9,
    alt: "Xurmo yonidagi arqonda ikkita yashil burd (rido) birin-ketin paydo bo'lib, shabadada tebranadi",
    d: () => (
      <>
        <Land k="green" y={130} />
        <Palm x={56} y={130} s={0.82} P={FRESH} />
        <Line x0={120} x1={340} y={36} />
        <Q s={1} p>
          <Garment x={190} y={44} kind={1} c="#2f8a63" />
        </Q>
        <Q s={2} p>
          <Garment x={270} y={44} kind={1} c="#2f8a63" />
        </Q>
        <Q s={3}>
          <T x={230} y={110} t="ikki yashil burd" s={12} c={GR} />
        </Q>
        <Q s={4}>
          <Spark x={206} y={58} s={0.6} />
          <Spark x={284} y={64} s={0.7} d={-1} />
        </Q>
      </>
    ),
  },
  xushboylik: {
    bg: "masjid",
    T: 10,
    alt: "Atir shishasidan xushbo'y hid ko'tarilib, joynamoz tomon suzadi; joynamoz nurlanadi — ko'z quvonchi namozdadir",
    d: () => (
      <>
        <Floor rug={false} />
        <Flower x={70} y={118} s={1.2} />
        <Flower x={150} y={118} s={1} c="#f6d0b8" />
        <Bottle x={110} y={118} s={1.6} />
        <Scent x={110} y={64} n={3} />
        <Q s={1}>
          <T x={110} y={30} t="xushbo'ylik" s={12} c={GOLD} />
        </Q>
        <Q s={2}>
          <path d="M126 58Q210 30 284 96" stroke={GOLD} stroke-width="1.6" fill="none" stroke-dasharray="3 5" class="v-flow" />
        </Q>
        <Q s={3}>
          <Glow x={290} y={118} r={50} o={0.3} />
        </Q>
        <Mat x={290} y={140} w={120} />
        <Q s={4} p>
          <Heart x={290} y={66} s={1.2} />
        </Q>
        <Q s={4}>
          <T x={290} y={40} t="ko'z quvonchi — namozda" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "xushboylik#1": {
    bg: "asr",
    T: 10,
    alt: "Bir uydan ikkinchi uyga atir hadyasi yo'l bo'ylab yetib boradi va qabul qilinadi — ustida yurak paydo bo'ladi",
    d: () => (
      <>
        <Land k="sand" y={128} />
        <House x={20} y={128} w={84} h={52} P={WARM} />
        <House x={296} y={128} w={84} h={52} P={WARM} lit />
        <path d="M104 122Q200 106 296 122" stroke="#c9ab80" stroke-width="1.6" fill="none" stroke-dasharray="3 5" />
        <G x={276} y={124}>
          <A c="m2" st={sv({ "--mx": "-180px" })}>
            <Gift x={0} y={0} s={0.9} c="#b8553f" />
            <Scent x={0} y={-24} n={2} />
          </A>
        </G>
        <Q s={4} p>
          <Heart x={338} y={56} s={1.3} />
        </Q>
        <Q s={4}>
          <T x={200} y={40} t="xushbo'ylik hadyasi qaytarilmaydi" s={12} c={GR} />
        </Q>
      </>
    ),
  },
  "chiroyli-korinish": {
    bg: "green",
    T: 10,
    alt: "«Innallaha jamilun yuhibbul-jamal» yozuvi ostida ozoda kiyim, kovush va taroq; atrofda gullar birin-ketin ochiladi",
    d: () => (
      <>
        <Land k="green" y={130} />
        <Q s={1}>
          <Ar x={200} y={34} t="إِنَّ اللَّهَ جَمِيلٌ يُحِبُّ الْجَمَالَ" s={20} c={GR} />
        </Q>
        <path d="M200 50V126M184 126H216M180 52H220" stroke="#8a6440" stroke-width="2.6" stroke-linecap="round" />
        <Garment x={200} y={54} kind={2} />
        <Sandals x={252} y={130} s={1.1} />
        <CombT x={150} y={122} s={1.1} />
        {(
          [
            [56, 132, 1.2, 2],
            [96, 136, 0.9, 3],
            [304, 134, 1, 4],
            [344, 130, 1.2, 5],
            [26, 138, 0.8, 6],
            [376, 138, 0.8, 6],
          ] as [number, number, number, number][]
        ).map(([x, y, s, st], i) => (
          <Q key={i} s={st} p>
            <Flower x={x} y={y} s={s} c={i % 2 ? "#f6d0b8" : "#f2b8a0"} />
          </Q>
        ))}
        <Q s={7}>
          <T x={200} y={147} t="Alloh go'zal, go'zallikni sevadi" s={11} c={GR} />
        </Q>
      </>
    ),
  },
};

/** Uy derazasidan taraladigan tilovat to'lqinlari */
function Waves2() {
  return (
    <g>
      {[0, 1, 2].map((i) => (
        <g key={i} transform="translate(212 86)">
          <circle r="10" fill="none" stroke="#fff1c4" stroke-width="1.6" class="v-ring" style={sv({ "animation-delay": `${-i * 0.9}s`, "--rs": 3.2, "--rt": "2.7s" })} />
        </g>
      ))}
    </g>
  );
}
