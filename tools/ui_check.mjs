// Drives real headless Chrome over the DevTools protocol (Node 22+, no packages).
// Usage: node tools/ui_check.mjs <base-url> [out-dir]
// Asserts what the page shows for each role, captures screenshots, and fails on console errors,
// CSP violations, or any request that leaves the page's own origin.
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = (process.argv[2] || "http://127.0.0.1:8000").replace(/\/$/, "");
const out = process.argv[3] || ".impeccable/review";
mkdirSync(out, { recursive: true });
const chromeBin = process.env.CHROME || "google-chrome";
const port = 9300 + Math.floor(Math.random() * 500);
const profile = mkdtempSync(join(tmpdir(), "cpt-chrome-"));

const chrome = spawn(chromeBin, [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`, "--window-size=1440,900", "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const problems = [];
function check(name, ok, detail = "") {
  results.push({ name, ok });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok || !detail ? "" : `  -> ${detail}`}`);
}

async function connect() {
  for (let i = 0; i < 100; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch (_) { /* not up yet */ }
    await sleep(100);
  }
  throw new Error("Chrome did not start");
}

const ws = new WebSocket(await connect());
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let nextId = 1;
const pending = new Map();
const listeners = [];
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  else listeners.forEach((fn) => fn(msg));
};
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = nextId++;
  pending.set(id, (m) => (m.error ? reject(new Error(`${method}: ${m.error.message}`)) : resolve(m.result)));
  ws.send(JSON.stringify({ id, method, params }));
});

const requests = [];
listeners.push((m) => {
  if (m.method === "Network.requestWillBeSent") requests.push(m.params.request.url);
  if (m.method === "Runtime.exceptionThrown") problems.push(`exception: ${m.params.exceptionDetails.text} ${m.params.exceptionDetails.exception?.description || ""}`);
  if (m.method === "Runtime.consoleAPICalled" && ["error", "assert"].includes(m.params.type)) problems.push(`console.${m.params.type}: ${m.params.args.map((a) => a.value ?? a.description).join(" ")}`);
  if (m.method === "Log.entryAdded" && m.params.entry.level === "error") problems.push(`log: ${m.params.entry.text} ${m.params.entry.url || ""}`);
});
for (const d of ["Page", "Runtime", "Network", "Log"]) await send(`${d}.enable`);
await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] }); // settle motion for captures

const evaluate = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};
const waitFor = async (expression, ms = 8000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await evaluate(expression).catch(() => false)) return true; await sleep(60); }
  return false;
};
const settled = `(() => { const m = document.getElementById('main'); return !!m && !m.hasAttribute('aria-busy') && !!m.querySelector('[data-view]'); })()`;
const text = () => evaluate("document.getElementById('main').innerText");
const count = (sel) => evaluate(`document.querySelectorAll(${JSON.stringify(sel)}).length`);
const exists = async (sel) => (await count(sel)) > 0;
// the text of every cell in a "Flags" column, across all tables on the page
const flagCells = () => evaluate(`(() => { const out = []; for (const t of document.querySelectorAll('table.data')) {
  const heads = [...t.querySelectorAll('thead th')].map((th) => th.innerText.trim());
  const i = heads.indexOf('Flags'); if (i < 0) continue;
  for (const tr of t.querySelectorAll('tbody tr[data-row]')) out.push(tr.children[i].innerText.trim().split('\\n')[0]); }
  return out; })()`);

async function load() {
  await send("Page.navigate", { url: base + "/" });
  await waitFor("document.readyState === 'complete'");
  await waitFor(settled);
}
async function view(role, subject) {
  await evaluate(`(() => { sessionStorage.clear(); const r = document.getElementById('role'); r.value = ${JSON.stringify(role)}; r.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  await waitFor(`document.getElementById('subject').options.length > 0 && document.getElementById('role').value === ${JSON.stringify(role)}`);
  if (subject) {
    await evaluate(`(() => { const s = document.getElementById('subject'); s.value = ${JSON.stringify(subject)}; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  }
  await sleep(150);
  await waitFor(settled);
}
async function goto(hash) {
  await evaluate(`location.hash = ${JSON.stringify(hash)}`);
  await sleep(150);
  await waitFor(settled);
}
async function click(sel) { await evaluate(`document.querySelector(${JSON.stringify(sel)}).click()`); await sleep(150); await waitFor(settled); }
async function shot(name, width, height) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 600 });
  await sleep(250);
  const m = await send("Page.getLayoutMetrics");
  const h = Math.ceil(m.cssContentSize.height);
  const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width, height: Math.min(h, 6000), scale: 1 } });
  writeFileSync(join(out, name), Buffer.from(r.data, "base64"));
}
async function overflowX() {
  return evaluate(`document.documentElement.scrollWidth - window.innerWidth`);
}

