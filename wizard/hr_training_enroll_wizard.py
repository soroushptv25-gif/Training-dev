from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrTrainingEnrollWizard(models.TransientModel):
    """Bulk assignment of employees to a session. Requirement A40."""

    _name = 'hr.training.enroll.wizard'
    _description = "Enrol Employees in Training"

    course_id = fields.Many2one('hr.training.course', string="Course", required=True)
    session_id = fields.Many2one(
        'hr.training.session', string="Session",
        domain="[('course_id', '=', course_id), ('state', 'in', ('draft', 'confirmed'))]")
    create_session = fields.Boolean(
        string="Create a New Session",
        help="Tick to schedule a new session instead of adding to an existing one.")
    plan_id = fields.Many2one('hr.training.plan', string="Training Plan")
    date_start = fields.Datetime(string="Start", default=fields.Datetime.now)
    date_end = fields.Datetime(string="End")
    instructor_id = fields.Many2one('hr.training.instructor', string="Instructor")
    location = fields.Char(string="Location")
    capacity = fields.Integer(string="Capacity")

    employee_ids = fields.Many2many('hr.employee', string="Employees")
    department_id = fields.Many2one(
        'hr.department', string="Add Whole Department",
        help="Selecting a department adds all of its employees to the list.")
    need_ids = fields.Many2many('hr.training.need', string="Training Needs")
    notify = fields.Boolean(string="Notify Employees", default=True)

    seats_warning = fields.Char(string="Warning", compute='_compute_seats_warning')

    @api.onchange('department_id')
    def _onchange_department_id(self):
        if self.department_id:
            employees = self.env['hr.employee'].search([
                ('department_id', 'child_of', self.department_id.id)])
            self.employee_ids = [(4, employee.id) for employee in employees]

    @api.onchange('course_id')
    def _onchange_course_id(self):
        if self.course_id:
            self.capacity = self.capacity or 0
            if len(self.course_id.instructor_ids) == 1:
                self.instructor_id = self.course_id.instructor_ids

    @api.depends('session_id', 'employee_ids', 'create_session')
    def _compute_seats_warning(self):
        for wizard in self:
            wizard.seats_warning = False
            session = wizard.session_id
            if wizard.create_session or not session or not session.capacity:
                continue
            already = set(session.enrollment_ids.mapped('employee_id').ids)
            new_count = len([e for e in wizard.employee_ids if e.id not in already])
            if session.seats_taken + new_count > session.capacity:
                wizard.seats_warning = _(
                    "%(requested)s employees exceed the %(left)s seats left in this session.",
                    requested=new_count, left=session.seats_available)

    def action_enroll(self):
        self.ensure_one()
        if not self.employee_ids:
            raise UserError(_("Select at least one employee."))
        session = self.session_id
        if self.create_session or not session:
            session = self._create_session()
        existing = set(session.enrollment_ids.mapped('employee_id').ids)
        needs_by_employee = {need.employee_id.id: need for need in self.need_ids}

        values = []
        for employee in self.employee_ids:
            if employee.id in existing:
                continue
            need = needs_by_employee.get(employee.id)
            values.append({
                'session_id': session.id,
                'employee_id': employee.id,
                'need_id': need.id if need else False,
                'state': 'registered',
            })
        if session.capacity and session.seats_taken + len(values) > session.capacity:
            raise UserError(_(
                "Only %(left)s seats are left in %(session)s.",
                left=session.seats_available, session=session.name))

        enrollments = self.env['hr.training.enrollment'].create(values) if values else None
        if enrollments:
            for enrollment in enrollments:
                if enrollment.need_id:
                    enrollment.need_id.write({
                        'state': 'planned',
                        'session_id': session.id,
                        'enrollment_id': enrollment.id,
                    })
        if self.notify:
            session.action_notify_attendees()

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.training.session',
            'res_id': session.id,
            'view_mode': 'form',
        }

    def _create_session(self):
        self.ensure_one()
        if not self.date_end:
            raise UserError(_("Give the new session an end date."))
        return self.env['hr.training.session'].create({
            'course_id': self.course_id.id,
            'plan_id': self.plan_id.id,
            'instructor_id': self.instructor_id.id,
            'date_start': self.date_start,
            'date_end': self.date_end,
            'duration_hours': self.course_id.duration_hours,
            'location': self.location,
            'capacity': self.capacity,
            'cost_basis': self.course_id.cost_basis,
            'unit_cost': self.course_id.standard_cost,
            'institute_id': self.course_id.institute_id.id,
        })
