// Bola ekranlari: bosh sahifa, kurs xaritasi, dars (video + matn), reyting, profil, jonli darslar.
import {
  api, post, h, mount, go, state, toast, errToast, ava, bar, weekChart, renderBlock, emptyBox, fmtDate, fmtTime,
  weekday, daysLeft, starsText, button, setSound, avatarPicker, confirmBox, ApiError, modal,
} from "./core.js";

// ------------------------------------------------------------------ umumiy qobiq
export function shell(active, ...content) {
  const me = state.me;
  const kid = me.child || me.account;
  const s = me.summary || { streak: 0, xp: 0, stars: 0 };
  const isParent = me.account.role === "parent";
  const staff = ["admin", "teacher"].includes(me.account.role);
  const nav = [["/", "🏠", "Bosh sahifa"], ["/rating", "🏆", "Reyting"], ["/live", "📺", "Jonli dars"], ["/me", "🎖", "Men"]];
  return [
    h("header.topbar", h("div.topbar-in",
      h("a.logo", { href: "#/" }, h("span.owl", "🦉"), h("span", me.school || "Farzandim")),
      h("div.grow"),
      staff ? null : h("span.stat-pill.fire", { title: "Ketma-ket kunlar" }, "🔥 ", s.streak),
      staff ? null : h("span.stat-pill.xp", { title: "Tajriba ballari" }, "⚡ ", s.xp),
      staff ? h("a.btn.small.ghost", { href: "#/admin" }, "⚙️", h("span.hide-sm", "Boshqaruv")) : null,
      isParent ? h("button.btn.small.ghost", { onclick: toParent, title: "Ota-ona paneli" }, "👨‍👩‍👧", h("span.hide-sm", "Ota-ona")) : null,
      staff ? null : h("a", { href: "#/me", title: kid.name }, ava(kid.avatar, "sm")))),
    h("main.page", content),
    staff ? null : h("nav.bottom-nav", nav.map(([href, i, t]) => h("a" + (active === href ? ".on" : ""), { href: "#" + href }, h("span.i", i), h("span", t)))),
  ];
}
async function toParent() {
  try { await post("parent/switch", { child_id: null }); state.me.child = null; go("/parent"); } catch (e) { errToast(e); }
}
async function refreshMe() { state.me = await api("me"); }

