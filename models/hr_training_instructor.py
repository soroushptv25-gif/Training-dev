from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrTrainingInstructor(models.Model):
    _name = 'hr.training.instructor'
    _description = "Training Instructor"
    _inherit = ['mail.thread']
    _order = 'name'

    name = fields.Char(string="Name", required=True, tracking=True)
    active = fields.Boolean(string="Active", default=True)
    color = fields.Integer(string="Colour")
    instructor_type = fields.Selection(
        selection=[('internal', "Internal"), ('external', "External")],
        string="Type", required=True, default='internal', tracking=True)

    employee_id = fields.Many2one('hr.employee', string="Employee", tracking=True)
    partner_id = fields.Many2one('res.partner', string="Contact", tracking=True)
    institute_id = fields.Many2one(
        'res.partner', string="Institute", domain="[('is_company', '=', True)]")

    image_128 = fields.Image(string="Photo", max_width=128, max_height=128)
    email = fields.Char(string="Email")
    phone = fields.Char(string="Phone")
    biography = fields.Html(string="Biography")

    specialty_skill_ids = fields.Many2many('hr.skill', string="Specialities")
    course_ids = fields.Many2many('hr.training.course', string="Courses")
    cv_attachment_ids = fields.Many2many(
        'ir.attachment', 'hr_training_instructor_attachment_rel', 'instructor_id', 'attachment_id',
        string="Documents")

    hourly_rate = fields.Monetary(string="Hourly Rate", currency_field='currency_id')
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    rating_avg = fields.Float(string="Rating", compute='_compute_rating', store=True, digits=(3, 2))
    rating_count = fields.Integer(string="Ratings", compute='_compute_rating', store=True)
    rating_override = fields.Float(
        string="Manual Rating", digits=(3, 2),
        help="Set by the training officer to override the participant average. "
             "Leave at zero to use the computed average.")
    rating_display = fields.Float(
        string="Effective Rating", compute='_compute_rating_display', store=True, digits=(3, 2))

    session_ids = fields.One2many('hr.training.session', 'instructor_id', string="Sessions")
    session_count = fields.Integer(string="Total Sessions", compute="_compute_session_stats")
    total_hours = fields.Float(string="Hours Taught", compute='_compute_session_stats')

    _sql_constraints = [
        ('rating_override_range', 'CHECK(rating_override >= 0 AND rating_override <= 5)',
         "A manual rating must be between 0 and 5."),
    ]

    @api.depends('rating_override', 'rating_avg')
    def _compute_rating_display(self):
        for record in self:
            record.rating_display = record.rating_override or record.rating_avg

    @api.depends('session_ids.evaluation_ids.score_pct', 'session_ids.evaluation_ids.state')
    def _compute_rating(self):
        data = self.env['hr.training.evaluation']._read_group(
            [('instructor_id', 'in', self.ids), ('eval_type', '=', 'instructor'),
             ('state', '=', 'done')],
            groupby=['instructor_id'], aggregates=['score_pct:avg', '__count'])
        stats = {instructor.id: (avg or 0.0, count) for instructor, avg, count in data}
        for record in self:
            average, count = stats.get(record.id, (0.0, 0))
            # score_pct is 0-100; instructor ratings are shown out of 5.
            record.rating_avg = average / 20.0
            record.rating_count = count

    def _compute_session_stats(self):
        data = self.env['hr.training.session']._read_group(
            [('instructor_id', 'in', self.ids)],
            groupby=['instructor_id'], aggregates=['__count', 'duration_hours:sum'])
        stats = {instructor.id: (count, hours or 0.0) for instructor, count, hours in data}
        for record in self:
            count, hours = stats.get(record.id, (0, 0.0))
            record.session_count = count
            record.total_hours = hours

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.name = self.employee_id.name
            self.email = self.employee_id.work_email
            self.phone = self.employee_id.work_phone
            self.image_128 = self.employee_id.image_128

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            self.name = self.partner_id.name
            self.email = self.partner_id.email
            self.phone = self.partner_id.phone

    @api.constrains('instructor_type', 'employee_id', 'partner_id')
    def _check_link(self):
        for record in self:
            if record.instructor_type == 'internal' and not record.employee_id:
                raise ValidationError(_("An internal instructor must be linked to an employee."))
            if record.instructor_type == 'external' and not (record.partner_id or record.institute_id):
                raise ValidationError(_(
                    "An external instructor must be linked to a contact or an institute."))

    def action_view_sessions(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_session')
        action['domain'] = [('instructor_id', '=', self.id)]
        action['context'] = {'default_instructor_id': self.id}
        return action
