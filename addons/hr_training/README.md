# Training & Development (`hr_training`)

An Odoo 17 application for running corporate training end to end: what people need,
what you schedule, who turned up, what they scored, what certificate they hold, and
what it all cost.

Built from `smith.xlsx` — a Persian requirements sheet, translated and mapped row by row
in [docs/01](docs/01-requirements-translation.md) and
[docs/smith-implementation-map.xlsx](docs/smith-implementation-map.xlsx).

**Online learning (LMS) is deliberately out of scope.** No course player, no online exams,
no learning paths.

---

## 1. The shape of it

Everything lives in one place: **Training → Workspace**. That is a single page with its own
left sidebar carrying every section of the module. The top menu bar holds only *Workspace*,
*Request Training* and *Configuration*, so the two navigations never compete.

Each sidebar tab is a card view of the same records the list views hold, and every tab has
an **Open in list** button (top right) that drops you into the full Odoo list for filtering,
grouping, mass edit and XLSX export.

The sidebar adapts to your role: a tab you are not allowed to read is never offered.

---

## 2. Getting started in five minutes

The order matters — the later steps compute from the earlier ones.

| # | Do this | Where |
|---|---|---|
| 1 | Check what is missing | **Workspace → Configuration → Data readiness** |
| 2 | Define the competency scale | Configuration → Skill Types and Levels |
| 3 | Say which skills each position needs | Configuration → Job Skill Profiles |
| 4 | Say which courses each position must take, and how often | Configuration → **Training Matrix** |
| 5 | Add courses | Workspace → Courses → Open in list → New |
| 6 | Add instructors | Workspace → Instructors |
| 7 | Set the year's budget | Workspace → Budget |

**The Training Matrix is the engine.** A line says *position X must take course Y, repeating
every N months*. From it the module works out, for every employee, whether they are
compliant, due soon, overdue or have never taken it — and raises the training need by itself.

Nothing computes until steps 3 and 4 exist. If the Skills tab or the coverage KPI looks
empty, that is why.

---

## 3. The main flow, end to end

```
manager requests  →  officer approves  →  officer schedules  →  attendance
      │                                        │                    │
      │                                        │                    ├─ certificate issued
      │                                        │                    ├─ skill level credited
      │                                        │                    ├─ compliance refreshed
      │                                        │                    └─ evaluations sent
      └─ or the system raises the need itself, from the Training Matrix
```

### 3.1 A manager asks for training

**Training → Request Training** (managers only) — type to search the catalogue, then type to
search your people. The employee dropdown is scoped to your own reporting tree, so a hundred
employees do not get in the way of finding the three you mean.

**There is no manager approval stage on these.** You are the requester, so the request goes
straight to the training officer, who is the only approver. Requests an employee files for
themselves still go through you first.

Anyone already holding an open request for that course is listed and skipped, so asking twice
does not create duplicates.

You can also raise them one at a time from **Workspace → Needs → New**, and employees can
file their own from their Dashboard.

### 3.2 The system asks by itself

Every night the module crosses the Training Matrix with completion history. Anything overdue
or never taken raises a need with source *Training non-conformity*, at high priority. See
**Workspace → Needs → Compliance**.

### 3.3 Approval

Employee-raised: `Submit → Manager Approved → Officer Approved → Planned → Done`
Manager-raised: `Submit → Officer Approved → Planned → Done`

A manager approves from **Needs → To Approve** or the *Waiting for my approval* panel on their
Dashboard. On a manager-raised request the manager stage disappears from the status bar
entirely and the officer can approve straight from Submitted.

### 3.4 The officer schedules it

From **Needs**, select the officer-approved requests and press **Plan Training**. That opens the
enrolment wizard already carrying those employees. Tick *Create a New Session* and you set in
one step:

- **date, time and location**
- **instructor** (or the training institute, for external courses)
- **capacity** — enrolling past it is blocked
- **cost** per participant or per session — the session total is your estimated budget, and it
  rolls straight into Budget → Actual once delivered

Confirming the session e-mails every participant. The needs move to *Planned* and link to the
enrolment, so the request closes itself.

### 3.5 Attendance and results

Open the session's **Participants** tab and mark the whole cohort inline: present / partial /
absent, absence reason, score. The result derives from the course pass mark and can be
overridden. The instructor signs the sheet with **Confirm Attendance**.

Then **Close Session** — the single click that fires everything downstream:

