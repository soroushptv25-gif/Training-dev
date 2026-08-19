# 02 — Proposed Data Model (Odoo 17)

Target stack: `E:\odoo17` — Odoo 17 + Enterprise, container `odoo17`, port **8169**.
Module technical name: **`hr_training`** · Display name: **Training & Development**.

## Manifest dependencies

```python
'depends': [
    'hr',            # Employees          → hr.employee, hr.job, hr.department
    'hr_skills',     # Skills Management  → hr.skill, hr.skill.type, hr.skill.level,
                     #                      hr.employee.skill, hr.resume.line
    'survey',        # Surveys            → exams, satisfaction, effectiveness, instructor eval
    'mail',          # chatter, activities, e-mail templates, expiry alerts
    'web',
    # 'documents',   # Enterprise — optional, see Q5
]
```

Reused, **not** re-invented: `hr.employee`, `hr.job`, `hr.department`, `hr.skill`,
`hr.skill.type`, `hr.skill.level`, `hr.employee.skill`, `hr.employee.skill.log`,
`hr.resume.line`, `survey.survey`, `survey.user_input`, `res.currency`, `ir.attachment`.

---

## A. Configuration & master data → *Section 1, Section 2*

### `hr.job.skill` — skills required per position  *(A4, A11)*
Odoo 17's `hr_skills` stores skills **per employee only**; there is no job-side requirement.
This model is the missing half that makes gap analysis possible.

| Field | Type | Notes |
|---|---|---|
| `job_id` | Many2one `hr.job` | required, ondelete cascade |
| `skill_id` | Many2one `hr.skill` | required |
| `skill_type_id` | Many2one `hr.skill.type` | required, domain driver |
| `required_level_id` | Many2one `hr.skill.level` | required, domain `skill_type_id` |
| `level_progress` | Integer | related `required_level_id.level_progress`, stored |
| `is_critical` | Boolean | critical competency flag |
| `company_id` | Many2one `res.company` | |

*SQL constraint:* unique `(job_id, skill_id)`.

### `hr.training.course.category` — course taxonomy  *(A20–A23)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | required, translatable |
| `code` | Char | |
| `kind` | Selection | `mandatory` / `refresher` / `individual` / `managerial` / `skill` / `other` |
| `sequence` | Integer | |
| `color` | Integer | kanban colour |
| `default_validity_months` | Integer | seeds certificate expiry |
| `company_id` | Many2one | |

### `hr.training.course` — the course catalogue  *(A17–A27)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | required, translatable |
| `code` | Char | `ir.sequence` `hr.training.course` |
| `active` | Boolean | archiving |
| `category_id` | Many2one `hr.training.course.category` | required |
| `delivery_type` | Selection | `internal` / `external`  ← A17 / A18 |
| `is_mandatory` | Boolean | ← A19 |
| `duration_hours` | Float | ← A24, widget `float_time` |
| `duration_days` | Float | computed from hours ÷ hours-per-day (config) |
| `standard_cost` | Monetary | ← A25 |
| `cost_basis` | Selection | `per_participant` / `per_session` |
| `currency_id` | Many2one `res.currency` | default company |
| `instructor_ids` | Many2many `hr.training.instructor` | ← A26 |
| `institute_id` | Many2one `res.partner` | external provider, ← A26 |
| `skill_ids` | Many2many `hr.skill` | skills the course develops |
| `target_level_id` | Many2one `hr.skill.level` | level reached on pass |
| `validity_months` | Integer | 0 = never expires → drives certificate expiry |
| `pass_mark` | Float | default 60 |
| `max_score` | Float | default 100 |
| `exam_survey_id` | Many2one `survey.survey` | ← A67 |
| `satisfaction_survey_id` | Many2one `survey.survey` | ← A70 |
| `effectiveness_survey_id` | Many2one `survey.survey` | ← A68 |
| `instructor_survey_id` | Many2one `survey.survey` | ← A69 |
| `attachment_ids` | Many2many `ir.attachment` | course material, ← A27 |
| `description` | Html | |
| `job_ids` | Many2many `hr.job` | computed from requirements, for filtering |
| `session_count`, `enrolled_count`, `certified_count` | Integer | computed |
| `state` | Selection | `draft` / `available` / `archived` |
| `company_id` | Many2one | |