// ------------------------------------------------------------------ bosh sahifa
export async function homeRoute(_, alive) {
  const d = await api("home");
  if (!alive()) return;
  state.me.summary = d.summary;
  const me = state.me.child || state.me.account;
  const s = d.summary;
  const goalPct = Math.min(100, Math.round((100 * s.today_xp) / (s.daily_goal || 50)));
  const first = me.name.split(" ")[0];
  const cont = d.continue;
  mount(shell("/",
    h("div.hello", { style: { marginBottom: "18px" } }, ava(me.avatar, "lg"),
      h("div.grow", h("h1", `Salom, ${first}! 👋`), h("div.muted", `${me.grade}-sinf · Maqsad: ${me.target_label || "bilim"}`))),
    !d.access ? h("div.card.tip.warning", { style: { marginBottom: "16px" } }, h("span.who", "👑"),
      h("div", h("b", "Sinov muddati tugadi"), h("div", "Birinchi darslar ochiq. Hamma darslar uchun ota-onangizdan obunani yoqishni so'rang."))) : null,
    h("div.grid.two",
      cont ? h("button.card.continue", { style: { "--c": cont.course.color }, onclick: () => go(`/lesson/${cont.lesson.id}`) },
        h("div.label", cont.course.emoji + " " + cont.course.title),
        h("h2", cont.lesson.title),
        h("span.btn.big.ghost", { style: { color: cont.course.color } }, cont.lesson.premium ? "👑 Obuna kerak" : "▶ Davom etish"),
        h("div.deco", cont.course.emoji))
        : h("div.card.continue", h("div.label", "Ajoyib!"), h("h2", "Hamma darslar tugadi 🎉"), h("div", "Reytingda o'z o'rningni ko'r yoki darslarni takrorla"), h("div.deco", "🏆")),
      h("div.card.stack",
        h("div.goal",
          h("div.ring" + (s.goal_done ? ".done" : ""), { style: { "--p": goalPct } }, h("div", s.goal_done ? "✅" : `${s.today_xp}/${s.daily_goal}`)),
          h("div", h("h3", s.goal_done ? "Bugungi maqsad bajarildi!" : "Bugungi maqsad"), h("div.muted.small", s.goal_done ? "Zo'r! Ertaga ham kutamiz 🔥" : `Yana ${Math.max(0, s.daily_goal - s.today_xp)} XP to'pla`))),
        h("div.level-card", h("div.level-badge", s.level.level),
          h("div.grow", h("b", `${s.level.level}-daraja · ${s.level.name}`), bar(s.level.progress, "gold"), h("div.tiny.muted", `${s.xp} / ${s.level.to} XP`))))),
    h("h2", { style: { marginTop: "26px" } }, "📚 Kurslarim"),
    d.courses.length ? h("div.grid.three", d.courses.map(courseCard)) : emptyBox("📭", "Sizning sinfingiz uchun kurslar tez orada qo'shiladi"),
    h("div.grid.two", { style: { marginTop: "26px" } },
      h("div.card", h("h3", "📅 Shu hafta"), weekChart(d.week), h("div.small.muted.center", { style: { marginTop: "6px" } }, `🔥 ${s.streak} kun ketma-ket`)),
      h("div.card", h("div.row.between", h("h3", "📺 Jonli darslar"), h("a.small", { href: "#/live" }, "Hammasi →")),
        d.live.length ? d.live.map(liveMini) : h("div.muted", "Yaqin kunlarda jonli dars yo'q"))),
    h("div.card", { style: { marginTop: "16px" } },
      h("div.row.between", h("h3", `🎖 Nishonlar · ${d.badges.count}/${d.badges.total}`), h("a.small", { href: "#/me" }, "Hammasi →")),
      d.badges.earned.length ? h("div.badges-row", d.badges.earned.map(badgeEl)) : h("div.muted", "Birinchi darsni tugatib, birinchi nishoningni ol!")),
  ));
}

function courseCard(c) {
  return h("button.card.course-card", { style: { "--c": c.color }, onclick: () => go(`/course/${c.id}`) },
    h("div.top", h("div.subj", c.subject_title), h("h3", c.title), h("span.emoji", c.emoji)),
    bar(c.percent),
    h("div.meta", h("span", `${c.completed}/${c.total} dars`), h("span", `⭐ ${c.stars}/${c.max_stars}`)));
}
export function badgeEl(b) {
  return h("div.badge" + (b.earned ? "" : ".off"), { title: b.desc }, h("div.e", b.emoji), h("b", b.title), h("span", b.desc));
}
function liveMini(x) {
  return h("div.live-item", { style: { marginTop: "10px" } },
    h("div.when", h("b", fmtTime(x.starts_at)), h("span.tiny", fmtDate(x.starts_at))),
    h("div.grow", h("b", x.title), h("div.small.muted", x.teacher), x.state === "live" ? h("div.small", h("span.live-dot"), " Hozir efirda") : null),
    x.room && x.allowed && (x.state === "soon" || x.state === "live") ? h("button.btn.small.red", { onclick: () => joinRoom(x) }, "🎥 Kirish") : null);
}

