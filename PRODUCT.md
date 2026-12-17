# Product

<!-- impeccable:product-schema 1 -->

> Written without an interview: this session had no structured question tool and the user's turn was a build instruction. Every fact below comes from `briefs/Tool A…md`, `spec/`, and `data/`. Facts the sources do not state are marked **(assumed)** or listed as undecided.

## Platform

web

## Stack

Fixed by the user's constraints (spec/requirements.md D7): Python 3 + FastAPI serving plain HTML, CSS and JavaScript. No build step, no framework, no CDN, no web fonts from a host. The page is served by the same server at `/`.

## Users

White Spaces runs 1:1 coaching for BFSI middle managers in the UAE and Saudi Arabia. Four users switch between views (the role switch is a demo device, not a login):

- **Coachee**: a BFSI manager (finance roles such as credit, treasury, FP&A; non-finance roles such as branch operations, HR, IT, compliance). Wants to see where they are on each goal and what they committed to.
- **Coach**: a White Spaces expert. Before each session wants to know who needs attention and why. Is the only role that sees the private session note and the wellbeing alert.
- **Sponsor**: line manager or HR. Wants the agreed goals and progress, never the private notes, commitments or escalation.
- **White Spaces partner**: wants the caseload and outcomes across all coachees, and the Data Checks. Never sees escalation.

## Product Purpose

Turn each manager's coaching goals into a visible pathway using Goal Attainment Scaling (GAS): five written levels per goal from -2 (worse than today) to +2 (best plausible), 0 is the expected outcome, a baseline, a rating at each session. Replace notes and spreadsheets. Success: every figure traceable to the data, bad rows listed rather than used silently, private notes never exposed.

## Positioning

Not a coaching chat or an LMS. It is a pathway tracker that shows its formula on screen, lists the data problems it found, and enforces who may see what on the server.

## Operating Context

- Office and desk use on a laptop; a partner may screen-share it in a meeting. **(assumed)**
- As-of date is fixed at 2026-12-10; everything is computed from that date, not today's.
- Data is synthetic (22 coachees, 4 coaches, 50 goals, 245 sessions) and contains deliberate errors; 14 are recorded and shown.
- Terms the product uses: GAS, goal, level, baseline, latest rating, trend, caseload, flag, escalation, wellbeing protocol, Data Checks.
- The AI is off by default and not part of this surface yet; the page must work fully without it.

## Capabilities and Constraints

- JSON API already built: `/api/meta`, `/api/subjects`, `/api/coachees/{id}/pathway`, `/api/coachees/{id}/notes`, `/api/coach/caseload`, `/api/sponsor/overview`, `/api/partner/overview`, `/api/data-checks`. Role and subject are sent as `X-Role` and `X-Subject` headers.
- The role switch must use `/api/subjects`.
- Formula and trend rule must be shown on screen with the numbers behind them (n, numerator, denominator).
- The alert text "Refer under the wellbeing protocol" appears for the assigned coach only.
- No external resources; works offline; text from the data is rendered as text only.
- Arabic layout is not built; markup should avoid hard-coded left/right so it can be added. Undecided: Arabic copy and translation.

## Brand Commitments

Product name in the spec is "1:1 Coaching Pathway Tracker" for White Spaces. No logo, colours or typography were supplied. Undecided: any White Spaces identity.

## Evidence on Hand

Real (synthetic) data and the computed API values; the briefs and spec. There are no testimonials, customers or benchmarks, and none may be invented. 100% of coachees are at or above 0 on this data, which does not separate good coaching from poor; the screen must show n, not imply impact.

## Product Principles

1. Show the number and the rule that produced it, beside each other.
2. Say what was left out: bad rows and withheld items are visible, not hidden.
3. Each role sees only what its job needs; a missing field is correct, not a bug.
4. Safeguarding information (the wellbeing alert) is unmissable for the one person who should act on it, and absent for everyone else.
5. Plain words for non-technical readers; "GAS" is defined on screen.

## Accessibility & Inclusion

No product-specific standard was stated. **(assumed)** Aim for WCAG 2.2 AA: keyboard operable, visible focus, contrast, status never by colour alone, `lang` set, right-to-left-ready CSS (logical properties).
