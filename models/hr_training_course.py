from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression


class HrTrainingCourseCategory(models.Model):
    _name = 'hr.training.course.category'
    _description = "Training Course Category"
    _order = 'sequence, name'

    name = fields.Char(string="Name", required=True, translate=True)
    code = fields.Char(string="Code")
    kind = fields.Selection(
        selection=[
            ('mandatory', "Mandatory"),
            ('refresher', "Refresher"),
            ('individual', "Individual Development"),
            ('managerial', "Managerial"),
            ('skill', "Skill"),
            ('other', "Other"),
        ],
        string="Kind", required=True, default='other',
        help="The families of course named in the requirements. Drives default "
             "behaviour such as certificate validity and report grouping.")
    sequence = fields.Integer(string="Sequence", default=10)
    color = fields.Integer(string="Colour")
    default_validity_months = fields.Integer(
        string="Default Certificate Validity (months)",
        help="Seeds the validity of new courses in this category. 0 means the "
             "certificate never expires.")
    course_count = fields.Integer(string="Courses", compute='_compute_course_count')
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    def _compute_course_count(self):
        data = self.env['hr.training.course']._read_group(
            [('category_id', 'in', self.ids)], groupby=['category_id'], aggregates=['__count'])
        counts = {category.id: count for category, count in data}
        for record in self:
            record.course_count = counts.get(record.id, 0)


