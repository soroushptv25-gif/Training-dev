from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models


class HrTrainingCompliance(models.Model):
    """Employee x training requirement, with a due date and a status.

    This is materialised rather than computed on read: the whole point of the
    requirement is to *filter*, *group* and *dashboard* non-conformity, which a
    non-stored compute cannot do.  A nightly cron rebuilds it, and enrolment
    completion refreshes the affected rows immediately.
    """

    _name = 'hr.training.compliance'
    _description = "Training Compliance"
    _order = 'status, days_overdue desc, employee_id'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, ondelete='cascade', index=True)
    department_id = fields.Many2one('hr.department', string="Department", index=True)
    job_id = fields.Many2one('hr.job', string="Position", index=True)
    requirement_id = fields.Many2one(
        'hr.training.requirement', string="Requirement", required=True, ondelete='cascade')
    course_id = fields.Many2one(
        'hr.training.course', string="Course", required=True, ondelete='cascade', index=True)
    is_mandatory = fields.Boolean(string="Mandatory")
    periodicity_months = fields.Integer(string="Repeat Every (months)")

    last_completion_date = fields.Date(string="Last Completed")
    due_date = fields.Date(string="Due")
    days_overdue = fields.Integer(string="Days Overdue")
    status = fields.Selection(
        selection=[
            ('compliant', "Compliant"),
            ('due_soon', "Due Soon"),
            ('overdue', "Overdue"),
            ('never_taken', "Never Taken"),
        ],
        string="Status", required=True, default='never_taken', index=True)
    company_id = fields.Many2one('res.company', string="Company", index=True)

    _sql_constraints = [
        ('unique_employee_requirement', 'unique(employee_id, requirement_id)',
         "Compliance is tracked once per employee and requirement."),
    ]

    # ------------------------------------------------------------------
    # Refresh engine
    # ------------------------------------------------------------------
    @api.model
    def refresh_compliance(self, employee_ids=None):
        """Rebuild compliance rows.

        Restricting to ``employee_ids`` keeps the enrolment-completion path
        cheap; the nightly cron passes nothing and rebuilds everything.
        """
        Employee = self.env['hr.employee'].sudo()
        domain = [('job_id', '!=', False)]
        if employee_ids:
            domain.append(('id', 'in', employee_ids))
        employees = Employee.search(domain)
        requirements = self.env['hr.training.requirement'].sudo().search([])
        by_job = {}
        for requirement in requirements:
            by_job.setdefault(requirement.job_id.id, []).append(requirement)

        today = fields.Date.context_today(self)
        lead_days = int(self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.compliance_due_soon_days', 30))

        existing = self.sudo().search([('employee_id', 'in', employees.ids)])
        existing_by_key = {(row.employee_id.id, row.requirement_id.id): row for row in existing}
        seen_keys = set()
        to_create = []

        completions = self._read_last_completions(employees.ids)

        for employee in employees:
            for requirement in by_job.get(employee.job_id.id, []):
                if requirement.department_id and requirement.department_id != employee.department_id:
                    continue
                key = (employee.id, requirement.id)
                seen_keys.add(key)
                last_date = completions.get((employee.id, requirement.course_id.id))
                values = self._evaluate(employee, requirement, last_date, today, lead_days)
                row = existing_by_key.get(key)
                if row:
                    row.write(values)
                else:
                    values.update({
                        'employee_id': employee.id,
                        'requirement_id': requirement.id,
                    })
                    to_create.append(values)

        if to_create:
            self.sudo().create(to_create)

        stale = [row.id for key, row in existing_by_key.items() if key not in seen_keys]
        if stale:
            self.sudo().browse(stale).unlink()
        return True

    @api.model
    def _read_last_completions(self, employee_ids):
        """Latest passing completion date per (employee, course)."""
        if not employee_ids:
            return {}
        # Raw SQL bypasses the ORM cache, so pending enrolment writes -- the very
        # ones that triggered this refresh -- must reach the database first.
        self.env.flush_all()
        self.env.cr.execute(
            """
            SELECT e.employee_id, e.course_id, MAX(s.date_end)::date
              FROM hr_training_enrollment e
              JOIN hr_training_session s ON s.id = e.session_id
             WHERE e.employee_id IN %s
               AND e.result = 'passed'
             GROUP BY e.employee_id, e.course_id
            """,
            (tuple(employee_ids),),
        )
        return {(row[0], row[1]): row[2] for row in self.env.cr.fetchall()}

    @api.model
    def _evaluate(self, employee, requirement, last_date, today, lead_days):
        values = {
            'department_id': employee.department_id.id,
            'job_id': employee.job_id.id,
            'course_id': requirement.course_id.id,
            'is_mandatory': requirement.is_mandatory,
            'periodicity_months': requirement.periodicity_months,
            'company_id': employee.company_id.id,
            'last_completion_date': last_date or False,
            'due_date': False,
            'days_overdue': 0,
            'status': 'never_taken',
        }
        if not last_date:
            due_date = False
            # first_contract_date only exists when hr_contract is installed, and
            # this module deliberately does not depend on it.
            hire_date = employee._fields.get('first_contract_date') and employee.first_contract_date
            if requirement.due_within_days_of_hire and hire_date:
                due_date = hire_date + relativedelta(
                    days=requirement.due_within_days_of_hire)
            values['due_date'] = due_date
            if due_date:
                overdue = (today - due_date).days - requirement.grace_days
                if overdue > 0:
                    values['days_overdue'] = overdue
                    values['status'] = 'overdue'
                elif (due_date - today).days <= lead_days:
                    values['status'] = 'due_soon'
            return values

        if not requirement.periodicity_months:
            values['status'] = 'compliant'
            return values

        due_date = last_date + relativedelta(months=requirement.periodicity_months)
        values['due_date'] = due_date
        overdue = (today - due_date).days - requirement.grace_days
        if overdue > 0:
            values['days_overdue'] = overdue
            values['status'] = 'overdue'
        elif (due_date - today).days <= lead_days:
            values['status'] = 'due_soon'
        else:
            values['status'] = 'compliant'
        return values

    # ------------------------------------------------------------------
    # Automation
    # ------------------------------------------------------------------
    @api.model
    def cron_refresh_compliance(self):
        self.refresh_compliance()
        self.raise_nonconformity_needs()
        return True

    @api.model
    def raise_nonconformity_needs(self):
        """Turn overdue mandatory rows into training needs, once each."""
        Need = self.env['hr.training.need'].sudo()
        rows = self.sudo().search([
            ('status', 'in', ('overdue', 'never_taken')),
            ('is_mandatory', '=', True),
        ])
        open_states = ('draft', 'submitted', 'manager_approved', 'officer_approved', 'planned')
        created = Need
        for row in rows:
            duplicate = Need.search_count([
                ('employee_id', '=', row.employee_id.id),
                ('course_id', '=', row.course_id.id),
                ('state', 'in', open_states),
            ])
            if duplicate:
                continue
            created |= Need.create({
                'employee_id': row.employee_id.id,
                'course_id': row.course_id.id,
                'source': 'nonconformity',
                'priority': '2',
                'state': 'submitted',
                'compliance_id': row.id,
                'justification': _(
                    "Raised automatically: the mandatory course %(course)s is %(status)s.",
                    course=row.course_id.name,
                    status=dict(self._fields['status'].selection).get(row.status)),
            })
        return created

    def action_create_need(self):
        Need = self.env['hr.training.need']
        needs = Need
        for row in self:
            needs |= Need.create({
                'employee_id': row.employee_id.id,
                'course_id': row.course_id.id,
                'source': 'nonconformity',
                'priority': '2',
                'compliance_id': row.id,
            })
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_need')
        action['domain'] = [('id', 'in', needs.ids)]
        return action
