# Partner memo: 1:1 Coaching Pathway Tracker

**The answer:** the tool works on the sample data, runs fully without AI, and shows who needs attention. Do not use its headline score to judge coaching quality: 21 of 21 coachees score 0 or above on the coaching score (GAS, which runs from −2 to +2 (true minus)), which cannot separate stronger from weaker coaching. Use the flags.

## Problem
Coaching goals and progress sit in notes and spreadsheets. A coach cannot see who needs attention before a session, and a sponsor cannot see progress without risking the private notes.

## What I built
A web tool you start with one command and open in a browser, with four views: coachee, coach, sponsor and White Spaces partner. Each goal shows five written levels, the baseline, the latest rating and the trend. Coaches also get a caseload table with flags, a **pre-session brief** built only from the data (each line says where its numbers come from), and the private notes. Sponsors never see notes or commitments; the server enforces this, not just the page. A **Data Checks** page lists every problem row and how it changes the figures. Wellbeing alerts go to the assigned coach only, so this memo does not report them.

## How far it goes
As of 10 December 2026 the sample has 21 coachees and a mean GAS (the coaching score, −2 to +2) of 1.17.
- **21 of 21 are at or above 0.** With no spread, the score cannot separate stronger from weaker coaching.
- **Trend rule:** a goal's trend is its latest rating minus the one before. With only one valid rating it shows "n/a", even if a baseline exists.
- **Five flags to review:** two coachees with no session for 40 days, one with three identical latest ratings, one who kept 5 of 35 commitments, and one coach with 6 coachees against a maximum of 4.
- **Data problems:** the partner screen lists 12 (for example a duplicate coachee and a coachee whose coach is not on file). A few more concern single coachees and show only to their coach.

## What I cut
AI drafting of the five levels is **not built**; nothing calls an AI model, and the tool runs fully without one. Also cut: real sign-in, Arabic right-to-left layout, saving changes, consent capture.

## Risks
1. **The role switch is not security.** Anyone can pick any role. Real data needs sign-in first.
2. **A 100% score invites the reading "coaching works".** The data cannot support it.
3. **Data quality.** The sample gave 14 data-check records. Real files will have their own; a person must fix the source.

## Next steps
1. Add real sign-in.
2. Please confirm five rules I interpreted: (a) a sponsor means a bank plus a sponsor role, (b) 'no rating change' means the last 3 valid ratings of a goal are equal, (c) commitments are counted cumulatively to the as-of date, (d) Data Checks are visible to the partner and to the assigned coach only, (e) the partner must not see wellbeing information.
3. Build AI-drafted levels (coach edits and approves) once White Spaces decides on consent and a UAE- or Saudi-hosted model.
