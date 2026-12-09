// Boshqaruv paneli (administrator va o'qituvchi): statistika, kurslar, dars muharriri (video, matn, mashqlar),
// o'quvchilar, to'lovlar, jonli darslar, xodimlar, sozlamalar.
import {
  api, post, h, mount, go, state, toast, errToast, ava, bar, emptyBox, fmtDate, ago, daysLeft, money, button, modal,
  field, select, confirmBox, promptBox, clear, localInput, fmtTime, AVATARS, put,
} from "./core.js";
import { reportView, logout } from "./parent.js";

const isAdmin = () => state.me?.account?.role === "admin";
const STATUS = { draft: ["Qoralama", "grey"], published: ["E'lon qilingan", "green"], archived: ["Arxiv", "red"] };
const statusChip = (s) => h("span.chip." + (STATUS[s]?.[1] || "grey"), STATUS[s]?.[0] || s);

function ashell(active, ...content) {
  const me = state.me.account;
  const items = [
    ["/admin", "📊", "Statistika"], ["/admin/courses", "📚", "Kurslar"], ["/admin/students", "👧", "O'quvchilar"],
    isAdmin() ? ["/admin/payments", "💳", "To'lovlar", state.pendingPayments] : null, ["/admin/live", "📺", "Jonli darslar"],
    isAdmin() ? ["/admin/staff", "🧑‍🏫", "Xodimlar"] : null, isAdmin() ? ["/admin/settings", "⚙️", "Sozlamalar"] : null,
  ].filter(Boolean);
  return h("div.admin",
    h("aside.side",
      h("a.logo", { href: "#/admin" }, h("span.owl", "🦉"), h("span", state.me.school || "Farzandim")),
      items.map(([href, i, t, n]) => h("a" + (active === href ? ".on" : ""), { href: "#" + href }, h("span", i), h("span", t), n ? h("span.n", n) : null)),
      h("a", { href: "#/admin/me" }, h("span", "👤"), h("span", me.name.split(" ")[0])),
      h("a", { href: "javascript:void 0", onclick: logout }, h("span", "🚪"), h("span", "Chiqish"))),
    h("main.admin-main", content));
}

// ================================================================== statistika
export async function overviewRoute(_, alive) {
  const d = await api("admin/overview");
  if (!alive()) return;
  state.pendingPayments = d.pending_payments;
  const max = Math.max(1, ...d.days.map((x) => x.active));
  mount(ashell("/admin",
    h("div.admin-head", h("h1", "📊 Statistika"), h("a.btn.small.ghost", { href: "#/admin/courses" }, "📚 Kurslar")),
    h("div.kpis",
      [["👨‍👩‍👧", d.parents, "ota-ona"], ["👧", d.students, "o'quvchi"], ["💳", d.paying, "obunachi"], ["🎁", d.trial ?? 0, "sinov muddatida"],
        ["🟢", d.active_today, "bugun faol"], ["📅", d.active_week, "hafta davomida faol"], ["✅", d.lessons_done_week, "dars tugatildi (hafta)"],
        ["🎮", d.games_week, "o'yin o'ynaldi (hafta)"], ["⚡", d.xp_week, "XP (hafta)"],
        isAdmin() ? ["💰", money(d.revenue_month), "shu oy tushum"] : null, isAdmin() ? ["⏳", d.pending_payments, "tekshiriladigan to'lov"] : null]
        .filter(Boolean).map(([e, v, t]) => h("div.kpi", h("b", e, " ", v), h("span", t)))),
    h("div.grid.two", { style: { marginTop: "16px" } },
      h("div.card", h("h3", "Faol o'quvchilar (14 kun)"), h("div.chart", d.days.map((x) => h("div.c", h("span", x.active || ""), h("i", { style: { height: `${(x.active / max) * 100}px` } }), h("span", x.day.slice(8)))))),
      h("div.card", h("h3", "Sinflar bo'yicha o'quvchilar"), d.by_grade.map((g) => h("div.prog-row", h("span.t", `${g.grade}-sinf`), bar(d.students ? (100 * g.count) / d.students : 0, "purple"), h("span", g.count))))),
    h("div.grid.two", { style: { marginTop: "16px" } },
      h("div.card", h("h3", "🧩 Eng qiyin topshiriqlar"), d.hardest.length ? d.hardest.map((t) => h("div", { style: { marginBottom: "10px" } },
        h("a", { href: `#/admin/lesson/${t.lesson_id}` }, h("b", t.title)), h("div.small.muted", `${t.course} · ${t.lesson} · ${t.answers} ta javob · xato: ${t.wrong_rate}%`))) : h("div.muted", "Ma'lumot yetarli emas")),
      h("div.card", h("h3", "📚 Kurslar"), h("div.table-wrap", h("table.table", h("tbody", d.courses.map((c) => h("tr.click", { onclick: () => go(`/admin/course/${c.id}`) },
        h("td", h("b", c.title)), h("td.muted", `${c.lessons} dars`), h("td", `${c.learners} o'quvchi`))))))))));
}

// ================================================================== kurslar ro'yxati
export async function coursesRoute(_, alive) {
  const d = await api("admin/courses");
  if (!alive()) return;
  const byGrade = {};
  for (const c of d.courses) (byGrade[c.grade || 0] ||= []).push(c);
  mount(ashell("/admin/courses",
    h("div.admin-head", h("h1", "📚 Kurslar"), button("+ Yangi kurs", "", () => courseCreate(d.meta))),
    d.courses.length ? Object.keys(byGrade).sort((a, b) => a - b).map((g) => h("div", { style: { marginBottom: "22px" } },
      h("h2", g === "0" ? "Barcha sinflar" : `${g}-sinf`),
      h("div.grid.three", byGrade[g].map((c) => h("button.card.course-card", { style: { "--c": c.color }, onclick: () => go(`/admin/course/${c.id}`) },
        h("div.top", h("div.subj", c.subject_title), h("h3", c.title), h("span.emoji", c.emoji)),
        h("div.row.wrap", statusChip(c.status), h("span.chip.grey", `${c.lessons} dars`), h("span.chip.grey", `${c.tasks} mashq`), h("span.chip.grey", `${c.learners} o'quvchi`)))))))
      : emptyBox("📭", "Hali kurs yo'q", button("+ Birinchi kursni yaratish", "", () => courseCreate(d.meta)))));
}

function courseCreate(meta) {
  const title = h("input.input", { placeholder: "Masalan: Matematika · 4-sinf" });
  const subj = select(Object.entries(meta.subjects).map(([k, v]) => [k, `${v.emoji} ${v.title}`]), "math");
  const grade = select([["", "Barcha sinflar"], ...meta.grades.map((g) => [g, `${g}-sinf`])], 4);
  const m = modal("Yangi kurs", h("div", field("Kurs nomi", title), h("div.grid.two", { style: { gap: "12px" } }, field("Fan", subj), field("Sinf", grade)),
    h("div.modal-foot", button("Yaratish", "", async () => {
      const r = await post("admin/courses", { title: title.value, subject: subj.value, grade: grade.value || null });
      m.close(); go(`/admin/course/${r.course.id}`);
    }))));
}

