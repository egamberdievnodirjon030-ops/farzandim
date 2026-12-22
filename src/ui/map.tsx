/**
 * Joyni xaritadan belgilash: nishon o'rtada turadi, xarita uning ostida suriladi.
 * Xarita — OpenFreeMap (OpenStreetMap ma'lumoti), faqat shu oyna ochilganda yuklanadi. Tanlangan nuqta hech qayerga yuborilmaydi.
 */
import type { Map as GLMap } from "maplibre-gl";
import { useEffect, useRef, useState } from "preact/hooks";
import { KINDS, kindById } from "../data/care";
import type { Place } from "../lib/care";
import { getState, uid } from "../lib/store";
import { Icon } from "./icons";
import { ChipRow, Seg, toast } from "./kit";

const STYLE = (dark: boolean) => `https://tiles.openfreemap.org/styles/${dark ? "dark" : "liberty"}`;

/** Xaritada `r` metr necha piksel */
const px = (r: number, lat: number, zoom: number) => (r * 512 * 2 ** zoom) / (40075016.7 * Math.cos((lat * Math.PI) / 180));

/** Doira ekranga sig'adigan yaqinlik */
const fit = (r: number, lat: number) => Math.log2((Math.min(window.innerWidth, window.innerHeight * 0.6) * 0.66) / (2 * px(r, lat, 0)));

