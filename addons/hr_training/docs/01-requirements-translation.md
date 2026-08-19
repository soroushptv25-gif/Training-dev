# 01 — Requirements Translation (`smith.xlsx` → English)

Source: `C:\Users\sorou\Downloads\smith.xlsx`, single sheet `Sheet1`, single column `A`, rows 1–109.
Original language: **Persian (Farsi)**.

## Legend — how the spreadsheet encodes structure

| Fill | Hex | Rows | Meaning (as read) |
|---|---|---|---|
| Green | `FF92D050` | 15 rows | **Section header ("green line")** → one navigation tab each |
| Yellow | `FFFFFF00` | 76 rows | Highlighted line item — treated as **in scope / to be built** |
| No fill | — | 17 rows | Line item **without** highlight — see open question Q1 |
| Theme accent | row 1 | 1 row | Document title: *Training & Development* |

15 green lines: 11 are numbered `۱`–`۱۱` (1–11); 4 are unnumbered
(*Training Budget*, *Instructor Management*, *Online Training (LMS)*, *Training Dashboard*).

Parenthetical hints in the green lines (`Employees`, `Documents`, `Skills Management`, `Surveys`)
name the **standard Odoo modules** each section is expected to build on.

---

## Section 1 — Pre-Implementation Requirements
`A2` · `۱ پیش‌نیازهای استقرار Pre-Implementation Requirements`

| Row | Persian | English | Fill |
|---|---|---|---|
| A3 | تعریف شایستگی‌های شغلی در Skills Management | Define job competencies in Skills Management | — |
| A4 | تعریف مهارت‌های موردنیاز هر سمت | Define the skills required for each position | — |
| A5 | تعریف سطوح مهارت | Define skill levels | yellow |
| A6 | تکمیل اطلاعات پرسنلی در Employees | Complete personnel data in Employees | — |
| A7 | اتصال مدارک آموزشی به پروفایل کارکنان | Attach educational/training credentials to employee profiles | — |
| A8 | تعریف مسیر توسعه شغلی | Define the career-development path | — |
| A9 | تعریف ساختار واحد آموزش | Define the structure of the Training unit | — |
| A10 | تعریف ماتریس آموزش بر اساس سمت | Define the training matrix by position | yellow |
| A11 | تعیین دوره‌های الزامی هر شغل | Determine the mandatory courses for each job | — |

## Section — Training Budget
`A12` · `بودجه آموزش`

| Row | Persian | English | Fill |
|---|---|---|---|
| A13 | بودجه سالانه آموزش | Annual training budget | yellow |
| A14 | مقایسه بودجه و هزینه واقعی | Budget vs. actual-cost comparison | yellow |
| A15 | گزارش انحراف بودجه | Budget-variance report | yellow |

## Section 2 — Course Definition (Employees + Documents)
`A16` · `۲ تعریف دوره‌ها (Employees + Documents`

| Row | Persian | English | Fill |
|---|---|---|---|
| A17 | تعریف دوره‌های آموزشی داخلی | Define internal training courses | yellow |
| A18 | تعریف دوره‌های آموزشی خارجی | Define external training courses | yellow |
| A19 | تعریف دوره‌های الزامی برای هر سمت | Define mandatory courses for each position | — |
| A20 | تعریف دوره‌های بازآموزی | Define refresher (re-training) courses | yellow |
| A21 | تعریف دوره‌های توسعه فردی | Define individual-development courses | yellow |
| A22 | تعریف دوره‌های مدیریتی | Define managerial courses | yellow |
| A23 | تعریف دوره‌های مهارتی | Define skill-based courses | yellow |
| A24 | تعریف مدت زمان دوره | Define course duration | yellow |
| A25 | تعریف هزینه دوره | Define course cost | yellow |
| A26 | تعریف مدرس یا مؤسسه آموزشی | Define the instructor or training institute | yellow |
| A27 | بارگذاری فایل دوره | Upload course file / material | yellow |

## Section 3 — Training Needs Assessment (Skills Management)
`A28` · `۳ مدیریت نیازسنجی آموزشی (Skills Management`

