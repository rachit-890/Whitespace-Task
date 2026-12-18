// The signature element: a goal drawn as depth bands (the five written levels, palest = -2,
// deepest = +2) with the baseline and latest rating charted as fixes, and the rating history
// plotted as a course over the same bands.
import { h, s } from "./dom.js";
import { levelsBestFirst, signed } from "./format.js";
import { trendIcon } from "./icons.js";

const RATINGS = [2, 1, 0, -1, -2]; // top to bottom
const BAND = { "-2": "b-2", "-1": "b-1", "0": "b0", "1": "b1", "2": "b2" };

function bandClass(rating) {
  return BAND[String(rating)];
}

function levelRow(level, goal) {
  const marks = [];
  if (goal.baseline !== null && goal.baseline === level.rating) {
    marks.push(h("span", { class: "fix fix-base" }, "Baseline"));
  }
  if (goal.latest !== null && goal.latest === level.rating) {
    marks.push(h("span", { class: "fix fix-latest" }, "Latest"));
  }
  return h(
    "li",
    { class: `level ${bandClass(level.rating)}`, "data-rating": level.rating },
    h("span", { class: "sounding", "aria-label": `Level ${signed(level.rating)}` }, signed(level.rating)),
    h("span", { class: "level-text" }, level.text),
    marks.length ? h("span", { class: "fixes" }, marks) : null,
  );
}

const W = 440, H = 150, PAD_L = 34, PAD_R = 66, PAD_T = 10, PAD_B = 28, INSET = 20;

function courseChart(goal) {
  const history = goal.trend.history;
  const innerH = H - PAD_T - PAD_B;
  const rowH = innerH / 5;
  const yFor = (rating) => PAD_T + (2 - rating) * rowH + rowH / 2;
  const innerW = W - PAD_L - PAD_R;
  const spanW = innerW - 2 * INSET; // points sit inside the bands, clear of the axis and the edge
  const xFor = (i) => (history.length === 1 ? PAD_L + innerW / 2 : PAD_L + INSET + (spanW * i) / (history.length - 1));

  const summary = history.length
    ? `Valid ratings in date order: ${history.map((p) => signed(p.rating)).join(", ")}.`
    : "No valid ratings yet.";
  const svg = s("svg", {
    class: "course", viewBox: `0 0 ${W} ${H}`, width: String(W), height: String(H), role: "img",
    "aria-label": `Rating history for this goal. ${summary}`,
  });
  RATINGS.forEach((rating, i) => {
    svg.append(s("rect", { class: `band ${bandClass(rating)}`, x: PAD_L, y: PAD_T + i * rowH, width: innerW, height: rowH }));
    svg.append(s("text", { class: "axis", x: PAD_L - 8, y: yFor(rating) + 4, "text-anchor": "end" }, signed(rating)));
  });
  if (goal.baseline !== null) {
    svg.append(s("line", { class: "baseline", x1: PAD_L, x2: W - PAD_R + 6, y1: yFor(goal.baseline), y2: yFor(goal.baseline) }));
    svg.append(s("text", { class: "baseline-label", x: W - PAD_R + 10, y: yFor(goal.baseline) + 4, "text-anchor": "start" }, "Baseline"));
  }
  if (history.length > 1) {
    svg.append(s("polyline", { class: "track", pathLength: "1", points: history.map((p, i) => `${xFor(i)},${yFor(p.rating)}`).join(" ") }));
  }
  history.forEach((p, i) => {
    const last = i === history.length - 1;
    svg.append(s("circle", { class: last ? "fix-dot latest" : "fix-dot", cx: xFor(i), cy: yFor(p.rating), r: last ? 5 : 3.5 }));
    svg.append(s("text", { class: "sounding-label", x: xFor(i), y: yFor(p.rating) - 8, "text-anchor": "middle" }, signed(p.rating)));
  });
  if (history.length) {
    svg.append(s("text", { class: "axis date", x: xFor(0), y: H - 8, "text-anchor": "start" }, history[0].session_date));
    if (history.length > 1) {
      svg.append(s("text", { class: "axis date", x: xFor(history.length - 1), y: H - 8, "text-anchor": "end" }, history[history.length - 1].session_date));
    }
  }
  return svg;
}

export function goalCard(goal) {
  const trend = goal.trend;
  const trendText = trend.delta === null
    ? "n/a (fewer than 2 valid ratings)"
    : `${trend.label} (${trend.direction})`;
  return h(
    "article",
    { class: "goal", "data-goal": goal.goal_id },
    h("header", { class: "goal-head" },
      h("h3", null, goal.goal_statement),
      h("p", { class: "muted" }, goal.competency)),
    h("div", { class: "goal-body" },
      h("figure", { class: "scale" },
        h("figcaption", null, "Written levels, best first. Darker band = further along."),
        h("ol", { class: "levels" }, levelsBestFirst(goal.levels).map((lv) => levelRow(lv, goal)))),
      h("figure", { class: "history" },
        h("figcaption", null, "Rating history, session by session"),
        courseChart(goal))),
    h("dl", { class: "facts" },
      h("div", null, h("dt", null, "Baseline"),
        h("dd", { "data-field": "baseline" }, goal.baseline === null ? "Not recorded" : signed(goal.baseline))),
      h("div", null, h("dt", null, "Latest rating"),
        h("dd", { "data-field": "latest" }, goal.latest === null ? "No rating yet" : signed(goal.latest))),
      h("div", null, h("dt", null, "Trend"),
        h("dd", { "data-field": "trend", class: "trend" }, trend.delta === null ? null : trendIcon(trend.direction), trendText))),
  );
}