// ------------------------------------------------------------------ kurs xaritasi
export async function courseRoute({ id }, alive) {
  const o = await api(`courses/${id}`);
  if (!alive()) return;
  const c = o.course;
  const path = h("div.path");
  let k = 0;
  for (const m of o.modules) {
    path.append(h("div.unit-banner", h("div", m.title, ` · ${m.done}/${m.lessons.length}`)));
    for (const x of m.lessons) {
      const off = Math.round(Math.sin(k * 0.9) * 90);
      k++;
      const icon = x.state === "locked" ? "🔒" : x.premium ? "👑" : x.state === "done" ? "★" : x.mode === "exam" ? "📝" : x.tasks ? "🎮" : "🎬";
      const node = h("button.node." + x.state + (x.premium ? ".premium" : ""), { style: { "--c": c.color }, "aria-label": x.title }, icon,
        x.state === "done" ? h("span.node-stars", starsText(x.stars)) : null,
        x.state === "current" && !x.premium ? h("span.start-tip", "BOSHLASH") : null);
      node.onclick = () => {
        if (x.state === "locked") return toast("🔒 Avval oldingi darsni tugating");
        if (x.premium) return premiumModal();
        go(`/lesson/${x.id}`);
      };
      path.append(h("div.node-wrap", { style: { transform: `translateX(${off}px)` } }, node, h("div.node-label", x.title)), h("div.node-wrap", h("div.spacer")));
    }
  }
  mount(shell("/",
    h("a.back", { href: "#/" }, "← Bosh sahifa"),
    h("div.map-head", { style: { "--c": c.color } }, h("span.emoji", c.emoji), h("div.small", c.subject_title + (c.grade ? ` · ${c.grade}-sinf` : "")),
      h("h1", c.title), c.short ? h("div", c.short) : null, bar(o.percent),
      h("div.row.between.small", { style: { marginTop: "6px", fontWeight: 900 } }, h("span", `${o.completed}/${o.total} dars tugadi`), h("span", `⭐ ${o.stars}/${o.max_stars}`))),
    path));
  const cur = path.querySelector(".node.current");
  if (cur) setTimeout(() => cur.scrollIntoView({ block: "center", behavior: "smooth" }), 150);
}

export function premiumModal() {
  const isParent = state.me?.account?.role === "parent";
  {
    const m = modal("👑 Obuna kerak", h("div.center",
      h("div", { style: { fontSize: "64px" } }, "🔐"),
      h("p", { style: { fontSize: "18px" } }, "Bu dars obuna bilan ochiladi. Birinchi darslar bepul!"),
      h("p.muted", isParent ? "Obunani ota-ona paneli → «Obuna» bo'limida yoqish mumkin." : "Ota-onangizdan obunani yoqishni so'rang."),
      h("div.modal-foot", { style: { justifyContent: "center" } },
        isParent ? h("button.btn", { onclick: async () => { m.close(); await toParent(); go("/parent/billing"); } }, "Obunani yoqish") : null,
        h("button.btn.ghost", { onclick: () => m.close() }, "Yaxshi"))));
  }
}