| Row | Persian | English | Fill |
|---|---|---|---|
| A29 | تعریف نیازسنجی سالانه | Define the annual needs assessment | yellow |
| A30 | تعریف نیازسنجی بر اساس شایستگی | Define competency-based needs assessment | yellow |
| A31 | تعریف نیازسنجی بر اساس عملکرد | Define performance-based needs assessment | yellow |
| A32 | تعریف نیازسنجی بر اساس سمت | Define position-based needs assessment | yellow |
| A33 | ثبت نیازهای آموزشی کارکنان | Record employees' training needs | yellow |
| A34 | تأیید نیازهای آموزشی توسط مدیران | Approval of training needs by managers | yellow |
| A35 | تعریف نیازهای آموزش موردی | Define ad-hoc (case-by-case) training needs | yellow |
| A36 | کنترل خودکار عدم انطباق آموزشی | Automatic detection of training non-conformity | yellow |

## Section 4 — Training Plan Management (Employees)
`A37` · `۴ مدیریت برنامه آموزشی (Employees`

| Row | Persian | English | Fill |
|---|---|---|---|
| A38 | ایجاد برنامه آموزشی سالانه | Create the annual training plan | yellow |
| A39 | ایجاد برنامه آموزشی ماهانه | Create the monthly training plan | yellow |
| A40 | تخصیص کارکنان به دوره‌ها | Assign employees to courses | yellow |
| A41 | ثبت ظرفیت دوره | Record course capacity | yellow |
| A42 | ثبت زمان و مکان دوره | Record course date/time and location | yellow |
| A43 | ثبت مدرس دوره | Record the course instructor | yellow |
| A44 | ثبت هزینه دوره | Record the course cost | yellow |
| A45 | ارسال اطلاع‌رسانی به کارکنان | Send notifications to employees | yellow |

## Section 5 — Course Attendance Management (Employees)
`A46` · `۵ مدیریت حضور در دوره‌ها (Employees`

| Row | Persian | English | Fill |
|---|---|---|---|
| A47 | ثبت حضور کارکنان در دوره | Record employee attendance in the course | yellow |
| A48 | ثبت غیبت کارکنان | Record employee absence | yellow |
| A49 | ثبت تأیید حضور توسط مدرس | Record attendance confirmation by the instructor | yellow |
| A50 | ثبت نمره یا ارزیابی پایانی | Record the final score or assessment | yellow |
| A51 | ثبت وضعیت قبولی یا مردودی | Record pass/fail status | yellow |
| A52 | بارگذاری گواهی پایان دوره | Upload the course-completion certificate | yellow |

## Section 6 — Certificate Management (Employees)
`A53` · `۶ مدیریت گواهی‌نامه‌ها (Employees`

| Row | Persian | English | Fill |
|---|---|---|---|
| A54 | ثبت گواهی پایان دوره | Record the course-completion certificate | yellow |
| A55 | ثبت تاریخ صدور | Record the issue date | yellow |
| A56 | ثبت تاریخ انقضا | Record the expiry date | yellow |
| A57 | هشدار انقضای گواهی | Certificate-expiry alert | yellow |
| A58 | بارگذاری فایل گواهی | Upload the certificate file | yellow |
| A59 | اتصال گواهی به پروفایل کارکنان | Link the certificate to the employee profile | yellow |

## Section 7 — Skills & Competency Management (Skills Management)
`A60` · `۷ مدیریت مهارت‌ها و شایستگی‌ها (Skills Management`

