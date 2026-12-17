---
version: 1
slug: "app-static-index-html"
primary_target: "app/static/index.html"
related_targets: []
---

# Surface brief: Coaching Pathway Tracker (served at "/")

## Scope and visitor mode
Operate. One single-page app served by the same FastAPI process. Four roles (coachee, coach, sponsor, partner) switch with a demo role switch fed by /api/subjects. Audience: coaches and White Spaces partners at a desk; coachees and sponsors reading their own pathway. Task per role: see where each coachee stands on each goal, who needs attention, what data was left out. Constraint: plain HTML, CSS and JavaScript, no CDN, no hosted fonts, no inline styles or scripts (strict CSP), text from data rendered as text only. Arabic layout not built; CSS uses logical properties.

## Direction contract
THESIS: A coaching pathway is a course plotted across a chart, so every goal's five written levels are drawn as five depth bands with the baseline and the latest rating charted as fixes. The surface refuses the category-default arrangement: a grid of same-size score cards with big numbers.
OWN-WORLD: A Gulf hydrographic chart. Deep-navy shell rail, pale chart-blue ground, white work surfaces, a five-step blue depth ramp (palest = level -2, deepest = level +2), ochre for flags that need a look, magenta only for the wellbeing alert. System sans stack with tabular figures; level numerals set like soundings. Compact density: 40px table rows, 15px body. No compass roses, waves, ropes or texture.
STORY: A coach opens the app, sees at once which coachees need attention and why, opens one, reads each goal as a position on the scale with its history, and reads the private notes. A sponsor or partner sees the same pathway with exactly their fields. Everyone can see the formula and n behind each number, and what the data checks left out.
FIRST VIEWPORT: Left rail (navy, 17rem): product name, role select, who select, section links, as-of date and AI status. Main: page heading and a one-line statement of scope with n; for the coach, the wellbeing alert banner first (magenta, text "Refer under the wellbeing protocol", one line per coachee), then the caseload table (coachee, GAS, last session, flags with reason). The depth-band scale and the course chart appear on every goal card; the primary action is opening a coachee from the table.
FORM: Gulf hydrographic chart, position 6 of 7 on the ordered list (metro diagram, wayfinding signage, annual-report tables, Sadu bands, Najdi earth palette, hydrographic chart, geometric tilework), assigned by the roll. seed:a05d6d3623b9fdbb (degraded roll: no challengers).
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Unresolved decisions
- No White Spaces logo, colours or typeface were supplied; the system font stack stands in.
- Right-to-left layout is not built (logical CSS only).
- AI controls and the pre-session brief belong to a later task and are absent.
