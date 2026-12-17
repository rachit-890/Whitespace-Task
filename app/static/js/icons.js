// Small authored icons: one stroke weight (1.75), 20px box, drawn for this tool.
import { s } from "./dom.js";

function icon(label, ...paths) {
  const attrs = {
    class: "icon", width: "20", height: "20", viewBox: "0 0 20 20", fill: "none", stroke: "currentColor",
    "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round",
  };
  if (label) { attrs.role = "img"; attrs["aria-label"] = label; } else attrs["aria-hidden"] = "true";
  return s("svg", attrs, ...paths);
}

export const iconUp = (label) => icon(label, s("path", { d: "M10 16V4" }), s("path", { d: "M5 9l5-5 5 5" }));
export const iconDown = (label) => icon(label, s("path", { d: "M10 4v12" }), s("path", { d: "M5 11l5 5 5-5" }));
export const iconFlat = (label) => icon(label, s("path", { d: "M3 10h14" }), s("path", { d: "M13 6l4 4-4 4" }));
export const iconAlert = (label) =>
  icon(label, s("path", { d: "M10 2.5l8 14H2z" }), s("path", { d: "M10 8v4" }), s("path", { d: "M10 14.5v.01" }));
export const iconLock = (label) =>
  icon(label, s("rect", { x: "4", y: "9", width: "12", height: "8", rx: "1.5" }), s("path", { d: "M7 9V6.5a3 3 0 016 0V9" }));
export const iconBack = (label) => icon(label, s("path", { d: "M12 4l-6 6 6 6" }));

export function trendIcon(direction) {
  if (direction === "up") return iconUp();
  if (direction === "down") return iconDown();
  return iconFlat();
}

export const iconCaret = (dir) =>
  icon(null, dir === "asc" ? s("path", { d: "M5 12l5-5 5 5" }) : dir === "desc" ? s("path", { d: "M5 8l5 5 5-5" })
    : s("path", { d: "M6 8l4-4 4 4M6 12l4 4 4-4" }));
