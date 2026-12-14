import { nowPlaying, startSound, stopSound } from "../lib/ambience";
import { setState, useStore } from "../lib/store";
import { Icon } from "./icons";
import { toast } from "./kit";

/** Tabiat ovozlarini yoqish/o'chirish (sahna ustidagi tugma) */
export function toggleSound(v: boolean) {
  if (v) {
    if (!startSound()) {
      toast("Bu brauzer ovozni qo'llamaydi");
      return;
    }
    toast(`Tabiat ovozlari: ${nowPlaying()}`);
  } else stopSound();
  setState((s) => {
    s.settings.sound = v;
  });
}

export function SoundButton() {
  const on = useStore((s) => s.settings.sound);
  return (
    <button
      class={`icon-btn glass snd ${on ? "on" : ""}`}
      onClick={() => toggleSound(!on)}
      aria-pressed={on}
      aria-label={on ? "Tabiat ovozlarini o'chirish" : "Tabiat ovozlarini yoqish"}
      title={on ? "Tabiat ovozlarini o'chirish" : "Tabiat ovozlari"}
    >
      <Icon n={on ? "volume" : "volume-off"} s={20} />
    </button>
  );
}
