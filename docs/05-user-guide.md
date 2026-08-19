# 05 — User Guide: where to do each thing

Every requirement from `smith.xlsx` mapped to the screen that does it.
Row references (`A17`, `A45`…) point at [docs/01](01-requirements-translation.md).

**Getting in:** the app is `Training` in the app menu. The top bar carries only
**Workspace** and **Configuration** — all navigation lives in the workspace's own
left sidebar. Every tab has an **Open in list** button (top right) that drops you into the
full Odoo list for filtering, grouping, mass edit and XLSX export.

---

## 0. Before anything works — Configuration

Section 1 of the spreadsheet is prerequisites. Nothing computes until these exist.

| Do this | Where | Req. |
|---|---|---|
| Define the competency scale | **Configuration → Skill Types and Levels** | A3, A5 |
| Say which skills each position needs | **Configuration → Job Skill Profiles** | A4 |
| Say which courses each position must take, and how often | **Configuration → Training Matrix** | A10, A11, A19 |
| Course families (mandatory / refresher / managerial / skill / individual) | **Configuration → Course Categories** | A20–A23 |
| Career moves and what they require | **Configuration → Career Paths** | A8 |
| Training department, alert lead times, approval flow | **Configuration → Settings** | A9 |
| Employee records and their positions | standard **Employees** app | A6 |
| Existing qualifications | Employee form → **Resume** tab | A7 |

> The **Configuration** tab in the workspace shows a *Data readiness* meter for exactly
> these four things. If a number is low, that is why a report looks empty.

**The Training Matrix is the engine.** A line says *position X must take course Y, repeating
every N months*. From it the module derives, for every employee, whether they are compliant,
due soon, overdue or have never taken it — and raises the training need automatically (A36).

---

## 1. Build the catalogue — Courses tab

| Do this | Where | Req. |
|---|---|---|
| Add an internal or external course | **Courses → Open in list → New** | A17, A18 |
| Mark it mandatory | Course form → *Mandatory* | A19 |
| Refresher / individual / managerial / skill course | set its **Category** | A20–A23 |
| Duration | Course form → *Duration (hours)* | A24 |
| Cost, and whether it is per person or per session | *Cost* group | A25 |
| Instructor or training institute | *Delivery* group | A26 |
| Upload the course material | **Material** tab | A27 |
| Which skill it develops, and the level it grants | **Skills** tab | — |
| Certificate validity | *Assessment* group → *Certificate Validity (months)* | A56 |

Publish with **Publish** in the header; only published courses are offered as recommendations.

## 2. The instructor pool — Instructors tab

Internal instructors link to an employee, external ones to a contact and an institute
(A73, A74). Their rating (A75) is the average of participant evaluations, out of 5, with a
*Manual Rating* field on the **Rating** tab if the officer wants to override it.

## 3. Collect what people need — Needs tab

| Do this | Where | Req. |
|---|---|---|
| Open an annual assessment | **Needs → Assessment Campaigns → New** | A29 |
| Competency / performance / position based | set the campaign's **Assessment Basis** | A30–A32 |
| An employee records a need | **Needs → New**, or their own Dashboard | A33 |
| A manager approves | **Needs → To Approve**, or the *Waiting for my approval* panel | A34 |
| A one-off request | **Needs → New** with source *Ad-hoc* | A35 |
| Non-conformity raised automatically | **Needs → Compliance**, nightly | A36 |

The chain is **Submit → Manager Approved → Officer Approved → Planned → Done**.
Once officer-approved, select the needs and press **Plan Training** — that opens the enrolment
wizard pre-filled with those employees.

## 4. Plan the year — Plans and Sessions tabs

| Do this | Where | Req. |
|---|---|---|
| Annual plan | **Plans → Open in list → New**, type *Annual* | A38 |
| Monthly plan | same, type *Monthly* + month | A39 |
| Schedule a delivery | **Sessions → Open in list → New** | A42 |
| Capacity | Session form → *Capacity* | A41 |
| Date, time, place | *Schedule* group | A42 |
| Instructor | *Delivery* group | A43 |
| Cost | *Cost* group | A44 |
| **Assign employees** | Session form → **Enrol Participants** | A40 |
| Notify them | **Confirm and Notify** (or *Re-send Invitations*) | A45 |

**Assigning people — the three ways in:**
1. Session form → **Enrol Participants** — pick employees, or a whole department at once.
2. **Needs** → select approved needs → **Plan Training** — carries the need through to the enrolment.
3. The wizard's *Create a New Session* box — schedule and enrol in one step.

The **compact calendar** on the Sessions tab shows the month at a glance; days carrying
sessions are dotted, and clicking one lists them beside it. The full Odoo calendar is still
there via **Open in list → calendar** in the view switcher.