### `hr.training.requirement` — training matrix by position  *(A10, A11, A19)*
The heart of compliance: *which job must take which course, how often.*

| Field | Type | Notes |
|---|---|---|
| `job_id` | Many2one `hr.job` | required |
| `course_id` | Many2one `hr.training.course` | required |
| `department_id` | Many2one `hr.department` | optional narrowing |
| `is_mandatory` | Boolean | default True |
| `periodicity_months` | Integer | 0 = one-off; >0 = recurring refresher |
| `grace_days` | Integer | days after due before "overdue" |
| `due_within_days_of_hire` | Integer | onboarding requirement |
| `company_id` | Many2one | |

*SQL constraint:* unique `(job_id, course_id, department_id)`.
Presented as an editable **matrix pivot** (rows = jobs, cols = courses) — see UI doc.

### `hr.career.path` — career-development path  *(A8)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | required |
| `from_job_id` / `to_job_id` | Many2one `hr.job` | required |
| `min_years_in_role` | Float | |
| `required_course_ids` | Many2many `hr.training.course` | |
| `required_skill_ids` | One2many `hr.career.path.skill` | skill + min level |
| `sequence`, `active` | | |

### Settings — `res.config.settings` extension  *(A9)*
`training_department_id`, `hours_per_training_day`, `certificate_alert_lead_days` (default 60),
`certificate_alert_recipients` (employee / manager / officer, multi),
`need_approval_flow` (see Q9), `fiscal_year_start_month`, `default_currency_id`.

---

## B. Budget → *Training Budget section*

### `hr.training.budget`  *(A13–A15)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | e.g. "Training Budget 2026" |
| `date_from` / `date_to` | Date | required, fiscal year |
| `company_id` | Many2one | |
| `planned_amount` | Monetary | sum of lines |
| `committed_amount` | Monetary | computed — confirmed sessions not yet done |
| `actual_amount` | Monetary | computed — cost of `done` enrolments |
| `variance_amount` | Monetary | `planned - actual`, stored computed ← A14 |
| `variance_pct` | Float | ← A15 |
| `consumption_pct` | Float | `actual ÷ planned`, gauge widget |
| `line_ids` | One2many | |
| `plan_ids` | One2many `hr.training.plan` | |
| `state` | Selection | `draft` / `confirmed` / `closed` |

### `hr.training.budget.line`
`budget_id`, `department_id`, `category_id`, `period` (Q1–Q4 / month), `planned_amount`,
`actual_amount` (computed), `variance_amount`, `variance_pct`.

---

## C. Needs assessment → *Section 3*

### `hr.training.need.campaign` — annual needs assessment  *(A29)*
`name`, `year`, `date_from`, `date_to`, `department_ids`, `source` default,
`state` (`draft`/`open`/`review`/`closed`), computed `need_count`, `submitted_count`,
`approved_count`, `response_rate`.

### `hr.training.need` — one training need  *(A30–A36)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | sequence `TN/2026/0001` |
| `campaign_id` | Many2one `hr.training.need.campaign` | |
| `employee_id` | Many2one `hr.employee` | required |
| `department_id` / `job_id` | Many2one | related, stored |
| `manager_id` | Many2one `hr.employee` | related `employee_id.parent_id`, stored |
| `source` | Selection | `annual` A29 · `competency` A30 · `performance` A31 · `position` A32 · `adhoc` A35 · `nonconformity` A36 |
| `course_id` | Many2one `hr.training.course` | requested course |
| `skill_id` + `target_level_id` | Many2one | need expressed as a skill |
| `priority` | Selection | `0` low / `1` medium / `2` high |
| `justification` | Text | |
| `requested_date` | Date | |
| `state` | Selection | `draft` → `submitted` → `manager_approved` → `officer_approved` → `planned` → `done` · `rejected` |
| `approved_by_manager_id`, `manager_approval_date` | | ← A34 |
| `approved_by_officer_id`, `officer_approval_date` | | |
| `rejection_reason` | Text | |
| `session_id` | Many2one `hr.training.session` | set when planned |
| `enrollment_id` | Many2one `hr.training.enrollment` | |

