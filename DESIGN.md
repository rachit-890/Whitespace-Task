---
name: Coaching Pathway Tracker
description: A working tool for coaches and partners in which every goal is drawn as depth bands on a Gulf hydrographic chart and every figure sits beside its formula.
colors:
  chart-ink: "#13222e"
  chart-ink-2: "#3f5160"
  chart-muted: "#4a5b69"
  chart-ground: "#edf2f5"
  paper: "#ffffff"
  header-tint: "#e3ebf0"
  hairline: "#c9d5dc"
  row-hover: "#f6f9fb"
  control-line: "#5f7688"
  link-blue: "#0b5fa5"
  rail-navy: "#0d2740"
  rail-ink: "#e9f1f6"
  rail-ink-2: "#a8bfd0"
  rail-line: "#27465f"
  rail-focus: "#ffd27a"
  depth-shallow: "#ddebf3"
  depth-1: "#bad5e5"
  depth-mid: "#8db9d2"
  depth-4: "#386f96"
  depth-deep: "#1f5a83"
  flag-ochre-bg: "#fbeed0"
  flag-ochre-ink: "#5a3700"
  flag-ochre-line: "#d3a03a"
  alert-magenta: "#a3194f"
typography:
  display:
    fontFamily: "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 650
    lineHeight: 1.2
  title:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 600
    lineHeight: 1.2
  body:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 600
    lineHeight: 1.4
  sounding:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: 1.2
  chip:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 700
    lineHeight: 1.2
  chart-label:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.2
  display-phone:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 650
    lineHeight: 1.2
  chart-label-phone:
    fontFamily: "ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.2
rounded:
  xs: "2px"
  sm: "4px"
  md: "6px"
spacing:
  xs: "0.25rem"
  sm: "0.5rem"
  md: "0.75rem"
  lg: "1.25rem"
  xl: "2rem"
components:
  nav-link:
    backgroundColor: "transparent"
    textColor: "{colors.rail-ink}"
    rounded: "{rounded.md}"
    padding: "0.5rem 0.75rem"
    height: "2.5rem"
  nav-link-current:
    backgroundColor: "{colors.depth-deep}"
    textColor: "#ffffff"
  select:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.chart-ink}"
    rounded: "{rounded.md}"
    padding: "0.375rem 2rem 0.375rem 0.625rem"
    height: "2.5rem"
  flag-badge:
    backgroundColor: "{colors.flag-ochre-bg}"
    textColor: "{colors.flag-ochre-ink}"
    rounded: "{rounded.sm}"
    padding: "0.125rem 0.5rem"
  alert-banner:
    backgroundColor: "{colors.alert-magenta}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "1rem 1.25rem"
  data-table-header:
    backgroundColor: "{colors.header-tint}"
    textColor: "{colors.chart-ink}"
    padding: "0.5rem 0.75rem"
  level-band-deep:
    backgroundColor: "{colors.depth-deep}"
    textColor: "#ffffff"
    padding: "0.5rem 0.75rem"
    height: "3rem"
---

# Design System: Coaching Pathway Tracker

## Overview

**Creative North Star: "The Plotted Course"**

A coaching pathway is a course plotted across a chart. The tool borrows the Gulf hydrographic chart for four things only: its type (plain, tabular, set like soundings), its palette (deep navy, pale chart blue, a five-step ramp from shallow to deep, one magenta), its density (compact, ruled, every number labelled) and one signature move, the depth band. The shell, navigation and controls are the standard ones a coach already knows. The world never supplies the layout.

The surface is light because it is used at a desk in an office, and sometimes shared on a screen in a meeting. It is dense because coaches scan 4 to 6 rows and read the reason beside each flag. It refuses the category default of a grid of same-size score cards with a big number: a score here is a sentence with the arithmetic printed under it.

**Key Characteristics:**
- Every figure is shown with its formula and its n.
- Colour carries meaning once: depth means progress along the scale, ochre means "look at this", magenta means the wellbeing alert and nothing else.
- Status is never colour alone; every band carries its numeral and every badge carries words.
- Text from the data is only ever rendered as text.

