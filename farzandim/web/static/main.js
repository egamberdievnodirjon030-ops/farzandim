// Kirish nuqtasi: kirish/ro'yxatdan o'tish, rollarga qarab marshrutlar.
import { api, h, mount, go, route, render, state, toast, field, select, currentPath, ApiError, button } from "./core.js";
import * as S from "./student.js";
import * as P from "./parent.js";
import * as A from "./admin.js";
import { playRoute } from "./game.js";

const STAFF = ["admin", "teacher"];
const role = () => state.me?.account?.role;
const isStudentMode = () => role() === "student" || (role() === "parent" && state.me.child);

async function loadMe() {
  try { state.me = await api("me"); }
  catch (e) { if (e instanceof ApiError && e.status === 401) state.me = null; else throw e; }
  return state.me;
}

// Rol tekshiruvi bilan marshrut
function guard(kind, fn) {
  return async (params, alive) => {
    if (!state.me) await loadMe();
    if (!state.me) return go("/login", true);
    const r = role();
    if (kind === "student") {
      if (r === "parent" && !state.me.child) return go(state.me.children?.length ? "/who" : "/parent", true);
      if (STAFF.includes(r)) return go("/admin", true);
    }
    if (kind === "view" && r === "parent" && !state.me.child) return go("/who", true); // dars/xarita: bola yoki xodim
    if (kind === "parent" && r !== "parent") return go("/", true);
    if (kind === "staff" && !STAFF.includes(r)) return go("/", true);
    return fn(params, alive);
  };
}

route("/login", () => authView("login"));
route("/register", () => authView("register"));
route("/", guard("student", S.homeRoute));
route("/course/:id", guard("view", S.courseRoute));
route("/lesson/:id", guard("view", S.lessonRoute));
route("/play/:id", guard("student", playRoute));
route("/rating", guard("student", S.ratingRoute));
route("/me", guard("student", S.profileRoute));
route("/live", guard("student", S.liveRoute));
route("/who", guard("parent", P.whoRoute));
route("/parent", guard("parent", async (p, alive) => { if (state.me.child) { await api("parent/switch", { method: "POST", body: { child_id: null } }); state.me.child = null; } return P.parentRoute(p, alive); }));
route("/parent/child/:id", guard("parent", P.childRoute));
route("/parent/billing", guard("parent", async (p, alive) => { if (state.me.child) { await api("parent/switch", { method: "POST", body: { child_id: null } }); state.me.child = null; } return P.billingRoute(p, alive); }));
route("/parent/settings", guard("parent", P.settingsRoute));
route("/admin", guard("staff", A.overviewRoute));
route("/admin/courses", guard("staff", A.coursesRoute));
route("/admin/course/:id", guard("staff", A.courseEditRoute));
route("/admin/lesson/:id", guard("staff", A.lessonEditRoute));
route("/admin/students", guard("staff", A.studentsRoute));
route("/admin/student/:id", guard("staff", A.studentRoute));
route("/admin/payments", guard("staff", A.paymentsRoute));
route("/admin/live", guard("staff", A.liveAdminRoute));
route("/admin/staff", guard("staff", A.staffRoute));
route("/admin/settings", guard("staff", A.settingsAdminRoute));
route("/admin/me", guard("staff", A.adminMeRoute));

