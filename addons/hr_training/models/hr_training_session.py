from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HrTrainingSession(models.Model):
    _name = 'hr.training.session'
    _description = "Training Session"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'

    name = fields.Char(string="Reference", copy=False, readonly=True, default="New")
    course_id = fields.Many2one(
        'hr.training.course', string="Course", required=True, tracking=True, index=True)
    category_id = fields.Many2one(
        related='course_id.category_id', string="Category", store=True, readonly=True)
    plan_id = fields.Many2one('hr.training.plan', string="Training Plan", tracking=True)
    color = fields.Integer(string="Colour")

    instructor_id = fields.Many2one('hr.training.instructor', string="Instructor", tracking=True)
    institute_id = fields.Many2one(
        'res.partner', string="Institute", domain="[('is_company', '=', True)]")

    date_start = fields.Datetime(string="Start", required=True, tracking=True,
                                 default=fields.Datetime.now)
    date_end = fields.Datetime(string="End", required=True, tracking=True)
    duration_hours = fields.Float(string="Duration (hours)", tracking=True)
    location = fields.Char(string="Location", tracking=True)
    venue_partner_id = fields.Many2one('res.partner', string="Venue")

    capacity = fields.Integer(string="Capacity", default=0,
                              help="0 means unlimited seats.")
    seats_taken = fields.Integer(string="Enrolled", compute='_compute_seats', store=True)
    seats_available = fields.Integer(string="Seats Left", compute='_compute_seats', store=True)
    seats_pct = fields.Float(string="Fill Rate", compute='_compute_seats', store=True, digits=(5, 2))

    cost_basis = fields.Selection(
        selection=[('per_participant', "Per Participant"), ('per_session', "Per Session")],
        string="Cost Basis", required=True, default='per_participant')
    unit_cost = fields.Monetary(string="Unit Cost", currency_field='currency_id', tracking=True)
    total_cost = fields.Monetary(
        string="Total Cost", currency_field='currency_id', compute='_compute_total_cost', store=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    enrollment_ids = fields.One2many('hr.training.enrollment', 'session_id', string="Participants")
    evaluation_ids = fields.One2many('hr.training.evaluation', 'session_id', string="Evaluations")
    need_ids = fields.One2many('hr.training.need', 'session_id', string="Needs Covered")

    attendance_confirmed = fields.Boolean(string="Attendance Confirmed", readonly=True, copy=False)
    confirmed_by_id = fields.Many2one('res.users', string="Confirmed By", readonly=True, copy=False)
    confirm_date = fields.Datetime(string="Confirmed On", readonly=True, copy=False)
    notification_sent = fields.Boolean(string="Notified", readonly=True, copy=False)

    attendance_rate = fields.Float(
        string="Attendance Rate", compute='_compute_results', store=True, digits=(5, 2))
    pass_rate = fields.Float(
        string="Pass Rate", compute='_compute_results', store=True, digits=(5, 2))
    satisfaction_avg = fields.Float(
        string="Satisfaction", compute='_compute_satisfaction', digits=(5, 2))

    note = fields.Html(string="Notes")

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('confirmed', "Confirmed"),
            ('in_progress', "In Progress"),
            ('done', "Done"),
            ('cancelled', "Cancelled"),
        ],
        string="Status", default='draft', required=True, tracking=True, index=True)

    _sql_constraints = [
        ('positive_capacity', 'CHECK(capacity >= 0)', "Capacity cannot be negative."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == "New":
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.training.session') or "New"
        return super().create(vals_list)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for record in self:
            if record.date_end <= record.date_start:
                raise ValidationError(_("A session must end after it starts."))

    @api.constrains('capacity', 'enrollment_ids')
    def _check_capacity(self):
        for record in self:
            if record.capacity and len(record.enrollment_ids) > record.capacity:
                raise ValidationError(_(
                    "Session %(session)s takes %(capacity)s participants; "
                    "%(enrolled)s are enrolled.",
                    session=record.name, capacity=record.capacity,
                    enrolled=len(record.enrollment_ids)))

    @api.depends('enrollment_ids', 'capacity')
    def _compute_seats(self):
        for record in self:
            taken = len(record.enrollment_ids.filtered(lambda e: e.state != 'cancelled'))
            record.seats_taken = taken
            record.seats_available = max(record.capacity - taken, 0) if record.capacity else 0
            record.seats_pct = (taken / record.capacity) * 100.0 if record.capacity else 0.0

    @api.depends('cost_basis', 'unit_cost', 'seats_taken')
    def _compute_total_cost(self):
        for record in self:
            if record.cost_basis == 'per_participant':
                record.total_cost = record.unit_cost * record.seats_taken
            else:
                record.total_cost = record.unit_cost

    @api.depends('enrollment_ids.attendance_status', 'enrollment_ids.result')
    def _compute_results(self):
        for record in self:
            active = record.enrollment_ids.filtered(lambda e: e.state != 'cancelled')
            present = active.filtered(lambda e: e.attendance_status in ('present', 'partial'))
            graded = active.filtered(lambda e: e.result in ('passed', 'failed'))
            passed = active.filtered(lambda e: e.result == 'passed')
            record.attendance_rate = (len(present) / len(active)) * 100.0 if active else 0.0
            record.pass_rate = (len(passed) / len(graded)) * 100.0 if graded else 0.0

    def _compute_satisfaction(self):
        data = self.env['hr.training.evaluation']._read_group(
            [('session_id', 'in', self.ids), ('eval_type', '=', 'satisfaction'),
             ('state', '=', 'done')],
            groupby=['session_id'], aggregates=['score_pct:avg'])
        averages = {session.id: avg or 0.0 for session, avg in data}
        for record in self:
            record.satisfaction_avg = averages.get(record.id, 0.0)

    @api.onchange('course_id')
    def _onchange_course_id(self):
        if not self.course_id:
            return
        course = self.course_id
        self.duration_hours = course.duration_hours
        self.cost_basis = course.cost_basis
        self.unit_cost = course.standard_cost
        self.institute_id = course.institute_id
        if len(course.instructor_ids) == 1:
            self.instructor_id = course.instructor_ids

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_confirm(self):
        for record in self:
            if not record.enrollment_ids:
                raise UserError(_("Enrol at least one participant before confirming %s.", record.name))
        self.write({'state': 'confirmed'})
        self.enrollment_ids.filtered(lambda e: e.state == 'registered').write({'state': 'confirmed'})
        self.action_notify_attendees()

    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_done(self):
        for record in self:
            record.enrollment_ids.filtered(
                lambda e: e.state not in ('cancelled', 'completed'))._close_enrollment()
        self.write({'state': 'done'})
        self._schedule_instructor_confirmation()

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        self.enrollment_ids.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_notify_attendees(self):
        """Mail every enrolled employee. Requirement A45."""
        template = self.env.ref(
            'hr_training.mail_template_session_invitation', raise_if_not_found=False)
        if not template:
            return False
        for record in self:
            for enrollment in record.enrollment_ids.filtered(lambda e: e.state != 'cancelled'):
                if enrollment.employee_id.work_email:
                    template.send_mail(enrollment.id, force_send=False)
            record.notification_sent = True
        return True

    def action_confirm_attendance(self):
        """Instructor sign-off on the attendance sheet. Requirement A49."""
        self.write({
            'attendance_confirmed': True,
            'confirmed_by_id': self.env.user.id,
            'confirm_date': fields.Datetime.now(),
        })
        self.enrollment_ids.write({'instructor_confirmed': True})
        return True

    def _schedule_instructor_confirmation(self):
        for record in self:
            user = record.instructor_id.employee_id.user_id
            if user and not record.attendance_confirmed:
                record.activity_schedule(
                    'mail.mail_activity_data_todo',
                    user_id=user.id,
                    summary=_("Confirm attendance for %s", record.name),
                )

    def action_send_evaluations(self):
        """Create the pending evaluation records for this session. A67-A70."""
        Evaluation = self.env['hr.training.evaluation']
        created = Evaluation
        for record in self:
            created |= Evaluation._generate_for_session(record)
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_evaluation')
        action['domain'] = [('id', 'in', created.ids)]
        return action

    def action_open_attendance(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_enrollment')
        action['domain'] = [('session_id', '=', self.id)]
        action['context'] = {'default_session_id': self.id}
        return action

    def action_enroll(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Enrol Participants"),
            'res_model': 'hr.training.enroll.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_session_id': self.id,
                'default_course_id': self.course_id.id,
            },
        }