## Colors

A committed blue ramp on a pale blue-grey ground, an ochre for attention, a single magenta for safeguarding.

### Primary
- **Deep Chart Blue** (#1f5a83): the deepest depth band (level +2), the current navigation item and the latest fix. It is the colour of "furthest along".
- **Mid-Depth Blue** (#386f96): the +1 band. White text only.

### Secondary
- **Open-Water Blue** (#8db9d2): the 0 band, the expected outcome; also text selection.
- **Shoal Blue** (#bad5e5) and **Shallows** (#ddebf3): the -1 and -2 bands.

### Tertiary
- **Hazard Ochre** (#fbeed0 fill, #5a3700 text, #d3a03a edge): flags that need a look (no session in 28 days, no rating change, under 50% kept, over caseload) and the over-caseload notice.
- **Alert Magenta** (#a3194f): the wellbeing alert banner and its badge. Used nowhere else.

### Neutral
- **Chart Ink** (#13222e), **Chart Ink 2** (#3f5160), **Chart Muted** (#4a5b69): primary, secondary and tertiary text; 16.2, 8.2 and 7.0 to 1 on white.
- **Chart Ground** (#edf2f5): the page. **Paper** (#ffffff): tables, goal cards, the formula box.
- **Header Tint** (#e3ebf0) and **Hairline** (#c9d5dc): table headers and dividers. **Row Hover** (#f6f9fb) tints a table row under the pointer. **Control Line** (#5f7688): form control borders (3 to 1 or better).
- **Rail Navy** (#0d2740) with **Rail Ink** (#e9f1f6) and **Rail Ink 2** (#a8bfd0): the left rail only.

### Named Rules
**The One Magenta Rule.** Magenta appears only for the wellbeing alert. If it shows up on anything else the alert stops being unmissable.
**The Depth Means Progress Rule.** Darker blue always means further along the scale (level +2 is the deepest). Blue is never reused as decoration.

## Typography

**Display Font:** the system UI sans stack (`ui-sans-serif, system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`). No font files are shipped, so nothing leaves the page's origin.
**Body Font:** the same stack.

**Character:** plain and workmanlike, with tabular figures everywhere so columns of numbers line up; the level numerals (+2 to −2) are set at 1.125rem bold like depth soundings.

### Hierarchy
- **Display** (650, 1.75rem, 1.2): the page title only (one per page).
- **Headline** (650, 1.25rem, 1.2): section headings.
- **Title** (600, 1.0625rem, 1.2): goal statements, and the quieter section headings (`section.minor`) on pages with a lead section.
- **Gloss** (400, body size, ink-2): one plain sentence under a title that says what GAS means. Copy only.
- **Body** (400, 0.9375rem, 1.5): everything else; paragraphs capped at 70ch.
- **Label** (600, 0.8125rem): badges, table headers' secondary text, chart axis, captions.
- **Sounding** (700, 1.125rem): the level numerals (+2 to −2) on the depth bands.
- **Chip** (700, 0.8125rem): the "Baseline" and "Latest" markers on a band.
- **Chart label** (600, 13px; baseline label 12px): text inside the rating-history chart, drawn in chart units. On a phone these rise to 17px and 16px so they stay near 11px after the chart scales down.
- **Display, phone** (650, 1.5rem): the page title below 56rem.

### Named Rules
**The Real Minus Rule.** Negative ratings use the true minus sign (U+2212), never a hyphen, so −1 does not read as a dash.

## Layout

A fixed 17rem navy rail on the left (sticky, full height) and a fluid main column up to 84rem. Pages are a single column of sections separated by 2rem; within a goal card the written levels and the rating history sit side by side on wide screens and stack under 56rem. At 56rem and below the rail becomes a top block and the section links scroll horizontally. Below 30rem the chart labels are enlarged so they stay near 11px. Each page has one lead section at headline size (partner "Needs attention"); the others are demoted to title size and ink-2. On the coach's coachee page the pre-session brief carries GAS, commitments and flags once (topic and text in two columns, source line under the text), so those standalone sections only appear if the brief is unavailable. The wellbeing alert reads in order: heading, who and the exact alert text, then a quiet note. Table links have a minimum 24px tap height. Tables sit in a keyboard-focusable scroll region so nothing is clipped on a phone. All spacing and positioning use CSS logical properties so a right-to-left layout can be added without rewriting.

## Elevation & Depth

Flat. Depth is carried by the depth ramp, never by shadows: surfaces are separated by a 1px hairline and a change of ground (page, then paper). There are no shadows in the system.

### Named Rules
**The No Shadow Rule.** If a surface needs lifting, give it a hairline and paper, not a shadow.

## Shapes

Small, quiet corners: 6px on panels, controls and bands, 4px on badges, 2px only on the corner of a keyboard focus outline. 1px hairlines for tables and cards. No pills, no clip-paths, no ornament. The only illustration is data: the course chart (bands, a dashed baseline, a track with a filled dot for the latest rating).

## Components

### Buttons and controls
- **Select:** 2.5rem tall, 6px corners, white fill, a 5f7688 border. Disabled shows the header tint.
- **Sort button:** a bare text button with a small drawn caret; sets `aria-sort` on its column.
- **Focus:** a 3px outline (#0b5fa5 on light, #ffd27a on the rail and #fff inside the alert), offset 2px.

### Navigation
- **Rail links:** 2.5rem tall, 6px corners; the current page is Deep Chart Blue with white text and `aria-current="page"`.

### Flag badge
Ochre fill, ochre-brown text, 1px ochre edge, 4px corners, 0.8125rem 600. Always followed by the plain-language reason in 0.8125rem muted text. The alert variant swaps to Alert Magenta with white text and an icon.

### Alert banner
Full-width Alert Magenta panel with a drawn warning icon, the heading "Wellbeing alert", a line saying only the assigned coach sees it, and one line per coachee: name (a link), a dash, and the alert text in bold.

### Data table
A row with no flags says "No flags" in muted text, never "None". Header on Header Tint with bold labels; hairline row dividers; rows 40px or more; numeric columns end-aligned; sortable columns carry a button and a caret. Empty tables say why they are empty.

### Depth-band goal (signature)
The five written levels stacked best first, each a full-width band in its depth colour with its numeral at the start, the written text, and "Baseline" (dashed outline) and "Latest" (solid ink) chips where they apply. Beside it the rating history is drawn over the same five bands: a dashed baseline, a track through the valid ratings, hollow dots for earlier sessions and a solid dot for the latest, each labelled with its value, first and last dates underneath. The track is drawn in once on load (800 ms, exponential ease-out) and not at all under reduced motion.

### Pre-session brief
A white panel (hairline border, 6px corners) titled "Pre-session brief", shown to the assigned coach between the alert and the GAS score. A muted line says it is computed with fixed rules and no AI; a bold one-sentence summary follows (the wellbeing line comes first when there is one); then one row per fact: a bold topic with a colon, the sentence, and under it a small muted line saying where the numbers come from. Rows are separated by hairlines. No icons, no colour beyond the neutrals.

### Formula box
White panel titled "How these numbers are worked out", holding the GAS formula and the trend rule verbatim from the server. It appears on every page that shows a score.

## Do's and Don'ts

### Do:
- **Do** print the arithmetic under every GAS score, for example "(2 + 0 + 2) ÷ 3 = 1.33".
- **Do** show n beside every proportion ("21 of 21 coachees (100%)").
- **Do** pair each colour with words or a numeral.
- **Do** use the true minus sign and tabular figures for ratings.
- **Do** render every string from the data as text.

### Don't:
- **Don't** use magenta for anything but the wellbeing alert.
- **Don't** add shadows, gradients, blur, glass or decorative textures.
- **Don't** add a kicker or eyebrow above a heading.
- **Don't** reuse the blue ramp as decoration; darker blue means further along.
- **Don't** show the alert, the private notes, escalation or commitments to a role the server did not allow them for. A missing field is correct, not a bug.