Inherits `mail.thread`, `mail.activity.mixin`.

### `hr.training.compliance` — automatic non-conformity control  *(A36, A92)*
Materialised (stored, cron-refreshed) so it can be filtered, grouped and dashboarded.
One row per `(employee, requirement)`.

| Field | Type | Notes |
|---|---|---|
| `employee_id`, `job_id`, `department_id` | Many2one | |
| `requirement_id`, `course_id` | Many2one | |
| `last_completion_date` | Date | latest passed enrolment |
| `due_date` | Date | last completion + periodicity, or hire + onboarding days |
| `status` | Selection | `compliant` / `due_soon` / `overdue` / `never_taken` |
| `days_overdue` | Integer | |

Refreshed by `ir.cron` (nightly) **and** on enrolment completion / job change.
An `overdue` / `never_taken` row auto-creates a `hr.training.need` with `source = nonconformity`.

---

## D. Plan & sessions → *Section 4*

### `hr.training.plan`  *(A38, A39, A91)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | |
| `plan_type` | Selection | `annual` A38 / `monthly` A39 |
| `year` | Integer · `month` | Selection 1–12 (monthly only) |
| `date_from` / `date_to` | Date | computed from year/month, editable |
| `department_id`, `company_id` | Many2one | |
| `budget_id` | Many2one `hr.training.budget` | |
| `session_ids` | One2many | |
| `planned_cost` / `actual_cost` | Monetary | computed |
| `planned_session_count` / `done_session_count` | Integer | computed |
| `achievement_pct` | Float | done ÷ planned ← A91 |
| `state` | Selection | `draft` → `confirmed` → `in_progress` → `done` · `cancelled` |

### `hr.training.session` — a scheduled run of a course  *(A40–A45)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | sequence `TS/2026/0001` |
| `course_id` | Many2one | required |
| `plan_id` | Many2one `hr.training.plan` | |
| `instructor_id` | Many2one `hr.training.instructor` | ← A43 |
| `institute_id` | Many2one `res.partner` | external provider |
| `date_start` / `date_end` | Datetime | required ← A42 |
| `duration_hours` | Float | default from course |
| `location` | Char · `venue_partner_id` Many2one `res.partner` | ← A42 |
| `capacity` | Integer | ← A41 |
| `seats_taken` / `seats_available` | Integer | computed |
| `seats_pct` | Float | progressbar widget |
| `cost_basis` | Selection | `per_participant` / `per_session` |
| `unit_cost` | Monetary | ← A44 |
| `total_cost` | Monetary | computed |
| `enrollment_ids` | One2many `hr.training.enrollment` | ← A40 |
| `attendance_confirmed` | Boolean | ← A49 |
| `confirmed_by_id` / `confirm_date` | | instructor sign-off |
| `state` | Selection | `draft` → `confirmed` → `in_progress` → `done` · `cancelled` |
| `notification_sent` | Boolean | ← A45, mail template + `action_notify_attendees()` |

Constraint: `seats_taken <= capacity` when capacity > 0; `date_end > date_start`.
Inherits `mail.thread`, `mail.activity.mixin`.

---

## E. Attendance & results → *Section 5*

