from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.tools.misc import format_date, format_datetime


class HrTrainingDashboard(models.TransientModel):
    """Server side of the training workspace.

    The workspace is one client action with its own sidebar: every tab is a
    card view of the same data the list views hold, so the whole module reads
    as one product rather than a menu of tables.

    Everything is shaped by the caller's highest training group -- the tab list
    itself included, so a tab a role may not read is never offered.
    """

    _name = 'hr.training.dashboard'
    _description = "Training Dashboard"

    # Tab key -> (label, icon, minimum role)
    _TABS = [
        ('dashboard', "Dashboard", "fa-th-large", 'employee'),
        ('needs', "Needs", "fa-lightbulb-o", 'employee'),
        ('plans', "Plans", "fa-calendar-check-o", 'manager'),
        ('sessions', "Sessions", "fa-calendar", 'employee'),
        ('attendance', "Attendance", "fa-check-square-o", 'employee'),
        ('certificates', "Certificates", "fa-certificate", 'employee'),
        ('skills', "Skills", "fa-bullseye", 'employee'),
        ('evaluations', "Evaluations", "fa-star-o", 'employee'),
        ('courses', "Courses", "fa-graduation-cap", 'employee'),
        ('instructors', "Instructors", "fa-user-o", 'manager'),
        ('budget', "Budget", "fa-money", 'officer'),
        ('reports', "Reports", "fa-bar-chart", 'manager'),
        ('implementation', "Implementation", "fa-tasks", 'officer'),
        ('configuration', "Configuration", "fa-cog", 'admin'),
    ]

    _ROLE_RANK = {'employee': 0, 'manager': 1, 'officer': 2, 'admin': 3}

    # ------------------------------------------------------------------
    # Entry points
    # ------------------------------------------------------------------
    @api.model
    def get_workspace_data(self, tab=None, year=None):
        """One payload: the shell (role, tabs, year) plus the active tab."""
        year = year or fields.Date.context_today(self).year
        role = self._resolve_role()
        tabs = self._allowed_tabs(role)
        tab = tab if tab in [entry['key'] for entry in tabs] else 'dashboard'
        employee = self.env.user.employee_id
        scope = self._scope_domain(role, employee)
        return {
            'role': role,
            'role_label': dict(
                employee=_("Employee"), manager=_("Manager"),
                officer=_("Training Officer"), admin=_("Administrator"))[role],
            'year': year,
            'tab': tab,
            'tabs': tabs,
            'employee_name': employee.name or self.env.user.name,
            'currency_symbol': self.env.company.currency_id.symbol or '',
            'counters': self._sidebar_counters(role, employee, scope),
            'data': self._tab_data(tab, role, employee, scope, year),
        }

    @api.model
    def get_dashboard_data(self, year=None):
        """Kept for the KPI payload on its own."""
        year = year or fields.Date.context_today(self).year
        role = self._resolve_role()
        employee = self.env.user.employee_id
        scope = self._scope_domain(role, employee)
        previous = self._kpis(year - 1, scope)
        return {
            'role': role,
            'year': year,
            'employee_name': employee.name or self.env.user.name,
            'kpis': self._kpis(year, scope, previous=previous),
        }

    # ------------------------------------------------------------------
    # Shell
    # ------------------------------------------------------------------
    @api.model
    def _resolve_role(self):
        user = self.env.user
        if user.has_group('hr_training.group_training_admin'):
            return 'admin'
        if user.has_group('hr_training.group_training_officer'):
            return 'officer'
        if user.has_group('hr_training.group_training_manager'):
            return 'manager'
        return 'employee'

    @api.model
    def _allowed_tabs(self, role):
        rank = self._ROLE_RANK[role]
        return [
            {'key': key, 'label': label, 'icon': icon}
            for key, label, icon, minimum in self._TABS
            if self._ROLE_RANK[minimum] <= rank
        ]

    @api.model
    def _scope_domain(self, role, employee):
        """Employee ids the caller may see aggregated; None means everyone."""
        if role in ('officer', 'admin'):
            return None
        if role == 'manager' and employee:
            return self.env['hr.employee'].search([('id', 'child_of', employee.id)]).ids
        return employee.ids if employee else [-1]

    @api.model
    def _apply_scope(self, domain, scope):
        return domain + [('employee_id', 'in', scope)] if scope is not None else domain

    @api.model
    def _headcount(self, scope):
        if scope is not None:
            return len(scope) or 1
        return self.env['hr.employee'].search_count([]) or 1

    @api.model
    def _sidebar_counters(self, role, employee, scope):
        """Small badges next to the sidebar entries: only actionable numbers."""
        counters = {}
        Need = self.env['hr.training.need']
        if role == 'employee':
            counters['needs'] = Need.search_count(self._apply_scope(
                [('state', 'not in', ('done', 'rejected'))], scope))
        elif role == 'manager':
            counters['needs'] = Need.search_count([
                ('state', '=', 'submitted'), ('manager_id', '=', employee.id)])
        else:
            counters['needs'] = Need.search_count([
                ('state', 'in', ('submitted', 'manager_approved', 'officer_approved'))])
        counters['certificates'] = self.env['hr.training.certificate'].search_count(
            self._apply_scope([('status', 'in', ('expiring_soon', 'expired'))], scope))
        counters['evaluations'] = self.env['hr.training.evaluation'].search_count(
            [('evaluator_id', '=', self.env.user.id), ('state', 'in', ('pending', 'sent'))])
        if self._ROLE_RANK[role] >= self._ROLE_RANK['officer']:
            counters['sessions'] = self.env['hr.training.session'].search_count([
                ('state', '=', 'done'), ('attendance_confirmed', '=', False)])
        return {key: value for key, value in counters.items() if value}

    # ------------------------------------------------------------------
    # Tab dispatch
    # ------------------------------------------------------------------
    @api.model
    def _tab_data(self, tab, role, employee, scope, year):
        handler = getattr(self, '_tab_%s' % tab, None)
        return handler(role, employee, scope, year) if handler else {}

    # ------------------------------------------------------------------
    # KPIs - requirements A90 to A95
    # ------------------------------------------------------------------
    @api.model
    def _kpis(self, year, scope, previous=None):
        date_from = fields.Datetime.to_datetime('%s-01-01 00:00:00' % year)
        date_to = fields.Datetime.to_datetime('%s-12-31 23:59:59' % year)
        period = [('date_start', '>=', date_from), ('date_start', '<=', date_to)]

        groups = self.env['hr.training.report']._read_group(
            self._apply_scope(period, scope), groupby=[],
            aggregates=['attended_hours:sum', 'cost:sum', 'enrolled_count:sum'])
        hours, cost, enrolments = (groups[0] if groups else (0.0, 0.0, 0))
        hours, cost = hours or 0.0, cost or 0.0
        headcount = self._headcount(scope)

        plan_groups = self.env['hr.training.plan']._read_group(
            [('year', '=', year), ('state', '!=', 'cancelled')], groupby=[],
            aggregates=['planned_session_count:sum', 'done_session_count:sum'])
        planned_sessions, done_sessions = (plan_groups[0] if plan_groups else (0, 0))

        Compliance = self.env['hr.training.compliance']
        total_req = Compliance.search_count(self._apply_scope([('is_mandatory', '=', True)], scope))
        compliant_req = Compliance.search_count(self._apply_scope(
            [('is_mandatory', '=', True), ('status', '=', 'compliant')], scope))

        Certificate = self.env['hr.training.certificate']
        total_certs = Certificate.search_count(self._apply_scope([], scope))
        expiring_certs = Certificate.search_count(self._apply_scope(
            [('status', 'in', ('expired', 'expiring_soon'))], scope))

        eval_groups = self.env['hr.training.evaluation']._read_group(
            self._apply_scope(
                [('eval_type', '=', 'effectiveness'), ('state', '=', 'done')], scope),
            groupby=[], aggregates=['score_pct:avg'])
        effectiveness = (eval_groups[0][0] if eval_groups else 0.0) or 0.0

        kpis = {
            'hours_per_capita': round(hours / headcount, 1),
            'plan_achievement': round(
                (done_sessions / planned_sessions * 100.0) if planned_sessions else 0.0, 1),
            'mandatory_coverage': round(
                (compliant_req / total_req * 100.0) if total_req else 0.0, 1),
            'certificate_expiry': round(
                (expiring_certs / total_certs * 100.0) if total_certs else 0.0, 1),
            'cost_per_capita': round(cost / headcount, 2),
            'effectiveness': round(effectiveness, 1),
            'total_hours': round(hours, 1),
            'total_cost': round(cost, 2),
            'enrolments': enrolments or 0,
            'headcount': headcount,
            'expiring_certs': expiring_certs,
        }
        if previous:
            for key in ('hours_per_capita', 'plan_achievement', 'mandatory_coverage',
                        'certificate_expiry', 'cost_per_capita', 'effectiveness'):
                kpis['%s_delta' % key] = round(kpis[key] - (previous.get(key) or 0.0), 1)
        return kpis

    @api.model
    def _monthly_hours(self, scope, year):
        """Twelve values, for the sparkline on the hours KPI."""
        rows = self.env['hr.training.report'].read_group(
            self._apply_scope([('year', '=', year)], scope),
            fields=['attended_hours'], groupby=['month'], lazy=False)
        by_month = {row['month']: row['attended_hours'] or 0.0 for row in rows if row.get('month')}
        return [round(by_month.get(index, 0.0), 1) for index in range(1, 13)]

    # ------------------------------------------------------------------
    # Tab: Dashboard
    # ------------------------------------------------------------------
    @api.model
    def _tab_dashboard(self, role, employee, scope, year):
        payload = {
            'kpis': self._kpis(year, scope, previous=self._kpis(year - 1, scope)),
            'spark_hours': self._monthly_hours(scope, year),
        }
        if role == 'employee':
            payload.update(self._blocks_employee(employee))
        elif role == 'manager':
            payload.update(self._blocks_manager(employee, scope))
        elif role == 'officer':
            payload.update(self._blocks_officer())
        else:
            payload.update(self._blocks_admin(year))
        return payload

    @api.model
    def _blocks_employee(self, employee):
        if not employee:
            return {'panels': []}
        certificates = self.env['hr.training.certificate'].search(
            [('employee_id', '=', employee.id)], order='expiry_date', limit=6)
        gaps = self.env['hr.training.skill.gap'].search(
            [('employee_id', '=', employee.id), ('gap_status', '!=', 'met')],
            order='gap_progress desc', limit=6)
        needs = self.env['hr.training.need'].search(
            [('employee_id', '=', employee.id), ('state', 'not in', ('done', 'rejected'))], limit=6)
        idp = self.env['hr.training.idp'].search(
            [('employee_id', '=', employee.id)], order='year desc', limit=1)
        upcoming = self.env['hr.training.enrollment'].search(
            [('employee_id', '=', employee.id),
             ('session_date_start', '>=', fields.Datetime.now()),
             ('state', 'not in', ('cancelled', 'completed'))],
            order='session_date_start', limit=6)
        return {
            'idp_progress': idp.progress if idp else 0.0,
            'pending_surveys': self.env['hr.training.evaluation'].search_count(
                [('employee_id', '=', employee.id), ('state', 'in', ('pending', 'sent'))]),
            'certificates': [self._cert_row(record) for record in certificates],
            'gaps': [self._gap_row(record) for record in gaps],
            'needs': [self._need_row(record) for record in needs],
            'upcoming': [{
                'id': record.id,
                'model': 'hr.training.enrollment',
                'title': record.course_id.name,
                'meta': record.session_id.name,
                'side': self._short_datetime(record.session_date_start),
            } for record in upcoming],
        }

    @api.model
    def _blocks_manager(self, employee, scope):
        Need = self.env['hr.training.need']
        awaiting = Need.search(
            [('state', '=', 'submitted'), ('manager_id', '=', employee.id)], limit=8)
        overdue = self.env['hr.training.compliance'].search([
            ('employee_id', 'in', scope or []),
            ('status', 'in', ('overdue', 'never_taken')),
            ('is_mandatory', '=', True),
        ], order='days_overdue desc', limit=8)
        expiring = self.env['hr.training.certificate'].search([
            ('employee_id', 'in', scope or []),
            ('status', 'in', ('expiring_soon', 'expired')),
        ], order='expiry_date', limit=8)
        return {
            'awaiting_count': Need.search_count(
                [('state', '=', 'submitted'), ('manager_id', '=', employee.id)]),
            'awaiting_approval': [{
                'id': record.id,
                'model': 'hr.training.need',
                'title': record.course_id.name or record.skill_id.name,
                'meta': record.employee_id.name,
                'side': record.name,
            } for record in awaiting],
            'overdue': [{
                'id': record.id,
                'model': 'hr.training.compliance',
                'title': record.course_id.name,
                'meta': record.employee_id.name,
                'status': record.status,
            } for record in overdue],
            'expiring': [self._cert_row(record, with_employee=True) for record in expiring],
            'heatmap': self._team_heatmap(scope),
        }

    @api.model
    def _team_heatmap(self, scope):
        rows = self.env['hr.training.compliance'].read_group(
            [('employee_id', 'in', scope or []), ('is_mandatory', '=', True)],
            fields=['employee_id'], groupby=['employee_id', 'status'], lazy=False)
        by_employee = {}
        for row in rows:
            employee = row['employee_id']
            if not employee:
                continue
            entry = by_employee.setdefault(
                employee[0], {'name': employee[1], 'compliant': 0, 'total': 0})
            entry['total'] += row['__count']
            if row['status'] == 'compliant':
                entry['compliant'] += row['__count']
        return [{
            'id': key,
            'name': value['name'],
            'done': value['compliant'],
            'total': value['total'],
            'pct': round(value['compliant'] / value['total'] * 100.0, 1) if value['total'] else 0.0,
        } for key, value in sorted(by_employee.items(), key=lambda item: item[1]['name'])]

    @api.model
    def _blocks_officer(self):
        now = fields.Datetime.now()
        Session = self.env['hr.training.session']
        upcoming = Session.search([
            ('date_start', '>=', now), ('date_start', '<=', now + relativedelta(days=7)),
            ('state', 'not in', ('cancelled', 'done')),
        ], order='date_start', limit=8)
        to_confirm = Session.search(
            [('state', '=', 'done'), ('attendance_confirmed', '=', False)], limit=8)
        to_plan = self.env['hr.training.need'].search([('state', '=', 'officer_approved')], limit=8)
        return {
            'counts': {
                'sessions_week': len(upcoming),
                'attendance_pending': Session.search_count(
                    [('state', '=', 'done'), ('attendance_confirmed', '=', False)]),
                'needs_to_plan': self.env['hr.training.need'].search_count(
                    [('state', '=', 'officer_approved')]),
                'evaluations_pending': self.env['hr.training.evaluation'].search_count(
                    [('state', 'in', ('pending', 'sent'))]),
            },
            'sessions_week': [self._session_row(record) for record in upcoming],
            'attendance_pending': [self._session_row(record) for record in to_confirm],
            'needs_to_plan': [{
                'id': record.id,
                'model': 'hr.training.need',
                'title': record.course_id.name or record.skill_id.name,
                'meta': record.employee_id.name,
                'side': record.name,
            } for record in to_plan],
        }

    @api.model
    def _blocks_admin(self, year):
        budgets = self.env['hr.training.budget'].search([
            ('date_from', '<=', '%s-12-31' % year), ('date_to', '>=', '%s-01-01' % year)])
        planned = sum(budgets.mapped('planned_amount'))
        by_department = self.env['hr.training.report'].read_group(
            [('year', '=', year)], fields=['cost', 'attended_hours'],
            groupby=['department_id'], lazy=False)
        by_category = self.env['hr.training.report'].read_group(
            [('year', '=', year)], fields=['cost'], groupby=['category_id'], lazy=False)
        compliance = self.env['hr.training.compliance'].read_group(
            [('is_mandatory', '=', True)], fields=['id'], groupby=['status'], lazy=False)
        return {
            'budget': {
                'planned': planned,
                'committed': sum(budgets.mapped('committed_amount')),
                'actual': sum(budgets.mapped('actual_amount')),
                'variance': sum(budgets.mapped('variance_amount')),
                'consumption': round(
                    sum(budgets.mapped('actual_amount')) / planned * 100.0, 1) if planned else 0.0,
            },
            'by_department': [{
                'name': row['department_id'][1] if row['department_id'] else _("Unassigned"),
                'value': row['cost'] or 0.0,
                'meta': "%s h" % round(row['attended_hours'] or 0.0, 1),
            } for row in by_department],
            'by_category': [{
                'name': row['category_id'][1] if row['category_id'] else _("Uncategorised"),
                'value': row['cost'] or 0.0,
            } for row in by_category],
            'compliance_split': [{
                'status': row['status'], 'count': row['__count'],
            } for row in compliance],
            'readiness': self._data_readiness(),
        }

    @api.model
    def _data_readiness(self):
        Employee = self.env['hr.employee']
        Course = self.env['hr.training.course']
        total = Employee.search_count([]) or 1
        jobs = self.env['hr.job'].search_count([]) or 1
        return [
            {'label': _("Employees with a position"),
             'done': Employee.search_count([('job_id', '!=', False)]), 'total': total},
            {'label': _("Positions with a skill profile"),
             'done': len(self.env['hr.job.skill'].read_group(
                 [], fields=['job_id'], groupby=['job_id'], lazy=False)), 'total': jobs},
            {'label': _("Positions in the training matrix"),
             'done': len(self.env['hr.training.requirement'].read_group(
                 [], fields=['job_id'], groupby=['job_id'], lazy=False)), 'total': jobs},
            {'label': _("Courses published"),
             'done': Course.search_count([('state', '=', 'available')]),
             'total': Course.search_count([]) or 1},
        ]

    # ------------------------------------------------------------------
    # Tab: Needs
    # ------------------------------------------------------------------
    @api.model
    def _tab_needs(self, role, employee, scope, year):
        Need = self.env['hr.training.need']
        base = self._apply_scope([], scope)
        sources = dict(Need._fields['source'].selection)
        by_source = Need.read_group(base, fields=['id'], groupby=['source'], lazy=False)
        Compliance = self.env['hr.training.compliance']
        return {
            'stats': [
                {'label': _("Open"), 'value': Need.search_count(
                    base + [('state', 'not in', ('done', 'rejected'))])},
                {'label': _("Awaiting approval"), 'value': Need.search_count(
                    base + [('state', 'in', ('submitted', 'manager_approved'))])},
                {'label': _("Ready to plan"), 'value': Need.search_count(
                    base + [('state', '=', 'officer_approved')])},
                {'label': _("High priority"), 'value': Need.search_count(
                    base + [('priority', '=', '2'),
                            ('state', 'not in', ('done', 'rejected'))])},
            ],
            'by_source': [{'name': sources.get(row['source'], row['source']),
                           'value': row['__count']} for row in by_source],
            'recent': [self._need_row(record) for record in Need.search(
                base + [('state', 'not in', ('done', 'rejected'))],
                order='priority desc, requested_date desc', limit=10)],
            'nonconformity': [{
                'id': record.id,
                'model': 'hr.training.compliance',
                'title': record.course_id.name,
                'meta': record.employee_id.name,
                'status': record.status,
            } for record in Compliance.search(
                self._apply_scope(
                    [('is_mandatory', '=', True),
                     ('status', 'in', ('overdue', 'never_taken'))], scope),
                order='days_overdue desc', limit=10)],
        }

    # ------------------------------------------------------------------
    # Tab: Plans
    # ------------------------------------------------------------------
    @api.model
    def _tab_plans(self, role, employee, scope, year):
        plans = self.env['hr.training.plan'].search(
            [('year', '=', year)], order='plan_type, month, id')
        return {
            'stats': [
                {'label': _("Plans"), 'value': len(plans)},
                {'label': _("Sessions planned"),
                 'value': sum(plans.mapped('planned_session_count'))},
                {'label': _("Delivered"), 'value': sum(plans.mapped('done_session_count'))},
                {'label': _("Participants"), 'value': sum(plans.mapped('participant_count'))},
            ],
            'cards': [{
                'id': plan.id,
                'model': 'hr.training.plan',
                'title': plan.name,
                'subtitle': plan.department_id.name or _("All departments"),
                'chips': [dict(self.env['hr.training.plan']._fields['plan_type'].selection).get(
                    plan.plan_type), str(plan.year)],
                'progress': round(plan.achievement_pct, 1),
                'progress_label': _("Achievement"),
                'metrics': [
                    {'label': _("sessions"),
                     'value': "%s/%s" % (plan.done_session_count, plan.planned_session_count)},
                    {'label': _("planned cost"), 'value': self._money(plan.planned_cost)},
                    {'label': _("actual cost"), 'value': self._money(plan.actual_cost)},
                ],
                'state': plan.state,
            } for plan in plans],
        }

    # ------------------------------------------------------------------
    # Tab: Sessions
    # ------------------------------------------------------------------
    @api.model
    def _tab_sessions(self, role, employee, scope, year):
        Session = self.env['hr.training.session']
        year_domain = [('date_start', '>=', fields.Datetime.to_datetime('%s-01-01 00:00:00' % year)),
                       ('date_start', '<=', fields.Datetime.to_datetime('%s-12-31 23:59:59' % year))]
        return {
            'stats': [
                {'label': _("Scheduled"), 'value': Session.search_count(
                    year_domain + [('state', 'in', ('draft', 'confirmed'))])},
                {'label': _("Running"), 'value': Session.search_count(
                    year_domain + [('state', '=', 'in_progress')])},
                {'label': _("Delivered"), 'value': Session.search_count(
                    year_domain + [('state', '=', 'done')])},
                {'label': _("Seats taken"), 'value': sum(
                    Session.search(year_domain).mapped('seats_taken'))},
            ],
            # Feeds the compact month calendar. The whole year is sent once so
            # paging between months costs no round trip.
            'calendar': self._calendar_entries(Session.search(year_domain, order='date_start')),
        }

    # ------------------------------------------------------------------
    # Tab: Attendance
    # ------------------------------------------------------------------
    @api.model
    def _tab_attendance(self, role, employee, scope, year):
        Enrollment = self.env['hr.training.enrollment']
        base = self._apply_scope(
            [('session_date_start', '>=',
              fields.Datetime.to_datetime('%s-01-01 00:00:00' % year))], scope)
        total = Enrollment.search_count(base) or 1
        present = Enrollment.search_count(base + [('attendance_status', 'in', ('present', 'partial'))])
        absent = Enrollment.search_count(base + [('attendance_status', '=', 'absent')])
        pending = Enrollment.search_count(base + [('attendance_status', '=', 'pending')])
        passed = Enrollment.search_count(base + [('result', '=', 'passed')])
        graded = Enrollment.search_count(base + [('result', 'in', ('passed', 'failed'))]) or 1
        return {
            'stats': [
                {'label': _("Enrolments"), 'value': Enrollment.search_count(base)},
                {'label': _("Present"), 'value': present},
                {'label': _("Absent"), 'value': absent},
                {'label': _("Awaiting"), 'value': pending},
            ],
            'gauges': [
                {'label': _("Attendance rate"), 'pct': round(present / total * 100.0, 1)},
                {'label': _("Pass rate"), 'pct': round(passed / graded * 100.0, 1)},
            ],
            'unconfirmed': [self._session_row(session) for session in
                            self.env['hr.training.session'].search(
                                [('state', '=', 'done'), ('attendance_confirmed', '=', False)],
                                limit=10)],
            'recent': [{
                'id': record.id,
                'model': 'hr.training.enrollment',
                'title': record.course_id.name,
                'meta': record.employee_id.name,
                'side': self._short_datetime(record.session_date_start),
                'status': record.result,
            } for record in Enrollment.search(base, order='session_date_start desc', limit=10)],
        }

    # ------------------------------------------------------------------
    # Tab: Certificates
    # ------------------------------------------------------------------
    @api.model
    def _tab_certificates(self, role, employee, scope, year):
        Certificate = self.env['hr.training.certificate']
        base = self._apply_scope([], scope)
        return {
            'stats': [
                {'label': _("Valid"), 'value': Certificate.search_count(
                    base + [('status', '=', 'valid')])},
                {'label': _("Expiring soon"), 'value': Certificate.search_count(
                    base + [('status', '=', 'expiring_soon')])},
                {'label': _("Expired"), 'value': Certificate.search_count(
                    base + [('status', '=', 'expired')])},
                {'label': _("Revoked"), 'value': Certificate.search_count(
                    base + [('status', '=', 'revoked')])},
            ],
            'expiring': [self._cert_row(record, with_employee=True) for record in
                         Certificate.search(
                             base + [('status', 'in', ('expiring_soon', 'expired'))],
                             order='expiry_date', limit=12)],
            'recent': [self._cert_row(record, with_employee=True) for record in
                       Certificate.search(base, order='issue_date desc', limit=8)],
        }

    # ------------------------------------------------------------------
    # Tab: Skills
    # ------------------------------------------------------------------
    @api.model
    def _tab_skills(self, role, employee, scope, year):
        Gap = self.env['hr.training.skill.gap']
        base = self._apply_scope([], scope)
        Idp = self.env['hr.training.idp']
        idps = Idp.search(self._apply_scope([('year', '=', year)], scope), limit=10)
        # Average, not sum: a total of percentages across employees reads as a
        # nonsense figure (eight people 80% short is not "640%").
        by_skill = Gap.read_group(
            base + [('gap_status', '!=', 'met')], fields=['gap_progress:avg'],
            groupby=['skill_id'], lazy=False, orderby='gap_progress desc', limit=10)
        return {
            'stats': [
                {'label': _("Skills tracked"), 'value': Gap.search_count(base)},
                {'label': _("Met"), 'value': Gap.search_count(base + [('gap_status', '=', 'met')])},
                {'label': _("Partial"), 'value': Gap.search_count(
                    base + [('gap_status', '=', 'partial')])},
                {'label': _("Missing"), 'value': Gap.search_count(
                    base + [('gap_status', '=', 'missing')])},
            ],
            'top_gaps': [{
                'name': row['skill_id'][1] if row['skill_id'] else _("Unspecified"),
                'value': round(row['gap_progress'] or 0.0),
                'meta': _("%s employees", row['__count']),
            } for row in by_skill],
            'gaps': [self._gap_row(record, with_employee=True) for record in Gap.search(
                base + [('gap_status', '!=', 'met')], order='gap_progress desc', limit=12)],
            'idps': [{
                'id': idp.id,
                'model': 'hr.training.idp',
                'title': idp.employee_id.name,
                'meta': idp.name,
                'pct': round(idp.progress, 1),
                'done': idp.achieved_count,
                'total': idp.line_count,
            } for idp in idps],
        }

    # ------------------------------------------------------------------
    # Tab: Evaluations
    # ------------------------------------------------------------------
    @api.model
    def _tab_evaluations(self, role, employee, scope, year):
        Evaluation = self.env['hr.training.evaluation']
        base = self._apply_scope([], scope)
        labels = dict(Evaluation._fields['eval_type'].selection)
        # `read_group` sums numeric fields by default; averaging is what a
        # score means, otherwise four answered surveys read as 400%.
        rows = Evaluation.read_group(
            base + [('state', '=', 'done')], fields=['score_pct:avg'],
            groupby=['eval_type'], lazy=False)
        return {
            'stats': [
                {'label': _("Pending"), 'value': Evaluation.search_count(
                    base + [('state', '=', 'pending')])},
                {'label': _("Sent"), 'value': Evaluation.search_count(
                    base + [('state', '=', 'sent')])},
                {'label': _("Answered"), 'value': Evaluation.search_count(
                    base + [('state', '=', 'done')])},
                {'label': _("Expired"), 'value': Evaluation.search_count(
                    base + [('state', '=', 'expired')])},
            ],
            'scores': [{
                'label': labels.get(row['eval_type'], row['eval_type']),
                'pct': round(row['score_pct'] or 0.0, 1),
                'meta': _("%s answers", row['__count']),
            } for row in rows],
            'mine': [{
                'id': record.id,
                'model': 'hr.training.evaluation',
                'title': record.course_id.name,
                'meta': labels.get(record.eval_type, ''),
                'side': self._short_date(record.due_date),
                'status': record.state,
            } for record in Evaluation.search(
                [('evaluator_id', '=', self.env.user.id),
                 ('state', 'in', ('pending', 'sent'))], limit=10)],
        }

    # ------------------------------------------------------------------
    # Tab: Courses
    # ------------------------------------------------------------------
    @api.model
    def _tab_courses(self, role, employee, scope, year):
        Course = self.env['hr.training.course']
        courses = Course.search([], order='name', limit=60)
        categories = Course.read_group([], fields=['id'], groupby=['category_id'], lazy=False)
        return {
            'stats': [
                {'label': _("Courses"), 'value': Course.search_count([])},
                {'label': _("Published"), 'value': Course.search_count(
                    [('state', '=', 'available')])},
                {'label': _("Mandatory"), 'value': Course.search_count(
                    [('is_mandatory', '=', True)])},
                {'label': _("External"), 'value': Course.search_count(
                    [('delivery_type', '=', 'external')])},
            ],
            'by_category': [{
                'name': row['category_id'][1] if row['category_id'] else _("Uncategorised"),
                'value': row['__count'],
            } for row in categories],
            'cards': [{
                'id': course.id,
                'model': 'hr.training.course',
                'title': course.name,
                'subtitle': course.category_id.name,
                'chips': [chip for chip in (
                    dict(Course._fields['delivery_type'].selection).get(course.delivery_type),
                    _("Mandatory") if course.is_mandatory else None) if chip],
                'metrics': [
                    {'label': _("hours"), 'value': round(course.duration_hours, 1)},
                    {'label': _("cost"), 'value': self._money(course.standard_cost)},
                    {'label': _("participants"), 'value': course.enrolled_count},
                ],
                'state': course.state,
            } for course in courses],
        }

    # ------------------------------------------------------------------
    # Tab: Instructors
    # ------------------------------------------------------------------
    @api.model
    def _tab_instructors(self, role, employee, scope, year):
        Instructor = self.env['hr.training.instructor']
        instructors = Instructor.search([], order='rating_display desc, name', limit=60)
        return {
            'stats': [
                {'label': _("Instructors"), 'value': Instructor.search_count([])},
                {'label': _("Internal"), 'value': Instructor.search_count(
                    [('instructor_type', '=', 'internal')])},
                {'label': _("External"), 'value': Instructor.search_count(
                    [('instructor_type', '=', 'external')])},
                {'label': _("Rated 4+"), 'value': Instructor.search_count(
                    [('rating_display', '>=', 4)])},
            ],
            'cards': [{
                'id': instructor.id,
                'model': 'hr.training.instructor',
                'title': instructor.name,
                'subtitle': instructor.institute_id.name or '',
                'chips': [dict(Instructor._fields['instructor_type'].selection).get(
                    instructor.instructor_type)],
                'rating': round(instructor.rating_display, 1),
                'metrics': [
                    {'label': _("sessions"), 'value': instructor.session_count},
                    {'label': _("hours"), 'value': round(instructor.total_hours, 1)},
                    {'label': _("ratings"), 'value': instructor.rating_count},
                ],
            } for instructor in instructors],
        }

    # ------------------------------------------------------------------
    # Tab: Budget
    # ------------------------------------------------------------------
    @api.model
    def _tab_budget(self, role, employee, scope, year):
        budgets = self.env['hr.training.budget'].search([
            ('date_from', '<=', '%s-12-31' % year), ('date_to', '>=', '%s-01-01' % year)])
        planned = sum(budgets.mapped('planned_amount'))
        actual = sum(budgets.mapped('actual_amount'))
        by_department = self.env['hr.training.report'].read_group(
            [('year', '=', year)], fields=['cost'], groupby=['department_id'], lazy=False)
        by_category = self.env['hr.training.report'].read_group(
            [('year', '=', year)], fields=['cost'], groupby=['category_id'], lazy=False)
        return {
            'stats': [
                {'label': _("Planned"), 'value': self._money(planned)},
                {'label': _("Committed"), 'value': self._money(
                    sum(budgets.mapped('committed_amount')))},
                {'label': _("Actual"), 'value': self._money(actual)},
                {'label': _("Variance"), 'value': self._money(
                    sum(budgets.mapped('variance_amount')))},
            ],
            'consumption': round(actual / planned * 100.0, 1) if planned else 0.0,
            'cards': [{
                'id': budget.id,
                'model': 'hr.training.budget',
                'title': budget.name,
                'subtitle': "%s - %s" % (self._short_date(budget.date_from),
                                         self._short_date(budget.date_to)),
                'progress': round(budget.consumption_pct, 1),
                'progress_label': _("Consumed"),
                'metrics': [
                    {'label': _("planned"), 'value': self._money(budget.planned_amount)},
                    {'label': _("actual"), 'value': self._money(budget.actual_amount)},
                    {'label': _("variance"), 'value': self._money(budget.variance_amount)},
                ],
                'state': budget.state,
            } for budget in budgets],
            'by_department': [{
                'name': row['department_id'][1] if row['department_id'] else _("Unassigned"),
                'value': row['cost'] or 0.0,
            } for row in by_department],
            'by_category': [{
                'name': row['category_id'][1] if row['category_id'] else _("Uncategorised"),
                'value': row['cost'] or 0.0,
            } for row in by_category],
        }

    # ------------------------------------------------------------------
    # Tab: Reports
    # ------------------------------------------------------------------
    @api.model
    def _tab_reports(self, role, employee, scope, year):
        return {
            'tiles': [
                {'label': _("Completed Courses"), 'icon': 'fa-check-circle-o',
                 'action': 'hr_training.action_report_completed_courses',
                 'hint': _("Passed enrolments by course, employee and period.")},
                {'label': _("Mandatory Courses"), 'icon': 'fa-shield',
                 'action': 'hr_training.action_hr_training_compliance_gaps',
                 'hint': _("Coverage of the training matrix, by department.")},
                {'label': _("Skill Gaps"), 'icon': 'fa-bullseye',
                 'action': 'hr_training.action_hr_training_skill_gap',
                 'hint': _("Required level against current level, per employee.")},
                {'label': _("Certificate Status"), 'icon': 'fa-certificate',
                 'action': 'hr_training.action_hr_training_certificate_expiring',
                 'hint': _("Valid, expiring, expired and revoked certificates.")},
                {'label': _("Training by Position"), 'icon': 'fa-sitemap',
                 'action': 'hr_training.action_report_training_by_position',
                 'hint': _("Hours and cost grouped by job position.")},
                {'label': _("Training by Employee"), 'icon': 'fa-user-o',
                 'action': 'hr_training.action_report_training_by_employee',
                 'hint': _("Hours, cost and results per person.")},
                {'label': _("Training Costs"), 'icon': 'fa-money',
                 'action': 'hr_training.action_report_training_costs',
                 'hint': _("Spend by department, category and month.")},
                {'label': _("All Training Analysis"), 'icon': 'fa-table',
                 'action': 'hr_training.action_hr_training_report',
                 'hint': _("The full pivot, every dimension available.")},
            ],
        }

    # ------------------------------------------------------------------
    # Tab: Implementation
    # ------------------------------------------------------------------
    @api.model
    def _tab_implementation(self, role, employee, scope, year):
        Checklist = self.env['hr.training.checklist']
        phases = dict(Checklist._fields['phase'].selection)
        groups = []
        for key, label in Checklist._fields['phase'].selection:
            items = Checklist.search([('phase', '=', key)], order='sequence, id')
            done = len(items.filtered(lambda item: item.status in ('passed', 'na')))
            groups.append({
                'key': key,
                'label': label,
                'done': done,
                'total': len(items),
                'pct': round(done / len(items) * 100.0, 1) if items else 0.0,
                'items': [{
                    'id': item.id,
                    'model': 'hr.training.checklist',
                    'title': item.name,
                    'meta': item.reference or '',
                    'status': item.status,
                    'owner': item.owner_id.name or '',
                } for item in items],
            })
        total = Checklist.search_count([]) or 1
        return {
            'phases': phases,
            'stats': [
                {'label': _("Items"), 'value': Checklist.search_count([])},
                {'label': _("Passed"), 'value': Checklist.search_count(
                    [('status', '=', 'passed')])},
                {'label': _("Open"), 'value': Checklist.search_count(
                    [('status', 'in', ('todo', 'in_progress', 'blocked'))])},
                {'label': _("Failed"), 'value': Checklist.search_count(
                    [('status', '=', 'failed')])},
            ],
            'overall': round(
                Checklist.search_count([('status', 'in', ('passed', 'na'))]) / total * 100.0, 1),
            'groups': groups,
        }

    # ------------------------------------------------------------------
    # Tab: Configuration
    # ------------------------------------------------------------------
    @api.model
    def _tab_configuration(self, role, employee, scope, year):
        return {
            'tiles': [
                {'label': _("Settings"), 'icon': 'fa-cog',
                 'action': 'base_setup.action_general_configuration',
                 'hint': _("Training department, alert lead times, approval flow.")},
                {'label': _("Job Skill Profiles"), 'icon': 'fa-id-badge',
                 'action': 'hr_training.action_hr_job_skill',
                 'hint': _("Skills and levels each position requires.")},
                {'label': _("Training Matrix"), 'icon': 'fa-th',
                 'action': 'hr_training.action_hr_training_requirement',
                 'hint': _("Which position must take which course, how often.")},
                {'label': _("Course Categories"), 'icon': 'fa-tags',
                 'action': 'hr_training.action_hr_training_course_category',
                 'hint': _("Mandatory, refresher, managerial, skill, individual.")},
                {'label': _("Career Paths"), 'icon': 'fa-road',
                 'action': 'hr_training.action_hr_career_path',
                 'hint': _("Position to position, with the training it needs.")},
                {'label': _("Skill Types and Levels"), 'icon': 'fa-sliders',
                 'action': 'hr_skills.hr_skill_type_action',
                 'hint': _("The competency scale used across the module.")},
            ],
            'readiness': self._data_readiness(),
        }

    # ------------------------------------------------------------------
    # Row helpers
    # ------------------------------------------------------------------
    @api.model
    def _money(self, amount):
        return round(amount or 0.0, 2)

    @api.model
    def _calendar_entries(self, sessions):
        """Sessions keyed by local calendar day, for the compact month grid."""
        entries = []
        for session in sessions:
            local = fields.Datetime.context_timestamp(session, session.date_start)
            entries.append({
                'id': session.id,
                'model': 'hr.training.session',
                'date': local.strftime('%Y-%m-%d'),
                'date_label': format_date(self.env, local.date()),
                'time': local.strftime('%H:%M'),
                'title': session.course_id.name,
                'reference': session.name,
                'instructor': session.instructor_id.name or '',
                'location': session.location or '',
                'seats': session.seats_taken,
                'capacity': session.capacity,
                'state': session.state,
            })
        return entries

    @api.model
    def _short_datetime(self, value):
        """Localised and short. The raw ORM string is UTC and unreadable."""
        return format_datetime(self.env, value, dt_format='short') if value else ''

    @api.model
    def _short_date(self, value):
        return format_date(self.env, value) if value else ''

    @api.model
    def _need_row(self, record):
        return {
            'id': record.id,
            'model': 'hr.training.need',
            'title': record.course_id.name or record.skill_id.name,
            'meta': record.employee_id.name,
            'side': record.name,
            'status': record.state,
            'priority': record.priority,
        }

    @api.model
    def _cert_row(self, record, with_employee=False):
        return {
            'id': record.id,
            'model': 'hr.training.certificate',
            'title': record.course_id.name or record.name,
            'meta': record.employee_id.name if with_employee else record.name,
            'side': self._short_date(record.expiry_date) if record.expiry_date else _("No expiry"),
            'days': record.days_to_expiry,
            'status': record.status,
        }

    @api.model
    def _gap_row(self, record, with_employee=False):
        return {
            'id': record.id,
            'model': 'hr.training.skill.gap',
            'title': record.skill_id.name,
            'meta': record.employee_id.name if with_employee else (record.job_id.name or ''),
            'current': record.current_progress,
            'required': record.required_progress,
            'gap': record.gap_progress,
            'status': record.gap_status,
            'critical': record.is_critical,
        }

    @api.model
    def _session_row(self, record):
        return {
            'id': record.id,
            'model': 'hr.training.session',
            'title': record.course_id.name,
            'meta': "%s%s" % (
                self._short_datetime(record.date_start),
                " - %s" % record.instructor_id.name if record.instructor_id else ''),
            'side': "%s%s" % (
                record.seats_taken, "/%s" % record.capacity if record.capacity else ''),
            'status': record.state,
        }

    # ------------------------------------------------------------------
    # Click-through
    # ------------------------------------------------------------------
    @api.model
    def open_action(self, xml_id, domain=None, res_id=None):
        action = self.env['ir.actions.act_window']._for_xml_id(xml_id)
        if domain:
            action['domain'] = domain
        if res_id:
            action['res_id'] = res_id
            action['views'] = [(False, 'form')]
            action['view_mode'] = 'form'
        return action
