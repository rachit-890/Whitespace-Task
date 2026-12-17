// Pure helpers: no DOM, so they can be tested with `node --test`.

export const MINUS = "\u2212";

export const FLAG_LABELS = {
  NO_SESSION_28D: "No session in 28 days",
  NO_RATING_CHANGE_3: "No rating change in the last 3 sessions",
  LOW_COMMITMENTS: "Under 50% of commitments kept",
  ESCALATION: "Refer under the wellbeing protocol",
  OVER_CASELOAD: "Over maximum caseload",
};

export function flagLabel(code) {
  return FLAG_LABELS[code] || code;
}

// +1, 0, −1 with a real minus sign. null or undefined means "n/a".
export function signed(n) {
  if (n === null || n === undefined) return "n/a";
  if (n === 0) return "0";
  return n > 0 ? `+${n}` : `${MINUS}${Math.abs(n)}`;
}

export function mean2(value) {
  if (value === null || value === undefined) return "n/a";
  const text = Number(value).toFixed(2);
  return text.startsWith("-") ? MINUS + text.slice(1) : text;
}

// "(2 + 0 + 1) ÷ 3 = 1.00": the arithmetic behind a coachee's GAS, from their goals' latest ratings.
export function gasArithmetic(goals) {
  const latest = goals.map((g) => g.latest).filter((v) => v !== null && v !== undefined);
  if (latest.length === 0) return "No goal has a valid rating yet";
  const sum = latest.reduce((a, b) => a + b, 0);
  const terms = latest.map((v) => (v < 0 ? `${MINUS}${Math.abs(v)}` : String(v))).join(" + ");
  return `(${terms}) \u00f7 ${latest.length} = ${mean2(sum / latest.length)}`;
}

export function percent(numerator, made) {
  if (!made) return "n/a";
  return `${Math.round((100 * numerator) / made)}%`;
}

export function daysLabel(days) {
  if (days === null || days === undefined) return "No session";
  if (days === 0) return "today";
  return days === 1 ? "1 day ago" : `${days} days ago`;
}

export function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many || one + "s"}`;
}

// Sort rows by a key, nulls last, numbers numerically, text by locale. dir is "asc" or "desc".
export function sortRows(rows, key, dir = "asc", pick = (row) => row[key]) {
  const sign = dir === "desc" ? -1 : 1;
  return [...rows].sort((a, b) => {
    const x = pick(a);
    const y = pick(b);
    const xn = x === null || x === undefined;
    const yn = y === null || y === undefined;
    if (xn && yn) return 0;
    if (xn) return 1; // nulls last in both directions
    if (yn) return -1;
    if (typeof x === "number" && typeof y === "number") return sign * (x - y);
    return sign * String(x).localeCompare(String(y), "en", { numeric: true });
  });
}

// The levels list comes from the API as -2..+2. The scale reads best-first.
export function levelsBestFirst(levels) {
  return [...levels].sort((a, b) => b.rating - a.rating);
}

export function roleLabel(role) {
  return { coachee: "Coachee", coach: "Coach", sponsor: "Sponsor", partner: "White Spaces partner" }[role] || role;
}