// ------------------------------------------------------------------ dars
export async function lessonRoute({ id }, alive) {
  let d;
  try { d = await api(`lessons/${id}`); }
  catch (e) {
    if (!(e instanceof ApiError) || ![402, 403, 404].includes(e.status)) throw e;
    if (!alive()) return;
    const prem = e.code === "premium";
    return mount(shell("/", h("div.card.lock-screen",
      h("div.e", prem ? "👑" : "🔒"), h("h2", prem ? "Bu dars obuna bilan ochiladi" : "Bu dars hali yopiq"),
      h("p.muted", e.message),
      prem && state.me.account.role === "parent" ? h("button.btn", { onclick: async () => { await toParent(); go("/parent/billing"); } }, "Obunani yoqish") : null,
      h("div", { style: { marginTop: "12px" } }, h("button.btn.ghost", { onclick: () => history.back() }, "← Orqaga")))));
  }
  if (!alive()) return;
  const c = d.course; const p = d.practice; const pr = d.progress;
  const blocks = d.blocks.map((b) => renderBlock(b, c.color)).filter(Boolean);
  const exam = p.mode === "exam";
  let cta = null;
  if (d.preview) {
    cta = h("div.card.tip.info", h("span.who", "👀"), h("div", h("b", "Ko'rish rejimi"), h("div", "Siz darsni o'quvchi ko'zi bilan ko'ryapsiz. O'yinni o'quvchi o'ynaydi.")));
  } else if (p.has) {
    const label = p.active_id ? "▶ Davom ettirish" : exam ? "📝 Imtihonni boshlash" : pr.completed ? "🔄 Qayta o'ynash" : "🎮 O'yinni boshlash";
    const info = exam
      ? `${p.tasks} ta savol · ${p.time_min ? p.time_min + " daqiqa" : "vaqt cheklanmagan"}${p.attempts_left !== null ? ` · ${p.attempts_left} ta urinish qoldi` : ""}`
      : `${p.tasks} ta savol · ${p.hearts ? "❤️ ".repeat(Math.min(p.hearts, 5)).trim() : "❤️ cheksiz"} · o'tish: ${p.pass}%`;
    const startBtn = button(label, "big " + (exam ? "gold" : "green"), async () => {
      if (p.active_id) return go(`/play/${p.active_id}`);
      if (exam && !(await confirmBox(`Imtihon ${p.time_min ? p.time_min + " daqiqa" : ""} davom etadi. Tayyormisiz?`, { ok: "Boshlash" }))) return;
      if (!pr.read) await post(`lessons/${d.lesson.id}/read`).catch(() => {});
      const r = await post(`lessons/${d.lesson.id}/start`);
      go(`/play/${r.id}`);
    });
    if (!p.can_start && !p.active_id) startBtn.disabled = true;
    cta = h("div.practice-cta", h("div.card", { style: { "--c": c.color } }, h("span.e", exam ? "📝" : "🎮"),
      h("div.grow", h("b", { style: { fontSize: "18px" } }, exam ? "Sinov imtihoni" : "Mashq-o'yin"), h("div.small.muted", info),
        pr.stars ? h("div.small", `Eng yaxshi natija: ${starsText(pr.stars)} (${pr.best}%)`) : null,
        !p.can_start && p.reason ? h("div.small", { style: { color: "var(--red)" } }, p.reason) : null),
      startBtn));
  } else {
    cta = pr.completed
      ? h("div.card.tip.info", h("span.who", "✅"), h("div", h("b", "Dars tugatilgan"), h("div", "Keyingi darsga o'tishingiz mumkin")))
      : h("div.practice-cta", h("div.card", { style: { "--c": c.color } }, h("span.e", "🎬"), h("div.grow", h("b", "Videoni ko'rib bo'ldingmi?"), h("div.small.muted", "Darsni tugatib, +20 XP ol!")),
        button("✅ Darsni tugatdim", "big green", async () => {
          const r = await post(`lessons/${d.lesson.id}/read`);
          if (r.completed) { toast(r.xp ? `Barakalla! +${r.xp} XP 🎉` : "Dars tugatildi", "ok"); await refreshMe(); }
          if (d.next && !d.next.locked && !d.next.premium) go(`/lesson/${d.next.id}`); else go(`/course/${c.id}`);
        })));
  }
  mount(shell("/",
    h("a.back", { href: `#/course/${c.id}` }, "← ", c.title),
    h("div.lesson-title", h("span", { style: { fontSize: "40px" } }, c.emoji), h("div.grow", h("h1", { style: { margin: 0 } }, d.lesson.title),
      pr.completed ? h("span.chip.green", "✅ Tugatilgan " + (pr.stars ? starsText(pr.stars) : "")) : null)),
    h("div.stack", blocks.length ? blocks : emptyBox("📝", "Bu darsda hali material yo'q")),
    h("div", { style: { marginTop: "20px" } }, cta),
    h("div.row.between", { style: { marginTop: "22px" } },
      d.prev ? h("a.btn.ghost.small", { href: `#/lesson/${d.prev.id}` }, "← Oldingi") : h("span"),
      d.next ? h("a.btn.ghost.small", { href: d.next.locked || d.next.premium ? undefined : `#/lesson/${d.next.id}`, onclick: d.next.premium ? premiumModal : d.next.locked ? () => toast("🔒 Avval shu darsni tugating") : null }, "Keyingi →") : h("span"))));
}