### `hr.training.enrollment` — one employee on one session  *(A40, A47–A52)*
| Field | Type | Notes |
|---|---|---|
| `session_id` | Many2one | required, cascade |
| `employee_id` | Many2one `hr.employee` | required |
| `department_id` / `job_id` / `manager_id` | Many2one | related, stored |
| `course_id` | Many2one | related `session_id.course_id`, stored |
| `need_id` | Many2one `hr.training.need` | origin |
| `attendance_status` | Selection | `pending` / `present` A47 / `absent` A48 / `partial` |
| `attended_hours` | Float | |
| `attendance_pct` | Float | attended ÷ session hours |
| `absence_reason` | Text | ← A48 |
| `instructor_confirmed` | Boolean | ← A49 |
| `score` | Float | ← A50 |
| `result` | Selection | `pending` / `passed` / `failed` ← A51, computed vs `pass_mark`, overridable |
| `certificate_id` | Many2one `hr.training.certificate` | ← A52 |
| `cost` | Monetary | allocated share of session cost |
| `exam_input_id`, `satisfaction_input_id` | Many2one `survey.user_input` | |
| `state` | Selection | `draft` → `registered` → `confirmed` → `attended` → `completed` · `cancelled` |

*SQL constraint:* unique `(session_id, employee_id)`.

### `hr.training.attendance.line` — per-day attendance *(optional, see Q10)*
`enrollment_id`, `date`, `hours`, `present` (bool), `note`.
Needed only if multi-day courses must be tracked day by day.

---

## F. Certificates → *Section 6*

### `hr.training.certificate`  *(A54–A59, A93)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | sequence `CERT/2026/0001` |
| `employee_id` | Many2one | required |
| `course_id`, `session_id`, `enrollment_id` | Many2one | |
| `issue_date` | Date | ← A55, default today |
| `expiry_date` | Date | ← A56, computed `issue_date + course.validity_months`, editable |
| `has_expiry` | Boolean | |
| `issuer` | Char · `institute_id` Many2one `res.partner` | |
| `certificate_file` | Binary + `certificate_filename` | ← A58 |
| `attachment_ids` | Many2many `ir.attachment` | |
| `status` | Selection | `valid` / `expiring_soon` / `expired` / `revoked` ← computed + cron |
| `days_to_expiry` | Integer | computed |
| `resume_line_id` | Many2one `hr.resume.line` | ← A59, auto-created so it appears on the employee's Resume tab |
| `alert_sent` | Boolean | expiry alert dedupe ← A57 |

`ir.cron` recomputes `status` daily and raises `mail.activity` + e-mail
`certificate_alert_lead_days` before `expiry_date` ← A57.

---

## G. Skills, gaps & IDP → *Section 7*

- **A61, A62** → reuse `hr.employee.skill` as-is (skill + level already exist).
  Extend with `source` (`manual` / `training`) and `certificate_id` so a passed course can raise a level.
- **A65** → reuse `hr.employee.skill.log` (already records level over time) + a progress graph view.

### `hr.training.skill.gap` — skill gap  *(A63, A84)*
Stored, cron-refreshed; one row per `(employee, required skill)`.

| Field | Type | Notes |
|---|---|---|
| `employee_id`, `job_id`, `department_id` | Many2one | |
| `skill_id`, `skill_type_id` | Many2one | |
| `required_level_id` / `required_progress` | | from `hr.job.skill` |
| `current_level_id` / `current_progress` | | from `hr.employee.skill` |
| `gap_progress` | Integer | `required - current`, ≤0 = met |
| `gap_status` | Selection | `met` / `partial` / `missing` |
| `is_critical` | Boolean | related |
| `recommended_course_ids` | Many2many `hr.training.course` | computed — courses whose `skill_ids` cover the gap |

### `hr.training.idp` — Individual Development Plan  *(A64)*
`name`, `employee_id`, `manager_id`, `year`, `date_from`, `date_to`, `objective` (Html),
`line_ids`, `progress` (computed %), `state` (`draft`/`confirmed`/`in_progress`/`done`/`cancelled`).
Inherits `mail.thread`.

### `hr.training.idp.line`
`idp_id`, `skill_id`, `current_level_id`, `target_level_id`, `course_id`, `target_date`,
`progress` (%), `status` (`not_started`/`in_progress`/`achieved`/`dropped`), `note`.

---

## H. Evaluation → *Section 8*