- a **certificate** is issued to everyone who passed, with an expiry date from the course's
  validity, and a line written to their Employee → Resume tab
- their **skill level** is raised to the level the course grants
- **compliance** and **skill gaps** are recalculated
- **evaluations** can be sent

### 3.6 Mandatory focus

While an employee owes mandatory training — an open request or an unfinished enrolment for a
mandatory course — **the catalogue narrows to just that**. They see the obligation and nothing
else until it is dealt with.

It is enforced on the model, so it holds in the workspace, the list views and any search.
Managers, officers and admins always see the whole catalogue; they have to plan against it.
Turn it off under **Configuration → Settings → Focus on Mandatory Training**.

---

## 4. The tabs

| Tab | What it holds | Who sees it |
|---|---|---|
| **Dashboard** | Six KPIs, then panels that change with your role | everyone |
| **Needs** | Requests, assessment campaigns, and the compliance list | everyone |
| **Plans** | Annual and monthly training plans, with achievement % | manager + |
| **Sessions** | Compact month calendar — click a day to see its sessions | everyone |
| **Attendance** | The editable cohort sheet, rates, sign-off queue | everyone |
| **Certificates** | Valid / expiring / expired / revoked, with expiry feed | everyone |
| **Skills** | Gaps against the position profile, and development plans | everyone |
| **Evaluations** | Average score by type, and what is waiting on you | everyone |
| **Courses** | The catalogue as cards | everyone |
| **Instructors** | Internal and external pools, with ratings | manager + |
| **Budget** | Planned / committed / actual / variance, spend breakdowns | officer + |
| **Reports** | The seven HR reports, each a saved chart | manager + |
| **Implementation** | UAT and go-live checklist | officer + |
| **Configuration** | Master data and the data-readiness meter | admin |

### The six dashboard KPIs

`Hours / Capita` · `Plan Achievement` · `Mandatory Coverage` · `Certificate Expiry` ·
`Cost / Person` · `Effectiveness Rate` — each with a trend against last year, and clickable
through to the data behind it.

Below them the panels change with your role:

- **Employee** — my upcoming courses, my certificates, my skill gaps, my requests, my IDP
- **Manager** — approvals waiting on me, overdue mandatory training in my team, expiring
  certificates, a team compliance strip
- **Training Officer** — sessions this week, needs to plan, attendance to confirm, evaluations
  pending
- **Admin** — budget position, spend by department and category, compliance split, data readiness

### The seven reports

Completed Courses · Mandatory Courses · Skill Gaps · Certificate Status · Training by Position ·
Training by Employee · Training Costs. Each opens as a chart, with pivot and list on the view
switcher, and exports to XLSX.

---

## 5. Roles

Set on the user form under **Training**. Each level implies the one below it.

| Role | Sees and does |
|---|---|
| **Employee** | Own records only. Files requests, answers evaluations, sees own certificates and gaps. |
| **Manager** | Their whole reporting tree. Requests training for the team and approves what the team files. |
| **Training Officer** | Everything operational: courses, sessions, attendance, certificates, instructors, budget (read). |
| **Administrator** | The above plus configuration and budget editing. |

Scoping is by record rule, not just menus — a manager sees their subordinate tree via
`child_of`, an employee only rows where they are the employee.

### Test users

Three users exist in `hr_training_demo`, with a real reporting line
(Emma and Sam report to Marcus):

| Login | Name | Role | Position |
|---|---|---|---|
| `t.officer` | Olivia Officer | Training Officer | Training Officer |
| `t.manager` | Marcus Manager | Manager | Operations Manager |
| `t.employee` | Emma Employee | Employee | Operations Technician |

They have **no password set** — set one per user under
*Settings → Users & Companies → Users → (user) → Action → Change Password*.

---

## 6. Configuration

**Training → Configuration**

| Screen | Purpose |
|---|---|
| Settings | Training department, alert lead times, approval flow, mandatory focus |
| Job Skill Profiles | Which skills each position needs, and at what level |
| Training Matrix | Which courses each position must take, and how often |
| Course Categories | Mandatory / refresher / individual / managerial / skill |
| Career Paths | From one position to the next, and what the move requires |
| Skill Types and Levels | The competency scale (seeded Novice 20% → Expert 100%) |

### Settings worth knowing