## 5. Record what happened — Attendance tab

Open the session and use the **Participants** tab, or **Attendance → Attendance Sheets**,
and edit the whole cohort inline:

| Column | Req. |
|---|---|
| *Attendance* → Present / Partial / Absent | A47, A48 |
| *Absence Reason* | A48 |
| *Score* (out of the course maximum) | A50 |
| *Result* → derived from the pass mark, overridable | A51 |
| *Confirmed by Instructor* | A49 |

For multi-day courses, the enrolment form has a **Daily Attendance** tab.

Then **Close Session** in the session header. That is the moment everything downstream fires:
certificates are issued, skills are credited, compliance and gaps are recalculated.

The instructor signs the sheet with **Confirm Attendance** (A49).

## 6. Certificates — Certificates tab

Issued automatically when someone passes (switch off in Settings if you would rather do it by
hand). Each carries issue date (A55), expiry (A56), the file (A58) and appears on the
employee's **Resume** tab (A59).

**Expiry alerts (A57)** run nightly: an activity plus an e-mail, `certificate_alert_lead_days`
before expiry (default 60), to whoever is listed in Settings. Status moves
*Valid → Expiring Soon → Expired* on its own. **Renew** on an expiring certificate opens the
enrolment wizard for the same course.

## 7. Skills and development — Skills tab

| Do this | Where | Req. |
|---|---|---|
| Record an individual's skills and level | Employee form → **Skills**, or **Skills → Employee Skills** | A61, A62 |
| See the gap against the position | **Skills → Skill Gaps** | A63 |
| Turn a gap into a request | *Raise Need* button on the gap | — |
| Individual Development Plan | **Skills → Development Plans → New** | A64 |
| Seed a plan from the gaps | IDP form → **Fill from Skill Gaps** | — |
| Track progress over time | Employee form → Skills, and the IDP progress bar | A65 |

A gap is *required level for the position* minus *current level*. It needs a **Job Skill
Profile** to exist, otherwise there is nothing to compare against.

## 8. Evaluate — Evaluations tab

Attach the four surveys on the course's **Evaluation** tab (A67–A70), then on a delivered
session press **Send Evaluations**. That creates:

- **exam** and **satisfaction** for each participant,
- **instructor** evaluation for each participant,
- **effectiveness**, addressed to the line manager, due 60 days later (configurable).

Results roll up to the course, the session and the instructor's rating; analyse them in
**Evaluations** (pivot by type) — A71. Without a survey attached, a 1–5 star rating on the
evaluation record does the job.

## 9. Budget — Budget tab

Create a budget per fiscal year (A13) with lines per department, category and quarter.
*Actual* is the cost of completed enrolments in the period, so **budget vs. actual (A14)** and
the **variance report (A15)** need no data entry at all.

## 10. Reports and the dashboard

**Reports tab** — the seven required reports (A82–A88), each a saved pivot you can regroup and
export to XLSX.

**Dashboard tab** — the six KPIs (A90–A95). What you see below them depends on your role:
*Employee* gets their own courses, certificates, gaps and IDP; *Manager* gets approvals waiting
on them and a team compliance strip; *Training Officer* gets the operational queue; *Admin*
gets budget, spend by department and category, and data readiness.

## 11. Rollout — Implementation tab

The UAT items (A97–A102), the two sign-offs (A103, A104) and the go-live steps (A106–A109),
each with an owner, a status and a place to record evidence. Pre-implementation prerequisites
(A3–A11) are in there too, so you can tick off the configuration work.

---

## Roles

Set on the user form, under **Training**:

| Role | Sees |
|---|---|
| **Employee** | own records only; can raise needs and answer evaluations |
| **Manager** | their whole team; approves needs |
| **Training Officer** | everything operational: courses, sessions, attendance, certificates |
| **Administrator** | the above plus budget and configuration |

The sidebar itself adapts — a role is never offered a tab it cannot read.

## Automation

| When | What happens |
|---|---|
| Session confirmed | invitation e-mail to every participant |
| Session closed | certificates issued, skills credited, compliance and gaps refreshed |
| Nightly | compliance rebuilt, non-conformity needs raised, certificate statuses recomputed, expiry alerts sent |
| Every 6 hours | survey answers pulled back into the evaluations |

## Sample data

The database `hr_training_demo` ships with 5 of each master record and enough transactions to
make every tab meaningful. It is generated by `hr.training.demo.generate()` (see
`models/hr_training_demo.py`), is idempotent, and pushes records through the real workflow —
so certificates, compliance and the analysis view are genuinely derived, not hand-written.
