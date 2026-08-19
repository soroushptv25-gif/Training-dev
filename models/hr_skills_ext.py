from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrJobSkill(models.Model):
    """Skill required by a position.

    Odoo's Skills Management only stores skills per *employee*
    (``hr.employee.skill``).  Without the job-side requirement there is nothing
    to compare an employee against, so no gap can be computed.  This model is
    that missing half.
    """

    _name = 'hr.job.skill'
    _description = "Skill Required by a Position"
    _order = 'job_id, skill_type_id, skill_id'

    job_id = fields.Many2one('hr.job', string="Position", required=True, ondelete='cascade', index=True)
    skill_type_id = fields.Many2one(
        'hr.skill.type', string="Skill Type", required=True, ondelete='cascade',
        default=lambda self: self.env['hr.skill.type'].search([], limit=1))
    skill_id = fields.Many2one(
        'hr.skill', string="Skill", required=True, ondelete='cascade',
        domain="[('skill_type_id', '=', skill_type_id)]")
    required_level_id = fields.Many2one(
        'hr.skill.level', string="Required Level", required=True, ondelete='cascade',
        domain="[('skill_type_id', '=', skill_type_id)]")
    required_progress = fields.Integer(
        string="Required Progress", related='required_level_id.level_progress', store=True)
    is_critical = fields.Boolean(
        string="Critical", help="A gap on a critical skill is escalated in the gap report.")
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    _sql_constraints = [
        ('unique_job_skill', 'unique(job_id, skill_id)',
         "This skill is already required by that position."),
    ]

    @api.constrains('skill_id', 'skill_type_id', 'required_level_id')
    def _check_skill_consistency(self):
        for record in self:
            if record.skill_id not in record.skill_type_id.skill_ids:
                raise ValidationError(_(
                    "Skill %(skill)s does not belong to skill type %(type)s.",
                    skill=record.skill_id.name, type=record.skill_type_id.name))
            if record.required_level_id not in record.skill_type_id.skill_level_ids:
                raise ValidationError(_(
                    "Level %(level)s is not valid for skill type %(type)s.",
                    level=record.required_level_id.name, type=record.skill_type_id.name))

    @api.onchange('skill_type_id')
    def _onchange_skill_type_id(self):
        self.skill_id = False
        self.required_level_id = False


class HrCareerPath(models.Model):
    _name = 'hr.career.path'
    _description = "Career Development Path"
    _order = 'sequence, id'

    name = fields.Char(string="Name", required=True, translate=True)
    sequence = fields.Integer(string="Sequence", default=10)
    active = fields.Boolean(string="Active", default=True)
    from_job_id = fields.Many2one('hr.job', string="From Position", required=True)
    to_job_id = fields.Many2one('hr.job', string="To Position", required=True)
    min_years_in_role = fields.Float(string="Minimum Years in Role")
    required_course_ids = fields.Many2many('hr.training.course', string="Required Courses")
    skill_ids = fields.One2many('hr.career.path.skill', 'path_id', string="Required Skills")
    note = fields.Html(string="Notes")
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    color = fields.Integer(string="Colour")

    course_count = fields.Integer(string="Courses Required", compute='_compute_requirement_counts')
    skill_count = fields.Integer(string="Skills Required", compute='_compute_requirement_counts')

    @api.depends('required_course_ids', 'skill_ids')
    def _compute_requirement_counts(self):
        for record in self:
            record.course_count = len(record.required_course_ids)
            record.skill_count = len(record.skill_ids)

    @api.constrains('from_job_id', 'to_job_id')
    def _check_distinct_jobs(self):
        for record in self:
            if record.from_job_id == record.to_job_id:
                raise ValidationError(_("A career path must lead to a different position."))


class HrCareerPathSkill(models.Model):
    _name = 'hr.career.path.skill'
    _description = "Skill Required by a Career Path"
    _order = 'path_id, skill_id'

    path_id = fields.Many2one('hr.career.path', string="Career Path", required=True, ondelete='cascade')
    skill_type_id = fields.Many2one('hr.skill.type', string="Skill Type", required=True, ondelete='cascade')
    skill_id = fields.Many2one(
        'hr.skill', string="Skill", required=True, ondelete='cascade',
        domain="[('skill_type_id', '=', skill_type_id)]")
    required_level_id = fields.Many2one(
        'hr.skill.level', string="Required Level", required=True, ondelete='cascade',
        domain="[('skill_type_id', '=', skill_type_id)]")