| Row | Persian | English | Fill |
|---|---|---|---|
| A61 | ثبت مهارت‌های فردی | Record individual skills | yellow |
| A62 | ثبت سطح مهارت | Record skill level | yellow |
| A63 | ثبت شکاف مهارتی | Record the skill gap | yellow |
| A64 | تعریف برنامه توسعه فردی (IDP | Define the Individual Development Plan (IDP) | yellow |
| A65 | پایش پیشرفت مهارتی کارکنان | Monitor employees' skill progress | yellow |

## Section 8 — Course Evaluation (Surveys)
`A66` · `۸ ارزیابی دوره‌ها (Surveys`

| Row | Persian | English | Fill |
|---|---|---|---|
| A67 | تعریف آزمون پایان دوره | Define the end-of-course exam | — |
| A68 | تعریف ارزیابی اثربخشی دوره | Define the course-effectiveness evaluation | — |
| A69 | تعریف ارزیابی مدرس | Define the instructor evaluation | — |
| A70 | تعریف نظرسنجی رضایت از دوره | Define the course-satisfaction survey | — |
| A71 | تحلیل نتایج نظرسنجی | Analyse the survey results | — |

## Section — Instructor Management
`A72` · `مدیریت مدرسین`

| Row | Persian | English | Fill |
|---|---|---|---|
| A73 | ایجاد بانک مدرسین داخلی | Build the internal instructor pool | yellow |
| A74 | ایجاد بانک مدرسین خارجی | Build the external instructor pool | yellow |
| A75 | رتبه بندی مدرس | Instructor rating / ranking | yellow |

## Section — Online Training (LMS) — ❌ OUT OF SCOPE
`A76` · `آموزش‌های آنلاین (LMS)`

Excluded by explicit instruction. Recorded here only for completeness.

| Row | Persian | English | Fill |
|---|---|---|---|
| A77 | دوره‌های آنلاین | Online courses | yellow |
| A78 | آزمون آنلاین | Online exams | yellow |
| A79 | صدور خودکار گواهی | Automatic certificate issuance | yellow |
| A80 | ایجاد مسیر یادگیری (Learning Path) | Create a Learning Path | yellow |

> ⚠️ `A79` (*automatic certificate issuance*) is filed under LMS but is not an LMS feature —
> it is the natural end of the attendance → pass → certificate chain in Section 5/6.
> See open question **Q4**.

## Section 9 — HR Reports
`A81` · `۹ گزارش‌های HR`

| Row | Persian | English | Fill |
|---|---|---|---|
| A82 | گزارش دوره‌های گذرانده‌شده | Completed-courses report | yellow |
| A83 | گزارش دوره‌های الزامی | Mandatory-courses report | yellow |
| A84 | گزارش شکاف مهارتی | Skill-gap report | yellow |
| A85 | گزارش وضعیت گواهی‌نامه‌ها | Certificate-status report | yellow |
| A86 | گزارش آموزش بر اساس سمت | Training-by-position report | yellow |
| A87 | گزارش آموزش بر اساس فرد | Training-by-employee report | yellow |
| A88 | گزارش هزینه‌های آموزشی | Training-costs report | yellow |

## Section — Training Dashboard
`A89` · `داشبورد آموزشی`

| Row | Persian | English | KPI formula |
|---|---|---|---|
| A90 | سرانه ساعات آموزش | Training hours per capita | Σ attended hours ÷ headcount |
| A91 | درصد تحقق برنامه آموزشی | Training-plan achievement % | done sessions ÷ planned sessions |
| A92 | درصد پوشش دوره‌های اجباری | Mandatory-course coverage % | compliant requirements ÷ total requirements |
| A93 | درصد انقضای گواهینامه‌ها | Certificate-expiry % | expired + expiring ÷ total certificates |
| A94 | هزینه آموزش به ازای هر نفر | Training cost per employee | Σ actual cost ÷ headcount |
| A95 | نرخ اثربخشی آموزش | Training-effectiveness rate | Σ effectiveness scores ÷ evaluations |

## Section 10 — Final Testing (UAT)
`A96` · `۱۰ تست نهایی (UAT`

| Row | Persian | English | Fill |
|---|---|---|---|
| A97 | تست تعریف دوره | Test course definition | — |
| A98 | تست تخصیص کارکنان | Test employee assignment | — |
| A99 | تست ثبت حضور | Test attendance recording | — |
| A100 | تست ثبت گواهی | Test certificate recording | — |
| A101 | تست هشدار انقضای گواهی | Test the certificate-expiry alert | — |
| A102 | تست گزارش‌های آموزشی | Test the training reports | — |
| A103 | تأیید واحد آموزش | Sign-off by the Training unit | — |
| A104 | تأیید واحد HR | Sign-off by the HR unit | — |

## Section 11 — Final Go-Live
`A105` · `۱۱ استقرار نهایی`

| Row | Persian | English | Fill |
|---|---|---|---|
| A106 | قفل‌کردن داده‌های تست | Lock / purge the test data | — |
| A107 | شروع ثبت واقعی دوره‌ها | Start real course registration | — |
| A108 | پایش ماه اول | First-month monitoring | — |
| A109 | تحویل مستندات استقرار | Hand over the deployment documentation | — |

> ⚠️ Sections 10 and 11 are **project rollout checklists**, not application features.
> See open question **Q3**.
