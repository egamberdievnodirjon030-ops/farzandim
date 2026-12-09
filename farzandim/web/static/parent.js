// Ota-ona: «Kim o'qiydi?», farzandlar paneli, batafsil hisobot, farzand qo'shish, obuna (chek yuklash), sozlamalar.
import {
  api, post, h, mount, go, state, toast, errToast, ava, bar, weekChart, emptyBox, fmtDate, ago, daysLeft, money,
  button, modal, field, select, avatarPicker, confirmBox, clear, starsText,
} from "./core.js";

async function switchTo(childId) {
  const r = await post("parent/switch", { child_id: childId });
  state.me = await api("me");
  if (r.child) go("/"); else go("/parent");
}

// ------------------------------------------------------------------ «Kim o'qiydi?»
export async function whoRoute() {
  state.me = await api("me");
  const kids = state.me.children || [];
  if (!kids.length) return go("/parent", true);
  mount(h("div.who",
    h("div", { style: { fontSize: "54px" } }, "🦉"),
    h("h1", "Kim o'qiydi?"),
    h("div.who-grid",
      kids.map((k) => h("button.who-card", { onclick: () => switchTo(k.id).catch(errToast) }, h("div.ava", ava(k.avatar, "").textContent), h("b", k.name.split(" ")[0]), h("div.muted", `${k.grade}-sinf`))),
      h("button.who-card.add", { onclick: () => go("/parent") }, h("div.ava", "👨‍👩‍👧"), h("b", "Ota-ona"), h("div.muted", "Hisobot va obuna")))));
}

// ------------------------------------------------------------------ qobiq
function pshell(active, ...content) {
  const me = state.me;
  const nav = [["/parent", "📊", "Farzandlar"], ["/parent/billing", "💳", "Obuna"], ["/parent/settings", "⚙️", "Sozlamalar"]];
  return [
    h("header.topbar", h("div.topbar-in",
      h("a.logo", { href: "#/parent" }, h("span.owl", "🦉"), h("span", me.school || "Farzandim")),
      h("span.chip.hide-sm", "Ota-ona paneli"), h("div.grow"),
      (me.children || []).length ? h("a.btn.small.green", { href: "#/who" }, "▶", h("span", h("span.hide-sm", "O'qishni "), "boshlash")) : null)),
    h("main.page", content),
    h("nav.bottom-nav", nav.map(([href, i, t]) => h("a" + (active === href ? ".on" : ""), { href: "#" + href }, h("span.i", i), h("span", t)))),
  ];
}

// ------------------------------------------------------------------ farzandlar paneli
export async function parentRoute(_, alive) {
  const d = await api("parent/home");
  if (!alive()) return;
  state.me.children = d.children.map((x) => x.child);
  const first = d.parent.name.split(" ")[0];
  mount(pshell("/parent",
    h("div.row.between.wrap", { style: { marginBottom: "16px" } },
      h("div", h("h1", { style: { margin: 0 } }, `Assalomu alaykum, ${first}!`), h("div.muted", "Farzandlaringizning o'qishi bir qarashda")),
      button("+ Farzand qo'shish", "", () => childForm(null))),
    d.pending_payment ? h("div.card.tip.info", { style: { marginBottom: "16px" } }, h("span.who", "⏳"), h("div", h("b", "To'lov tekshirilmoqda"), h("div", "Administrator chekni tasdiqlagach, obuna avtomatik yoqiladi."))) : null,
    d.children.length ? h("div.grid.two", d.children.map(kidCard))
      : h("div.card", emptyBox("👧", "Hali farzand qo'shilmagan", h("div", { style: { marginTop: "12px" } }, button("+ Farzand qo'shish", "big", () => childForm(null)))))));
}

