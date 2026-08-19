# 03 — UI / Navigation & Role-Based Access Control

## 1. Navigation — one tab per green line

The spreadsheet's 15 green lines map to 13 top-level menus (LMS excluded; UAT + Go-Live
folded into one *Implementation* tab, pending **Q3**). Order is reworked so the daily-use
tabs sit left and configuration sits right — Odoo convention.

| # | Tab (menu) | Green line | Landing view | Primary model |
|---|---|---|---|---|
| 1 | **Dashboard** | داشبورد آموزشی | OWL KPI dashboard | — |
| 2 | **Needs** | ۳ نیازسنجی آموزشی | Kanban by state | `hr.training.need` |
| 3 | **Plans** | ۴ برنامه آموزشی | Kanban → Gantt/Calendar of sessions | `hr.training.plan` |
| 4 | **Sessions** | ۴ (sub) | Calendar (default) / Kanban / List | `hr.training.session` |
| 5 | **Attendance** | ۵ حضور در دوره‌ها | Session-scoped editable list | `hr.training.enrollment` |
| 6 | **Certificates** | ۶ گواهی‌نامه‌ها | Kanban by status (colour-coded) | `hr.training.certificate` |
| 7 | **Skills** | ۷ مهارت‌ها و شایستگی‌ها | Gap matrix pivot + IDP kanban | `hr.training.skill.gap`, `hr.training.idp` |
| 8 | **Evaluations** | ۸ ارزیابی دوره‌ها | Kanban by eval type | `hr.training.evaluation` |
| 9 | **Courses** | ۲ تعریف دوره‌ها | Kanban cards w/ cover + badges | `hr.training.course` |
| 10 | **Instructors** | مدیریت مدرسین | Kanban w/ avatar + star rating | `hr.training.instructor` |
| 11 | **Budget** | بودجه آموزش | List + variance gauge | `hr.training.budget` |
| 12 | **Reports** | ۹ گزارش‌های HR | Menu of 7 saved pivot/graph actions | `hr.training.report` et al. |
| 13 | **Configuration** | ۱ پیش‌نیازهای استقرار | Settings + master-data submenus | various |
| — | *Implementation* | ۱۰ UAT + ۱۱ استقرار | Checklist list view | `hr.training.checklist` (Q3) |
| ❌ | ~~Online Training~~ | LMS | **excluded by instruction** | — |

> **Menubar density.** 13 top-level menus is heavy. Odoo 17's app menubar collapses the
> overflow into a **⋯ More** dropdown at narrow widths, so nothing is lost — but if you
> prefer, `Sessions` folds under `Plans` and `Evaluations` under `Courses`, taking it to 11.
> Flagged, not decided.

### Configuration submenus (Section 1 mapping)
| Submenu | Requirement |
|---|---|
| Skill Types & Levels | A3, A5 |
| Job Skill Profiles (`hr.job.skill`) | A4 |
| Training Matrix (job × course) | A10, A11, A19 |
| Course Categories | A20–A23 |
| Career Paths | A8 |
| Training Institutes | A26 |
| Settings (training dept., alert lead days, approval flow) | A9 |

Employee data completeness (A6) and credential attachment (A7) are **data-entry tasks in
the standard Employees app**, not new screens — surfaced as a *Data Readiness* checklist
card on the admin dashboard rather than duplicated UI.

---

## 2. Frontend design direction

Odoo 17's backend is OWL 2 + Bootstrap 5. The polish comes from three layers:

**Layer 1 — a design system.** One SCSS file of CSS custom properties scoped to the app root:
a 60/30/10 palette (neutral canvas / brand teal-indigo / amber-coral accent), a 4-point
spacing scale, one radius scale, two elevation levels. Status colours are semantic and fixed
across every view: `compliant/valid/passed` green · `due_soon/expiring` amber ·
`overdue/expired/failed` red · `draft/pending` slate. A certificate chip, a compliance chip
and an enrolment result chip therefore read identically everywhere.

**Layer 2 — view choice per record type.** Kanban with real content (not label:value rows):
course cards carry category badge, duration, cost, seat gauge and a mandatory ribbon;
instructor cards carry avatar, type badge and a 5-star rating; certificate cards carry a
days-to-expiry ring that turns amber then red. Sessions default to **Calendar**;
plans to **Gantt** (`web_gantt`, Enterprise). Attendance is a single editable list where
the officer marks present/absent/score inline for the whole cohort — no per-record form round-trip.

**Layer 3 — a custom OWL dashboard.** Not a list of Odoo tiles: a responsive CSS-grid of
six KPI cards (A90–A95) each with value, sparkline trend vs. prior period and click-through
to the underlying filtered action; plus a compliance heat strip by department, a budget
consumption gauge, and an expiring-certificates feed. Renders as a 3-column grid ≥1200px,
2-column ≥768px, single column below.

**Responsiveness & RTL.** All spacing in `rem`; tables wrapped in `overflow-x:auto`;
Odoo's mobile view switcher kept intact. Because the source requirements are Persian, every
label is passed through `_()` and an `fa.po` is shipped, and the SCSS uses logical properties
(`margin-inline-start`, not `margin-left`) so `dir="rtl"` works without a second stylesheet.
See **Q7** on whether Persian/Jalali is actually required.

---

## 3. Roles & security groups