// ================================================================== kurs muharriri
export async function courseEditRoute({ id }, alive) {
  const d = await api(`admin/courses/${id}`);
  if (!alive()) return;
  const c = d.course; const meta = d.meta;
  const reload = () => courseEditRoute({ id }, () => true);
  const f = {
    title: h("input.input", { value: c.title }),
    subject: select(Object.entries(meta.subjects).map(([k, v]) => [k, `${v.emoji} ${v.title}`]), c.subject),
    grade: select([["", "Barcha sinflar"], ...meta.grades.map((g) => [g, `${g}-sinf`])], c.grade ?? ""),
    short: h("input.input", { value: c.short, placeholder: "Kartada ko'rinadigan qisqa tavsif" }),
    status: select(Object.entries(STATUS).map(([k, v]) => [k, v[0]]), c.status),
    free_lessons: h("input.input", { type: "number", min: 0, max: 100, value: c.free_lessons }),
    color: h("input.input", { type: "color", value: c.color, style: { padding: "4px", height: "48px" } }),
    free_navigation: h("input", { type: "checkbox", checked: c.free_navigation }),
    certificate_enabled: h("input", { type: "checkbox", checked: c.certificate_enabled }),
  };
  const layout = () => d.modules.map((m) => ({ id: m.id, lessons: m.lessons.map((x) => x.id) }));
  async function saveOrder() { await post(`admin/courses/${id}/reorder`, { layout: layout() }); reload(); }
  function move(arr, i, dir) { const j = i + dir; if (j < 0 || j >= arr.length) return false; [arr[i], arr[j]] = [arr[j], arr[i]]; return true; }

  const tree = d.modules.map((m, mi) => h("div.tree-mod",
    h("div.tree-mod-head", h("b.grow", `📁 ${m.title}`), m.status === "draft" ? h("span.chip.grey", "yashirin") : null,
      h("button.mini-btn", { title: "Yuqoriga", onclick: () => move(d.modules, mi, -1) && saveOrder() }, "↑"),
      h("button.mini-btn", { title: "Pastga", onclick: () => move(d.modules, mi, 1) && saveOrder() }, "↓"),
      h("button.mini-btn", { title: "Nomini o'zgartirish", onclick: async () => { const t = await promptBox("Bo'lim nomi", { value: m.title }); if (t) { await post(`admin/modules/${m.id}`, { title: t }); reload(); } } }, "✏️"),
      h("button.mini-btn.danger", { title: "O'chirish", onclick: async () => { if (await confirmBox(`«${m.title}» bo'limi va undagi ${m.lessons.length} ta dars o'chirilsinmi?`, { ok: "O'chirish", danger: true })) { await post(`admin/modules/${m.id}/delete`); reload(); } } }, "🗑")),
    m.lessons.map((x, li) => h("div.tree-lesson",
      h("span", x.mode === "exam" ? "📝" : x.tasks ? "🎮" : "🎬"),
      h("a", { href: `#/admin/lesson/${x.id}` }, x.title),
      x.status === "draft" ? h("span.chip.grey", "qoralama") : null,
      h("span.chip.grey", { title: "Video bor" }, x.video ? "🎬" : "—"), h("span.chip.grey", `${x.tasks} mashq`),
      h("button.mini-btn", { onclick: () => move(m.lessons, li, -1) && saveOrder() }, "↑"),
      h("button.mini-btn", { onclick: () => move(m.lessons, li, 1) && saveOrder() }, "↓"),
      d.modules.length > 1 ? h("button.mini-btn", { title: "Boshqa bo'limga", onclick: () => {
        const target = d.modules[(mi + 1) % d.modules.length]; m.lessons.splice(li, 1); target.lessons.push(x); saveOrder();
      } }, "⇄") : null,
      h("button.mini-btn", { title: "Nusxa", onclick: async () => { await post(`admin/lessons/${x.id}/copy`); toast("Nusxa olindi", "ok"); reload(); } }, "⧉"))),
    button("+ Dars qo'shish", "small ghost", async () => {
      const t = await promptBox("Yangi dars", { label: "Dars mavzusi" }); if (!t) return;
      const r = await post(`admin/modules/${m.id}/lessons`, { title: t }); go(`/admin/lesson/${r.id}`);
    })));

  mount(ashell("/admin/courses",
    h("a.back", { href: "#/admin/courses" }, "← Kurslar"),
    h("div.admin-head", h("span", { style: { fontSize: "36px" } }, c.emoji), h("h1", c.title), statusChip(c.status),
      h("a.btn.small.ghost", { href: `#/course/${c.id}`, title: "O'quvchi ko'rinishi" }, "👀 Ko'rish")),
    h("div.grid.edit-cols",
      h("div", h("h2", "Tuzilma"), tree.length ? tree : emptyBox("📁", "Bo'lim yo'q"),
        button("+ Bo'lim qo'shish", "ghost", async () => { const t = await promptBox("Yangi bo'lim", { label: "Bo'lim nomi" }); if (t) { await post(`admin/courses/${id}/modules`, { title: t }); reload(); } })),
      h("div.card",
        h("h3", "Kurs sozlamalari"),
        field("Nomi", f.title), field("Fan", f.subject), field("Sinf", f.grade), field("Qisqa tavsif", f.short),
        field("Holat", f.status, "O'quvchilar faqat «E'lon qilingan» kurslarni ko'radi"),
        field("Bepul darslar soni", f.free_lessons, "Obunasiz ham ochiq bo'ladigan birinchi darslar"),
        field("Rang", f.color),
        h("label.check", f.free_navigation, "Darslar tartibsiz ochiladi (ketma-ketlik shart emas)"),
        h("label.check", f.certificate_enabled, "Kurs tugaganda sertifikat berilsin"),
        h("div.row.wrap",
          button("Saqlash", "green", async () => {
            await post(`admin/courses/${id}`, { title: f.title.value, subject: f.subject.value, grade: f.grade.value || null, short: f.short.value,
              status: f.status.value, free_lessons: Number(f.free_lessons.value), color: f.color.value,
              free_navigation: f.free_navigation.checked, certificate_enabled: f.certificate_enabled.checked });
            toast("Saqlandi", "ok"); reload();
          }),
          isAdmin() ? button("O'chirish", "small ghost", async () => {
            if (!(await confirmBox(`«${c.title}» kursi butunlay o'chirilsinmi? Barcha darslar, mashqlar va natijalar o'chadi.`, { ok: "O'chirish", danger: true }))) return;
            await post(`admin/courses/${id}/delete`); go("/admin/courses");
          }) : null)))));
}

// ================================================================== fayl yuklash (bo'laklab)
export async function uploadFile(file, onProgress = () => {}) {
  const CHUNK = 8 * 1024 * 1024;
  const uid = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
  let seq = 0;
  for (let off = 0; off < file.size || (off === 0 && file.size === 0); off += CHUNK) {
    seq++;
    const part = file.slice(off, off + CHUNK);
    for (let attempt = 1; ; attempt++) {
      try { await api(`admin/media/chunk?uid=${uid}&seq=${seq}`, { method: "POST", raw: part }); break; }
      catch (e) { if (attempt >= 4 || (e.status && e.status !== 0 && e.status < 500)) throw e; await new Promise((r) => setTimeout(r, 1000 * attempt)); }
    }
    onProgress(Math.min(100, Math.round((100 * (off + part.size)) / (file.size || 1))));
    if (file.size === 0) break;
  }
  const r = await post("admin/media", { upload: { uid, name: file.name, mime: file.type }, title: file.name.replace(/\.[^.]+$/, "") });
  return r.media;
}
function uploader(accept, label, onDone) {
  const inp = h("input", { type: "file", accept, style: { display: "none" } });
  const zone = h("div.upload-zone", label);
  const go_ = async (file) => {
    zone.textContent = "⏳ Yuklanmoqda… 0%";
    try { const m = await uploadFile(file, (p) => (zone.textContent = `⏳ Yuklanmoqda… ${p}%`)); zone.textContent = "✅ Yuklandi: " + file.name; await onDone(m); }
    catch (e) { zone.textContent = label; errToast(e); }
  };
  zone.onclick = () => inp.click();
  zone.ondragover = (e) => { e.preventDefault(); zone.classList.add("drag"); };
  zone.ondragleave = () => zone.classList.remove("drag");
  zone.ondrop = (e) => { e.preventDefault(); zone.classList.remove("drag"); if (e.dataTransfer.files[0]) go_(e.dataTransfer.files[0]); };
  inp.onchange = () => inp.files[0] && go_(inp.files[0]);
  return h("div", zone, inp);
}