function kidCard(x) {
  const k = x.child; const s = x.summary;
  const left = daysLeft(k.access_until);
  return h("div.card.kid-card",
    h("div.head", ava(k.avatar, "md"),
      h("div.grow", h("h3", { style: { margin: 0 } }, k.name), h("div.small.muted", `${k.grade}-sinf · ${k.target_label}`),
        k.access ? h("span.chip" + (left <= 3 ? ".gold" : ".green"), left <= 3 ? `Obuna: ${left} kun qoldi` : `Obuna: ${fmtDate(k.access_until)} gacha`) : h("span.chip.red", "Obuna yo'q")),
      h("button.mini-btn", { title: "Tahrirlash", onclick: () => childForm(k) }, "✏️")),
    h("div.kid-stats",
      h("div", h("b", "🔥 " + s.streak), h("span", "kun ketma-ket")),
      h("div", h("b", `${s.today_xp}/${s.daily_goal}`), h("span", "bugungi XP")),
      h("div", h("b", "⭐ " + s.stars), h("span", `${s.level.level}-daraja`))),
    weekChart(x.week),
    h("div", { style: { marginTop: "12px" } }, x.courses.slice(0, 4).map((c) => h("div.prog-row", h("span.t", c.title), bar(c.percent), h("span", `${c.percent}%`)))),
    x.weak.length ? h("div", { style: { marginTop: "8px" } }, h("div.small.muted", "Ko'proq mashq kerak:"), h("div.weak", x.weak.map((w) => h("span.chip.red", `${w.topic} · ${100 - w.rate}%`)))) : null,
    h("div.row.wrap", { style: { marginTop: "14px" } },
      button("▶ O'qishni boshlash", "green", () => switchTo(k.id)),
      h("a.btn.ghost", { href: `#/parent/child/${k.id}` }, "📊 Batafsil"),
      !k.access || left <= 5 ? h("a.btn.gold", { href: "#/parent/billing?child=" + k.id }, "💳 Obuna") : null));
}

export function childForm(k, after) {
  let avatar = k?.avatar || "fox";
  const name = h("input.input", { value: k?.name || "", placeholder: "Masalan: Aziza Karimova" });
  const grade = select(state.me.grades.map((g) => [g, `${g}-sinf`]), k?.grade || 4);
  const target = select(Object.entries(state.me.targets), k?.target || "prezident");
  const err = h("div.err");
  const m = modal(k ? "Farzand ma'lumotlari" : "Farzand qo'shish", h("div",
    field("Ism va familiya", name), h("div.grid.two", { style: { gap: "12px" } }, field("Sinf", grade), field("Maqsad", target)),
    field("Avatar", avatarPicker(avatar, (v) => (avatar = v))), err,
    h("div.modal-foot",
      k ? button("O'chirish", "ghost", async () => {
        if (!(await confirmBox(`${k.name} akkauntini o'chirasizmi? Natijalari saqlanib qoladi, lekin kira olmaydi.`, { ok: "O'chirish", danger: true }))) return;
        await post(`parent/children/${k.id}/delete`); m.close(); toast("O'chirildi"); go("/parent"); after ? after() : parentRoute({}, () => true);
      }) : null,
      button(k ? "Saqlash" : "Qo'shish", "", async () => {
        const body = { name: name.value, full_name: name.value, grade: Number(grade.value), avatar, target: target.value };
        try { await post(k ? `parent/children/${k.id}` : "parent/children", body); }
        catch (e) { err.textContent = e.message; return; }
        m.close(); toast("Saqlandi", "ok"); state.me = await api("me");
        if (after) after(); else parentRoute({}, () => true);
      }))));
}

// ------------------------------------------------------------------ batafsil hisobot
export async function childRoute({ id }, alive) {
  const d = await api(`parent/children/${id}`);
  if (!alive()) return;
  mount(pshell("/parent", h("a.back", { href: "#/parent" }, "← Farzandlar"), reportView(d)));
}

