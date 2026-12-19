// Page renderers. Each takes the current context and returns { title, node }.
// All text from the API is inserted as text nodes (see dom.js).
import { h } from "./dom.js";
import { api, enc } from "./api.js";
import { daysLabel, flagLabel, gasArithmetic, mean2, percent, plural, roleLabel, sortRows } from "./format.js";
import { goalCard } from "./goal.js";
import { iconAlert, iconBack, iconCaret, iconLock } from "./icons.js";

// ----------------------------------------------------------------- shared pieces
const FLAG_RULES = [
  ["No session in 28 days", "More than 28 days between the coachee's latest session and the as-of date, or no session at all."],
  ["No rating change in the last 3 sessions", "A goal's last 3 valid ratings are all the same. One such goal flags the coachee."],
  ["Under 50% of commitments kept", "Commitments kept divided by commitments made, over all sessions to the as-of date, is below one half."],
  ["Wellbeing alert", "Any session with the escalation flag set. Shown to the assigned coach only."],
  ["Over maximum caseload", "More active coachees than the coach's maximum."],
];

// One plain sentence that says what GAS is, shown where a score first appears (copy only; no calculation).
const GAS_GLOSS = "GAS (Goal Attainment Scaling) tracks progress on each coaching goal from \u22122 (worse than today) to +2 (best plausible). 0 is the expected outcome.";

// Plain-language names for the server's handling codes. The codes stay as the values used for sorting and filtering.
const HANDLING_LABELS = {
  DEDUPED: "Duplicate removed", QUARANTINED: "Quarantined", EXCLUDED_ROW: "Row excluded",
  EXCLUDED_FIELD: "Value excluded", CORRECTED: "Corrected", FLAGGED: "Flagged",
};
const handlingLabel = (code) => HANDLING_LABELS[code] || code;

function errorPage(status) {
  const text = {
    0: ["Can't reach the server", "The page could not contact the server. Check that it is running, then reload."],
    401: ["Choose who you are", "Pick a role and who you are in the panel on the left."],
    403: ["Not available for this role", "The server did not allow this role and person to open that. Nothing was sent."],
    404: ["Not found", "That page does not exist."],
  }[status] || ["Something went wrong", "The server could not complete the request. Try again."];
  return {
    title: text[0],
    node: h("section", { class: "page", "data-view": "error", "data-status": status },
      h("h1", null, text[0]), h("p", null, text[1])),
  };
}

function backLink(href, label) {
  return h("a", { class: "back", href }, iconBack(), label);
}

function pageHead(title, ...lines) {
  return h("header", { class: "page-head" }, h("h1", { tabindex: "-1" }, title), ...lines);
}

// The same header with a back link above the title, as one block.
function pageHeadWithBack(back, title, ...lines) {
  return h("header", { class: "page-head" }, back, h("h1", { tabindex: "-1" }, title), ...lines);
}

function formulaBox(meta, extra) {
  return h("section", { class: "formula", "aria-labelledby": "formula-title" },
    h("h2", { id: "formula-title" }, "How these numbers are worked out"),
    h("p", null, meta.gas_formula),
    h("p", null, meta.trend_rule),
    extra);
}

function alertBanner(items) {
  if (!items.length) return null;
  return h("section", { class: "alert", role: "region", "aria-labelledby": "alert-title", "data-view": "alert" },
    h("h2", { id: "alert-title" }, iconAlert(), "Wellbeing alert"),
    h("ul", null, items.map((it) => h("li", null,
      it.link ? h("a", { href: it.link }, it.name) : it.name, " \u2014 ",
      h("span", { class: "alert-text" }, it.text)))),
    h("p", { class: "alert-note" }, "Only the assigned coach sees this."));
}

function flagBadge(flag, reasons) {
  const isAlert = flag.code === "ESCALATION";
  return h("li", { class: isAlert ? "flagitem is-alert" : "flagitem", "data-flag": flag.code },
    h("span", { class: isAlert ? "badge badge-alert" : "badge" }, isAlert ? iconAlert() : null, flagLabel(flag.code)),
    isAlert || !reasons ? null : h("span", { class: "reason" }, flag.reason));
}

// reasons: false drops the reason sentence where the same sentence is already shown once elsewhere on the page.
function flagList(flags, { reasons = true } = {}) {
  if (!flags || !flags.length) return h("span", { class: "muted" }, "No flags");
  return h("ul", { class: "flaglist" }, flags.map((f) => flagBadge(f, reasons)));
}

