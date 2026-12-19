// Shell: the role switch (fed by /api/subjects), navigation, and routing by URL hash.
import { h } from "./dom.js";
import { api, setIdentity } from "./api.js";
import { navFor, renderRoute, roleLabel } from "./pages.js";

const KEY = "cpt.identity";
const state = { meta: null, subjects: null, role: "partner", subject: "partner", ticket: 0 };

const $ = (id) => document.getElementById(id);

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify({ role: state.role, subject: state.subject })); } catch (_) { /* private mode */ }
}

function restore() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (saved && state.subjects[saved.role] && state.subjects[saved.role].some((s) => s.id === saved.subject)) {
      state.role = saved.role;
      state.subject = saved.subject;
    }
  } catch (_) { /* ignore */ }
}

function subjectLabel(role, s) {
  return role === "coachee" || role === "coach" ? `${s.id} · ${s.name}` : s.name;
}

function paintSubjects() {
  const select = $("subject");
  const list = state.subjects[state.role] || [];
  select.replaceChildren(...list.map((s) => h("option", { value: s.id }, subjectLabel(state.role, s))));
  if (!list.some((s) => s.id === state.subject)) state.subject = list.length ? list[0].id : "";
  select.value = state.subject;
  select.title = select.selectedOptions.length ? select.selectedOptions[0].textContent : "";
  select.disabled = list.length < 2;
  $("subject-hint").textContent = list.length < 2 ? "Only one choice for this role." : "";
  $("subject-label").textContent = { coachee: "Which coachee", coach: "Which coach", sponsor: "Which sponsor", partner: "Who" }[state.role];
}

function paintNav() {
  const nav = $("nav");
  const here = location.hash || "#/";
  nav.replaceChildren(...navFor(state.role).map((item) =>
    h("a", { href: item.href, "aria-current": here === item.href || (item.href === "#/" && here.startsWith("#/coachee/")) ? "page" : null }, item.label)));
}

async function render(focus) {
  const ticket = ++state.ticket;
  setIdentity(state.role, state.subject);
  paintNav();
  const main = $("main");
  main.setAttribute("aria-busy", "true");
  const ctx = { role: state.role, subject: state.subject, meta: state.meta };
  let result;
  try {
    result = await renderRoute(ctx, location.hash);
  } catch (_) {
    result = { title: "Something went wrong", node: h("section", { class: "page", "data-view": "error" }, h("h1", { tabindex: "-1" }, "Something went wrong"), h("p", null, "The page could not be drawn. Reload to try again.")) };
  }
  if (ticket !== state.ticket) return; // a newer navigation won
  main.replaceChildren(result.node);
  main.removeAttribute("aria-busy");
  document.title = `${result.title} · Coaching Pathway Tracker`;
  $("live").textContent = `${result.title}. Viewing as ${roleLabel(state.role)}.`;
  paintNav();
  if (focus) {
    const heading = main.querySelector("h1");
    if (heading) heading.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }
}

function go(hash) {
  if ((location.hash || "#/") === hash) render(true);
  else location.hash = hash; // hashchange renders
}

async function init() {
  const [meta, subjects] = await Promise.all([api("/api/meta"), api("/api/subjects")]);
  if (!meta.ok || !subjects.ok) {
    $("main").replaceChildren(h("section", { class: "page", "data-view": "error" },
      h("h1", null, "Can't reach the server"), h("p", null, "The page could not load its data. Check that the server is running, then reload.")));
    return;
  }
  state.meta = meta.body;
  state.subjects = subjects.body.subjects;
  $("asof").textContent = state.meta.as_of;
  // AI drafting is not built, so the page reports Off unless the server says a drafting feature exists.
  $("ai").textContent = state.meta.ai_enabled && state.meta.ai_drafting_built ? "On" : "Off";
  restore();
  $("role").value = state.role;
  paintSubjects();

  $("role").addEventListener("change", (e) => {
    state.role = e.target.value;
    state.subject = "";
    paintSubjects();
    save();
    go("#/");
  });
  $("subject").addEventListener("change", (e) => {
    state.subject = e.target.value;
    e.target.title = e.target.selectedOptions[0].textContent;
    save();
    go("#/");
  });
  $("identity").addEventListener("submit", (e) => e.preventDefault());
  window.addEventListener("hashchange", () => render(true));
  await render(false);
}

init();