class HrTrainingCourse(models.Model):
    _name = 'hr.training.course'
    _description = "Training Course"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string="Title", required=True, translate=True, tracking=True)
    code = fields.Char(string="Reference", copy=False, readonly=True, default="New")
    active = fields.Boolean(string="Active", default=True)
    color = fields.Integer(string="Colour")
    description = fields.Html(string="Description", translate=True)

    category_id = fields.Many2one(
        'hr.training.course.category', string="Category", required=True, tracking=True)
    category_kind = fields.Selection(related='category_id.kind', store=True, string="Category Kind")
    delivery_type = fields.Selection(
        selection=[('internal', "Internal"), ('external', "External")],
        string="Delivery", required=True, default='internal', tracking=True,
        help="Internal courses are run by the company; external ones are bought "
             "from a training institute.")
    is_mandatory = fields.Boolean(
        string="Mandatory", tracking=True,
        help="Marks the course as compulsory. Which positions must take it, and "
             "how often, is defined in the Training Matrix.")

    duration_hours = fields.Float(string="Duration (hours)", default=8.0, tracking=True)
    duration_days = fields.Float(string="Duration (days)", compute='_compute_duration_days', store=True)

    cost_basis = fields.Selection(
        selection=[('per_participant', "Per Participant"), ('per_session', "Per Session")],
        string="Cost Basis", required=True, default='per_participant')
    standard_cost = fields.Monetary(string="Standard Cost", currency_field='currency_id', tracking=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    instructor_ids = fields.Many2many('hr.training.instructor', string="Instructors")
    institute_id = fields.Many2one(
        'res.partner', string="Training Institute",
        domain="[('is_company', '=', True)]",
        help="External provider delivering the course.")

    skill_ids = fields.Many2many('hr.skill', string="Skills Developed")
    target_level_id = fields.Many2one(
        'hr.skill.level', string="Level Reached",
        help="Skill level an employee is credited with once they pass this course.")

    validity_months = fields.Integer(
        string="Certificate Validity (months)",
        help="0 means the certificate issued for this course never expires.")
    pass_mark = fields.Float(string="Pass Mark", default=60.0)
    max_score = fields.Float(string="Maximum Score", default=100.0)

    exam_survey_id = fields.Many2one('survey.survey', string="End-of-Course Exam")
    satisfaction_survey_id = fields.Many2one('survey.survey', string="Satisfaction Survey")
    effectiveness_survey_id = fields.Many2one('survey.survey', string="Effectiveness Evaluation")
    instructor_survey_id = fields.Many2one('survey.survey', string="Instructor Evaluation")

    attachment_ids = fields.Many2many(
        'ir.attachment', 'hr_training_course_attachment_rel', 'course_id', 'attachment_id',
        string="Course Material")
    attachment_count = fields.Integer(string="Files", compute='_compute_attachment_count')

    requirement_ids = fields.One2many('hr.training.requirement', 'course_id', string="Required By")
    session_ids = fields.One2many('hr.training.session', 'course_id', string="Sessions")
    session_count = fields.Integer(string="Total Sessions", compute="_compute_counts")
    enrolled_count = fields.Integer(string="Participants", compute='_compute_counts')
    certified_count = fields.Integer(string="Certificates", compute='_compute_counts')
    satisfaction_avg = fields.Float(string="Satisfaction", compute='_compute_satisfaction_avg')

    state = fields.Selection(
        selection=[('draft', "Draft"), ('available', "Available"), ('archived', "Archived")],
        string="Status", default='draft', required=True, tracking=True)

    _sql_constraints = [
        ('positive_duration', 'CHECK(duration_hours > 0)', "Course duration must be greater than zero."),
        ('positive_validity', 'CHECK(validity_months >= 0)', "Certificate validity cannot be negative."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('code') or vals['code'] == "New":
                vals['code'] = self.env['ir.sequence'].next_by_code('hr.training.course') or "New"
        return super().create(vals_list)

    # ------------------------------------------------------------------
    # Mandatory focus
    #
    # While an employee owes mandatory training, the catalogue narrows to just
    # that: nothing else is offered until the obligation is dealt with. This is
    # enforced in _search rather than a record rule because the restriction is
    # conditional on the caller's own open records, which a static rule domain
    # cannot express.
    # ------------------------------------------------------------------
    _OPEN_NEED_STATES = ('draft', 'submitted', 'manager_approved', 'officer_approved', 'planned')
    _OPEN_ENROLMENT_STATES = ('draft', 'registered', 'confirmed', 'attended')

    @api.model
    def _mandatory_focus_ids(self):
        """Mandatory courses the caller owes, or None when the rule doesn't apply.

        Must be called with `hr_training_no_focus` in the context: the searches
        below filter on `course_id.is_mandatory`, which walks back into this
        model's own _search and would otherwise recurse forever.
        """
        enabled = self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.mandatory_focus', 'True')
        if enabled in ('False', 'false', '0', ''):
            return None
        user = self.env.user
        # Anyone who runs training needs the whole catalogue to do their job.
        if user.has_group('hr_training.group_training_manager') or not user.has_group(
                'hr_training.group_training_employee'):
            return None
        employee = user.employee_id
        if not employee:
            return None

        needs = self.env['hr.training.need'].sudo().search([
            ('employee_id', '=', employee.id),
            ('state', 'in', self._OPEN_NEED_STATES),
            ('course_id.is_mandatory', '=', True),
        ])
        enrolments = self.env['hr.training.enrollment'].sudo().search([
            ('employee_id', '=', employee.id),
            ('state', 'in', self._OPEN_ENROLMENT_STATES),
            ('course_id.is_mandatory', '=', True),
        ])
        course_ids = set(needs.mapped('course_id').ids) | set(enrolments.mapped('course_id').ids)
        return sorted(course_ids) or None

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, access_rights_uid=None):
        if not self.env.context.get('hr_training_no_focus'):
            focus = self.with_context(hr_training_no_focus=True)._mandatory_focus_ids()
            if focus:
                domain = expression.AND([domain or [], [('id', 'in', focus)]])
        return super()._search(
            domain, offset=offset, limit=limit, order=order,
            access_rights_uid=access_rights_uid)

    @api.depends('duration_hours')
    def _compute_duration_days(self):
        hours_per_day = float(self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.hours_per_training_day', 8.0)) or 8.0
        for record in self:
            record.duration_days = record.duration_hours / hours_per_day

    def _compute_attachment_count(self):
        for record in self:
            record.attachment_count = len(record.attachment_ids)

    def _compute_counts(self):
        session_data = self.env['hr.training.session']._read_group(
            [('course_id', 'in', self.ids)], groupby=['course_id'], aggregates=['__count'])
        sessions = {course.id: count for course, count in session_data}
        enroll_data = self.env['hr.training.enrollment']._read_group(
            [('course_id', 'in', self.ids)], groupby=['course_id'], aggregates=['__count'])
        enrolled = {course.id: count for course, count in enroll_data}
        cert_data = self.env['hr.training.certificate']._read_group(
            [('course_id', 'in', self.ids)], groupby=['course_id'], aggregates=['__count'])
        certified = {course.id: count for course, count in cert_data}
        for record in self:
            record.session_count = sessions.get(record.id, 0)
            record.enrolled_count = enrolled.get(record.id, 0)
            record.certified_count = certified.get(record.id, 0)

    def _compute_satisfaction_avg(self):
        data = self.env['hr.training.evaluation']._read_group(
            [('course_id', 'in', self.ids), ('eval_type', '=', 'satisfaction'), ('state', '=', 'done')],
            groupby=['course_id'], aggregates=['score_pct:avg'])
        averages = {course.id: avg or 0.0 for course, avg in data}
        for record in self:
            record.satisfaction_avg = averages.get(record.id, 0.0)

    @api.onchange('category_id')
    def _onchange_category_id(self):
        if self.category_id:
            if self.category_id.default_validity_months:
                self.validity_months = self.category_id.default_validity_months
            if self.category_id.kind == 'mandatory':
                self.is_mandatory = True

    @api.constrains('pass_mark', 'max_score')
    def _check_pass_mark(self):
        for record in self:
            if record.max_score <= 0:
                raise ValidationError(_("The maximum score must be greater than zero."))
            if not 0 <= record.pass_mark <= record.max_score:
                raise ValidationError(_("The pass mark must lie between zero and the maximum score."))

    def action_set_available(self):
        self.write({'state': 'available'})

    def action_set_draft(self):
        self.write({'state': 'draft'})

    def action_archive_course(self):
        self.write({'state': 'archived', 'active': False})

    def action_view_sessions(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_session')
        action['domain'] = [('course_id', '=', self.id)]
        action['context'] = {'default_course_id': self.id}
        return action

    def action_view_enrollments(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_enrollment')
        action['domain'] = [('course_id', '=', self.id)]
        return action

    def action_view_certificates(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_certificate')
        action['domain'] = [('course_id', '=', self.id)]
        action['context'] = {'default_course_id': self.id}
        return action