// A table with sortable columns. columns: [{ key, label, cell(row), sortValue?(row), numeric? }]
function dataTable({ caption, columns, rows, sortKey, sortDir = "asc", empty, rowClass, compact }) {
  const state = { key: sortKey, dir: sortDir };
  const table = h("table", { class: compact ? "data compact" : "data" });
  const head = h("tr");
  const body = h("tbody");
  table.append(h("caption", { class: "sr-only" }, caption), h("thead", null, head), body);

  function paint() {
    head.replaceChildren(...columns.map((col) => {
      const sorted = state.key === col.key;
      const th = h("th", { scope: "col", class: col.numeric ? "num" : null, "aria-sort": col.sortValue ? (sorted ? (state.dir === "asc" ? "ascending" : "descending") : "none") : null });
      if (!col.sortValue) { th.append(col.label); return th; }
      th.append(h("button", { type: "button", class: "sort", onclick: () => {
        state.dir = state.key === col.key && state.dir === "asc" ? "desc" : "asc";
        state.key = col.key;
        paint();
      } }, col.label, iconCaret(sorted ? state.dir : null)));
      return th;
    }));
    const col = columns.find((c) => c.key === state.key);
    const ordered = col && col.sortValue ? sortRows(rows, state.key, state.dir, col.sortValue) : rows;
    body.replaceChildren(...(ordered.length
      ? ordered.map((row) => h("tr", { "data-row": row.coachee_id || row.issue_id || row.subject_id || null, class: rowClass ? rowClass(row) : null },
        columns.map((c) => h("td", { class: [c.numeric ? "num" : "", c.nowrap ? "nowrap" : ""].join(" ").trim() || null }, c.cell(row)))))
      : [h("tr", null, h("td", { colspan: columns.length, class: "empty" }, empty || "Nothing to show."))]));
  }
  paint();
  return h("div", { class: "table-wrap", role: "region", tabindex: "0", "aria-label": caption }, table);
}

const nameCell = (row) => h("span", { class: "who" },
  h("a", { href: `#/coachee/${enc(row.coachee_id)}` }, row.display_name), h("span", { class: "id" }, row.coachee_id));

function lastSessionCell(row) {
  if (!row.last_session) return h("span", { class: "muted" }, "No session");
  return h("span", null, row.last_session, h("span", { class: "muted" }, ` (${daysLabel(row.days_since_last_session)})`));
}

// --------------------------------------------------------------------- pathway
async function pathwayPage(ctx, coacheeId, { home }) {
  const res = await api(`/api/coachees/${enc(coacheeId)}/pathway`);
  if (!res.ok) return errorPage(res.status);
  const v = res.body;
  const role = ctx.role;
  const [noteRes, briefRes] = role === "coach"
    ? await Promise.all([api(`/api/coachees/${enc(coacheeId)}/notes`), api(`/api/coachees/${enc(coacheeId)}/brief`)])
    : [null, null];
  const back = home ? null : backLink("#/", role === "coach" ? "Caseload" : "Overview");
  const briefOk = Boolean(briefRes && briefRes.ok); // the brief already states GAS, commitments and flags once

  const gasSection = h("section", { class: "gas", "aria-labelledby": "gas-title" },
    h("h2", { id: "gas-title" }, "GAS score"),
    v.gas.n_goals === 0
      ? h("p", null, "No goal has a valid rating yet, so there is no GAS score.")
      : [h("p", { class: "gas-line" },
        h("strong", { "data-field": "gas" }, mean2(v.gas.mean)),
        ` is the mean of the latest ratings across ${plural(v.gas.n_goals, "goal")}. `,
        v.gas.at_or_above_zero ? "That is at or above 0, the expected outcome." : "That is below 0, under the expected outcome."),
      h("p", { class: "arith", "data-field": "arith" }, gasArithmetic(v.goals))]);

  const parts = [
    pageHeadWithBack(back, v.display_name, h("p", { class: "muted" }, `${v.coachee_id} · as of ${v.as_of}`)),
    v.alert ? alertBanner([{ name: v.display_name, text: v.alert.text }]) : null,
    briefRes ? briefSection(briefRes, v) : null,
    role === "partner" && v.coach_in_coaches_file === false
      ? h("p", { class: "notice" }, `Coach ${v.coach_id} is not in the coaches file, so no coach can open this coachee. They are still counted in the GAS figures.`)
      : null,
    briefOk ? null : gasSection,
    v.commitments && !briefOk ? h("section", { class: "commitments", "aria-labelledby": "commit-title" },
      h("h2", { id: "commit-title" }, "Commitments"),
      v.commitments.made === 0
        ? h("p", null, "No commitments recorded.")
        : h("p", { "data-field": "commitments" }, `${v.commitments.kept} of ${v.commitments.made} kept (${percent(v.commitments.kept, v.commitments.made)}).`)) : null,
    v.flags && !briefOk ? h("section", { class: "flags", "aria-labelledby": "flags-title" },
      h("h2", { id: "flags-title" }, "Flags"), flagList(v.flags)) : null,
    h("section", { class: "goals", "aria-labelledby": "goals-title" },
      h("h2", { id: "goals-title" }, plural(v.goals.length, "goal")),
      v.goals.map(goalCard)),
    noteRes ? notesSection(noteRes) : null,
    formulaBox(ctx.meta),
  ];
  return { title: v.display_name, node: h("section", { class: "page", "data-view": "pathway", "data-coachee": v.coachee_id }, parts) };
}