// ------------------------------------------------------------------ reyting
export async function ratingRoute(_, alive) {
  const period = sessionStorage.getItem("fz_rating_p") || "week";
  const scope = sessionStorage.getItem("fz_rating_s") || "grade";
  const d = await api(`rating?period=${period}&scope=${scope}`);
  if (!alive()) return;
  const tab = (key, val, label, cur) => h("button" + (cur === val ? ".on" : ""), { onclick: () => { sessionStorage.setItem(key, val); ratingRoute(_, alive); } }, label);
  const top = d.rows.slice(0, 3);
  const order = [top[1], top[0], top[2]];
  const podium = h("div.podium", order.map((r, i) => r ? h("div.p.p" + [2, 1, 3][i], ava(r.avatar), h("div.name", r.name + (r.me ? " (sen)" : "")), h("div.xp", `${r.xp} XP`), h("div.stand", [2, 1, 3][i])) : h("div.p")));
  mount(shell("/rating",
    h("h1", "🏆 Reyting"),
    h("div.tabs", tab("fz_rating_p", "week", "Shu hafta", period), tab("fz_rating_p", "all", "Umumiy", period)),
    h("div.tabs", tab("fz_rating_s", "grade", `${d.grade || ""}-sinf`, scope), tab("fz_rating_s", "all", "Barcha sinflar", scope)),
    d.rows.length ? h("div.card", podium,
      d.rows.slice(3).map((r) => rankRow(r)),
      d.me && !d.rows.some((r) => r.me) ? [h("div.center.muted", "…"), rankRow(d.me)] : null)
      : emptyBox("🌱", "Hali hech kim XP to'plamagan. Birinchi bo'l!"),
    h("p.small.muted.center", { style: { marginTop: "12px" } }, "XP to'plash uchun darslarni tugating va o'yinlarda to'g'ri javob bering. Ketma-ket to'g'ri javoblar — qo'shimcha XP!")));
}
function rankRow(r) {
  return h("div.rank-row" + (r.me ? ".me" : ""), h("span.n", r.place), ava(r.avatar, "sm"), h("b.grow", r.name + (r.me ? " (sen)" : "")), h("span.x", `${r.xp} XP`));
}

// ------------------------------------------------------------------ profil
export async function profileRoute(_, alive) {
  const d = await api("profile");
  if (!alive()) return;
  const u = d.user; const s = d.summary; const st = d.stats;
  const left = daysLeft(u.access_until);
  mount(shell("/me",
    h("div.card", h("div.hello", ava(u.avatar, "lg"),
      h("div.grow", h("h1", u.name), h("div.muted", `${u.grade}-sinf · ${u.target_label}`),
        h("div.row.wrap", { style: { marginTop: "8px" } },
          h("span.chip.gold", `${s.level.level}-daraja · ${s.level.name}`),
          u.access ? h("span.chip.green", `Obuna: ${left} kun`) : h("span.chip.red", "Obuna yo'q"))),
      h("button.btn.small.ghost", { onclick: () => editProfile(u) }, "✏️ O'zgartirish"))),
    h("div.kpis", { style: { marginTop: "16px" } },
      [["⚡", s.xp, "XP"], ["🔥", s.streak, "kun ketma-ket"], ["⭐", st.stars, "yulduz"], ["✅", st.completed, "dars tugadi"], ["⚡", st.best_combo, "eng uzun combo"], ["🏅", st.best_streak, "eng uzun seriya"]]
        .map(([e, v, t]) => h("div.kpi", h("b", e, " ", v), h("span", t)))),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "📅 Shu hafta"), weekChart(d.week)),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "🎖 Nishonlar"), h("div.badges-row", d.badges.map(badgeEl))),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "🎓 Sertifikatlar"),
      d.certificates.length ? d.certificates.map((c) => h("a.file-row", { href: c.url, target: "_blank" }, h("span.ext", "🎓"), h("div.grow", h("b", c.course), h("div.tiny.muted", `${fmtDate(c.issued_at)} · ${Math.round(c.score)}% · ${c.code}`)), h("span", "→")))
        : h("div.muted", "Kursni to'liq tugatsang, sertifikat olasan!")),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "⚙️ Sozlamalar"),
      h("label.check", h("input", { type: "checkbox", checked: state.sound, onchange: (e) => { setSound(e.target.checked); toast(e.target.checked ? "🔊 Tovush yoqildi" : "🔇 Tovush o'chirildi"); } }), "O'yinda tovushlar"),
      h("div.row.wrap", h("span.muted.small", "Kunlik maqsad:"),
        [20, 50, 100, 150].map((g) => button(`${g} XP`, "small " + (u.daily_goal === g ? "" : "ghost"), async () => { await post("profile", { daily_goal: g }); toast("Saqlandi", "ok"); profileRoute(_, alive); }))))));
}
function editProfile(u) {
  let avatar = u.avatar;
  {
    const m = modal("Avatar tanlash", h("div", avatarPicker(avatar, (k) => (avatar = k)),
      h("div.modal-foot", button("Saqlash", "", async () => {
        await post("profile", { avatar }); await refreshMe(); m.close(); toast("Saqlandi", "ok"); profileRoute({}, () => true);
      }))));
  }
}

