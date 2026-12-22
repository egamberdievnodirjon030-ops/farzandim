/**
 * Veb ko'rinish (build:single) uchun: jonli sahna rasmlari to'rttadan bitta JSON to'plamga yig'ilgan (scripts/pack-web.mjs).
 * pack.json: sahna kaliti -> to'plam raqami; p<N>.json: fayl nomi -> data: manzili
 */
let index: Promise<Record<string, number>> | null = null;
const packs = new Map<number, Promise<Record<string, string>>>();

const get = async (url: string) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
};

export async function packed(url: string): Promise<Blob> {
  const i = url.lastIndexOf("/") + 1;
  const base = url.slice(0, i);
  const name = url.slice(i);
  if (!index) {
    index = get(`${base}pack.json`);
    index.catch(() => (index = null));
  }
  const n = (await index)[name.slice(0, name.indexOf("."))];
  if (n === undefined) throw new Error(url);
  let p = packs.get(n);
  if (!p) {
    p = get(`${base}p${n}.json`);
    p.catch(() => packs.delete(n));
  }
  // eng oxirgi to'plamlar xotirada turadi, qolganini brauzer keshi saqlaydi
  packs.delete(n);
  packs.set(n, p);
  for (const k of packs.keys()) if (packs.size > 5) packs.delete(k);
  const data = (await p)[name];
  if (!data) throw new Error(url);
  const bin = atob(data.slice(data.indexOf(",") + 1));
  const b = new Uint8Array(bin.length);
  for (let k = 0; k < b.length; k++) b[k] = bin.charCodeAt(k);
  return new Blob([b], { type: "image/avif" });
}
