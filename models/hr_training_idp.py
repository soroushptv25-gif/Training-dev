from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrTrainingIdp(models.Model):
    _name = 'hr.training.idp'
    _description = "Individual Development Plan"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, id desc'

    name = fields.Char(string="Reference", copy=False, readonly=True, default="New")
    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, tracking=True, index=True,
        default=lambda self: self.env.user.employee_id)
    manager_id = fields.Many2one(
        related='employee_id.parent_id', string="Manager", store=True, readonly=True)
    department_id = fields.Many2one(
        related='employee_id.department_id', string="Department", store=True, readonly=True)
    job_id = fields.Many2one(related='employee_id.job_id', string="Position", store=True, readonly=True)
    company_id = fields.Many2one(
        related='employee_id.company_id', string="Company", store=True, readonly=True)

    year = fields.Integer(
        string="Year", required=True,
        default=lambda self: fields.Date.context_today(self).year)
    date_from = fields.Date(string="From", required=True, default=fields.Date.context_today)
    date_to = fields.Date(string="To", required=True)
    target_job_id = fields.Many2one('hr.job', string="Target Position")
    career_path_id = fields.Many2one('hr.career.path', string="Career Path")
    objective = fields.Html(string="Objective")

    line_ids = fields.One2many('hr.training.idp.line', 'idp_id', string="Development Actions")
    progress = fields.Float(
        string="Progress %", compute='_compute_progress', store=True, digits=(5, 2))
    line_count = fields.Integer(string="Actions", compute='_compute_progress', store=True)
    achieved_count = fields.Integer(string="Achieved", compute='_compute_progress', store=True)

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('confirmed', "Confirmed"),
            ('in_progress', "In Progress"),
            ('done', "Done"),
            ('cancelled', "Cancelled"),
        ],
        string="Status", default='draft', required=True, tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == "New":
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.training.idp') or "New"
        return super().create(vals_list)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_to < record.date_from:
                raise ValidationError(_("The plan must end after it starts."))

    @api.depends('line_ids.progress', 'line_ids.status')
    def _compute_progress(self):
        for record in self:
            lines = record.line_ids
            record.line_count = len(lines)
            record.achieved_count = len(lines.filtered(lambda line: line.status == 'achieved'))
            record.progress = (
                sum(lines.mapped('progress')) / len(lines) if lines else 0.0)

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_fill_from_gaps(self):
        """Seed the plan from the employee's open skill gaps."""
        self.ensure_one()
        gaps = self.env['hr.training.skill.gap'].search([
            ('employee_id', '=', self.employee_id.id),
            ('gap_status', '!=', 'met'),
        ])
        existing_skills = self.line_ids.mapped('skill_id')
        values = []
        for gap in gaps:
            if gap.skill_id in existing_skills:
                continue
            course = gap.recommended_course_ids[:1]
            values.append({
                'idp_id': self.id,
                'skill_id': gap.skill_id.id,
                'skill_type_id': gap.skill_type_id.id,
                'current_level_id': gap.current_level_id.id,
                'target_level_id': gap.required_level_id.id,
                'course_id': course.id if course else False,
                'target_date': self.date_to,
            })
        if values:
            self.env['hr.training.idp.line'].create(values)
        return True


class HrTrainingIdpLine(models.Model):
    _name = 'hr.training.idp.line'
    _description = "Individual Development Plan Action"
    _order = 'target_date, id'

    idp_id = fields.Many2one(
        'hr.training.idp', string="Development Plan", required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(
        related='idp_id.employee_id', string="Employee", store=True, readonly=True)
    skill_type_id = fields.Many2one('hr.skill.type', string="Skill Type")
    skill_id = fields.Many2one(
        'hr.skill', string="Skill", domain="[('skill_type_id', '=', skill_type_id)]")
    current_level_id = fields.Many2one(
        'hr.skill.level', string="Current Level", domain="[('skill_type_id', '=', skill_type_id)]")
    target_level_id = fields.Many2one(
        'hr.skill.level', string="Target Level", domain="[('skill_type_id', '=', skill_type_id)]")
    course_id = fields.Many2one('hr.training.course', string="Course")
    action_description = fields.Char(string="Action")
    target_date = fields.Date(string="Target Date")
    progress = fields.Float(string="Progress %", digits=(5, 2))
    status = fields.Selection(
        selection=[
            ('not_started', "Not Started"),
            ('in_progress', "In Progress"),
            ('achieved', "Achieved"),
            ('dropped', "Dropped"),
        ],
        string="Status", default='not_started', required=True)
    note = fields.Char(string="Note")

    _sql_constraints = [
        ('progress_range', 'CHECK(progress >= 0 AND progress <= 100)',
         "Progress must be between 0 and 100."),
    ]

    @api.onchange('status')
    def _onchange_status(self):
        if self.status == 'achieved':
            self.progress = 100.0
        elif self.status == 'not_started':
            self.progress = 0.0
