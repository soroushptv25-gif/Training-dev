from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrTrainingRequestWizard(models.TransientModel):
    """A manager asking for a course on behalf of their people.

    Creating one training need at a time works, but a manager usually wants the
    same course for several of their team at once. This raises one need per
    employee, already carrying the manager's approval -- they are the requester,
    so asking them to approve their own request again would be theatre.
    """

    _name = 'hr.training.request.wizard'
    _description = "Request Training for Employees"

    course_id = fields.Many2one(
        'hr.training.course', string="Course", required=True,
        domain="[('state', '=', 'available')]")
    course_is_mandatory = fields.Boolean(related='course_id.is_mandatory', readonly=True)

    employee_ids = fields.Many2many('hr.employee', string="Employees", required=True)
    # Scopes the dropdown to the requester's own reports, so typing a name
    # searches a handful of people rather than the whole company.
    allowed_employee_ids = fields.Many2many(
        'hr.employee', 'hr_training_request_allowed_rel', 'wizard_id', 'employee_id',
        string="Selectable Employees", compute='_compute_allowed_employee_ids')

    priority = fields.Selection(
        selection=[('0', "Low"), ('1', "Medium"), ('2', "High")],
        string="Priority", default='1', required=True)
    target_date = fields.Date(string="Needed By")
    justification = fields.Text(string="Justification")

    already_covered_ids = fields.Many2many(
        'hr.employee', 'hr_training_request_covered_rel', 'wizard_id', 'employee_id',
        string="Already Requested", compute='_compute_already_covered',
        help="These already have an open request or enrolment for this course.")

    def _my_team(self):
        """Subordinates of the caller, the whole tree, excluding themselves."""
        employee = self.env.user.employee_id
        if not employee:
            return self.env['hr.employee']
        return self.env['hr.employee'].search([
            ('id', 'child_of', employee.id), ('id', '!=', employee.id)])

    @api.depends_context('uid')
    def _compute_allowed_employee_ids(self):
        # Officers and admins request for anyone; a manager only for their tree.
        if self.env.user.has_group('hr_training.group_training_officer'):
            allowed = self.env['hr.employee'].search([])
        else:
            allowed = self._my_team()
        for wizard in self:
            wizard.allowed_employee_ids = allowed

    @api.depends('course_id', 'employee_ids')
    def _compute_already_covered(self):
        open_states = ('draft', 'submitted', 'manager_approved', 'officer_approved', 'planned')
        for wizard in self:
            if not wizard.course_id or not wizard.employee_ids:
                wizard.already_covered_ids = False
                continue
            needs = self.env['hr.training.need'].sudo().search([
                ('course_id', '=', wizard.course_id.id),
                ('employee_id', 'in', wizard.employee_ids.ids),
                ('state', 'in', open_states),
            ])
            wizard.already_covered_ids = needs.mapped('employee_id')

    def action_request(self):
        """Raise the needs, pre-approved by the requesting manager."""
        self.ensure_one()
        targets = self.employee_ids - self.already_covered_ids
        if not targets:
            raise UserError(_(
                "Every employee selected already has an open request for %s.",
                self.course_id.name))

        # The manager is the requester, so there is no manager approval stage:
        # these sit at Submitted waiting on the training officer alone.
        Need = self.env['hr.training.need']
        needs = Need.create([{
            'employee_id': employee.id,
            'course_id': self.course_id.id,
            'source': 'position' if self.course_id.is_mandatory else 'adhoc',
            'priority': self.priority,
            'target_date': self.target_date,
            'justification': self.justification or _(
                "Requested by %s for their team.", self.env.user.name),
            'state': 'submitted',
            'requested_by_manager': True,
        } for employee in targets])

        needs._notify_next_approver()

        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_need')
        action['domain'] = [('id', 'in', needs.ids)]
        action['context'] = {}
        return action