try {
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await load();

  // ---- shell and the role switch (fed by /api/subjects)
  check("page title is set", (await evaluate("document.title")).includes("Coaching Pathway Tracker"));
  check("default view is the partner overview", await exists('[data-view="partner"]'));
  check("role switch offers 4 roles", (await count("#role option")) === 4);
  check("as-of date shown", (await evaluate("document.getElementById('asof').textContent")) === "2026-12-10");
  check("AI status shown as Off", (await evaluate("document.getElementById('ai').textContent")) === "Off");
  check("states that the role switch is not a login", (await evaluate("document.getElementById('identity').innerText")).includes("not a login"));
  await view("coachee");
  check("coachee list comes from /api/subjects (21)", (await count("#subject option")) === 21);
  await view("coach");
  check("coach list comes from /api/subjects (4)", (await count("#subject option")) === 4);
  await view("sponsor");
  check("sponsor list comes from /api/subjects (12)", (await count("#subject option")) === 12);

  // ---- partner
  await view("partner");
  let t = await text();
  check("partner: share and n shown", t.includes("21 of 21 coachees (100%) have a GAS of 0 or more") && t.includes("n = 21"), t.slice(0, 300));
  check("partner: formula shown on screen", t.includes("How these numbers are worked out") && t.includes("sum of the latest rating"));
  check("partner: says what 100% cannot show", t.includes("cannot separate stronger from weaker coaching"));
  check("partner: no wellbeing alert or escalation anywhere", !/wellbeing|escalation flag|refer under/i.test(t) && !(await exists('[data-view="alert"]')));
  check("partner: CE21 listed as unknown coach", t.includes("CE21 is assigned to C05"));
  check("partner: over caseload coach C04 shown", t.includes("Over maximum caseload"));
  const partnerCells = await flagCells();
  check("partner tables: \"No flags\" for unflagged rows and never \"None\"", partnerCells.length >= 20 && !partnerCells.includes("None") && partnerCells.includes("No flags"), JSON.stringify(partnerCells.slice(0, 8)));
  check("partner: has Data Checks nav", (await evaluate("[...document.querySelectorAll('#nav a')].map(a=>a.textContent).join('|')")) === "Overview|Data Checks");
  await shot("partner-desktop.png", 1440, 900);
  await click('a[href="#/coachee/CE21"]');
  t = await text();
  check("partner opens CE21 and sees the missing-coach notice", t.includes("Coach C05 is not in the coaches file") && t.includes("Coachee 21"));
  check("partner pathway has no brief", !(await exists('[data-view="brief"]')));
  check("partner pathway has goal bands and a formula", (await count(".goal")) >= 2 && (await count(".level.b2")) >= 2 && t.includes("How these numbers are worked out"));

  // ---- coach C04: alert, over caseload, notes
  await view("coach", "C04");
  t = await text();
  check("C04: alert banner with the exact text", (await evaluate("document.querySelector('[data-view=\"alert\"]')?.innerText || ''")).includes("Refer under the wellbeing protocol"));
  check("C04: alert names Coachee 17", (await evaluate("document.querySelector('[data-view=\"alert\"]').innerText")).includes("Coachee 17"));
  check("alert banner separates the name from the alert text", (await evaluate("document.querySelector('[data-view=\"alert\"] li').innerText")).includes("Coachee 17 (CE17) \u2014 Refer under the wellbeing protocol"));
  check("C04: over-caseload notice 6 against 4", (await evaluate("document.querySelector('[data-view=\"over-caseload\"]')?.innerText || ''")).includes("6 active coachees against a maximum of 4"));
  check("C04: caseload has 6 rows", (await count("table.data tbody tr[data-row]")) === 6);
  check("caseload opens with the flagged coachee first (sorted by flags, highest first)", (await evaluate("document.querySelector('table.data tbody tr[data-row]').dataset.row")) === "CE17");
  const c04cells = await flagCells();
  check("coach caseload: a row with no flags says \"No flags\"", c04cells.filter((x) => x === "No flags").length === 5, JSON.stringify(c04cells));
  check("coach caseload: the string \"None\" is never a flag cell value", !c04cells.includes("None") && c04cells.length === 6, JSON.stringify(c04cells));
  const sortBefore = await evaluate("document.querySelector('th[aria-sort=\"ascending\"]')?.innerText.trim()");
  await click("table.data thead button.sort:nth-of-type(1)");
  await evaluate(`(() => { const th=[...document.querySelectorAll('table.data thead th')].find(x=>x.innerText.trim()==='GAS'); th.querySelector('button').click(); })()`);
  await sleep(120);
  check("sorting by GAS sets aria-sort", (await evaluate("[...document.querySelectorAll('table.data thead th')].find(x=>x.innerText.trim()==='GAS').getAttribute('aria-sort')")) === "ascending", String(sortBefore));
  await shot("desktop.png", 1440, 900);
  await shot("coach-mobile.png", 390, 844);
  check("mobile: no horizontal overflow on the coach caseload", (await overflowX()) <= 0, String(await overflowX()));
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await click('a[href="#/coachee/CE17"]');
  t = await text();
  check("C04 opens CE17: alert, notes and the note text", (await exists('[data-view="alert"]')) && (await exists('[data-view="notes"]')) && t.includes("wellbeing concern raised"));
  check("C04 CE17: private notes labelled coach-only", t.includes("Only you, as the assigned coach, can read these"));
  const brief = await evaluate("document.querySelector('[data-view=\"brief\"]')?.innerText || ''");
  check("coach: pre-session brief is shown and says it is computed with no AI", brief.includes("Pre-session brief") && brief.includes("Computed from the data with fixed rules. No AI is used."), brief.slice(0, 120));
  check("coach: brief carries the alert text and the GAS arithmetic", brief.includes("Refer under the wellbeing protocol") && brief.includes("(1 + 2) \u00f7 2 = 1.50"), brief.slice(0, 300));
  check("coach: brief never carries note text", !/wellbeing concern|placeholder|private coach note/i.test(brief), brief);
  check("coach: brief says where each number came from", (await count('[data-view="brief"] li .reason')) >= 6);
  check("note dates never wrap mid-date", (await evaluate("getComputedStyle(document.querySelector('[data-view=\"notes\"] tbody td')).whiteSpace")) === "nowrap");
  check("goal cards show baseline, latest and trend", (await count('[data-field="trend"]')) >= 2 && (await count('.fix-latest')) >= 2);
  await shot("coach-detail-desktop.png", 1440, 900);
  await shot("mobile.png", 390, 844);
  check("mobile: no horizontal overflow on a pathway", (await overflowX()) <= 0, String(await overflowX()));
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

  await view("coach", "C01");
  check("C01: alert for CE02 only", (await evaluate("document.querySelector('[data-view=\"alert\"]').innerText")).includes("Coachee 02") && !(await evaluate("document.querySelector('[data-view=\"alert\"]').innerText")).includes("Coachee 17"));
  await view("coach", "C02");
  check("C02: no alert banner", !(await exists('[data-view="alert"]')));
  await goto("#/coachee/CE17");
  check("C02 cannot open CE17 (server says no)", (await evaluate("document.querySelector('[data-view=\"error\"]')?.dataset.status")) === "403");

  // ---- sponsor
  await view("sponsor", "Bank Alpha|Head of function");
  t = await text();
  check("sponsor: scope heading and CE21 row", t.includes("Bank Alpha: Head of function") && t.includes("Coachee 21"));
  await click('a[href="#/coachee/CE21"]');
  t = await text();
  check("sponsor pathway: no notes, flags, commitments or alert", !(await exists('[data-view="notes"]')) && !(await exists('[data-view="alert"]'))
    && !/commitments|flags|private|wellbeing/i.test(t.replace(/How these numbers[\s\S]*$/, "")), t.slice(0, 200));
  check("sponsor pathway has no brief", !(await exists('[data-view="brief"]')));
  await shot("sponsor-desktop.png", 1440, 900);

  // ---- coachee
  await view("coachee", "CE08");
  t = await text();
  check("coachee: own pathway with commitments and GAS 0.00", t.includes("Coachee 08") && t.includes("0.00") && t.includes("30 of 35 kept"));
  check("coachee: no flags, notes or alert", !(await exists('[data-view="notes"]')) && !(await exists('[data-view="alert"]')) && !/Flags|wellbeing/.test(t));
  check("coachee page has no brief", !(await exists('[data-view="brief"]')));
  await shot("coachee-desktop.png", 1440, 900);
  await goto("#/coachee/CE02");
  check("coachee cannot open another coachee", (await evaluate("document.querySelector('[data-view=\"error\"]')?.dataset.status")) === "403");

  // ---- data checks
  await view("partner", "partner");
  await click('#nav a[href="#/data-checks"]');
  t = await text();
  check("partner Data Checks: 12 problems, effects shown", t.includes("12 problems found") && t.includes("Effect on results") && (await count('[data-slot="issues"] tbody tr[data-row]')) === 12);
  check("partner Data Checks: no escalation records", !/\bA12\b|\bA13\b|S0014|S0190|escalat.*normalised/i.test(t));
  await evaluate(`(() => { const s=document.getElementById('handling-filter'); s.value='EXCLUDED_ROW'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await sleep(150);
  check("Data Checks filter narrows to excluded rows", (await count('[data-slot="issues"] tbody tr[data-row]')) === 2);
  await shot("data-checks-desktop.png", 1440, 900);
  await view("coach", "C04");
  await click('#nav a[href="#/data-checks"]');
  t = await text();
  check("C04 Data Checks includes the escalation note record A13 (own coachee)", /\bA13\b/.test(t) && !/\bA2\b/.test(t));
  check("coachee/sponsor have no Data Checks link", await (async () => { await view("sponsor", "Bank Alpha|Head of function"); return !(await evaluate("[...document.querySelectorAll('#nav a')].some(a=>a.textContent==='Data Checks')")); })());

  // ---- the one authored motion: the course is drawn in, and ends fully visible (reduced motion is off here)
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });
  await view("coach", "C04");
  await goto("#/coachee/CE17");
  const animated = await evaluate("document.querySelector('.course .track').getAnimations().length");
  await sleep(1300);
  const offset = await evaluate("getComputedStyle(document.querySelector('.course .track')).strokeDashoffset");
  check("motion: the course track animates once and ends fully drawn", animated >= 1 && ["0px", "0"].includes(offset), `animations=${animated} offset=${offset}`);
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  await goto("#/coachee/CE17");
  check("reduced motion: no animation on the track", (await evaluate("document.querySelector('.course .track').getAnimations().length")) === 0);

  // ---- keyboard, security, resources
  await load();
  await evaluate("document.activeElement && document.activeElement.blur()");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  check("first Tab stop is the skip link", (await evaluate("document.activeElement.className")) === "skip");
  check("html has lang and dir", (await evaluate("document.documentElement.lang + '|' + document.documentElement.dir")) === "en|ltr");
  const external = requests.filter((u) => !u.startsWith(base) && !u.startsWith("data:"));
  check("no request left the page's own origin", external.length === 0, external.join(", "));
  // The browser logs a failed fetch as a console error. Two navigations above are deliberate "not allowed" checks.
  const expected403 = /status of 403 \(Forbidden\).*\/api\/coachees\/(CE17|CE02)\/pathway$/;
  const unexpected = problems.filter((p) => !expected403.test(p));
  check("no console errors, exceptions or CSP violations (except the two deliberate 403s)", unexpected.length === 0, unexpected.join(" | "));
  check("no inline style or script attributes in the DOM", (await evaluate("document.querySelectorAll('[style], script:not([src]), [onclick]').length")) === 0);
} catch (e) {
  check("ui check ran to the end", false, e.stack || String(e));
} finally {
  ws.close();
  chrome.kill("SIGKILL");
  try { rmSync(profile, { recursive: true, force: true }); } catch (_) { /* ignore */ }
}
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length} of ${results.length} browser checks passed`);
process.exit(failed.length ? 1 : 0);
