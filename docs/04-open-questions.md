# 04 — Open Questions (blocking / scope-changing)

Numbered so they can be answered by reference. **Q1–Q4** materially change scope; the rest
have a stated default I will use unless told otherwise.

---

## Q1 — What does the **yellow highlight** mean? *(scope-critical)*

76 of 92 line items are filled yellow; 17 are not. Candidate readings:

- **(a)** Yellow = *must be custom-built* (gap vs. standard Odoo); no-fill = *already covered by
  standard Odoo / a configuration task, not development*.
- **(b)** Yellow = *confirmed in scope*; no-fill = *deferred or undecided*.
- **(c)** Yellow = *reviewed/ticked off*; no-fill = *not yet reviewed* — i.e. no scope meaning.

Reading (a) fits the data: the no-fill rows are exactly the ones standard Odoo already does
(*complete employee data*, *define competencies in Skills Management*, the whole
*Surveys* section, and the UAT/go-live checklists). **My default is (a)**, and I will build
everything anyway — the distinction then only drives effort estimates and the demo script.

## Q2 — Where does the module live, and against which database?

Created at **`E:\odoo17\addons\hr_training\`** — the addons folder mounted into the running
`odoo17` container (port **8169**), alongside `legal_queries` and `digital_business_card`.
Confirm, and say which database to install into: `legal_test`, `learn`, or a **fresh
database** (recommended — this is a 21-model HR app and a clean DB keeps demo data honest).

## Q3 — Sections 10 (UAT) and 11 (Go-Live) — tabs, or project plan?

These are **rollout checklists**, not software features. *"Test course definition"*,
*"Sign-off by HR"*, *"Lock the test data"* describe the implementation project, not something
the app does. Options:

- **(a)** Build a small `hr.training.checklist` model (item, phase, owner, status, sign-off
  date, notes) so UAT and go-live are tracked **inside** the app — honours "a tab per green
  line" literally. *My recommendation.*
- **(b)** Leave them out of the module and deliver them as a project document + automated
  test suite (`tests/`) mapping 1:1 to A97–A102.
- **(c)** Both — the checklist model *and* the test suite.

## Q4 — Automatic certificate issuance (`A79`)

`A79` sits under the excluded **LMS** section, but automatic certificate creation is the
natural end of the Section 5 → 6 chain and needs no LMS. Should the module auto-create a
certificate when an enrolment is marked *passed*?

- **(a)** Yes, auto-create on pass (officer can still edit/revoke). *Recommended.*
- **(b)** No — certificates are always created manually; keep A79 strictly out of scope.

Everything else under LMS (A77 online courses, A78 online exams, A80 learning path) is
**excluded**, confirmed. Note this also means end-of-course exams (A67) are recorded as a
**score entered by the officer** or a `survey` response — not an online course player.

---

## Q5 — Enterprise `documents` dependency?

Course material (A27) and certificate files (A58) can be either:

- **(a)** Plain `ir.attachment` + binary fields — works on Community and Enterprise.
  *Recommended, fewer moving parts.*
- **(b)** Integrated with the Enterprise **Documents** app (the spreadsheet does name
  `Documents` in section 2's header) — workspaces, tagging, versioning.

## Q6 — Surveys for evaluation, or lightweight in-module forms?

Section 8 is headed `(Surveys`. Default: use `survey.survey` for exam (A67), satisfaction
(A70), instructor evaluation (A69) and effectiveness (A68), with a fallback 1–5 star rating
field for quick capture. Confirm, or say you want simple in-module rating forms only.

## Q7 — Persian UI, RTL and **Jalali (Shamsi) dates**? *(architecturally significant)*

The requirements are Persian. Do you need:
- Persian translation (`i18n/fa.po`) — cheap, planned by default;
- RTL layout — planned by default (logical CSS properties);
- **Jalali calendar dates** for training plans, sessions, certificates and the fiscal year?

Jalali is the expensive one: Odoo stores Gregorian and has no built-in Shamsi widget, so it
needs a custom OWL date field + conversion layer, or a third-party module. **Default: no
Jalali** unless you say otherwise.

## Q8 — Currency and fiscal year

Budget/cost fields are `Monetary`. Which currency (IRR / Toman / other), and does the
training fiscal year run **Jan–Dec** or Farvardin–Esfand (≈ 21 Mar – 20 Mar)? Default:
company currency, Jan–Dec.

## Q9 — Approval chain depth for training needs (A34)

Default: **employee → line manager → training officer → planned**. Alternatives: single-step
(manager only), or a fourth budget-holder approval when the request exceeds a threshold.
Also: should a manager see only **direct** reports or the whole subordinate tree
(`child_of`)? Default: whole tree.

## Q10 — Attendance granularity (A47)

Default: attendance recorded **once per enrolment** (present / absent / partial + hours).
If multi-day courses need day-by-day presence, I add `hr.training.attendance.line`. Which?

## Q11 — Employee self-service surface

Default: **backend only** — employees use the Odoo web client with the Employee group.
Do you also want a **portal** (`/my/training`) so non-licensed staff can see their courses,
certificates and submit needs? That is a meaningful extra build.

## Q12 — Skill levels (A5)

Default: reuse `hr.skill.type` / `hr.skill.level` from Odoo's Skills Management, seeded with
a 1–5 scale (Novice 20% · Basic 40% · Intermediate 60% · Advanced 80% · Expert 100%).
Confirm the scale and names, or supply your own.

---

## Gaps in the spreadsheet — things it does *not* specify

Flagged now because they will otherwise be invented:

1. **Course prerequisites** — no mention. Assume none.
2. **Waiting lists / cancellations** — capacity is defined (A41) but no over-subscription
   rule. Assume: block enrolment beyond capacity, no waiting list.
3. **External-training reimbursement / expense integration** — costs are tracked (A25, A44)
   but never linked to `hr.expense` or accounting. Assume: tracked in-module only, no
   journal entries.
4. **Training bond / mandatory-service commitment** — common in Iranian HR for expensive
   external training; not mentioned. Assume out of scope.
5. **Retake policy after failure (A51)** — no rule. Assume: officer manually enrols the
   employee again.
6. **Who owns instructor rating (A75)** — participants, the officer, or both? Assume:
   average of participant evaluations, with an officer override field.
7. **Data retention / archival** — no rule. Assume: standard Odoo archiving, nothing purged.
8. **Effectiveness evaluation timing (A68)** — Kirkpatrick level 3 is normally measured
   30–90 days post-course by the line manager. Assume: **60 days**, configurable.

---

# Decisions taken (2026-08-18)

| Q | Decision |
|---|---|
| **Q1** Yellow highlight | **Must be custom-built.** Everything was built regardless; the split now only informs effort estimates. |
| **Q3** UAT / Go-Live | **Checklist model in-app.** `hr.training.checklist` + an *Implementation* tab, seeded with all of A97–A109 and A3–A11, each carrying its source row reference. A `tests/` suite was written **as well**, covering A97–A102. |
| **Q7** Language | **English UI for now.** All strings still pass through `_()`, so an `i18n/fa.po` drops in later with no code change. No RTL work, no Jalali; Gregorian dates throughout. |
| **Q11** Access | **Backend only.** No portal controllers. |

Defaults applied for the remaining questions, all changeable in
**Training → Configuration → Settings**:

- **Q4** Certificates are issued automatically when a participant passes
  (`auto_issue_certificate`, on by default).
- **Q5** Plain `ir.attachment` and binary fields — no Enterprise `documents` dependency,
  so the module also runs on Community.
- **Q6** `survey.survey` drives exam / satisfaction / instructor / effectiveness, with a
  1–5 star fallback on `hr.training.evaluation.rating` when no survey is attached.
- **Q8** Company currency, January–December fiscal year.
- **Q9** employee → manager → training officer; managers see the whole subordinate tree.
- **Q10** Attendance once per enrolment, with an optional day-by-day
  `hr.training.attendance.line` already in place for multi-day courses.
- **Q12** Skill type *Job Competency* seeded with Novice 20 / Basic 40 / Intermediate 60 /
  Advanced 80 / Expert 100.
