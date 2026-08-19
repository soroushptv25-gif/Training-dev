from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HrTrainingNeedCampaign(models.Model):
    _name = 'hr.training.need.campaign'
    _description = "Training Needs Assessment Campaign"
    _inherit = ['mail.thread']
    _order = 'year desc, id desc'

    name = fields.Char(string="Name", required=True, tracking=True)
    year = fields.Integer(
        string="Year", required=True, tracking=True,
        default=lambda self: fields.Date.context_today(self).year)
    source = fields.Selection(
        selection=[
            ('annual', "Annual"),
            ('competency', "Competency-based"),
            ('performance', "Performance-based"),
            ('position', "Position-based"),
        ],
        string="Assessment Basis", required=True, default='annual', tracking=True,
        help="Seeded on every need collected by this campaign.")
    date_from = fields.Date(string="Opens", required=True)
    date_to = fields.Date(string="Closes", required=True)
    department_ids = fields.Many2many('hr.department', string="Departments")
    description = fields.Html(string="Instructions")
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    need_ids = fields.One2many('hr.training.need', 'campaign_id', string="Needs")
    need_count = fields.Integer(string="Total Needs", compute="_compute_stats")
    submitted_count = fields.Integer(string="Submitted", compute='_compute_stats')
    approved_count = fields.Integer(string="Approved", compute='_compute_stats')
    planned_count = fields.Integer(string="Planned", compute='_compute_stats')
    completion_pct = fields.Float(string="Progress %", compute='_compute_stats', digits=(5, 2))

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('open', "Collecting"),
            ('review', "Under Review"),
            ('closed', "Closed"),
        ],
        string="Status", default='draft', required=True, tracking=True)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_to < record.date_from:
                raise ValidationError(_("The campaign must close after it opens."))

    @api.depends('need_ids.state')
    def _compute_stats(self):
        approved_states = ('manager_approved', 'officer_approved', 'planned', 'done')
        for record in self:
            needs = record.need_ids
            record.need_count = len(needs)
            record.submitted_count = len(needs.filtered(lambda n: n.state != 'draft'))
            record.approved_count = len(needs.filtered(lambda n: n.state in approved_states))
            record.planned_count = len(needs.filtered(lambda n: n.state in ('planned', 'done')))
            record.completion_pct = (
                (record.planned_count / record.need_count) * 100.0 if record.need_count else 0.0)

    def action_open(self):
        self.write({'state': 'open'})

    def action_review(self):
        self.write({'state': 'review'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_view_needs(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_need')
        action['domain'] = [('campaign_id', '=', self.id)]
        action['context'] = {
            'default_campaign_id': self.id,
            'default_source': self.source,
        }
        return action


class HrTrainingNeed(models.Model):
    _name = 'hr.training.need'
    _description = "Training Need"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, requested_date desc, id desc'

    name = fields.Char(string="Reference", copy=False, readonly=True, default="New")
    campaign_id = fields.Many2one('hr.training.need.campaign', string="Campaign", tracking=True)
    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, tracking=True, index=True,
        default=lambda self: self.env.user.employee_id)
    department_id = fields.Many2one(
        related='employee_id.department_id', string="Department", store=True, readonly=True)
    job_id = fields.Many2one(
        related='employee_id.job_id', string="Position", store=True, readonly=True)
    manager_id = fields.Many2one(
        related='employee_id.parent_id', string="Manager", store=True, readonly=True)
    company_id = fields.Many2one(
        related='employee_id.company_id', string="Company", store=True, readonly=True)

    source = fields.Selection(
        selection=[
            ('annual', "Annual Assessment"),
            ('competency', "Competency Gap"),
            ('performance', "Performance Review"),
            ('position', "Position Requirement"),
            ('adhoc', "Ad-hoc Request"),
            ('nonconformity', "Training Non-conformity"),
        ],
        string="Source", required=True, default='adhoc', tracking=True, index=True)

    course_id = fields.Many2one('hr.training.course', string="Requested Course", tracking=True)
    skill_id = fields.Many2one('hr.skill', string="Skill")
    target_level_id = fields.Many2one('hr.skill.level', string="Target Level")
    priority = fields.Selection(
        selection=[('0', "Low"), ('1', "Medium"), ('2', "High")],
        string="Priority", default='1', required=True, tracking=True)
    justification = fields.Text(string="Justification")
    requested_date = fields.Date(
        string="Requested On", default=fields.Date.context_today, required=True)
    target_date = fields.Date(string="Needed By")

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('submitted', "Submitted"),
            ('manager_approved', "Manager Approved"),
            ('officer_approved', "Officer Approved"),
            ('planned', "Planned"),
            ('done', "Done"),
            ('rejected', "Rejected"),
        ],
        string="Status", default='draft', required=True, tracking=True, index=True)

    requested_by_manager = fields.Boolean(
        string="Raised by the Manager", readonly=True, copy=False,
        help="The line manager raised this request themselves, so there is no "
             "manager approval step: it goes straight to the training officer.")
    approved_by_manager_id = fields.Many2one('res.users', string="Approved by Manager", readonly=True)
    manager_approval_date = fields.Datetime(string="Manager Approval Date", readonly=True)
    approved_by_officer_id = fields.Many2one('res.users', string="Approved by Officer", readonly=True)
    officer_approval_date = fields.Datetime(string="Officer Approval Date", readonly=True)
    rejection_reason = fields.Text(string="Rejection Reason")

    session_id = fields.Many2one('hr.training.session', string="Session", readonly=True)
    enrollment_id = fields.Many2one('hr.training.enrollment', string="Enrolment", readonly=True)
    compliance_id = fields.Many2one('hr.training.compliance', string="Raised By", readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == "New":
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.training.need') or "New"
        return super().create(vals_list)

    @api.constrains('course_id', 'skill_id')
    def _check_subject(self):
        for record in self:
            if not record.course_id and not record.skill_id:
                raise ValidationError(_(
                    "A training need must name either a course or a skill."))

    @api.onchange('campaign_id')
    def _onchange_campaign_id(self):
        if self.campaign_id:
            self.source = self.campaign_id.source

    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("Only a draft need can be submitted."))
        self.write({'state': 'submitted'})
        self._notify_next_approver()

    def action_manager_approve(self):
        self.write({
            'state': 'manager_approved',
            'approved_by_manager_id': self.env.user.id,
            'manager_approval_date': fields.Datetime.now(),
        })
        self._notify_next_approver()

    def action_officer_approve(self):
        for record in self:
            # A request the manager raised themselves carries no manager
            # approval stage, so the officer may act on it while still
            # submitted.
            allowed = ('manager_approved', 'submitted') if record.requested_by_manager \
                else ('manager_approved',)
            if record.state not in allowed:
                raise UserError(_(
                    "%s is not waiting for the training officer.", record.name))
        self.write({
            'state': 'officer_approved',
            'approved_by_officer_id': self.env.user.id,
            'officer_approval_date': fields.Datetime.now(),
        })

    def action_reject(self):
        for record in self:
            if not record.rejection_reason:
                raise UserError(_(
                    "Give a reason before rejecting %s.", record.name))
        self.write({'state': 'rejected'})

    def action_reset_draft(self):
        self.write({
            'state': 'draft',
            'approved_by_manager_id': False,
            'manager_approval_date': False,
            'approved_by_officer_id': False,
            'officer_approval_date': False,
        })

    def _notify_next_approver(self):
        """Raise an activity on whoever must act next."""
        activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if not activity_type:
            return
        officer_group = self.env.ref('hr_training.group_training_officer', raise_if_not_found=False)
        for record in self:
            if record.state == 'submitted' and not record.requested_by_manager:
                user = record.manager_id.user_id
                summary = _("Approve training need %s", record.name)
            elif record.state == 'submitted' and record.requested_by_manager:
                # No manager stage: the officer is the only approver.
                user = officer_group and officer_group.users[:1]
                summary = _("Approve training need %s", record.name)
            elif record.state == 'manager_approved':
                user = officer_group and officer_group.users[:1]
                summary = _("Plan training need %s", record.name)
            else:
                continue
            if not user:
                continue
            record.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=user.id if len(user) == 1 else user[0].id,
                summary=summary,
            )

    def action_plan(self):
        """Open the enrolment wizard pre-filled with these needs."""
        needs = self.filtered(lambda n: n.state == 'officer_approved')
        if not needs:
            raise UserError(_("Only officer-approved needs can be planned."))
        courses = needs.mapped('course_id')
        if len(courses) != 1:
            raise UserError(_(
                "Select needs for a single course; these span %s courses.", len(courses)))
        return {
            'type': 'ir.actions.act_window',
            'name': _("Plan Training"),
            'res_model': 'hr.training.enroll.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_need_ids': needs.ids,
                'default_course_id': courses.id,
                'default_employee_ids': needs.mapped('employee_id').ids,
            },
        }
