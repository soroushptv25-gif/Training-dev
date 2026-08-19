from odoo import _, api, fields, models


class HrTrainingSkillGap(models.Model):
    """Required level (from the job profile) minus current level (from the employee).

    Stored and cron-refreshed for the same reason as compliance: the gap report
    has to be groupable and filterable, and recommended courses have to be
    reachable from a list view.
    """

    _name = 'hr.training.skill.gap'
    _description = "Employee Skill Gap"
    _order = 'gap_progress desc, employee_id'
    _rec_name = 'skill_id'

    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, ondelete='cascade', index=True)
    department_id = fields.Many2one('hr.department', string="Department", index=True)
    job_id = fields.Many2one('hr.job', string="Position", index=True)
    skill_id = fields.Many2one('hr.skill', string="Skill", required=True, ondelete='cascade')
    skill_type_id = fields.Many2one('hr.skill.type', string="Skill Type", ondelete='cascade')

    required_level_id = fields.Many2one('hr.skill.level', string="Required Level")
    required_progress = fields.Integer(string="Required %")
    current_level_id = fields.Many2one('hr.skill.level', string="Current Level")
    current_progress = fields.Integer(string="Current %")
    gap_progress = fields.Integer(
        string="Gap %", help="Required minus current. Zero or less means the skill is met.")
    gap_status = fields.Selection(
        selection=[('met', "Met"), ('partial', "Partial"), ('missing', "Missing")],
        string="Status", required=True, default='missing', index=True)
    is_critical = fields.Boolean(string="Critical", index=True)
    recommended_course_ids = fields.Many2many(
        'hr.training.course', string="Recommended Courses",
        compute='_compute_recommended_course_ids')
    company_id = fields.Many2one('res.company', string="Company", index=True)

    _sql_constraints = [
        ('unique_employee_skill', 'unique(employee_id, skill_id)',
         "A skill gap is tracked once per employee and skill."),
    ]

    def _compute_recommended_course_ids(self):
        Course = self.env['hr.training.course']
        for record in self:
            record.recommended_course_ids = Course.search([
                ('skill_ids', 'in', record.skill_id.id),
                ('state', '=', 'available'),
            ]) if record.skill_id else Course

    @api.model
    def refresh_gaps(self, employee_ids=None):
        domain = [('job_id', '!=', False)]
        if employee_ids:
            domain.append(('id', 'in', employee_ids))
        employees = self.env['hr.employee'].sudo().search(domain)

        job_skills = self.env['hr.job.skill'].sudo().search([])
        by_job = {}
        for job_skill in job_skills:
            by_job.setdefault(job_skill.job_id.id, []).append(job_skill)

        employee_skills = self.env['hr.employee.skill'].sudo().search([
            ('employee_id', 'in', employees.ids)])
        current = {
            (skill.employee_id.id, skill.skill_id.id): skill.skill_level_id
            for skill in employee_skills
        }

        existing = self.sudo().search([('employee_id', 'in', employees.ids)])
        existing_by_key = {(row.employee_id.id, row.skill_id.id): row for row in existing}
        seen_keys = set()
        to_create = []

        for employee in employees:
            for job_skill in by_job.get(employee.job_id.id, []):
                key = (employee.id, job_skill.skill_id.id)
                seen_keys.add(key)
                current_level = current.get(key)
                current_progress = current_level.level_progress if current_level else 0
                gap = job_skill.required_progress - current_progress
                if gap <= 0:
                    status = 'met'
                elif current_progress:
                    status = 'partial'
                else:
                    status = 'missing'
                values = {
                    'department_id': employee.department_id.id,
                    'job_id': employee.job_id.id,
                    'skill_type_id': job_skill.skill_type_id.id,
                    'required_level_id': job_skill.required_level_id.id,
                    'required_progress': job_skill.required_progress,
                    'current_level_id': current_level.id if current_level else False,
                    'current_progress': current_progress,
                    'gap_progress': max(gap, 0),
                    'gap_status': status,
                    'is_critical': job_skill.is_critical,
                    'company_id': employee.company_id.id,
                }
                row = existing_by_key.get(key)
                if row:
                    row.write(values)
                else:
                    values.update({
                        'employee_id': employee.id,
                        'skill_id': job_skill.skill_id.id,
                    })
                    to_create.append(values)

        if to_create:
            self.sudo().create(to_create)

        stale = [row.id for key, row in existing_by_key.items() if key not in seen_keys]
        if stale:
            self.sudo().browse(stale).unlink()
        return True

    @api.model
    def cron_refresh_gaps(self):
        return self.refresh_gaps()

    def action_create_need(self):
        Need = self.env['hr.training.need']
        needs = Need
        for record in self:
            course = record.recommended_course_ids[:1]
            needs |= Need.create({
                'employee_id': record.employee_id.id,
                'skill_id': record.skill_id.id,
                'target_level_id': record.required_level_id.id,
                'course_id': course.id if course else False,
                'source': 'competency',
                'priority': '2' if record.is_critical else '1',
                'justification': _(
                    "Skill gap of %(gap)s%% on %(skill)s.",
                    gap=record.gap_progress, skill=record.skill_id.name),
            })
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_need')
        action['domain'] = [('id', 'in', needs.ids)]
        return action