export function MapPicker({ place, onSave, onDelete, onClose }: { place?: Place; onSave: (p: Place) => void; onDelete?: () => void; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const ring = useRef<HTMLDivElement>(null);
  const map = useRef<GLMap | null>(null);
  const [kind, setKind] = useState(place?.kind || "uy");
  const [r, setR] = useState(place?.r || 200);
  const [st, setSt] = useState<"load" | "ok" | "err">("load");
  const [busy, setBusy] = useState(false);
  const [n, retry] = useState(0);
  const at = useRef<[number, number]>(place ? [place.lng, place.lat] : [getState().profile.lng, getState().profile.lat]);
  /** xarita ochilmasa ham turgan joyni saqlash mumkin */
  const [known, setKnown] = useState(!!place);
  const near = useRef(!!place);
  const rad = useRef(r);
  rad.current = r;
  const lay = () => {
    const m = map.current;
    if (!m || !ring.current) return;
    const d = 2 * px(rad.current, m.getCenter().lat, m.getZoom());
    ring.current.style.width = ring.current.style.height = `${d.toFixed(1)}px`;
  };
  useEffect(() => {
    lay();
    if (near.current) map.current?.easeTo({ zoom: fit(r, at.current[1]), duration: 350 });
  }, [r, st]);

  useEffect(() => {
    let dead = false;
    let m: GLMap | null = null;
    setSt("load");
    const slow = setTimeout(() => !dead && !m?.isStyleLoaded() && setSt("err"), 20000);
    void Promise.all([import("maplibre-gl/dist/maplibre-gl-csp"), import("maplibre-gl/dist/maplibre-gl-csp-worker?url"), import("maplibre-gl/dist/maplibre-gl.css")])
      .then(([{ default: ml }, w]) => {
        if (dead || !box.current) return;
        ml.setWorkerUrl(w.default);
        m = new ml.Map({
          container: box.current,
          style: STYLE(document.documentElement.dataset.theme === "dark"),
          center: at.current,
          // yangi joy hali noma'lum bo'lsa — butun shahar
          zoom: near.current ? fit(rad.current, at.current[1]) : 11.5,
          minZoom: 3,
          maxZoom: 19,
          pitchWithRotate: false,
          dragRotate: false,
          attributionControl: { compact: false },
        });
        map.current = m;
        m.touchZoomRotate.disableRotation();
        m.on("move", () => {
          const c = m!.getCenter();
          at.current = [c.lng, c.lat];
          lay();
        });
        m.on("dragstart", () => {
          setKnown(true);
          near.current = true;
        });
        m.once("load", () => {
          if (dead) return;
          setSt("ok");
          lay();
        });
        m.on("error", () => !dead && !m!.isStyleLoaded() && setSt("err"));
      })
      .catch(() => !dead && setSt("err"));
    return () => {
      dead = true;
      clearTimeout(slow);
      map.current = null;
      m?.remove();
    };
  }, [n]);

  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && close.current();
    window.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", k);
      document.body.style.overflow = "";
    };
  }, []);

  const here = () => {
    setBusy(true);
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setBusy(false);
        at.current = [p.coords.longitude, p.coords.latitude];
        setKnown(true);
        near.current = true;
        map.current?.flyTo({ center: at.current, zoom: fit(rad.current, at.current[1]), speed: 2.4 });
        if (p.coords.accuracy > 150) toast("Joy taxminiy aniqlandi, xaritada to'g'rilang");
        else if (!map.current?.isStyleLoaded()) toast("Turgan joyingiz aniqlandi");
      },
      (e) => {
        setBusy(false);
        toast(e.code === 1 ? "Joylashuvga ruxsat berilmadi" : "Joylashuv aniqlanmadi. Telefonda joylashuv yoqilganini tekshiring");
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 20000 },
    );
  };
  // yangi joy: ruxsat oldin berilgan bo'lsa, xarita turgan joydan ochiladi
  useEffect(() => {
    if (!place) void navigator.permissions?.query({ name: "geolocation" }).then((s) => s.state === "granted" && here(), () => undefined);
  }, []);

  const k = kindById[kind];
  return (
    <div class="mapw" role="dialog" aria-modal="true" aria-label="Joyni belgilash" data-esc>
      <div class="map-area">
        <div class="map-box" ref={box} />
        {st === "ok" && (
          <div class="map-pin" aria-hidden="true">
            <div class="map-ring" ref={ring} />
            <i>
              <Icon n={k.icon} s={20} />
            </i>
          </div>
        )}
        {st !== "ok" && (
          <div class="map-wait">
            {st === "load" ? (
              <p>Xarita yuklanmoqda…</p>
            ) : (
              <>
                <b>Xarita ochilmadi</b>
                <p>Internetni tekshiring. Xaritasiz ham bo'ladi: o'sha joyda turganingizda «Turgan joyim»ni bosing.</p>
                <button class="btn sm line" onClick={() => retry(n + 1)}>
                  Qayta urinish
                </button>
              </>
            )}
          </div>
        )}
        <button class={`icon-btn map-here ${busy ? "busy" : ""}`} onClick={here} disabled={busy} aria-label="Turgan joyim">
          <Icon n="location" s={22} />
        </button>
      </div>
      <div class="map-top">
        <button class="icon-btn" onClick={onClose} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        <ChipRow value={kind} options={KINDS.map((x): [string, string, string] => [x.id, x.title, x.icon])} onChange={setKind} label="Joy turi" />
      </div>
      <div class="map-foot">
        <p class="small muted">{st === "ok" ? "Xaritani suring: nishon binoning ustiga kelsin." : known ? "Joy aniqlandi." : "Joy hali tanlanmagan."} Doira ichiga kirganingizda eslatma keladi.</p>
        <Seg
          value={r}
          options={[
            [100, "100 m"],
            [200, "200 m"],
            [400, "400 m"],
          ]}
          onChange={setR}
        />
        <div class="row" style="gap:10px;margin-top:12px">
          {onDelete && (
            <button class="btn line" onClick={onDelete} aria-label="Joyni o'chirish">
              <Icon n="trash" s={19} />
            </button>
          )}
          <button class="btn grow" disabled={st !== "ok" && !known} onClick={() => onSave({ id: place?.id || uid(), kind, r, lng: +at.current[0].toFixed(6), lat: +at.current[1].toFixed(6) })}>
            {k.title} — shu yer
          </button>
        </div>
      </div>
    </div>
  );
}