// ------------------------------------------------------------------ kirish / ro'yxatdan o'tish
let info = null;
async function authView(mode) {
  if (!state.me) await loadMe().catch(() => null);
  if (state.me) return go(afterLogin(), true);
  if (!info) info = await api("/auth/info").catch(() => ({}));
  const err = h("div.err");
  const tabs = h("div.tabs",
    h("button" + (mode === "login" ? ".on" : ""), { onclick: () => go("/login") }, "Kirish"),
    h("button" + (mode === "register" ? ".on" : ""), { onclick: () => go("/register") }, "Ro'yxatdan o'tish"));
  const phone = h("input.input", { type: "tel", inputMode: "tel", autocomplete: "username", placeholder: "90 123 45 67" });
  const pw = h("input.input", { type: "password", autocomplete: mode === "login" ? "current-password" : "new-password", placeholder: "Parol" });
  let form;
  async function submit(ev) {
    ev?.preventDefault(); err.textContent = "";
    const btn = form.querySelector("button[type=submit]"); btn.disabled = true;
    try {
      if (mode === "login") await api("/auth/login", { method: "POST", body: { phone: phone.value, password: pw.value } });
      else await api("/auth/register", { method: "POST", body: { name: name.value, phone: phone.value, password: pw.value, child_name: child.value, grade: Number(grade.value), target: target.value } });
      await loadMe();
      if (mode === "register") toast("Xush kelibsiz! 3 kunlik sinov muddati yoqildi 🎉", "ok");
      go(afterLogin());
    } catch (e) { err.textContent = e.message; btn.disabled = false; }
  }
  const name = h("input.input", { autocomplete: "name", placeholder: "Masalan: Nodira Karimova" });
  const child = h("input.input", { placeholder: "Masalan: Aziza" });
  const grade = select([2, 3, 4, 5, 6].map((g) => [g, `${g}-sinf`]), 4);
  const target = select([["prezident", "Prezident maktabi"], ["ixtisos", "Ixtisoslashtirilgan maktab"], ["ijod", "Ijod maktabi"], ["umumiy", "Bilimni mustahkamlash"]], "prezident");
  if (mode === "login") {
    form = h("form", { onsubmit: submit }, field("Telefon raqami", phone), field("Parol", pw), err,
      h("button.btn.big.block", { type: "submit" }, "Kirish"),
      h("p.small.muted.center", { style: { marginTop: "12px" } }, "Parolni unutdingizmi? Administratorga murojaat qiling", info?.support ? ": " + info.support : "."));
  } else {
    form = h("form", { onsubmit: submit },
      h("div.small.muted", { style: { marginBottom: "10px" } }, "Ota-ona akkaunti ochiladi. Farzandlarni keyin ham qo'shish mumkin."),
      field("Ota-onaning ismi", name), field("Telefon raqami", phone), field("Parol (kamida 6 belgi)", pw),
      h("div.grid.two", { style: { gap: "12px" } }, field("Farzandning ismi", child), field("Sinfi", grade)), field("Maqsad", target), err,
      h("button.btn.big.block.green", { type: "submit" }, "Boshlash — 3 kun bepul"));
  }
  const demo = info?.demo ? h("div.demo-box", h("b", "🧪 Demo akkauntlar"), h("div", "Platformani sinab ko'rish uchun:"),
    [["👨‍👩‍👧 Ota-ona", "900000002", "demo123"], ["🧑‍🏫 O'qituvchi", "900000003", "teacher123"], ["⚙️ Administrator", "900000001", "admin123"]]
      .map(([t, ph, p]) => button(t, "small ghost", async () => { if (mode !== "login") go("/login"); setTimeout(() => { const f = document.querySelector("form"); f.querySelector("input[type=tel]").value = ph; f.querySelector("input[type=password]").value = p; f.requestSubmit(); }, mode === "login" ? 0 : 60); }))) : null;
  mount(h("div.auth",
    h("section.auth-hero",
      h("span.floaty", { style: { top: "8%", right: "10%" } }, "⭐"), h("span.floaty", { style: { bottom: "10%", right: "18%", animationDelay: ".6s" } }, "🏆"),
      h("span.floaty", { style: { top: "40%", right: "4%", animationDelay: "1.2s" } }, "🧩"),
      h("div", { style: { fontSize: "60px" } }, "🦉"),
      h("h1", info?.school || "Farzandim"),
      h("p", "2–6-sinf o'quvchilarini Prezident maktablari va ixtisoslashtirilgan maktablarga tayyorlaymiz — video darslar va o'yin kabi qiziqarli mashqlar bilan."),
      h("div.feats",
        h("div.feat", h("b", "🎬"), "Qisqa va tushunarli video darslar"),
        h("div.feat", h("b", "🎮"), "Mashqlar o'yin kabi: yuraklar, XP, yulduzlar, nishonlar"),
        h("div.feat", h("b", "📝"), "Haqiqiy imtihon kabi sinov testlari"),
        h("div.feat", h("b", "📊"), "Ota-onaga batafsil hisobot: qaysi mavzu qiyin"))),
    h("section.auth-form", h("div.card", tabs, form, demo))));
  (mode === "login" ? phone : name).focus();
}
function afterLogin() {
  const r = role();
  if (STAFF.includes(r)) return "/admin";
  if (r === "parent") return state.me.child ? "/" : state.me.children?.length ? "/who" : "/parent";
  return "/";
}

// ------------------------------------------------------------------ ishga tushirish
window.addEventListener("hashchange", render);
(async () => {
  try { await loadMe(); } catch { /* tarmoq xatosi — kirish sahifasi ko'rsatiladi */ }
  if (!location.hash || location.hash === "#" || location.hash === "#/") {
    if (!state.me) return go("/login", true);
    const target = afterLogin();
    if (target !== "/" || currentPath() !== "/") return go(target, true);
  }
  render();
})();
export { isStudentMode };