// ================================================================== dars muharriri
export async function lessonEditRoute({ id }, alive) {
  const d = await api(`admin/lessons/${id}`);
  if (!alive()) return;
  const x = d.lesson; const p = x.practice; const meta = d.meta; const c = d.course;
  const reload = () => lessonEditRoute({ id }, () => true);
  const title = h("input.input", { value: x.title, style: { fontSize: "20px", fontWeight: 900 } });
  const pf = {
    enabled: h("input", { type: "checkbox", checked: p.enabled }),
    mode: select(Object.entries(meta.modes), p.mode),
    hearts: h("input.input", { type: "number", min: 0, max: 10, value: p.hearts }),
    pass: h("input.input", { type: "number", min: 0, max: 100, value: p.pass }),
    time_min: h("input.input", { type: "number", min: 0, max: 300, value: p.time_min ?? "", placeholder: "cheklanmagan" }),
    attempts: h("input.input", { type: "number", min: 0, max: 100, value: p.attempts ?? "", placeholder: "cheksiz" }),
    description: h("input.input", { value: p.description || "", placeholder: "Masalan: 10 ta savol, 20 daqiqa" }),
    shuffle_tasks: h("input", { type: "checkbox", checked: p.shuffle_tasks }),
    shuffle_options: h("input", { type: "checkbox", checked: p.shuffle_options }),
  };
  const examOnly = h("div.grid.two", { style: { gap: "12px" } }, field("Vaqt (daqiqa)", pf.time_min), field("Urinishlar soni", pf.attempts));
  const gameOnly = field("Yuraklar soni (0 — cheksiz)", pf.hearts, "Shuncha xato qilsa, o'yin tugaydi");
  const toggleMode = () => { examOnly.classList.toggle("hidden", pf.mode.value !== "exam"); gameOnly.classList.toggle("hidden", pf.mode.value !== "game"); };
  pf.mode.onchange = toggleMode; toggleMode();
  const num = (el) => (el.value === "" ? null : Number(el.value));
  async function saveLesson(status) {
    await post(`admin/lessons/${id}`, { title: title.value, status: status || x.status, practice: {
      enabled: pf.enabled.checked, mode: pf.mode.value, hearts: num(pf.hearts) ?? 0, pass: num(pf.pass) ?? 60,
      time_min: num(pf.time_min) || null, attempts: num(pf.attempts) || null, description: pf.description.value,
      shuffle_tasks: pf.shuffle_tasks.checked, shuffle_options: pf.shuffle_options.checked } });
  }

  // --- bloklar
  const blocksEl = h("div");
  const blockOrder = d.blocks.map((b) => b.id);
  d.blocks.forEach((b, i) => blocksEl.append(blockEditor(b, i)));
  function blockEditor(b, i) {
    const bt = meta.block_types.find((t) => t.id === b.type);
    const data = { ...b.data };
    const body = h("div.ed-block-body");
    const save = async (patch = {}) => { Object.assign(data, patch); await post(`admin/blocks/${b.id}`, { data }); toast("Saqlandi", "ok"); };
    if (b.type === "video" || b.type === "image" || b.type === "audio") {
      const accept = { video: "video/*", image: "image/*", audio: "audio/*" }[b.type];
      const prev = h("div");
      const showPrev = (media) => clear(prev, media ? (b.type === "video" ? h("video", { src: media.url, controls: true, style: { maxHeight: "220px", borderRadius: "12px" } })
        : b.type === "image" ? h("img", { src: media.url, style: { maxHeight: "200px", borderRadius: "12px" } }) : h("audio", { src: media.url, controls: true })) : null);
      showPrev(b.media);
      const url = h("input.input", { value: data.url || "", placeholder: b.type === "video" ? "https://youtu.be/… (ixtiyoriy)" : "https://…" });
      const t = h("input.input", { value: data.title || "", placeholder: "Sarlavha" });
      const cap = h("input.input", { value: data.caption || "", placeholder: "Izoh (ixtiyoriy)" });
      put(body, field("Sarlavha", t),
        uploader(accept, b.type === "video" ? "🎬 Video faylni tanlang yoki shu yerga tashlang (MP4, 2 GB gacha)" : "📎 Faylni tanlang yoki tashlang",
          async (m) => { data.media_id = m.id; await save(); showPrev(m); }),
        prev,
        data.media_id ? h("button.link", { onclick: async () => { data.media_id = null; await save(); showPrev(null); } }, "Yuklangan faylni olib tashlash") : null,
        field(b.type === "video" ? "Yoki YouTube havolasi" : "Yoki havola", url), field("Izoh", cap),
        button("Saqlash", "small", () => save({ title: t.value, url: url.value, caption: cap.value })));
    } else if (b.type === "text" || b.type === "message") {
      const ed = rte(data.html || "");
      const t = h("input.input", { value: (b.type === "text" ? data.title : data.author) || "", placeholder: b.type === "text" ? "Sarlavha (ixtiyoriy)" : "Muallif, masalan: Ustoz maslahati" });
      const tone = b.type === "message" ? select([["tip", "🦉 Maslahat"], ["info", "💡 Ma'lumot"], ["warning", "⚠️ Diqqat"]], data.tone) : null;
      put(body, field(b.type === "text" ? "Sarlavha" : "Muallif", t), tone ? field("Turi", tone) : null, ed.el,
        h("div", { style: { marginTop: "8px" } }, button("Saqlash", "small", () => save(b.type === "text" ? { title: t.value, html: ed.html() } : { author: t.value, html: ed.html(), tone: tone.value }))));
    } else if (b.type === "files") {
      const list = h("div");
      const ids = [...(data.media_ids || [])];
      const paint = () => clear(list, (b.files || []).filter((f) => ids.includes(f.id)).map((f) => h("div.file-row", h("span.ext", f.ext), h("b.grow", f.title || f.name),
        h("button.mini-btn.danger", { onclick: async () => { ids.splice(ids.indexOf(f.id), 1); await save({ media_ids: ids }); paint(); } }, "🗑"))));
      paint();
      const t = h("input.input", { value: data.title || "", placeholder: "Masalan: Uy vazifasi" });
      put(body, field("Sarlavha", t), list, uploader("*/*", "📄 PDF yoki boshqa fayl qo'shish", async (m) => { ids.push(m.id); b.files = [...(b.files || []), m]; await save({ media_ids: ids, title: t.value }); paint(); }),
        button("Sarlavhani saqlash", "small ghost", () => save({ title: t.value })));
    } else if (b.type === "divider") {
      const t = h("input.input", { value: data.title || "", placeholder: "Bo'lim nomi" });
      put(body, h("div.row", t, button("Saqlash", "small", () => save({ title: t.value }))));
    }
    return h("div.ed-block" + (b.visible ? "" : ".hiddenb"),
      h("div.ed-block-head", h("b", `${i + 1}. ${bt?.label || b.type}`),
        h("button.mini-btn", { title: "Yuqoriga", onclick: () => moveBlock(b.id, -1) }, "↑"),
        h("button.mini-btn", { title: "Pastga", onclick: () => moveBlock(b.id, 1) }, "↓"),
        h("button.mini-btn", { title: b.visible ? "Yashirish" : "Ko'rsatish", onclick: async () => { await post(`admin/blocks/${b.id}`, { visible: !b.visible }); reload(); } }, b.visible ? "👁" : "🙈"),
        h("button.mini-btn.danger", { title: "O'chirish", onclick: async () => { if (await confirmBox("Blok o'chirilsinmi?", { ok: "O'chirish", danger: true })) { await post(`admin/blocks/${b.id}/delete`); reload(); } } }, "🗑")),
      body);
  }
  async function moveBlock(bid, dir) {
    const i = blockOrder.indexOf(bid); const j = i + dir;
    if (j < 0 || j >= blockOrder.length) return;
    [blockOrder[i], blockOrder[j]] = [blockOrder[j], blockOrder[i]];
    await post(`admin/lessons/${id}/blocks/order`, { ids: blockOrder }); reload();
  }
  const addBlock = h("div.row.wrap", meta.block_types.map((t) => button("+ " + t.label, "small ghost", async () => {
    await post(`admin/lessons/${id}/blocks`, { type: t.id, data: t.id === "message" ? { author: "Ustoz maslahati", tone: "tip" } : {} }); reload();
  })));

  // --- topshiriqlar
  const taskOrder = d.tasks.map((t) => t.id);
  const tasksEl = h("div", d.tasks.length ? d.tasks.map((t, i) => h("div.task-row",
    h("span.n", i + 1),
    h("div.body", h("div.tt", t.title), h("div.small.muted", meta.task_types.find((y) => y.id === t.type)?.label, " · ", h("b", { style: { color: "var(--green-d)" } }, "✓ ", solutionText(t)), t.points !== 1 ? ` · ${t.points} ball` : "", t.tags ? ` · #${t.tags}` : "",
      t.level ? ` · ${["", "🟢 oson", "🟡 o'rtacha", "🔴 qiyin"][t.level]}` : "", t.media ? " · 🖼" : "", t.hint ? " · 💡" : "")),
    h("button.mini-btn", { onclick: () => moveTask(t.id, -1) }, "↑"), h("button.mini-btn", { onclick: () => moveTask(t.id, 1) }, "↓"),
    h("button.mini-btn", { title: "Tahrirlash", onclick: () => taskForm(t, meta, reload) }, "✏️"),
    h("button.mini-btn", { title: "Nusxa", onclick: async () => { await post(`admin/tasks/${t.id}/copy`); reload(); } }, "⧉"),
    h("button.mini-btn.danger", { title: "O'chirish", onclick: async () => { if (await confirmBox("Topshiriq o'chirilsinmi?", { ok: "O'chirish", danger: true })) { await post(`admin/tasks/${t.id}/delete`); reload(); } } }, "🗑")))
    : emptyBox("🎮", "Hali mashq yo'q. «Matndan import» bilan bir zumda ko'p savol qo'shing!"));
  async function moveTask(tid, dir) {
    const i = taskOrder.indexOf(tid); const j = i + dir;
    if (j < 0 || j >= taskOrder.length) return;
    [taskOrder[i], taskOrder[j]] = [taskOrder[j], taskOrder[i]];
    await post(`admin/lessons/${id}/tasks/order`, { ids: taskOrder }); reload();
  }
  const typeSel = select(meta.task_types.map((t) => [t.id, t.label]), "single");

  mount(ashell("/admin/courses",
    h("a.back", { href: `#/admin/course/${c.id}` }, "← ", c.title),
    h("div.admin-head", h("div.grow", title), statusChip(x.status),
      h("a.btn.small.ghost", { href: `#/lesson/${x.id}` }, "👀 Ko'rish"),
      x.status === "published" ? button("Yashirish", "small ghost", async () => { await saveLesson("draft"); reload(); })
        : button("E'lon qilish", "small green", async () => { await saveLesson("published"); toast("Dars e'lon qilindi", "ok"); reload(); }),
      button("Saqlash", "small", async () => { await saveLesson(); toast("Saqlandi", "ok"); reload(); }),
      button("🗑", "small ghost", async () => { if (await confirmBox("Dars butunlay o'chirilsinmi?", { ok: "O'chirish", danger: true })) { await post(`admin/lessons/${id}/delete`); go(`/admin/course/${c.id}`); } })),
    h("div.grid.edit-cols",
      h("div",
        h("h2", "🎬 Dars materiallari"), h("p.small.muted", "Video, matn, rasm, ish varaqlari — o'quvchi shu tartibda ko'radi."),
        blocksEl, addBlock,
        h("h2", { style: { marginTop: "28px" } }, `🎮 Mashqlar (${d.tasks.length})`),
        tasksEl,
        h("div.row.wrap", { style: { marginTop: "10px" } }, typeSel,
          button("+ Topshiriq", "small", async () => { const r = await post(`admin/lessons/${id}/tasks`, { type: typeSel.value }); taskForm(r.task, meta, reload); }),
          button("📋 Matndan import", "small teal", () => importForm(id, meta, reload)))),
      h("div.card", { style: { position: "sticky", top: "16px" } },
        h("h3", "⚙️ Mashq sozlamalari"),
        h("label.check", pf.enabled, "Darsda mashq bor"),
        field("Rejim", pf.mode, "O'yin — har javob darhol tekshiriladi, yuraklar va combo. Imtihon — vaqt, natija oxirida."),
        gameOnly, examOnly,
        field("O'tish bali (%)", pf.pass, "Shu natijadan keyin dars tugagan hisoblanadi"),
        field("Tavsif", pf.description),
        h("label.check", pf.shuffle_tasks, "Savollar tartibini aralashtirish"),
        h("label.check", pf.shuffle_options, "Javob variantlarini aralashtirish"),
        button("Saqlash", "green block", async () => { await saveLesson(); toast("Saqlandi", "ok"); })))));
}