// The pre-session brief: coach only, computed from the data with fixed rules, no AI.
function briefSection(res, v) {
  if (!res.ok) return null;
  const b = res.body;
  const atZero = v && v.gas && v.gas.n_goals > 0
    ? (v.gas.at_or_above_zero ? "At or above 0 (the expected outcome)." : "Below 0 (under the expected outcome).") : null;
  return h("section", { class: "brief", "aria-labelledby": "brief-title", "data-view": "brief" },
    h("h2", { id: "brief-title" }, "Pre-session brief"),
    h("p", { class: "muted" }, b.built_from),
    h("p", { class: "brief-summary", "data-field": "brief-summary" }, b.summary),
    atZero ? h("p", { class: "muted" }, atZero) : null,
    h("ul", { class: "brief-items" }, b.items.map((it) =>
      h("li", { "data-topic": it.topic },
        h("strong", { class: "brief-topic" }, `${it.topic}:`), " ",
        h("span", { class: "brief-text" }, it.text, h("span", { class: "reason" }, it.source))))));
}

function notesSection(res) {
  if (!res.ok) return null;
  const n = res.body;
  return h("section", { class: "notes", "aria-labelledby": "notes-title", "data-view": "notes" },
    h("h2", { id: "notes-title" }, iconLock(), "Private session notes"),
    h("p", { class: "muted" }, "Only you, as the assigned coach, can read these. They are never shown to the coachee, sponsor or partner, and never sent to the AI."),
    dataTable({
      caption: "Private session notes", rows: n.notes, sortKey: "session_date", sortDir: "desc", compact: true,
      rowClass: (r) => (r.escalation === "Y" ? "is-set" : null),
      columns: [
        { key: "session_date", label: "Date", nowrap: true, sortValue: (r) => r.session_date, cell: (r) => r.session_date },
        { key: "session_id", label: "Session", nowrap: true, cell: (r) => r.session_id },
        { key: "escalation", label: "Escalation flag", cell: (r) => (r.escalation === "Y" ? h("strong", null, "Set") : h("span", { class: "muted" }, "Not set")) },
        { key: "note", label: "Note", cell: (r) => r.note },
      ],
      empty: "No notes recorded.",
    }));
}

// ----------------------------------------------------------------------- roles
async function coacheeHome(ctx) {
  return pathwayPage(ctx, ctx.subject, { home: true });
}

function caseloadColumns({ reasons = true } = {}) {
  return [
    { key: "name", label: "Coachee", sortValue: (r) => r.display_name, cell: nameCell },
    { key: "gas", label: "GAS", numeric: true, sortValue: (r) => r.gas.mean, cell: (r) => mean2(r.gas.mean) },
    { key: "last", label: "Last session", sortValue: (r) => r.days_since_last_session, cell: lastSessionCell },
    { key: "flags", label: "Flags", sortValue: (r) => r.flags.length, cell: (r) => flagList(r.flags, { reasons }) },
  ];
}

