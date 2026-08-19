from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrTrainingRequirement(models.Model):
    """One cell of the training matrix: this position must take this course.

    ``periodicity_months`` is what turns a one-off requirement into a recurring
    refresher, and it is the input the compliance engine uses to work out a due
    date from the last completion.
    """

    _name = 'hr.training.requirement'
    _description = "Training Requirement (Training Matrix)"
    _order = 'job_id, course_id'

    job_id = fields.Many2one('hr.job', string="Position", required=True, ondelete='cascade', index=True)
    course_id = fields.Many2one(
        'hr.training.course', string="Course", required=True, ondelete='cascade', index=True)
    department_id = fields.Many2one(
        'hr.department', string="Department",
        help="Leave empty to apply the requirement to the position in every department.")
    is_mandatory = fields.Boolean(string="Mandatory", default=True)
    periodicity_months = fields.Integer(
        string="Repeat Every (months)",
        help="0 for a one-off requirement. Any other value makes the course a "
             "refresher that falls due again after that many months.")
    grace_days = fields.Integer(
        string="Grace Period (days)", default=0,
        help="Days after the due date before the requirement counts as overdue.")
    due_within_days_of_hire = fields.Integer(
        string="Due Within Days of Hire",
        help="Onboarding requirement: a new joiner must take the course within "
             "this many days. 0 disables the onboarding deadline.")
    notes = fields.Char(string="Notes")
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    _sql_constraints = [
        ('unique_requirement', 'unique(job_id, course_id, department_id)',
         "That course is already required for this position and department."),
        ('positive_periodicity', 'CHECK(periodicity_months >= 0)',
         "The repeat interval cannot be negative."),
    ]

    @api.depends('job_id', 'course_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = "%s / %s" % (
                record.job_id.name or '', record.course_id.name or '')

    @api.constrains('grace_days', 'due_within_days_of_hire')
    def _check_positive_days(self):
        for record in self:
            if record.grace_days < 0 or record.due_within_days_of_hire < 0:
                raise ValidationError(_("Day counts cannot be negative."))

    def action_refresh_compliance(self):
        self.env['hr.training.compliance'].refresh_compliance()
        return True