| Setting | Default | Effect |
|---|---|---|
| Issue Certificates Automatically | on | Certificate created the moment someone passes |
| Certificate Alert Lead Time | 60 days | How far ahead expiry is flagged |
| Certificate Alert Recipients | employee, manager, officer | Who gets the alert |
| Compliance Warning Lead Time | 30 days | When a requirement starts showing as *due soon* |
| Effectiveness Evaluation Delay | 60 days | How long after a course the manager is asked |
| Training Officer Approval Required | on | Off sends a manager approval straight to planning |
| Focus on Mandatory Training | on | Hides the catalogue while mandatory training is owed |

---

## 7. What happens on its own

| When | What |
|---|---|
| Session confirmed | Invitation e-mail to every participant |
| Session closed | Certificates issued, skills credited, compliance and gaps refreshed |
| Nightly | Compliance rebuilt, non-conformity needs raised, certificate status recomputed, expiry alerts sent |
| Every 6 hours | Survey answers pulled back into the evaluations |

E-mail needs an outgoing mail server configured; without one, messages queue. The Odoo
*activities* raised alongside them work regardless.

---

## 8. Under the hood

22 models. The three decisions worth knowing before you change anything:

**`hr.job.skill` is the missing half.** Odoo's Skills Management stores skills per *employee*
only — there is no job-side requirement, so nothing to compare against. This model supplies it,
and without it no skill gap can be computed.

**Compliance and skill gaps are materialised, not computed on read.**
`hr.training.compliance` and `hr.training.skill.gap` are real tables, cron-refreshed and also
refreshed on enrolment completion and job change. They have to be filterable, groupable and
dashboardable, which a non-stored compute cannot do.

**Budget actuals are the opposite — never stored.** They aggregate enrolments, which are outside
the budget's dependency graph, so a stored value would go stale the moment a course completed.

Reporting runs off `hr.training.report`, a SQL view with one row per enrolment.

---

## 9. Running it

Stack: `E:\odoo17` (docker compose, project `odoo17`), container `odoo17`, web on
**http://localhost:8169**, database `hr_training_demo`.

Restart after changing views or Python:

```bash
docker restart odoo17
```

Run the test suite (19 tests):

```bash
docker exec odoo17 odoo -c /etc/odoo/odoo.conf -d hr_training_demo -u hr_training --test-enable --test-tags /hr_training --stop-after-init
```

Sample data — 5 of each master record plus enough transactions to make every tab meaningful —
is generated by `hr.training.demo.generate()`. It is idempotent, and pushes records through the
real workflow so certificates, compliance and the analysis view are genuinely derived. Odoo only
loads demo files on **install**, not upgrade; to load it into an existing database, run that
method in `odoo shell` and commit.

---

## 10. Documentation

| File | Contents |
|---|---|
| [docs/01-requirements-translation.md](docs/01-requirements-translation.md) | All 109 spreadsheet rows, Persian → English |
| [docs/02-data-model.md](docs/02-data-model.md) | Every model and field, mapped to its requirement |
| [docs/03-ui-navigation-and-rbac.md](docs/03-ui-navigation-and-rbac.md) | Tabs, roles, CRUD matrix, record rules |
| [docs/04-open-questions.md](docs/04-open-questions.md) | The 12 questions asked, the answers given, and 8 things the sheet never specified |
| [docs/05-user-guide.md](docs/05-user-guide.md) | Where to do each thing, requirement by requirement |
| [docs/smith-implementation-map.xlsx](docs/smith-implementation-map.xlsx) | The original sheet with a "Where in the module" column on all 108 rows |

---

## 11. Known limits

- **No LMS**, by instruction.
- **English UI.** Strings pass through `_()`, so a Persian `.po` drops in later; no RTL work and
  no Jalali dates were built.
- **Backend only** — no `/my/training` portal.
- **Surveys must be authored** before the Evaluation tab does anything; the module links to
  `survey.survey` records but ships none.
- **"Training unit structure"** (requirement A9) is a single setting naming a department, not an
  org model.

---

## 12. Running it with Docker

The repository root is a ready-to-run workspace: `docker-compose.yml` and the
config templates sit there, and this module is already at `addons/hr_training`,
where Odoo expects it. Clone, copy the two `.example` files, `docker compose
up -d`.

See the [workspace README](../../README.md) for the full quick start.
Odoo comes up on **http://localhost:8169**.

Credentials are not committed: the compose file reads the database user and
password from `.env`, and the real `odoo.conf` is gitignored. Odoo Enterprise is
licensed and is not distributed here; the module needs only Community modules.