async function coachHome(ctx) {
  const res = await api("/api/coach/caseload");
  if (!res.ok) return errorPage(res.status);
  const d = res.body;
  const coach = d.coach;
  const alerts = d.coachees.filter((r) => r.alert).map((r) => ({
    name: `${r.display_name} (${r.coachee_id})`, link: `#/coachee/${enc(r.coachee_id)}`, text: r.alert.text,
  }));
  const over = coach.over_caseload;
  const loadLine = `${plural(coach.active_coachees, "active coachee")} against a maximum of ${coach.max_active_coachees}.`;
  return {
    title: `Caseload: ${coach.coach_name}`,
    node: h("section", { class: "page", "data-view": "caseload" },
      pageHead(`Caseload: ${coach.coach_name}`,
        h("p", { class: "muted" }, `${coach.coach_id} · as of ${d.as_of}`),
        over ? null : h("p", null, loadLine)),
      alertBanner(alerts),
      h("section", { "aria-labelledby": "case-title" },
        h("h2", { id: "case-title" }, "Who needs attention"),
        h("p", { class: "gloss" }, GAS_GLOSS),
        dataTable({ caption: "Caseload", columns: caseloadColumns(), rows: d.coachees, sortKey: "flags", sortDir: "desc",
          empty: "No coachees are assigned to you." })),
      over ? h("p", { class: "notice", "data-view": "over-caseload" }, `Over maximum caseload: ${loadLine}`) : null,
      h("section", { class: "rules", "aria-labelledby": "rules-title" },
        h("h2", { id: "rules-title" }, "What the flags mean"),
        h("dl", null, FLAG_RULES.map(([term, text]) => h("div", null, h("dt", null, term), h("dd", null, text))))),
      formulaBox(ctx.meta)),
  };
}

async function coachCoachee(ctx, id) {
  return pathwayPage(ctx, id, { home: false });
}

async function sponsorHome(ctx) {
  const res = await api("/api/sponsor/overview");
  if (!res.ok) return errorPage(res.status);
  const d = res.body;
  const s = d.share_at_or_above_zero;
  return {
    title: `Overview: ${d.scope_bank}`,
    node: h("section", { class: "page", "data-view": "sponsor" },
      pageHead(`${d.scope_bank}: ${d.scope_sponsor_role}`, h("p", { class: "muted" }, `As of ${d.as_of}`)),
      h("p", { class: "statement", "data-field": "share" },
        `${s.numerator} of ${plural(s.denominator, "coachee")} (${s.pct === null ? "n/a" : s.pct.toFixed(0) + "%"}) have a GAS of 0 or more.`),
      h("section", { "aria-labelledby": "sp-title" },
        h("h2", { id: "sp-title" }, "Agreed goals and progress"),
        h("p", { class: "gloss" }, GAS_GLOSS),
        dataTable({ caption: "Coachees in your scope", rows: d.coachees, sortKey: "name", columns: [
          { key: "name", label: "Coachee", sortValue: (r) => r.display_name, cell: nameCell },
          { key: "gas", label: "GAS", numeric: true, sortValue: (r) => r.gas.mean, cell: (r) => mean2(r.gas.mean) },
          { key: "goals", label: "Goals rated", numeric: true, sortValue: (r) => r.gas.n_goals, cell: (r) => r.gas.n_goals },
        ], empty: "No coachees are in your scope." })),
      formulaBox(ctx.meta)),
  };
}

async function sponsorCoachee(ctx, id) {
  return pathwayPage(ctx, id, { home: false });
}