Four groups in category *Training & Development*, implication chain
`employee → manager → officer → admin`:

| XML ID | Label | Who |
|---|---|---|
| `group_training_employee` | Employee | every internal user (implied by `base.group_user`) |
| `group_training_manager` | Manager | line managers — `hr.employee.parent_id` chain |
| `group_training_officer` | Training Officer | the training unit |
| `group_training_admin` | Administrator | HR/system admin — implies `hr.group_hr_manager` |

### 3.1 Tab visibility by role

| Tab | Employee | Manager | Officer | Admin |
|---|---|---|---|---|
| Dashboard | ● own | ● team | ● org | ● org |
| Needs | ● own (create) | ● team (approve) | ● all | ● all |
| Plans | ○ | ● read team | ● full | ● full |
| Sessions | ● read (enrolled) | ● read team | ● full | ● full |
| Attendance | ● own read | ● team read | ● full | ● full |
| Certificates | ● own | ● team read | ● full | ● full |
| Skills | ● own + IDP | ● team + IDP approve | ● all | ● all |
| Evaluations | ● own (answer) | ● team + effectiveness eval | ● all | ● all |
| Courses | ● read catalogue | ● read | ● full | ● full |
| Instructors | ○ | ● read | ● full | ● full |
| Budget | ○ | ○ | ● read | ● full |
| Reports | ○ | ● team scope | ● all | ● all |
| Configuration | ○ | ○ | ○ | ● full |
| Implementation | ○ | ○ | ● read | ● full |

● visible · ○ hidden

### 3.2 CRUD matrix (`ir.model.access.csv`)

| Model | Employee | Manager | Officer | Admin |
|---|---|---|---|---|
| `hr.training.course` | R | R | RWC | RWCU |
| `hr.training.course.category` | R | R | R | RWCU |
| `hr.training.requirement` | R | R | R | RWCU |
| `hr.job.skill` | R | R | R | RWCU |
| `hr.career.path` | R | R | R | RWCU |
| `hr.training.budget(.line)` | — | — | R | RWCU |
| `hr.training.need.campaign` | R | R | RWC | RWCU |
| `hr.training.need` | RWC (own) | RW (team) | RWC | RWCU |
| `hr.training.compliance` | R (own) | R (team) | R | R |
| `hr.training.plan` | — | R | RWC | RWCU |
| `hr.training.session` | R | R | RWC | RWCU |
| `hr.training.enrollment` | R (own) | R (team) | RWC | RWCU |
| `hr.training.certificate` | R (own) | R (team) | RWC | RWCU |
| `hr.training.skill.gap` | R (own) | R (team) | R | R |
| `hr.training.idp(.line)` | RW (own) | RWC (team) | RWC | RWCU |
| `hr.training.evaluation` | RW (own) | RW (team) | RWC | RWCU |
| `hr.training.instructor` | — | R | RWC | RWCU |
| `hr.training.report` | R (own) | R (team) | R | R |

R read · W write · C create · U unlink

### 3.3 Record rules

- **Employee scope** — `[('employee_id.user_id', '=', user.id)]` on need, enrollment,
  certificate, skill gap, IDP, evaluation, compliance.
- **Manager scope** — `['|', ('employee_id.parent_id.user_id','=',user.id),
  ('employee_id.user_id','=',user.id)]`. Optionally extended to the full subordinate tree
  via `child_of` (see **Q9**).
- **Officer / Admin** — unrestricted within `company_ids`.
- **Multi-company** — `company_id` on every root model with the standard
  `[('company_id','in',company_ids)]` rule.

### 3.4 Role-specific dashboards

| Role | Dashboard content |
|---|---|
| **Employee** | *My training* — courses completed this year, hours logged, my certificates with expiry countdown, my open needs and their approval state, my IDP progress ring, my top-3 skill gaps + recommended courses, surveys awaiting my answer |
| **Manager** | *My team* — team compliance % vs. org average, team members with overdue mandatory courses, needs waiting on **my** approval (actionable count), team certificates expiring in 90 days, team skill-gap heat map by employee × skill, team training hours vs. plan |
| **Training Officer** | *Operations* — sessions this week/month, seats filled vs. capacity, needs approved but not yet planned (the work queue), attendance not yet confirmed by instructor, certificates to issue, evaluations pending, plan achievement %, instructor ratings |
| **Admin** | *Organisation* — all six KPIs (A90–A95), budget planned/committed/actual/variance, cost per department and per category, org-wide compliance heat map, YoY trend, data-readiness checklist (A6/A7 completeness) |

Implemented as one OWL dashboard component that resolves its widget set from the user's
highest group — not four separate actions.

---

## 4. Notifications & automation

| Trigger | Action | Req. |
|---|---|---|
| Session confirmed | E-mail enrolled employees (template, ICS attached) | A45 |
| Need submitted | Activity for line manager | A34 |
| Need approved | Activity for training officer to plan it | A34 |
| Session ends | Activity for instructor to confirm attendance | A49 |
| Enrolment passed | Certificate created (see **Q4**) | A52, A54 |
| Certificate nearing expiry | Activity + e-mail, `alert_lead_days` before | A57 |
| Nightly cron | Refresh compliance + skill gaps; raise needs for non-conformity | A36 |
| Nightly cron | Recompute certificate status | A93 |