function solutionText(t) {
  const d = t.data || {};
  switch (t.type) {
    case "single": return d.options?.find((o) => o.id === d.correct)?.text || "—";
    case "multiple": return d.options?.filter((o) => (d.correct || []).includes(o.id)).map((o) => o.text).join(", ") || "—";
    case "true_false": return d.correct ? "To'g'ri" : "Noto'g'ri";
    case "short": return (d.accepted || []).join(" / ") || "—";
    case "fill_gaps": return [...(d.text || "").matchAll(/\[([^\]]+)\]/g)].map((m) => m[1].split("|")[0]).join(", ") || "—";
    case "matching": return (d.pairs || []).map((p) => `${p.left}→${p.right}`).join("; ");
    case "word_order": return (d.accepted || [])[0] || "—";
    default: return "";
  }
}

// --- oddiy matn muharriri (qalin, kursiv, ro'yxat)
function rte(html) {
  const area = h("div.rte", { contentEditable: "true", html });
  const cmd = (c, v) => () => { area.focus(); document.execCommand(c, false, v); };
  const bar_ = h("div.rte-bar",
    h("button.mini-btn", { type: "button", onclick: cmd("bold"), title: "Qalin" }, h("b", "B")),
    h("button.mini-btn", { type: "button", onclick: cmd("italic"), title: "Kursiv" }, h("i", "I")),
    h("button.mini-btn", { type: "button", onclick: cmd("underline"), title: "Tagiga chizish" }, h("u", "U")),
    h("button.mini-btn", { type: "button", onclick: cmd("formatBlock", "h3"), title: "Sarlavha" }, "H"),
    h("button.mini-btn", { type: "button", onclick: cmd("formatBlock", "p"), title: "Oddiy matn" }, "¶"),
    h("button.mini-btn", { type: "button", onclick: cmd("insertUnorderedList"), title: "Ro'yxat" }, "• —"),
    h("button.mini-btn", { type: "button", onclick: cmd("insertOrderedList"), title: "Raqamli ro'yxat" }, "1."),
    h("button.mini-btn", { type: "button", onclick: cmd("hiliteColor", "#fff3a0"), title: "Belgilash" }, "🖍"),
    h("button.mini-btn", { type: "button", onclick: cmd("removeFormat"), title: "Formatni tozalash" }, "⌫"));
  area.addEventListener("paste", (e) => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain")); });
  return { el: h("div", bar_, area), html: () => area.innerHTML };
}

// --- topshiriq formasi (har bir tur uchun)
function taskForm(t, meta, reload) {
  const d = JSON.parse(JSON.stringify(t.data || {}));
  const title = h("textarea.input", { value: t.title, style: { minHeight: "80px" } });
  const points = h("input.input", { type: "number", min: 0.5, max: 100, step: 0.5, value: t.points });
  const expl = h("input.input", { value: t.explanation || "", placeholder: "Xato qilganda ko'rsatiladi" });
  const tags = h("input.input", { value: t.tags || "", placeholder: "Mavzu: masalan, kasrlar" });
  const level = select([["", "Ko'rsatilmagan"], ["1", "🟢 Oson (+10 XP)"], ["2", "🟡 O'rtacha (+15 XP)"], ["3", "🔴 Qiyin (+20 XP)"]], t.level ? String(t.level) : "");
  const hint = h("input.input", { value: t.hint || "", placeholder: "Masalan: avval kichik sonlar bilan sinab ko'ring" });
  let mediaId = t.media_id || null;
  const pic = h("div");
  const showPic = (m) => clear(pic, m && m.kind === "image" ? h("div.row", { style: { gap: "10px", alignItems: "center" } },
    h("img", { src: m.url, style: { maxHeight: "140px", maxWidth: "100%", borderRadius: "10px", background: "#fff", border: "1px solid #eee" } }),
    h("button.link", { type: "button", onclick: () => { mediaId = null; showPic(null); } }, "Rasmni olib tashlash")) : null);
  showPic(t.media);
  const body = h("div");
  let collect = () => d;
  const ttype = t.type;
  if (ttype === "single" || ttype === "multiple") {
    const rows = h("div");
    const opts = d.options.map((o) => ({ ...o }));
    let correct = ttype === "single" ? new Set([d.correct]) : new Set(d.correct || []);
    const paint = () => clear(rows, opts.map((o, i) => {
      const mark = h("input", { type: ttype === "single" ? "radio" : "checkbox", name: "corr", checked: correct.has(o.id), style: { width: "22px", height: "22px" },
        onchange: (e) => { if (ttype === "single") correct = new Set([o.id]); else e.target.checked ? correct.add(o.id) : correct.delete(o.id); } });
      const inp = h("input.input", { value: o.text, placeholder: `${i + 1}-variant`, oninput: (e) => (o.text = e.target.value) });
      return h("div.opt-edit", mark, inp, h("button.mini-btn.danger", { type: "button", onclick: () => { opts.splice(i, 1); correct.delete(o.id); paint(); } }, "✕"));
    }));
    paint();
    put(body, h("div.small.muted", "Belgilangan — to'g'ri javob"), rows,
      h("button.link", { type: "button", onclick: () => { let n = opts.length + 1; while (opts.some((o) => o.id === "o" + n)) n++; opts.push({ id: "o" + n, text: "" }); paint(); } }, "+ Variant qo'shish"));
    collect = () => ({ options: opts, correct: ttype === "single" ? [...correct][0] : [...correct], partial: d.partial });
  } else if (ttype === "true_false") {
    const sel = select([["1", "To'g'ri"], ["0", "Noto'g'ri"]], d.correct ? "1" : "0");
    put(body, field("To'g'ri javob", sel));
    collect = () => ({ correct: sel.value === "1" });
  } else if (ttype === "short") {
    const acc = h("input.input", { value: (d.accepted || []).join(" | "), placeholder: "Masalan: 1500 | 1 500" });
    const unit = h("input.input", { value: d.unit || "", placeholder: "sm, kg, so'm…" });
    put(body, field("Qabul qilinadigan javoblar («|» bilan)", acc, "Sonlar avtomatik solishtiriladi: 0,5 = 0.5"), field("O'lchov birligi (ixtiyoriy)", unit));
    collect = () => ({ accepted: acc.value.split("|").map((s) => s.trim()).filter(Boolean), unit: unit.value, case_sensitive: false });
  } else if (ttype === "fill_gaps") {
    const text = h("textarea.input", { value: d.text });
    const mode = select([["bank", "So'zlar bankidan tanlash (kichik sinflar uchun)"], ["input", "Klaviaturada yozish"]], d.mode);
    const extra = h("input.input", { value: (d.extra_words || []).join(", "), placeholder: "Chalg'ituvchi so'zlar, vergul bilan" });
    put(body, field("Matn (javoblar [kvadrat qavsda])", text, "Masalan: 7 × 8 = [56]. Bir nechta javob: [rang|tus]"), field("Rejim", mode), field("Qo'shimcha so'zlar", extra));
    collect = () => ({ text: text.value, mode: mode.value, extra_words: extra.value.split(",").map((s) => s.trim()).filter(Boolean) });
  } else if (ttype === "matching") {
    const rows = h("div"); const pairs = d.pairs.map((p) => ({ ...p }));
    const paint = () => clear(rows, pairs.map((p, i) => h("div.opt-edit",
      h("input.input", { value: p.left, placeholder: "Chap", oninput: (e) => (p.left = e.target.value) }), "→",
      h("input.input", { value: p.right, placeholder: "O'ng", oninput: (e) => (p.right = e.target.value) }),
      h("button.mini-btn.danger", { type: "button", onclick: () => { pairs.splice(i, 1); paint(); } }, "✕"))));
    paint();
    const distr = h("input.input", { value: (d.distractors || []).join(", "), placeholder: "Ortiqcha javoblar, vergul bilan" });
    put(body, rows, h("button.link", { type: "button", onclick: () => { pairs.push({ left: "", right: "" }); paint(); } }, "+ Juftlik"), field("Chalg'ituvchi javoblar", distr));
    collect = () => ({ pairs, distractors: distr.value.split(",").map((s) => s.trim()).filter(Boolean) });
  } else if (ttype === "word_order") {
    const acc = h("input.input", { value: (d.accepted || [])[0] || "" });
    const distr = h("input.input", { value: (d.distractors || []).join(", ") });
    put(body, field("To'g'ri gap", acc, "So'zlar aralashtirib beriladi"), field("Ortiqcha so'zlar (ixtiyoriy)", distr));
    collect = () => ({ accepted: [acc.value, ...(d.accepted || []).slice(1)], distractors: distr.value.split(",").map((s) => s.trim()).filter(Boolean) });
  }
  const m = modal(meta.task_types.find((y) => y.id === ttype)?.label || "Topshiriq", h("div",
    field("Savol", title), body,
    field("Rasm (ixtiyoriy)", h("div", uploader("image/*", "🖼 Rasm yoki chizma (PNG, JPG, SVG)", async (m) => { mediaId = m.id; showPic(m); }), pic)),
    h("div.grid.two", { style: { gap: "12px", marginTop: "12px" } }, field("Ball", points), field("Mavzu (teg)", tags)),
    h("div.grid.two", { style: { gap: "12px" } }, field("Qiyinlik", level, "O'yinda nishon va XP shunga qarab"), field("💡 Yordam (ixtiyoriy)", hint, "Bola so'rasa ko'rsatiladi, XP yarmi beriladi")),
    field("Izoh / yechim", expl),
    h("div.modal-foot", button("Saqlash", "green", async () => {
      await post(`admin/tasks/${t.id}`, { title: title.value, data: collect(), points: Number(points.value) || 1, explanation: expl.value, tags: tags.value, level: level.value || null, hint: hint.value, media_id: mediaId });
      m.close(); toast("Saqlandi", "ok"); reload();
    }))), { wide: true });
}

function importForm(lid, meta, reload) {
  const text = h("textarea.input", { style: { minHeight: "260px", fontFamily: "ui-monospace, Menlo, monospace", fontSize: "14px" }, placeholder: meta.import_help });
  const out = h("div");
  const m = modal("📋 Matndan import", h("div",
    h("p.small.muted", "Har bir savol «?» bilan boshlanadi. Belgilar: + to'g'ri variant, - noto'g'ri, = javob, ~ bo'sh joyli matn, > tartib, A = B juftlik, ! chalg'ituvchi so'zlar, * izoh, # ball, @ mavzu, ^ qiyinlik (oson / o'rtacha / qiyin), % yordam."),
    h("details", h("summary.link", "Namuna"), h("div.pre", meta.import_help)),
    text, out,
    h("div.modal-foot",
      button("Tekshirish", "ghost", async () => {
        const r = await post(`admin/lessons/${lid}/tasks/import`, { text: text.value, dry_run: true });
        clear(out, r.errors.length ? h("div.card.tip.warning", h("div", r.errors.map((e) => h("div", "• " + e))))
          : h("div.card.flat", h("b", `${r.preview.length} ta topshiriq topildi:`), r.preview.map((p, i) => h("div.small", `${i + 1}. [${p.label}] ${p.title} → `, h("b", p.answer)))));
      }),
      button("Qo'shish", "green", async () => {
        const r = await post(`admin/lessons/${lid}/tasks/import`, { text: text.value });
        if (r.errors.length) { clear(out, h("div.card.tip.warning", h("div", r.errors.map((e) => h("div", "• " + e))))); return; }
        m.close(); toast(`${r.created} ta topshiriq qo'shildi`, "ok"); reload();
      }))), { wide: true });
}

// ================================================================== o'quvchilar
export async function studentsRoute(_, alive) {
  const q = sessionStorage.getItem("fz_sq") || ""; const g = sessionStorage.getItem("fz_sg") || "";
  const d = await api(`admin/students?q=${encodeURIComponent(q)}&grade=${g}`);
  if (!alive()) return;
  const search = h("input.input", { value: q, placeholder: "Ism yoki ota-ona telefoni", style: { maxWidth: "320px" } });
  const grade = select([["", "Barcha sinflar"], ...[2, 3, 4, 5, 6].map((x) => [x, `${x}-sinf`])], g);
  const apply = () => { sessionStorage.setItem("fz_sq", search.value); sessionStorage.setItem("fz_sg", grade.value); studentsRoute(_, alive); };
  search.onkeydown = (e) => e.key === "Enter" && apply(); grade.onchange = apply;
  grade.style.maxWidth = "180px";
  mount(ashell("/admin/students",
    h("div.admin-head", h("h1", "👧 O'quvchilar"), search, grade, button("Qidirish", "small", apply)),
    d.students.length ? h("div.card", h("div.table-wrap", h("table.table",
      h("thead", h("tr", ["", "O'quvchi", "Sinf", "XP", "🔥", "Obuna", "Ota-ona", "Faollik"].map((t) => h("th", t)))),
      h("tbody", d.students.map((s) => h("tr.click", { onclick: () => go(`/admin/student/${s.id}`) },
        h("td", ava(s.avatar, "sm")), h("td", h("b", s.name), s.active ? null : h("span.chip.red", "o'chirilgan")), h("td", s.grade), h("td", s.xp), h("td", s.streak),
        h("td", s.access ? h("span.chip.green", `${daysLeft(s.access_until)} kun`) : h("span.chip.red", "yo'q")),
        h("td", s.parent ? [h("div", s.parent.name), h("div.tiny.muted", s.parent.phone)] : "—"), h("td.small.muted", ago(s.last_seen_at))))))))
      : emptyBox("🔍", "O'quvchi topilmadi")));
}
export async function studentRoute({ id }, alive) {
  const d = await api(`admin/students/${id}`);
  if (!alive()) return;
  const k = d.child;
  const actions = isAdmin() ? h("div.card", h("h3", "Boshqaruv"), h("div.row.wrap",
    [7, 30, 90].map((n) => button(`+${n} kun obuna`, "small ghost", async () => { await post(`admin/students/${id}/grant`, { days: n }); toast("Obuna uzaytirildi", "ok"); studentRoute({ id }, alive); })),
    button("Kun soni…", "small ghost", async () => { const v = await promptBox("Obuna (kun)", { label: "Manfiy son — qisqartirish", type: "number", value: "30" }); if (v) { await post(`admin/students/${id}/grant`, { days: Number(v) }); studentRoute({ id }, alive); } }),
    button("Ota-ona parolini tiklash", "small ghost", async () => { const v = await promptBox("Ota-ona uchun yangi parol", { label: "Kamida 6 belgi" }); if (v) { await post(`admin/students/${id}/parent-password`, { password: v }); toast("Parol o'rnatildi. Ota-onaga yuboring", "ok"); } }),
    k.active === false
      ? button("Akkauntni tiklash", "small green", async () => { await post(`admin/students/${id}/active`, { active: true }); studentRoute({ id }, alive); })
      : button("Akkauntni o'chirish", "small ghost", async () => {
        if (!(await confirmBox(`${k.name} akkaunti o'chirilsinmi? Natijalari saqlanadi.`, { ok: "O'chirish", danger: true }))) return;
        await post(`admin/students/${id}/active`, { active: false }); studentRoute({ id }, alive);
      })),
    h("div.small.muted", { style: { marginTop: "8px" } }, "Obuna: ", k.access ? `${fmtDate(k.access_until)} gacha` : "yo'q")) : null;
  mount(ashell("/admin/students", h("a.back", { href: "#/admin/students" }, "← O'quvchilar"), actions, h("div", { style: { marginTop: "16px" } }, reportView(d))));
}

// ================================================================== to'lovlar
export async function paymentsRoute(_, alive) {
  const status = sessionStorage.getItem("fz_ps") || "pending";
  const d = await api(`admin/payments?status=${status}`);
  if (!alive()) return;
  state.pendingPayments = d.pending;
  const tab = (v, t) => h("button" + (status === v ? ".on" : ""), { onclick: () => { sessionStorage.setItem("fz_ps", v); paymentsRoute(_, alive); } }, t);
  mount(ashell("/admin/payments",
    h("div.admin-head", h("h1", "💳 To'lovlar")),
    h("div.tabs", { style: { maxWidth: "560px" } }, tab("pending", `Kutilmoqda (${d.pending})`), tab("approved", "Tasdiqlangan"), tab("rejected", "Rad etilgan"), tab("all", "Hammasi")),
    d.payments.length ? h("div.grid.two", d.payments.map((p) => h("div.card",
      h("div.row.between", h("b", { style: { fontSize: "20px" } }, money(p.amount)), { pending: h("span.chip.gold", "Kutilmoqda"), approved: h("span.chip.green", "Tasdiqlangan"), rejected: h("span.chip.red", "Rad etilgan") }[p.status]),
      h("div", `${p.child?.name || "—"} (${p.child?.grade || "?"}-sinf) · ${p.months} oy`),
      h("div.small.muted", `${p.parent?.name || ""} · ${p.parent?.phone || ""} · ${fmtDate(p.created_at, true)}`),
      p.note ? h("div.small", "💬 ", p.note) : null,
      p.receipt ? h("a", { href: p.receipt.url, target: "_blank" }, p.receipt.kind === "image" ? h("img.receipt-thumb", { src: p.receipt.url, alt: "Chek", style: { marginTop: "8px" } }) : "📄 Chekni ochish") : h("div.small.muted", "Chek yo'q"),
      p.admin_note ? h("div.small.muted", "Izoh: " + p.admin_note) : null,
      p.status === "pending" ? h("div.row.wrap", { style: { marginTop: "12px" } },
        button("✅ Tasdiqlash", "small green", async () => { await post(`admin/payments/${p.id}/approve`); toast(`Obuna ${p.months} oyga uzaytirildi`, "ok"); paymentsRoute(_, alive); }),
        button("Rad etish", "small ghost", async () => { const n = await promptBox("Rad etish sababi", { label: "Ota-onaga ko'rinadi", ok: "Rad etish" }); if (n === null) return; await post(`admin/payments/${p.id}/reject`, { note: n }); paymentsRoute(_, alive); })) : null)))
      : emptyBox("🧾", "Bu bo'limda to'lov yo'q")));
}

// ================================================================== jonli darslar
export async function liveAdminRoute(_, alive) {
  const d = await api("live");
  if (!alive()) return;
  const reload = () => liveAdminRoute(_, alive);
  mount(ashell("/admin/live",
    h("div.admin-head", h("h1", "📺 Jonli darslar"), button("+ Jonli dars", "", () => liveForm(null, reload))),
    h("p.muted", "Darslar ilova ichidagi video xonada o'tadi: o'quvchilarni ko'rasiz, doska, ekran ulashish, tezkor savollar (XP bilan) va yozib olish. "
      + "O'quvchilar dars boshlanishiga 15 daqiqa qolganda kira oladi. Xohlasangiz, Zoom / Google Meet havolasini ham qo'yish mumkin."),
    d.items.length ? h("div.stack", d.items.map((x) => h("div.card.live-item",
      h("div.when", h("b", fmtTime(x.starts_at)), h("span.tiny", fmtDate(x.starts_at))),
      h("div.grow", h("div.row.wrap", h("b", x.title), x.grade ? h("span.chip", `${x.grade}-sinf`) : h("span.chip", "Hamma sinflar"),
        x.is_free ? h("span.chip.green", "Bepul") : h("span.chip.gold", "Obuna"),
        x.state === "live" ? h("span.chip.red", h("span.live-dot"), " Efirda") : x.state === "ended" ? h("span.chip.grey", "Tugagan") : null,
        x.in_room !== null && x.in_room !== undefined ? h("span.chip.green", `🎥 Xonada: ${x.in_room} o'quvchi`) : null),
        h("div.small.muted", `${x.duration_min} daqiqa · ${x.teacher || "—"} · ${x.room ? "Farzandim video xonasi" : "tashqi havola"}${x.recording || x.recording_url ? " · yozuv bor" : ""}`),
        h("div.row.wrap", { style: { marginTop: "8px", gap: "8px" } },
          x.room && x.state !== "ended" ? button("🎥 Xonaga kirish", "small red", async () => { const r = await post(`live/${x.id}/room`); location.href = r.url; }) : null,
          !x.room && x.url ? h("a.btn.small.ghost", { href: x.url, target: "_blank", rel: "noopener" }, "🔗 Havola") : null,
          x.recording ? button("▶ Yozuv", "small ghost", () => modal(`🎞 ${x.title}`, h("video", { src: x.recording.url, controls: true, autoplay: true, playsInline: true, style: { width: "100%", borderRadius: "16px", background: "#000" } }), { wide: true })) : null,
          x.room && x.state !== "planned" ? button("💬 Chat jurnali", "small ghost", () => chatLog(x)) : null)),
      h("button.mini-btn", { onclick: () => liveForm(x, reload), "aria-label": "Tahrirlash" }, "✏️"),
      h("button.mini-btn.danger", { "aria-label": "O'chirish", onclick: async () => { if (await confirmBox("Jonli dars o'chirilsinmi?", { ok: "O'chirish", danger: true })) { await post(`admin/live/${x.id}/delete`); reload(); } } }, "🗑"))))
      : emptyBox("📅", "Jonli darslar yo'q")));
}
async function chatLog(x) {
  const d = await api(`admin/live/${x.id}/chat`);
  modal(`💬 Chat: ${x.title}`, h("div.chat-log", d.items.length ? d.items.map((m) => h("div.small", { style: { padding: "6px 0", borderBottom: "1px solid var(--line)" } },
    h("b", m.name), h("span.tiny.muted", "  " + fmtTime(m.at)), h("div", { style: { whiteSpace: "pre-wrap" } }, m.text))) : emptyBox("💬", "Chatda xabar yo'q")), { wide: true });
}
function liveForm(x, after) {
  const f = {
    title: h("input.input", { value: x?.title || "" }),
    starts_at: h("input.input", { type: "datetime-local", value: x ? localInput(x.starts_at) : "" }),
    duration_min: h("input.input", { type: "number", value: x?.duration_min || 45 }),
    grade: select([["", "Hamma sinflar"], ...[2, 3, 4, 5, 6].map((g) => [g, `${g}-sinf`])], x?.grade ?? ""),
    subject: select([["", "—"], ...Object.entries(state.me.subjects).map(([k, v]) => [k, v.title])], x?.subject ?? ""),
    teacher: h("input.input", { value: x?.teacher || state.me.account.name }),
    url: h("input.input", { value: x?.url || "", placeholder: "https://meet.google.com/…" }),
    recording_url: h("input.input", { value: x?.recording_url || "", placeholder: "Dars yozuvi (YouTube va h.k.)" }),
    description: h("textarea.input", { value: x?.description || "" }),
    is_free: h("input", { type: "checkbox", checked: x ? x.is_free : true }),
  };
  const useRoom = !x || x.room;
  const roomR = h("input", { type: "radio", name: "lv-mode", checked: useRoom });
  const linkR = h("input", { type: "radio", name: "lv-mode", checked: !useRoom });
  const urlBox = h("div", { hidden: useRoom }, field("Zoom / Google Meet havolasi", f.url));
  const sync = () => { urlBox.hidden = roomR.checked; };
  roomR.onchange = sync; linkR.onchange = sync;
  const m = modal(x ? "Jonli darsni tahrirlash" : "Yangi jonli dars", h("div",
    field("Mavzu", f.title), h("div.grid.two", { style: { gap: "12px" } }, field("Boshlanishi (Toshkent vaqti)", f.starts_at), field("Davomiyligi (daqiqa)", f.duration_min),
      field("Sinf", f.grade), field("Fan", f.subject)),
    field("O'qituvchi", f.teacher),
    h("div.field", h("span", "Dars qayerda o'tadi"),
      h("label.check", roomR, h("span", h("b", "🎥 Farzandim video xonasi"), h("span.small.muted", " — tavsiya: kamera, doska, ekran, tezkor savollar, yozib olish"))),
      h("label.check", linkR, "🔗 Tashqi havola (Zoom, Google Meet, Telegram)")),
    urlBox, field("Yozuv havolasi (ixtiyoriy)", f.recording_url, "Video xonada yozib olingan dars avtomatik qo'shiladi"), field("Tavsif", f.description),
    h("label.check", f.is_free, "Bepul (obunasiz ham qo'shilish mumkin)"),
    h("div.modal-foot", button("Saqlash", "green", async () => {
      await post(x ? `admin/live/${x.id}` : "admin/live", { title: f.title.value, starts_at: f.starts_at.value, duration_min: Number(f.duration_min.value),
        grade: f.grade.value || null, subject: f.subject.value || null, teacher: f.teacher.value, room: roomR.checked, url: roomR.checked ? "" : f.url.value,
        recording_url: f.recording_url.value, description: f.description.value, is_free: f.is_free.checked });
      m.close(); toast("Saqlandi", "ok"); after();
    }))), { wide: true });
}

// ================================================================== xodimlar
export async function staffRoute(_, alive) {
  const d = await api("admin/staff");
  if (!alive()) return;
  const reload = () => staffRoute(_, alive);
  mount(ashell("/admin/staff",
    h("div.admin-head", h("h1", "🧑‍🏫 Xodimlar"), button("+ Xodim qo'shish", "", () => staffForm(reload))),
    h("p.muted", "O'qituvchi kurs, dars, mashq va jonli darslarni boshqaradi. Administrator — to'lovlar, sozlamalar va xodimlarni ham."),
    h("div.card", h("div.table-wrap", h("table.table", h("thead", h("tr", ["Ism", "Rol", "Telefon", "Oxirgi kirish", ""].map((t) => h("th", t)))),
      h("tbody", d.staff.map((u) => h("tr", h("td", h("b", u.name), u.active ? null : h("span.chip.red", "o'chirilgan")), h("td", u.role === "admin" ? "Administrator" : "O'qituvchi"),
        h("td", u.phone), h("td.small.muted", ago(u.last_seen_at)),
        h("td", h("div.row", button("Parol", "small ghost", async () => { const v = await promptBox(`${u.name}: yangi parol`, { label: "Kamida 6 belgi" }); if (v) { await post(`admin/staff/${u.id}`, { password: v }); toast("Parol o'zgardi", "ok"); } }),
          u.id !== state.me.account.id ? button(u.active ? "O'chirish" : "Yoqish", "small ghost", async () => { await post(`admin/staff/${u.id}`, { active: !u.active }); reload(); }) : null))))))))));
}
function staffForm(after) {
  const role = select([["teacher", "O'qituvchi"], ["admin", "Administrator"]], "teacher");
  const name = h("input.input"); const phone = h("input.input", { placeholder: "90 123 45 67" }); const pw = h("input.input", { placeholder: "kamida 6 belgi" });
  const m = modal("Yangi xodim", h("div", field("Rol", role), field("Ism", name), field("Telefon", phone), field("Parol", pw),
    h("div.modal-foot", button("Qo'shish", "green", async () => { await post("admin/staff", { role: role.value, name: name.value, phone: phone.value, password: pw.value }); m.close(); toast("Xodim qo'shildi", "ok"); after(); }))));
}

// ================================================================== sozlamalar
export async function settingsAdminRoute(_, alive) {
  const d = await api("admin/settings");
  if (!alive()) return;
  const s = d.settings; const L = d.labels;
  const inp = (k, type = "text") => h("input.input", { type, value: s[k] ?? "" });
  const f = {
    school_name: inp("school_name"), payment_card: inp("payment_card"), payment_holder: inp("payment_holder"),
    payment_note: h("textarea.input", { value: s.payment_note || "" }), support_phone: inp("support_phone"), support_telegram: inp("support_telegram"),
    trial_days: inp("trial_days", "number"), daily_goal: inp("daily_goal", "number"),
  };
  const plans = s.plans.map((p) => ({ ...p }));
  const plansEl = h("div");
  const paint = () => clear(plansEl, plans.map((p, i) => h("div.plan-edit",
    h("input.input", { value: p.title, placeholder: "Nomi", oninput: (e) => (p.title = e.target.value) }),
    h("input.input", { type: "number", min: 1, value: p.months, title: "Oy", oninput: (e) => (p.months = Number(e.target.value)) }),
    h("input.input", { type: "number", min: 0, step: 1000, value: p.price, title: "Narx (so'm)", oninput: (e) => (p.price = Number(e.target.value)) }),
    h("input.input", { value: p.note || "", placeholder: "Belgi (ixtiyoriy)", oninput: (e) => (p.note = e.target.value) }),
    h("button.mini-btn.danger", { onclick: () => { plans.splice(i, 1); paint(); } }, "✕"))));
  paint();
  mount(ashell("/admin/settings",
    h("div.admin-head", h("h1", "⚙️ Sozlamalar")),
    h("div.grid.two", { style: { alignItems: "start" } },
      h("div.card", h("h3", "Umumiy"), field(L.school_name, f.school_name), field(L.trial_days, f.trial_days, "Yangi farzand qo'shilganda bepul ochiladigan kunlar"),
        field(L.daily_goal, f.daily_goal), field(L.support_phone, f.support_phone), field(L.support_telegram, f.support_telegram, "Masalan: @farzandim_admin")),
      h("div.card", h("h3", "To'lov"), field(L.payment_card, f.payment_card, "Ota-onalar shu kartaga o'tkazadi"), field(L.payment_holder, f.payment_holder), field(L.payment_note, f.payment_note))),
    h("div.card", { style: { marginTop: "16px" } }, h("h3", "Tariflar"),
      h("div.plan-edit.head", h("span", "Nomi"), h("span", "Oylar"), h("span", "Narx (so'm)"), h("span", "Belgi"), h("span")), plansEl,
      h("button.link", { onclick: () => { plans.push({ key: "", title: "", months: 1, price: 0, note: "" }); paint(); } }, "+ Tarif")),
    h("div", { style: { marginTop: "16px" } }, button("Saqlash", "green big", async () => {
      await post("admin/settings", { settings: { plans, school_name: f.school_name.value, payment_card: f.payment_card.value, payment_holder: f.payment_holder.value,
        payment_note: f.payment_note.value, support_phone: f.support_phone.value, support_telegram: f.support_telegram.value,
        trial_days: Number(f.trial_days.value), daily_goal: Number(f.daily_goal.value) } });
      toast("Saqlandi", "ok"); state.me = await api("me"); settingsAdminRoute(_, alive);
    }))));
}

// ================================================================== mening akkauntim
export async function adminMeRoute() {
  const me = state.me.account;
  const old = h("input.input", { type: "password" }); const neu = h("input.input", { type: "password" });
  mount(ashell("",
    h("div.admin-head", h("h1", "👤 Akkaunt")),
    h("div.card", { style: { maxWidth: "480px" } }, h("div.hello", h("span.ava.md", AVATARS[me.avatar] || "🙂"), h("div", h("h3", { style: { margin: 0 } }, me.name), h("div.muted", me.phone))),
      h("h3", { style: { marginTop: "16px" } }, "Parolni o'zgartirish"), field("Hozirgi parol", old), field("Yangi parol", neu),
      button("Saqlash", "", async () => { await post("account/password", { old: old.value, new: neu.value }); toast("Parol o'zgardi. Qaytadan kiring", "ok"); go("/login"); }))));
}