// ------------------------------------------------------------------ jonli darslar
export async function liveRoute(_, alive) {
  const d = await api("live");
  if (!alive()) return;
  const upcoming = d.items.filter((x) => x.state !== "ended");
  const past = d.items.filter((x) => x.state === "ended");
  mount(shell("/live",
    h("h1", "📺 Jonli darslar"),
    h("p.muted", "Ustoz bilan onlayn video dars: savol berish, doskada birga masala yechish va tezkor savollar o'yini. «Darsga kirish» tugmasi dars boshlanishiga 15 daqiqa qolganda chiqadi."),
    upcoming.length ? h("div.stack", upcoming.map(liveCard)) : emptyBox("📅", "Yaqin kunlarda jonli dars rejalashtirilmagan"),
    past.length ? [h("h2", { style: { marginTop: "26px" } }, "🎞 O'tgan darslar"), h("div.stack", past.map(liveCard))] : null));
}
export function liveCard(x) {
  const chip = { planned: h("span.chip", "Rejada"), soon: h("span.chip.gold", "Tez orada"), live: h("span.chip.red", h("span.live-dot"), " Efirda"), ended: h("span.chip.grey", "Tugagan") }[x.state];
  let action = null;
  if (!x.allowed) action = h("button.btn.small.ghost", { onclick: premiumModal }, "👑 Obuna kerak");
  else if (x.room && (x.state === "soon" || x.state === "live")) action = h("button.btn.red", { onclick: () => joinRoom(x) }, "🎥 Darsga kirish");
  else if (x.url && x.state !== "ended") action = h("a.btn.red", { href: x.url, target: "_blank", rel: "noopener" }, "🎥 Qo'shilish");
  else if (x.recording) action = h("button.btn.small.ghost", { onclick: () => watchRecording(x) }, "▶ Yozuvni ko'rish");
  else if (x.recording_url) action = h("a.btn.small.ghost", { href: x.recording_url, target: "_blank", rel: "noopener" }, "▶ Yozuvni ko'rish");
  return h("div.card.live-item",
    h("div.when", h("b", fmtTime(x.starts_at)), h("span.tiny", fmtDate(x.starts_at))),
    h("div.grow", h("div.row.wrap", h("b", x.title), chip, x.is_free ? h("span.chip.green", "Bepul") : null),
      h("div.small.muted", `${weekday(x.starts_at)} · ${x.duration_min} daqiqa${x.teacher ? " · " + x.teacher : ""}${x.grade ? ` · ${x.grade}-sinf` : ""}${x.room ? " · Farzandim video xonasi" : ""}`),
      x.description ? h("div.small", x.description) : null),
    action);
}
// Ilova ichidagi video dars: imzolangan havola olinadi va xona sahifasi ochiladi
export async function joinRoom(x) {
  try {
    const r = await post(`live/${x.id}/room`);
    location.href = r.url;
  } catch (e) { errToast(e); }
}
export function watchRecording(x) {
  modal(`🎞 ${x.title}`, h("div",
    h("video", { src: x.recording.url, controls: true, autoplay: true, playsInline: true, preload: "metadata", controlsList: "nodownload",
      style: { width: "100%", borderRadius: "16px", background: "#000", maxHeight: "70vh" } }),
    h("p.small.muted", { style: { marginTop: "10px" } }, `${fmtDate(x.starts_at)} · ${x.teacher || ""}`)), { wide: true });
}