export function reportView(d) {
  const k = d.child; const s = d.summary;
  const acc = d.week_answers ? Math.round((100 * d.week_correct) / d.week_answers) : null;
  return h("div.stack",
    h("div.card", h("div.hello", ava(k.avatar, "lg"),
      h("div.grow", h("h1", { style: { margin: 0 } }, k.name), h("div.muted", `${k.grade}-sinf · ${k.target_label}`),
        h("div.small.muted", "Oxirgi faollik: " + (d.last_active ? ago(d.last_active) : "—"))))),
    h("div.kpis",
      [["🔥 " + s.streak, "kun ketma-ket"], ["⚡ " + s.xp, `XP · ${s.level.level}-daraja`], ["⭐ " + s.stars, "yulduz"],
        [d.week_xp, "shu haftadagi XP"], [acc === null ? "—" : acc + "%", `to'g'ri javoblar (hafta, ${d.week_answers} ta)`]]
        .map(([v, t]) => h("div.kpi", h("b", v), h("span", t)))),
    h("div.grid.two",
      h("div.card", h("h3", "📅 Shu hafta"), weekChart(d.week)),
      h("div.card", h("h3", "🎯 E'tibor berish kerak bo'lgan mavzular"),
        d.weak.length ? d.weak.map((w) => h("div.prog-row", h("span.t", w.topic), h("div.bar", h("i", { style: { width: `${100 - w.rate}%`, background: w.rate > 40 ? "var(--red)" : "var(--orange)" } })), h("span", `${100 - w.rate}%`)))
          : h("div.muted", "Hozircha qiyin mavzular aniqlanmadi 👍"),
        h("div.tiny.muted", { style: { marginTop: "6px" } }, "Foiz — shu mavzudagi to'g'ri javoblar ulushi"))),
    h("div.card", h("h3", "📚 Kurslar"),
      d.courses.length ? d.courses.map((c) => h("div", { style: { marginBottom: "12px" } },
        h("div.row.between", h("b", c.title), h("span.small.muted", `${c.completed}/${c.total} · ⭐ ${c.stars}/${c.max_stars}${c.avg !== null ? ` · o'rtacha ${Math.round(c.avg)}%` : ""}`)),
        bar(c.percent), c.current ? h("div.tiny.muted", "Keyingi dars: " + c.current.title) : null)) : h("div.muted", "Kurslar yo'q")),
    h("div.card", h("h3", "🕹 Oxirgi o'yinlar va imtihonlar"),
      d.recent.length ? h("div.table-wrap", h("table.table", h("thead", h("tr", ["Sana", "Dars", "Natija", "Yulduz", "XP"].map((t) => h("th", t)))),
        h("tbody", d.recent.map((r) => h("tr", h("td", fmtDate(r.at, true)), h("td", h("b", r.lesson), h("div.tiny.muted", r.course + (r.mode === "exam" ? " · imtihon" : ""))),
          h("td", r.ended === "no_hearts" ? h("span.chip.red", "yuraklar tugadi") : `${r.percent}% (${r.correct}/${r.total})`), h("td", starsText(r.stars || 0)), h("td", `+${r.xp || 0}`))))))
        : h("div.muted", "Hali o'yin o'ynalmagan")),
    h("div.card", h("h3", "🎖 Nishonlar"), h("div.row.wrap", (d.badges || []).filter((b) => b.earned).map((b) => h("span.chip.gold", b.emoji + " " + b.title)), (d.badges || []).some((b) => b.earned) ? null : h("span.muted", "Hali nishon yo'q"))));
}

// ------------------------------------------------------------------ obuna
export async function billingRoute(_, alive) {
  const d = await api("parent/billing");
  if (!alive()) return;
  const params = new URLSearchParams(location.hash.split("?")[1] || "");
  let plan = d.plans[1]?.key || d.plans[0]?.key;
  let childId = Number(params.get("child")) || d.children[0]?.id;
  let receipt = null;
  const plansEl = h("div.plans");
  const paintPlans = () => clear(plansEl, d.plans.map((p) => h("button.plan" + (p.key === plan ? ".on" : ""), { type: "button", onclick: () => { plan = p.key; paintPlans(); } },
    p.note ? h("span.chip.gold.note", p.note) : null, h("b", p.title), h("div.price", money(p.price)), h("div.small.muted", `${money(Math.round(p.price / p.months))} / oy`))));
  paintPlans();
  const childSel = select(d.children.map((k) => [k.id, `${k.name} (${k.grade}-sinf)`]), childId);
  childSel.onchange = () => (childId = Number(childSel.value));
  const fileInp = h("input", { type: "file", accept: "image/*,application/pdf", style: { display: "none" } });
  const zone = h("div.upload-zone", "📷 Chek rasmini tanlang yoki shu yerga tashlang");
  const preview = h("div");
  zone.onclick = () => fileInp.click();
  zone.ondragover = (e) => { e.preventDefault(); zone.classList.add("drag"); };
  zone.ondragleave = () => zone.classList.remove("drag");
  zone.ondrop = (e) => { e.preventDefault(); zone.classList.remove("drag"); if (e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]); };
  fileInp.onchange = () => fileInp.files[0] && upload(fileInp.files[0]);
  async function upload(file) {
    if (file.size > 10 * 1024 * 1024) return errToast("Fayl 10 MB dan katta");
    zone.textContent = "⏳ Yuklanmoqda…";
    const fd = new FormData(); fd.append("file", file, file.name);
    try {
      const r = await api("parent/receipt", { method: "POST", raw: fd });
      receipt = r;
      zone.textContent = "✅ Chek yuklandi: " + file.name + " (boshqasini tanlash uchun bosing)";
      clear(preview, file.type.startsWith("image/") ? h("img.receipt-thumb", { src: r.media.url, alt: "Chek" }) : null);
    } catch (e) { zone.textContent = "📷 Chek rasmini tanlang"; errToast(e); }
  }
  const note = h("input.input", { placeholder: "Masalan: Click orqali, 12:40 da" });
  const send = button("To'lovni yuborish", "big block green", async () => {
    if (!childId) return errToast("Avval farzand qo'shing");
    if (!receipt) return errToast("Chek rasmini yuklang");
    await post("parent/payments", { child_id: childId, plan, receipt_id: receipt.id, note: note.value });
    toast("Yuborildi! Administrator tekshirgach obuna yoqiladi", "ok");
    billingRoute(_, alive);
  });
  const card = (d.card || "").replace(/\s+/g, "");
  const pretty = card.replace(/(\d{4})(?=\d)/g, "$1 ");
  mount(pshell("/parent/billing",
    h("h1", "💳 Obuna"),
    h("p.muted", "Obuna barcha video darslar, o'yin-mashqlar, sinov imtihonlari va jonli darslarni ochadi. Har bir farzand uchun alohida."),
    h("div.row.wrap", { style: { marginBottom: "16px" } }, d.children.map((k) => h("span.chip" + (k.access ? ".green" : ".red"), `${k.name.split(" ")[0]}: ${k.access ? fmtDate(k.access_until) + " gacha" : "obuna yo'q"}`))),
    h("div.card.stack",
      h("h3", "1. Tarifni tanlang"), plansEl,
      field("Kim uchun", childSel),
      h("h3", "2. Kartaga o'tkazing"),
      card ? h("div.card.flat", h("div.row.between.wrap", h("div", h("div.cardnum", pretty), h("div.muted", d.holder || "")),
        button("📋 Nusxalash", "small ghost", async () => { await navigator.clipboard.writeText(card); toast("Karta raqami nusxalandi", "ok"); })))
        : h("div.card.tip.warning", h("span.who", "ℹ️"), h("div", "Karta raqami hali kiritilmagan. Administrator bilan bog'laning.")),
      d.note ? h("p.small.muted", d.note) : null,
      h("h3", "3. Chekni yuklang"), zone, fileInp, preview,
      field("Izoh (ixtiyoriy)", note),
      send),
    d.payments.length ? h("div.card", { style: { marginTop: "16px" } }, h("h3", "To'lovlar tarixi"),
      h("div.table-wrap", h("table.table", h("thead", h("tr", ["Sana", "Farzand", "Tarif", "Summa", "Holat"].map((t) => h("th", t)))),
        h("tbody", d.payments.map((p) => h("tr", h("td", fmtDate(p.created_at, true)), h("td", p.child?.name || "—"), h("td", `${p.months} oy`), h("td", money(p.amount)),
          h("td", { pending: h("span.chip.gold", "⏳ Tekshirilmoqda"), approved: h("span.chip.green", "✅ Tasdiqlandi"), rejected: h("span.chip.red", "❌ Rad etildi") }[p.status], p.admin_note ? h("div.tiny.muted", p.admin_note) : null)))))))
      : null,
    supportCard(d.support)));
}
function supportCard(sup) {
  if (!sup?.phone && !sup?.telegram) return null;
  return h("div.card", { style: { marginTop: "16px" } }, h("h3", "📞 Savol bo'lsa"),
    sup.phone ? h("div", h("a", { href: "tel:" + sup.phone.replace(/[^\d+]/g, "") }, sup.phone)) : null,
    sup.telegram ? h("div", h("a", { href: "https://t.me/" + sup.telegram.replace(/^@/, ""), target: "_blank", rel: "noopener" }, "Telegram: " + sup.telegram)) : null);
}

// ------------------------------------------------------------------ sozlamalar
export async function settingsRoute() {
  const me = state.me.account;
  const old = h("input.input", { type: "password", autocomplete: "current-password" });
  const neu = h("input.input", { type: "password", autocomplete: "new-password" });
  mount(pshell("/parent/settings",
    h("h1", "⚙️ Sozlamalar"),
    h("div.card", h("div.hello", ava(me.avatar, "md"), h("div", h("h3", { style: { margin: 0 } }, me.name), h("div.muted", me.phone)))),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "Parolni o'zgartirish"), field("Hozirgi parol", old), field("Yangi parol (kamida 6 belgi)", neu),
      button("Saqlash", "", async () => { await post("account/password", { old: old.value, new: neu.value }); toast("Parol o'zgardi. Qaytadan kiring", "ok"); go("/login"); })),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "Chiqish"), h("p.muted", "Bu qurilmadan akkauntdan chiqish."), button("Chiqish", "red", logout))));
}
export async function logout() {
  await api("/auth/logout", { method: "POST" }).catch(() => {});
  state.me = null; go("/login");
}
