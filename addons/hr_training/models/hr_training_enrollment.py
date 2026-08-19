from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HrTrainingEnrollment(models.Model):
    """One employee on one session: assignment, attendance, score and result."""

    _name = 'hr.training.enrollment'
    _description = "Training Enrolment"
    _inherit = ['mail.thread']
    _order = 'session_date_start desc, employee_id'
    _rec_name = 'employee_id'

    session_id = fields.Many2one(
        'hr.training.session', string="Session", required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, ondelete='cascade', index=True)
    course_id = fields.Many2one(
        related='session_id.course_id', string="Course", store=True, readonly=True, index=True)
    category_id = fields.Many2one(
        related='session_id.category_id', string="Category", store=True, readonly=True)
    plan_id = fields.Many2one(related='session_id.plan_id', string="Plan", store=True, readonly=True)
    instructor_id = fields.Many2one(
        related='session_id.instructor_id', string="Instructor", store=True, readonly=True)
    session_date_start = fields.Datetime(
        related='session_id.date_start', string="Session Date", store=True, readonly=True)
    session_hours = fields.Float(
        related='session_id.duration_hours', string="Session Hours", readonly=True)
    department_id = fields.Many2one(
        related='employee_id.department_id', string="Department", store=True, readonly=True)
    job_id = fields.Many2one(related='employee_id.job_id', string="Position", store=True, readonly=True)
    manager_id = fields.Many2one(
        related='employee_id.parent_id', string="Manager", store=True, readonly=True)
    company_id = fields.Many2one(
        related='session_id.company_id', string="Company", store=True, readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    need_id = fields.Many2one('hr.training.need', string="Training Need")

    attendance_status = fields.Selection(
        selection=[
            ('pending', "Pending"),
            ('present', "Present"),
            ('partial', "Partial"),
            ('absent', "Absent"),
        ],
        string="Attendance", default='pending', required=True, tracking=True, index=True)
    attended_hours = fields.Float(string="Hours Attended")
    attendance_pct = fields.Float(
        string="Attendance %", compute='_compute_attendance_pct', store=True, digits=(5, 2))
    absence_reason = fields.Text(string="Absence Reason")
    instructor_confirmed = fields.Boolean(string="Confirmed by Instructor", tracking=True)
    attendance_line_ids = fields.One2many(
        'hr.training.attendance.line', 'enrollment_id', string="Daily Attendance")

    score = fields.Float(string="Score", tracking=True)
    max_score = fields.Float(related='course_id.max_score', string="Out Of", readonly=True)
    pass_mark = fields.Float(related='course_id.pass_mark', string="Pass Mark", readonly=True)
    result = fields.Selection(
        selection=[('pending', "Pending"), ('passed', "Passed"), ('failed', "Failed")],
        # No default and no required: a default would mark the field as set and
        # skip the compute at create time.
        string="Result", tracking=True, index=True,
        compute='_compute_result', store=True, readonly=False,
        help="Derived from the score against the course pass mark; the training "
             "officer can override it.")

    certificate_id = fields.Many2one(
        'hr.training.certificate', string="Certificate", readonly=True, copy=False)
    certificate_file = fields.Binary(string="Certificate File", attachment=True)
    certificate_filename = fields.Char(string="Certificate Filename")

    cost = fields.Monetary(
        string="Cost", currency_field='currency_id', compute='_compute_cost', store=True,
        help="This participant's share of the session cost.")

    exam_input_id = fields.Many2one('survey.user_input', string="Exam Response", readonly=True)
    satisfaction_input_id = fields.Many2one(
        'survey.user_input', string="Satisfaction Response", readonly=True)

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('registered', "Registered"),
            ('confirmed', "Confirmed"),
            ('attended', "Attended"),
            ('completed', "Completed"),
            ('cancelled', "Cancelled"),
        ],
        string="Status", default='registered', required=True, tracking=True, index=True)

    _sql_constraints = [
        ('unique_participant', 'unique(session_id, employee_id)',
         "That employee is already enrolled in this session."),
        ('positive_score', 'CHECK(score >= 0)', "A score cannot be negative."),
    ]

    @api.constrains('session_id', 'state')
    def _check_session_capacity(self):
        """Guard capacity here, not only on the session.

        A constraint declared on the session's One2many does not fire when an
        enrolment is created directly, which is exactly how the wizard and the
        session form both create them.
        """
        for record in self:
            session = record.session_id
            if not session.capacity:
                continue
            taken = self.env['hr.training.enrollment'].search_count([
                ('session_id', '=', session.id),
                ('state', '!=', 'cancelled'),
            ])
            if taken > session.capacity:
                raise ValidationError(_(
                    "Session %(session)s takes %(capacity)s participants; "
                    "%(enrolled)s are enrolled.",
                    session=session.name, capacity=session.capacity, enrolled=taken))

    @api.constrains('score', 'course_id')
    def _check_score(self):
        for record in self:
            if record.course_id and record.score > record.course_id.max_score:
                raise ValidationError(_(
                    "The score cannot exceed the course maximum of %s.",
                    record.course_id.max_score))

    @api.depends('attended_hours', 'session_hours')
    def _compute_attendance_pct(self):
        for record in self:
            record.attendance_pct = (
                (record.attended_hours / record.session_hours) * 100.0
                if record.session_hours else 0.0)

    @api.depends('score', 'attendance_status', 'course_id.pass_mark')
    def _compute_result(self):
        for record in self:
            if record.attendance_status == 'absent':
                record.result = 'failed'
            elif record.attendance_status == 'pending':
                record.result = 'pending'
            elif record.course_id and record.score >= record.course_id.pass_mark:
                record.result = 'passed'
            else:
                record.result = 'failed'

    @api.depends('session_id.cost_basis', 'session_id.unit_cost', 'session_id.seats_taken',
                 'state')
    def _compute_cost(self):
        for record in self:
            session = record.session_id
            if record.state == 'cancelled' or not session:
                record.cost = 0.0
            elif session.cost_basis == 'per_participant':
                record.cost = session.unit_cost
            else:
                record.cost = session.unit_cost / session.seats_taken if session.seats_taken else 0.0

    def _sync_attended_hours_from_lines(self):
        """Roll daily attendance up into the enrolment total."""
        for record in self:
            if record.attendance_line_ids:
                record.attended_hours = sum(
                    record.attendance_line_ids.filtered('present').mapped('hours'))

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_mark_present(self):
        for record in self:
            record.write({
                'attendance_status': 'present',
                'attended_hours': record.session_hours,
                'state': 'attended',
            })

    def action_mark_absent(self):
        self.write({
            'attendance_status': 'absent',
            'attended_hours': 0.0,
            'state': 'attended',
        })

    def action_complete(self):
        self._close_enrollment()

    def _close_enrollment(self):
        """Finish the enrolment: issue the certificate and credit the skill."""
        auto_issue = self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.auto_issue_certificate', 'True')
        auto_issue = auto_issue not in ('False', 'false', '0', '')
        for record in self:
            record.state = 'completed'
            if record.result == 'passed':
                if auto_issue and not record.certificate_id:
                    record.certificate_id = record._create_certificate()
                record._credit_skill()
                record.need_id.filtered(lambda n: n.state != 'done').write({'state': 'done'})
        employees = self.mapped('employee_id')
        if employees:
            self.env['hr.training.compliance'].sudo().refresh_compliance(employees.ids)
            self.env['hr.training.skill.gap'].sudo().refresh_gaps(employees.ids)
        return True

    def _create_certificate(self):
        self.ensure_one()
        return self.env['hr.training.certificate'].create({
            'employee_id': self.employee_id.id,
            'course_id': self.course_id.id,
            'session_id': self.session_id.id,
            'enrollment_id': self.id,
            'issue_date': fields.Date.context_today(self),
            'institute_id': self.session_id.institute_id.id,
            'certificate_file': self.certificate_file,
            'certificate_filename': self.certificate_filename,
        })

    def _credit_skill(self):
        """Raise the employee's skill level to the level the course grants."""
        self.ensure_one()
        course = self.course_id
        if not course.target_level_id:
            return
        EmployeeSkill = self.env['hr.employee.skill'].sudo()
        for skill in course.skill_ids:
            if skill.skill_type_id != course.target_level_id.skill_type_id:
                continue
            existing = EmployeeSkill.search([
                ('employee_id', '=', self.employee_id.id),
                ('skill_id', '=', skill.id),
            ], limit=1)
            if existing:
                if existing.skill_level_id.level_progress < course.target_level_id.level_progress:
                    existing.skill_level_id = course.target_level_id
            else:
                EmployeeSkill.create({
                    'employee_id': self.employee_id.id,
                    'skill_type_id': skill.skill_type_id.id,
                    'skill_id': skill.id,
                    'skill_level_id': course.target_level_id.id,
                })

    def action_cancel(self):
        for record in self:
            if record.state == 'completed':
                raise UserError(_("A completed enrolment cannot be cancelled."))
        self.write({'state': 'cancelled'})

    def action_view_certificate(self):
        self.ensure_one()
        if not self.certificate_id:
            raise UserError(_("No certificate has been issued for this enrolment."))
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.training.certificate',
            'res_id': self.certificate_id.id,
            'view_mode': 'form',
        }


class HrTrainingAttendanceLine(models.Model):
    """Optional day-by-day attendance for multi-day courses."""

    _name = 'hr.training.attendance.line'
    _description = "Daily Training Attendance"
    _order = 'date, id'

    enrollment_id = fields.Many2one(
        'hr.training.enrollment', string="Enrolment", required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(
        related='enrollment_id.employee_id', string="Employee", store=True, readonly=True)
    session_id = fields.Many2one(
        related='enrollment_id.session_id', string="Session", store=True, readonly=True)
    date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    present = fields.Boolean(string="Present", default=True)
    hours = fields.Float(string="Hours")
    note = fields.Char(string="Note")

    _sql_constraints = [
        ('unique_day', 'unique(enrollment_id, date)',
         "Attendance for that day is already recorded."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.enrollment_id._sync_attended_hours_from_lines()
        return lines

    def write(self, vals):
        result = super().write(vals)
        self.enrollment_id._sync_attended_hours_from_lines()
        return result
