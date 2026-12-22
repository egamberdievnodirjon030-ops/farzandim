import { useEffect, useRef } from "preact/hooks";
import { nativeTheme } from "./lib/native";
import { tabOf, useRoute, type Route } from "./lib/router";
import { getState, useStore } from "./lib/store";
import { setAmbienceBase, setSoundVolume, soundPlaying, startSound, stopSound } from "./lib/ambience";
import { sceneForNow } from "./lib/planner";
import { Icon, Logo } from "./ui/icons";
import { Celebration, Toasts } from "./ui/kit";
import { Counter } from "./tasbih";
import { AdhanOverlay } from "./ui/adhan";
import { LookView } from "./live/look";
import { Mushaf } from "./mushaf";
import { Play } from "./play";
import { useAdhanClock } from "./lib/adhan";
import { CareScreen } from "./screens/Care";
import { Eras } from "./screens/Eras";
import { AppHadiths, ArtGallery, Book, HadithHome } from "./screens/Hadith";
import { Library } from "./screens/Library";
import { Now } from "./screens/Now";
import { Onboarding } from "./screens/Onboarding";
import { Plan } from "./screens/Plan";
import { Progress } from "./screens/Progress";
import { Settings } from "./screens/Settings";
import { SunnahView } from "./screens/SunnahView";
import { Today } from "./screens/Today";

const TABS = [
  ["bugun", "Bugun", "sun"],
  ["reja", "Reja", "calendar"],
  ["sunnatlar", "Sunnatlar", "star"],
  ["hadislar", "Hadislar", "book"],
  ["natija", "Natija", "chart"],
] as const;

function screen(r: Route) {
  switch (r.name) {
    case "bugun":
      return <Today />;
    case "reja":
      return <Plan date={r.date} />;
    case "sunnatlar":
      return <Library cat={r.cat} />;
    case "sunnat":
      return <SunnahView key={r.id} id={r.id} tod={r.tod} />;
    case "hadislar":
      return <HadithHome />;
    case "ilova":
      return <AppHadiths />;
    case "hlavha":
      return <ArtGallery />;
    case "kitob":
      return <Book book={r.book} sec={r.sec} h={r.h} />;
    case "natija":
      return <Progress />;
    case "sozlamalar":
      return <Settings />;
    case "eslatmalar":
      return <CareScreen />;
    case "hozir":
      return <Now act={r.act} />;
    case "lavhalar":
      return <Eras id={r.id} />;
    default:
      return <Today />;
  }
}

function useAppearance() {
  const theme = useStore((s) => s.settings.theme);
  const motion = useStore((s) => s.settings.motion);
  const ar = useStore((s) => s.settings.arSize);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const dark = theme === "dark" || (theme === "auto" && mq.matches);
      const root = document.documentElement;
      root.dataset.theme = dark ? "dark" : "light";
      document.querySelector(`meta[name="theme-color"]`)?.setAttribute("content", dark ? "#0b100e" : "#f3f5f2");
      nativeTheme(dark);
    };
    apply();
    mq.addEventListener?.("change", apply);
    return () => mq.removeEventListener?.("change", apply);
  }, [theme]);
  useEffect(() => {
    document.documentElement.dataset.motion = motion ? "on" : "off";
  }, [motion]);
  useEffect(() => {
    document.documentElement.style.setProperty("--ar-size", `${ar}px`);
  }, [ar]);
}

/** Tabiat ovozlari: sahnasiz sahifalarda hozirgi vaqt muhiti; yoqilgan bo'lsa — birinchi bosishda boshlanadi */
function useSoundscape() {
  const sound = useStore((s) => s.settings.sound);
  const vol = useStore((s) => s.settings.soundVol);
  useEffect(() => {
    setSoundVolume(vol);
  }, [vol]);
  useEffect(() => {
    const upd = () => {
      const { scene, tod } = sceneForNow(getState());
      setAmbienceBase(scene, tod);
    };
    upd();
    const t = setInterval(upd, 60000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (!sound) {
      stopSound();
      return;
    }
    if (soundPlaying()) return;
    // brauzerlar ovozni faqat foydalanuvchi harakatidan keyin ruxsat etadi
    const go = () => {
      rm();
      if (getState().settings.sound) startSound();
    };
    // (touchend/click/keydown — brauzer "foydalanuvchi faolligi" deb hisoblaydigan hodisalar)
    const EV = ["click", "touchend", "keydown"] as const;
    const rm = () => EV.forEach((e) => window.removeEventListener(e, go, true));
    EV.forEach((e) => window.addEventListener(e, go, true));
    return rm;
  }, [sound]);
}

/** Tab sahifalariga qaytganda aylantirish joyini tiklash */
const scrollMem = new Map<string, number>();
const RESTORE = /^#?(bugun|reja.*|sunnatlar.*|hadislar.*|kitob-[a-z]+|natija|lavhalar|eslatmalar|)$/;

export function App() {
  const r = useRoute();
  const onboarded = useStore((s) => s.profile.onboarded);
  useAppearance();
  useSoundscape();
  useAdhanClock();
  const hash = location.hash || "#bugun";
  const last = useRef(hash);

  useEffect(() => {
    const f = () => scrollMem.set(last.current, window.scrollY);
    window.addEventListener("scroll", f, { passive: true });
    return () => window.removeEventListener("scroll", f);
  }, []);
  useEffect(() => {
    last.current = hash;
    const y = RESTORE.test(hash) && r.name !== "kitob" ? scrollMem.get(hash) || 0 : r.name === "kitob" && r.h ? null : 0;
    if (y != null) requestAnimationFrame(() => window.scrollTo(0, y));
  }, [hash]);

  if (!onboarded || r.name === "boshlash")
    return (
      <>
        <Onboarding />
        <Toasts />
      </>
    );

  if (r.name === "quron")
    return (
      <>
        <Mushaf key={hash} s={r.s} a={r.a} p={r.p} />
        <Toasts />
        <AdhanOverlay />
      </>
    );

  if (r.name === "kun")
    return (
      <>
        <Play />
        <Counter />
        <Toasts />
        <AdhanOverlay />
      </>
    );

  const tab = tabOf(r);
  return (
    <div class="app">
      <nav class="nav" aria-label="Asosiy menyu">
        <a class="brand" href="#bugun">
          <Logo s={34} /> Ihyo
        </a>
        {TABS.map(([id, label, icon]) => (
          <a key={id} href={`#${id}`} class={tab === id ? "on" : ""} aria-current={tab === id ? "page" : undefined}>
            <i class="ic">
              <Icon n={icon} s={22} w={tab === id ? 2.1 : 1.7} />
            </i>
            <span>{label}</span>
          </a>
        ))}
      </nav>
      <main class="main" key={hash}>
        {screen(r)}
      </main>
      <Toasts />
      <Celebration />
      <Counter />
      <AdhanOverlay />
      <LookView />
    </div>
  );
}
