/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, markup, onWillStart, useState } from "@odoo/owl";

/**
 * The training workspace.
 *
 * One client action holding its own sidebar: every section of the module is a
 * tab here, and each tab renders the same data the list views hold as cards.
 * The server decides which tabs the caller may see, so a tab a role cannot
 * read is never offered.
 */
export class TrainingWorkspace extends Component {
    static template = "hr_training.Workspace";
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: [Number, Boolean], optional: true },
        className: { type: String, optional: true },
        updateActionState: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        const now = new Date();
        this.state = useState({
            loading: true,
            collapsed: false,
            tab: "dashboard",
            year: now.getFullYear(),
            payload: {},
            // Compact calendar on the Sessions tab
            calMonth: now.getMonth(),
            calDay: null,
        });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.payload = await this.orm.call(
            "hr.training.dashboard",
            "get_workspace_data",
            [this.state.tab, this.state.year]
        );
        this.state.tab = this.state.payload.tab;
        this.state.loading = false;
    }

    get data() {
        return this.state.payload.data || {};
    }

    get tabs() {
        return this.state.payload.tabs || [];
    }

    get activeTab() {
        return this.tabs.find((tab) => tab.key === this.state.tab) || { label: "" };
    }

    get years() {
        const current = new Date().getFullYear();
        return [current + 1, current, current - 1, current - 2];
    }

    counterFor(key) {
        return (this.state.payload.counters || {})[key] || 0;
    }

    async selectTab(key) {
        if (key === this.state.tab) {
            return;
        }
        this.state.tab = key;
        await this.load();
    }

    async onYearChange(ev) {
        this.state.year = parseInt(ev.target.value, 10);
        await this.load();
    }

    toggleSidebar() {
        this.state.collapsed = !this.state.collapsed;
    }

    // ----------------------------------------------------------------
    // KPI cards - requirements A90 to A95
    // ----------------------------------------------------------------
    get kpis() {
        const values = this.data.kpis || {};
        const currency = this.state.payload.currency_symbol || "";
        return [
            {
                key: "hours",
                icon: "fa-clock-o",
                label: "Hours / Capita",
                value: this.num(values.hours_per_capita),
                unit: "hrs",
                delta: values.hours_per_capita_delta,
                deltaGood: "up",
                pct: Math.min((values.hours_per_capita || 0) * 2.5, 100),
                spark: this.data.spark_hours || [],
                action: "hr_training.action_hr_training_report",
            },
            {
                key: "plan",
                icon: "fa-flag-checkered",
                label: "Plan Achievement",
                value: this.num(values.plan_achievement),
                unit: "%",
                delta: values.plan_achievement_delta,
                deltaGood: "up",
                pct: values.plan_achievement || 0,
                action: "hr_training.action_hr_training_plan",
            },
            {
                key: "coverage",
                icon: "fa-shield",
                label: "Mandatory Coverage",
                value: this.num(values.mandatory_coverage),
                unit: "%",
                delta: values.mandatory_coverage_delta,
                deltaGood: "up",
                pct: values.mandatory_coverage || 0,
                action: "hr_training.action_hr_training_compliance",
            },
            {
                key: "expiry",
                icon: "fa-certificate",
                label: "Certificate Expiry",
                value: this.num(values.certificate_expiry),
                unit: "%",
                delta: values.certificate_expiry_delta,
                deltaGood: "down",
                pct: values.certificate_expiry || 0,
                note: values.expiring_certs
                    ? `${values.expiring_certs} need attention`
                    : "",
                action: "hr_training.action_hr_training_certificate",
            },
            {
                key: "cost",
                icon: "fa-money",
                label: "Cost / Person",
                value: this.num(values.cost_per_capita),
                unit: currency,
                delta: values.cost_per_capita_delta,
                deltaGood: "down",
                pct: 0,
                action: "hr_training.action_report_training_costs",
            },
            {
                key: "effectiveness",
                icon: "fa-line-chart",
                label: "Effectiveness Rate",
                value: this.num(values.effectiveness),
                unit: "%",
                delta: values.effectiveness_delta,
                deltaGood: "up",
                pct: values.effectiveness || 0,
                action: "hr_training.action_hr_training_evaluation",
            },
        ];
    }

    // ----------------------------------------------------------------
    // Derived lists.
    //
    // These reshape payloads into the {label, done, total} / {name, value}
    // form the shared sub-templates expect. They live here rather than in the
    // template so the QWeb expressions stay simple.
    // ----------------------------------------------------------------
    get gapMeters() {
        return (this.data.gaps || []).map((gap) => ({
            label: gap.title,
            done: gap.current,
            total: gap.required,
        }));
    }

    get idpMeters() {
        return (this.data.idps || []).map((idp) => ({
            label: idp.title,
            done: idp.done,
            total: idp.total,
        }));
    }

    get phaseMeters() {
        return (this.data.groups || []).map((group) => ({
            label: group.label,
            done: group.done,
            total: group.total,
        }));
    }

    get complianceBars() {
        return (this.data.compliance_split || []).map((row) => ({
            name: this.label(row.status),
            value: row.count,
        }));
    }

    // ----------------------------------------------------------------
    // Compact month calendar (Sessions tab)
    //
    // A full Odoo calendar view fills the screen for what is usually a
    // handful of sessions. This is a small month grid: days carrying
    // sessions are marked, and picking one lists them beside it.
    // ----------------------------------------------------------------
    static MONTHS = ["January", "February", "March", "April", "May", "June",
                     "July", "August", "September", "October", "November", "December"];
    static WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

    get weekdays() {
        return TrainingWorkspace.WEEKDAYS;
    }

    get calendarLabel() {
        return `${TrainingWorkspace.MONTHS[this.state.calMonth]} ${this.state.year}`;
    }

    /** date string -> sessions, for the month currently shown. */
    get sessionsByDay() {
        const map = {};
        for (const entry of this.data.calendar || []) {
            (map[entry.date] = map[entry.date] || []).push(entry);
        }
        return map;
    }

    /** Six rows of seven days, Monday first. */
    get calendarWeeks() {
        const year = this.state.year;
        const month = this.state.calMonth;
        const byDay = this.sessionsByDay;
        const todayIso = this.isoDay(new Date());

        const first = new Date(year, month, 1);
        // getDay() is Sunday-based; shift so Monday starts the week.
        const lead = (first.getDay() + 6) % 7;
        const start = new Date(year, month, 1 - lead);

        const weeks = [];
        for (let week = 0; week < 6; week++) {
            const days = [];
            for (let day = 0; day < 7; day++) {
                const date = new Date(
                    start.getFullYear(), start.getMonth(), start.getDate() + week * 7 + day);
                const iso = this.isoDay(date);
                days.push({
                    iso,
                    label: date.getDate(),
                    inMonth: date.getMonth() === month,
                    isToday: iso === todayIso,
                    isSelected: iso === this.state.calDay,
                    count: (byDay[iso] || []).length,
                });
            }
            weeks.push({ key: `w${week}`, days });
        }
        return weeks;
    }

    /** Sessions for the selected day, or for the whole month when none is picked. */
    get daySessions() {
        const entries = this.data.calendar || [];
        if (this.state.calDay) {
            return entries.filter((entry) => entry.date === this.state.calDay);
        }
        const prefix = `${this.state.year}-${String(this.state.calMonth + 1).padStart(2, "0")}`;
        return entries.filter((entry) => entry.date.startsWith(prefix));
    }

    get daySessionsLabel() {
        if (!this.state.calDay) {
            return `Sessions in ${this.calendarLabel}`;
        }
        // Show the day the way the user's locale writes it, not as an ISO key.
        const [year, month, day] = this.state.calDay.split("-").map(Number);
        return `Sessions on ${new Date(year, month - 1, day).toLocaleDateString()}`;
    }

    isoDay(date) {
        const month = String(date.getMonth() + 1).padStart(2, "0");
        const day = String(date.getDate()).padStart(2, "0");
        return `${date.getFullYear()}-${month}-${day}`;
    }

    shiftMonth(delta) {
        let month = this.state.calMonth + delta;
        if (month < 0) {
            month = 11;
        } else if (month > 11) {
            month = 0;
        }
        this.state.calMonth = month;
        this.state.calDay = null;
    }

    selectDay(day) {
        if (!day.count) {
            return;
        }
        this.state.calDay = day.isSelected ? null : day.iso;
    }

    /** Inline sparkline path for a series of numbers. */
    sparkPath(series) {
        if (!series || series.length < 2) {
            return "";
        }
        const max = Math.max(...series, 1);
        const step = 100 / (series.length - 1);
        return series
            .map((value, index) => {
                const x = (index * step).toFixed(2);
                const y = (28 - (value / max) * 24).toFixed(2);
                return `${index === 0 ? "M" : "L"}${x},${y}`;
            })
            .join(" ");
    }

    // ----------------------------------------------------------------
    // Formatting
    // ----------------------------------------------------------------
    num(value) {
        if (value === undefined || value === null || value === "") {
            return "0";
        }
        if (typeof value !== "number") {
            return value;
        }
        return value.toLocaleString(undefined, { maximumFractionDigits: 1 });
    }

    /**
     * Severity in this module is carried by weight, not hue: the palette is
     * white, grey and blue only. "strong" is solid blue, "soft" a blue tint,
     * "muted" plain grey.
     */
    toneFor(status) {
        const strong = ["overdue", "never_taken", "expired", "failed", "missing", "rejected"];
        const soft = ["due_soon", "expiring_soon", "partial", "sent", "submitted",
                      "in_progress", "confirmed", "blocked", "manager_approved"];
        if (strong.includes(status)) {
            return "is-strong";
        }
        if (soft.includes(status)) {
            return "is-soft";
        }
        if (["compliant", "valid", "passed", "done", "met", "completed",
             "available", "officer_approved"].includes(status)) {
            return "is-ok";
        }
        return "is-muted";
    }

    label(value) {
        if (!value) {
            return "";
        }
        return String(value).replace(/_/g, " ");
    }

    deltaClass(delta, good) {
        if (!delta) {
            return "is-flat";
        }
        const positive = delta > 0;
        const wanted = good !== "down";
        return positive === wanted ? "is-good" : "is-bad";
    }

    deltaLabel(delta) {
        if (delta === undefined || delta === null || delta === 0) {
            return "no change vs. last year";
        }
        return `${delta > 0 ? "+" : ""}${this.num(delta)} vs. last year`;
    }

    /** Bar length relative to the biggest value in the same list. */
    shareOf(rows, value) {
        const max = Math.max(...rows.map((row) => Math.abs(row.value || 0)), 1);
        return Math.min((Math.abs(value || 0) / max) * 100, 100);
    }

    // ----------------------------------------------------------------
    // Navigation out of the workspace
    // ----------------------------------------------------------------
    async openAction(xmlId, domain) {
        if (!xmlId) {
            return;
        }
        if (!domain) {
            // Hand Odoo the xml id rather than a dict: loading the action is
            // what wraps `help` in markup(). Passing a dict leaves it a plain
            // string, and the empty-state help then renders as escaped HTML.
            await this.actionService.doAction(xmlId);
            return;
        }
        const action = await this.orm.call("hr.training.dashboard", "open_action", [
            xmlId,
            domain,
            false,
        ]);
        if (typeof action.help === "string") {
            action.help = markup(action.help);
        }
        await this.actionService.doAction(action);
    }

    async openRecord(model, resId) {
        if (!model || !resId) {
            return;
        }
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: resId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    /** "Open in list" for the tab currently shown. */
    get tabAction() {
        return {
            dashboard: "hr_training.action_hr_training_report",
            needs: "hr_training.action_hr_training_need",
            plans: "hr_training.action_hr_training_plan",
            sessions: "hr_training.action_hr_training_session",
            attendance: "hr_training.action_hr_training_enrollment",
            certificates: "hr_training.action_hr_training_certificate",
            skills: "hr_training.action_hr_training_skill_gap",
            evaluations: "hr_training.action_hr_training_evaluation",
            courses: "hr_training.action_hr_training_course",
            instructors: "hr_training.action_hr_training_instructor",
            budget: "hr_training.action_hr_training_budget",
            implementation: "hr_training.action_hr_training_checklist",
        }[this.state.tab];
    }
}

registry.category("actions").add("hr_training.dashboard", TrainingWorkspace);