Built on `survey` (the spreadsheet names it explicitly). A thin bridge model records
*which* survey response belongs to *which* session/enrolment/instructor.

### `hr.training.evaluation`  *(A67–A71)*
| Field | Type | Notes |
|---|---|---|
| `eval_type` | Selection | `exam` A67 / `effectiveness` A68 / `instructor` A69 / `satisfaction` A70 |
| `session_id`, `enrollment_id`, `employee_id`, `instructor_id` | Many2one | |
| `survey_id`, `user_input_id` | Many2one | |
| `evaluator_id` | Many2one `res.users` | employee, manager or instructor depending on type |
| `eval_date` | Date | effectiveness is evaluated N days *after* the course |
| `score` | Float · `score_pct` Float | from `user_input_id.scoring_percentage` |
| `rating` | Selection 1–5 | quick rating when no survey is used |
| `comment` | Text | |
| `state` | Selection | `pending` / `sent` / `done` / `expired` |

`hr.training.session.action_send_evaluations()` creates the pending rows and mails the
survey links; results roll up to session, course and instructor. ← A71

---

## I. Instructors → *Instructor Management section*

### `hr.training.instructor`  *(A73–A75)*
| Field | Type | Notes |
|---|---|---|
| `name` | Char | required |
| `instructor_type` | Selection | `internal` A73 / `external` A74 |
| `employee_id` | Many2one `hr.employee` | internal |
| `partner_id` | Many2one `res.partner` | external |
| `institute_id` | Many2one `res.partner` | |
| `email`, `phone` | Char | related/editable |
| `specialty_skill_ids` | Many2many `hr.skill` | |
| `course_ids` | Many2many `hr.training.course` | |
| `hourly_rate` | Monetary | |
| `rating_avg` | Float | computed from `hr.training.evaluation` type `instructor` ← A75 |
| `rating_count`, `session_count`, `total_hours` | Integer/Float | computed |
| `cv_attachment_ids` | Many2many `ir.attachment` | |
| `active` | Boolean | |

---

## J. Reporting → *Section 9 & Dashboard*

### `hr.training.report` — SQL view (`_auto = False`)
One row per enrolment, denormalised for fast pivot/graph. Dimensions: employee, department,
job, course, category, delivery type, instructor, plan, budget, year, month.
Measures: `attended_hours`, `cost`, `score`, `passed_count`, `enrolled_count`.

Powers **A82** (completed courses), **A86** (by position), **A87** (by employee),
**A88** (costs), and dashboard **A90**, **A94**.

**A83** (mandatory courses) & **A92** → `hr.training.compliance` pivot.
**A84** → `hr.training.skill.gap` pivot.
**A85** & **A93** → `hr.training.certificate` grouped by `status`.
**A91** → `hr.training.plan.achievement_pct`.
**A95** → `hr.training.evaluation` type `effectiveness`, average `score_pct`.

All seven reports ship as saved **pivot + graph + list** actions with pre-set filters,
plus XLSX export (standard Odoo) and a QWeb PDF for the certificate.

---

## Model count summary

| Group | New models |
|---|---|
| Config & master data | `hr.job.skill`, `hr.training.course.category`, `hr.training.course`, `hr.training.requirement`, `hr.career.path`, `hr.career.path.skill` |
| Budget | `hr.training.budget`, `hr.training.budget.line` |
| Needs | `hr.training.need.campaign`, `hr.training.need`, `hr.training.compliance` |
| Plan | `hr.training.plan`, `hr.training.session` |
| Attendance | `hr.training.enrollment`, `hr.training.attendance.line`* |
| Certificates | `hr.training.certificate` |
| Skills | `hr.training.skill.gap`, `hr.training.idp`, `hr.training.idp.line` |
| Evaluation | `hr.training.evaluation` |
| Instructors | `hr.training.instructor` |
| Reporting | `hr.training.report` (SQL view) |
| **Total** | **21 models** (+1 optional*) |

Extended existing models: `hr.employee`, `hr.job`, `hr.department`, `hr.employee.skill`,
`res.config.settings`.
