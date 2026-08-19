from odoo import _, api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    training_enrollment_ids = fields.One2many(
        'hr.training.enrollment', 'employee_id', string="Training Enrolments")
    training_certificate_ids = fields.One2many(
        'hr.training.certificate', 'employee_id', string="Training Certificates")
    training_need_ids = fields.One2many('hr.training.need', 'employee_id', string="Training Needs")
    training_gap_ids = fields.One2many('hr.training.skill.gap', 'employee_id', string="Skill Gaps")

    training_hours_ytd = fields.Float(
        string="Training Hours (YTD)", compute='_compute_training_stats')
    training_course_count = fields.Integer(
        string="Courses Completed", compute='_compute_training_stats')
    certificate_count = fields.Integer(string="Certificates", compute='_compute_training_stats')
    expiring_certificate_count = fields.Integer(
        string="Expiring Certificates", compute='_compute_training_stats')
    training_compliance_pct = fields.Float(
        string="Mandatory Coverage %", compute='_compute_training_stats', digits=(5, 2))
    skill_gap_count = fields.Integer(string="Open Skill Gaps", compute='_compute_training_stats')

    def _compute_training_stats(self):
        year_start = fields.Datetime.to_datetime(
            '%s-01-01 00:00:00' % fields.Date.context_today(self).year)
        Enrollment = self.env['hr.training.enrollment']
        Certificate = self.env['hr.training.certificate']
        Compliance = self.env['hr.training.compliance']
        Gap = self.env['hr.training.skill.gap']

        hours_data = Enrollment._read_group(
            [('employee_id', 'in', self.ids), ('session_date_start', '>=', year_start),
             ('state', '=', 'completed')],
            groupby=['employee_id'], aggregates=['attended_hours:sum'])
        hours = {employee.id: value or 0.0 for employee, value in hours_data}

        course_data = Enrollment._read_group(
            [('employee_id', 'in', self.ids), ('result', '=', 'passed')],
            groupby=['employee_id'], aggregates=['__count'])
        courses = {employee.id: value for employee, value in course_data}

        cert_data = Certificate._read_group(
            [('employee_id', 'in', self.ids)], groupby=['employee_id'], aggregates=['__count'])
        certificates = {employee.id: value for employee, value in cert_data}

        expiring_data = Certificate._read_group(
            [('employee_id', 'in', self.ids), ('status', 'in', ('expiring_soon', 'expired'))],
            groupby=['employee_id'], aggregates=['__count'])
        expiring = {employee.id: value for employee, value in expiring_data}

        total_data = Compliance._read_group(
            [('employee_id', 'in', self.ids), ('is_mandatory', '=', True)],
            groupby=['employee_id'], aggregates=['__count'])
        totals = {employee.id: value for employee, value in total_data}

        ok_data = Compliance._read_group(
            [('employee_id', 'in', self.ids), ('is_mandatory', '=', True),
             ('status', '=', 'compliant')],
            groupby=['employee_id'], aggregates=['__count'])
        compliant = {employee.id: value for employee, value in ok_data}

        gap_data = Gap._read_group(
            [('employee_id', 'in', self.ids), ('gap_status', '!=', 'met')],
            groupby=['employee_id'], aggregates=['__count'])
        gaps = {employee.id: value for employee, value in gap_data}

        for record in self:
            total = totals.get(record.id, 0)
            record.training_hours_ytd = hours.get(record.id, 0.0)
            record.training_course_count = courses.get(record.id, 0)
            record.certificate_count = certificates.get(record.id, 0)
            record.expiring_certificate_count = expiring.get(record.id, 0)
            record.skill_gap_count = gaps.get(record.id, 0)
            record.training_compliance_pct = (
                compliant.get(record.id, 0) / total * 100.0 if total else 100.0)

    def action_view_training(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_enrollment')
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action

    def action_view_training_certificates(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_certificate')
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action

    def action_view_skill_gaps(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_skill_gap')
        action['domain'] = [('employee_id', '=', self.id)]
        return action

    def write(self, vals):
        result = super().write(vals)
        if {'job_id', 'department_id'} & set(vals):
            self.env['hr.training.compliance'].sudo().refresh_compliance(self.ids)
            self.env['hr.training.skill.gap'].sudo().refresh_gaps(self.ids)
        return result


class HrJob(models.Model):
    _inherit = 'hr.job'

    job_skill_ids = fields.One2many('hr.job.skill', 'job_id', string="Required Skills")
    training_requirement_ids = fields.One2many(
        'hr.training.requirement', 'job_id', string="Required Training")
    required_course_count = fields.Integer(
        string="Required Courses", compute='_compute_training_counts')
    required_skill_count = fields.Integer(
        string="Required Skill Count", compute="_compute_training_counts")

    def _compute_training_counts(self):
        course_data = self.env['hr.training.requirement']._read_group(
            [('job_id', 'in', self.ids)], groupby=['job_id'], aggregates=['__count'])
        courses = {job.id: value for job, value in course_data}
        skill_data = self.env['hr.job.skill']._read_group(
            [('job_id', 'in', self.ids)], groupby=['job_id'], aggregates=['__count'])
        skills = {job.id: value for job, value in skill_data}
        for record in self:
            record.required_course_count = courses.get(record.id, 0)
            record.required_skill_count = skills.get(record.id, 0)

    def action_view_training_matrix(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_requirement')
        action['domain'] = [('job_id', '=', self.id)]
        action['context'] = {'default_job_id': self.id}
        return action


class HrDepartment(models.Model):
    _inherit = 'hr.department'

    training_cost_ytd = fields.Monetary(
        string="Training Cost (YTD)", compute='_compute_training_cost', currency_field='currency_id')
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    def _compute_training_cost(self):
        year_start = fields.Datetime.to_datetime(
            '%s-01-01 00:00:00' % fields.Date.context_today(self).year)
        data = self.env['hr.training.enrollment']._read_group(
            [('department_id', 'in', self.ids), ('session_date_start', '>=', year_start),
             ('state', '=', 'completed')],
            groupby=['department_id'], aggregates=['cost:sum'])
        costs = {department.id: value or 0.0 for department, value in data}
        for record in self:
            record.training_cost_ytd = costs.get(record.id, 0.0)