async function partnerHome(ctx) {
  const [ov, cl] = await Promise.all([api("/api/partner/overview"), api("/api/coach/caseload")]);
  if (!ov.ok) return errorPage(ov.status);
  if (!cl.ok) return errorPage(cl.status);
  const o = ov.body;
  const s = o.share_at_or_above_zero;
  const flagRows = o.flags.filter((f) => f.level === "coachee");
  const named = new Map();
  cl.body.coaches.forEach((c) => c.coachees.forEach((r) => named.set(r.coachee_id, r.display_name)));
  const allEqual = s.pct === 100;
  return {
    title: "Overview",
    node: h("section", { class: "page", "data-view": "partner" },
      pageHead("All coachees", h("p", { class: "muted" }, `As of ${o.as_of}`), h("p", { class: "gloss" }, GAS_GLOSS)),
      h("section", { "aria-labelledby": "sum-title" },
        h("h2", { id: "sum-title" }, "Outcomes"),
        h("p", { class: "statement", "data-field": "share" },
          `${s.numerator} of ${plural(s.denominator, "coachee")} (${s.pct === null ? "n/a" : s.pct.toFixed(0) + "%"}) have a GAS of 0 or more. `,
          `The mean of the coachee GAS scores is ${mean2(o.mean_of_coachee_gas)} (n = ${o.coachees_with_gas}).`),
        allEqual ? h("p", { class: "muted" }, "Every coachee is at or above 0, so this figure cannot separate stronger from weaker coaching. Read it with the flags below.") : null),
      h("section", { class: "lead", "aria-labelledby": "att-title" },
        h("h2", { id: "att-title" }, "Needs attention"),
        dataTable({ caption: "Flags across all coachees", rows: flagRows, sortKey: "code", columns: [
          { key: "code", label: "Flag", sortValue: (r) => flagLabel(r.code), cell: (r) => h("span", { class: "badge" }, flagLabel(r.code)) },
          { key: "subject", label: "Coachee", sortValue: (r) => r.subject_id, cell: (r) => h("span", { class: "who" },
            h("a", { href: `#/coachee/${enc(r.subject_id)}` }, named.get(r.subject_id) || r.subject_id), h("span", { class: "id" }, r.subject_id)) },
          { key: "reason", label: "Why", cell: (r) => r.reason },
        ], empty: "No flags." })),
      h("section", { class: "minor", "aria-labelledby": "coaches-title" },
        h("h2", { id: "coaches-title" }, "Coaches"),
        dataTable({ caption: "Coach caseloads", rows: o.coaches, sortKey: "coach", columns: [
          { key: "coach", label: "Coach", sortValue: (r) => r.coach_name, cell: (r) => `${r.coach_name} (${r.coach_id})` },
          { key: "active", label: "Active coachees", numeric: true, sortValue: (r) => r.active_coachees, cell: (r) => r.active_coachees },
          { key: "max", label: "Maximum", numeric: true, sortValue: (r) => r.max_active_coachees, cell: (r) => r.max_active_coachees },
          { key: "over", label: "Status", cell: (r) => (r.over_caseload ? h("span", { class: "badge" }, "Over maximum caseload") : "Within maximum") },
        ] })),
      o.coachees_with_unknown_coach.length ? h("section", { class: "minor", "aria-labelledby": "unk-title" },
        h("h2", { id: "unk-title" }, "Coachees whose coach is not in the coaches file"),
        h("ul", { class: "plain" }, o.coachees_with_unknown_coach.map((u) => h("li", null,
          h("a", { href: `#/coachee/${enc(u.coachee_id)}` }, u.coachee_id), ` is assigned to ${u.coach_id}. They are included in the GAS figures; no coach can open them.`)))) : null,
      h("section", { class: "minor", "aria-labelledby": "every-title" },
        h("h2", { id: "every-title" }, "Every coachee, by coach"),
        cl.body.coaches.map((c) => h("section", { class: "by-coach", "aria-labelledby": `cl-${c.coach.coach_id}`, "data-coach": c.coach.coach_id },
          h("h3", { id: `cl-${c.coach.coach_id}`, class: "coach-title" }, `${c.coach.coach_name}'s coachees`),
          dataTable({ caption: `Coachees of ${c.coach.coach_name}`, columns: caseloadColumns({ reasons: false }), rows: c.coachees, sortKey: "flags", sortDir: "desc",
            empty: "No coachees." })))),
      formulaBox(ctx.meta)),
  };
}

async function partnerCoachee(ctx, id) {
  return pathwayPage(ctx, id, { home: false });
}

// ----------------------------------------------------------------- data checks
async function dataChecksPage(ctx) {
  const res = await api("/api/data-checks");
  if (!res.ok) return errorPage(res.status);
  const d = res.body;
  const handlings = [...new Set(d.issues.map((i) => i.handling))].sort();
  const holder = h("div", { "data-slot": "issues" });
  const select = h("select", { id: "handling-filter", onchange: () => paint() },
    h("option", { value: "" }, "All"), handlings.map((x) => h("option", { value: x }, handlingLabel(x))));
  function paint() {
    const rows = d.issues.filter((i) => !select.value || i.handling === select.value);
    holder.replaceChildren(dataTable({
      caption: "Data problems found", rows, sortKey: "id", columns: [
        { key: "id", label: "ID", sortValue: (r) => Number(r.issue_id.replace(/\D/g, "")), cell: (r) => r.issue_id },
        { key: "what", label: "What was found", cell: (r) => h("span", null, r.message, h("span", { class: "reason" }, `${r.code}`)) },
        { key: "where", label: "Where", sortValue: (r) => r.file, cell: (r) => `${r.file}${r.line ? ` line ${r.line}` : ""} · ${r.row_key}` },
        { key: "handling", label: "Handling", sortValue: (r) => r.handling, cell: (r) => h("span", { class: "badge badge-plain" }, handlingLabel(r.handling)) },
        { key: "effect", label: "Effect on results", cell: (r) => r.effect },
      ], empty: "No problems of that kind.",
    }));
  }
  paint();
  return {
    title: "Data Checks",
    node: h("section", { class: "page", "data-view": "data-checks" },
      pageHead("Data Checks", h("p", { class: "muted" }, `Rows the tool left out, corrected or flagged, and what that does to the figures. As of ${d.as_of}.`)),
      h("section", { "aria-labelledby": "dc-issues" },
        h("h2", { id: "dc-issues" }, `${plural(d.issues.length, "problem")} found`),
        h("ul", { class: "counts" }, Object.entries(d.counts_by_handling).sort().map(([k, n]) => h("li", null, h("strong", null, n), ` ${handlingLabel(k).toLowerCase()}`))),
        h("dl", { class: "legend", "aria-label": "What each handling means" }, HANDLING_MEANING.map(([t, x]) =>
          h("div", null, h("dt", null, handlingLabel(t)), h("dd", null, x)))),
        h("div", { class: "filter" }, h("label", { for: "handling-filter" }, "Show handling"), select),
        holder),
      h("section", { class: "minor", "aria-labelledby": "dc-files" },
        h("h2", { id: "dc-files" }, "Rows read and used"),
        dataTable({ caption: "Rows per file", rows: d.files, columns: [
          { key: "file", label: "File", cell: (r) => r.file },
          { key: "raw", label: "Rows in file", numeric: true, cell: (r) => r.raw_rows },
          { key: "kept", label: "Rows used", numeric: true, cell: (r) => r.kept_rows },
          { key: "deduped", label: "Duplicates removed", numeric: true, cell: (r) => r.deduped },
          { key: "quar", label: "Quarantined", numeric: true, cell: (r) => r.quarantined },
          { key: "excl", label: "Rows excluded", numeric: true, cell: (r) => r.excluded_rows },
        ] }))),
  };
}

const HANDLING_MEANING = [
  ["DEDUPED", "An identical copy was dropped and logged."],
  ["QUARANTINED", "The row was left out of every figure."],
  ["EXCLUDED_ROW", "The whole row was left out of ratings and flags."],
  ["EXCLUDED_FIELD", "One value was not used; the rest of the row still counts."],
  ["CORRECTED", "The value was fixed in the tool (the file is never edited)."],
  ["FLAGGED", "Used as it is, with a warning."],
];

// ------------------------------------------------------------------------ router
export function navFor(role) {
  const home = { coachee: "My pathway", coach: "Caseload", sponsor: "Overview", partner: "Overview" }[role];
  const items = [{ href: "#/", label: home }];
  if (role === "coach" || role === "partner") items.push({ href: "#/data-checks", label: "Data Checks" });
  return items;
}

export async function renderRoute(ctx, hash) {
  const path = (hash || "#/").replace(/^#/, "") || "/";
  const coachee = path.match(/^\/coachee\/([^/]+)$/);
  if (path === "/data-checks") return dataChecksPage(ctx);
  if (coachee) {
    const id = decodeURIComponent(coachee[1]);
    if (ctx.role === "coach") return coachCoachee(ctx, id);
    if (ctx.role === "sponsor") return sponsorCoachee(ctx, id);
    if (ctx.role === "partner") return partnerCoachee(ctx, id);
    return pathwayPage(ctx, id, { home: false }); // coachee: the server decides (403 unless it is their own)
  }
  if (path !== "/") return errorPage(404);
  return { coachee: coacheeHome, coach: coachHome, sponsor: sponsorHome, partner: partnerHome }[ctx.role](ctx);
}

export { roleLabel };
