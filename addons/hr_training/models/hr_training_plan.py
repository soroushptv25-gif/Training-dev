import calendar

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrTrainingPlan(models.Model):
    _name = 'hr.training.plan'
    _description = "Training Plan"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, month desc, id desc'

    name = fields.Char(string="Name", required=True, tracking=True)
    plan_type = fields.Selection(
        selection=[('annual', "Annual"), ('monthly', "Monthly")],
        string="Type", required=True, default='annual', tracking=True)
    year = fields.Integer(
        string="Year", required=True, tracking=True,
        default=lambda self: fields.Date.context_today(self).year)
    month = fields.Selection(
        selection=[(str(index), calendar.month_name[index]) for index in range(1, 13)],
        string="Month")
    date_from = fields.Date(string="From", compute='_compute_dates', store=True, readonly=False)
    date_to = fields.Date(string="To", compute='_compute_dates', store=True, readonly=False)

    department_id = fields.Many2one('hr.department', string="Department")
    budget_id = fields.Many2one('hr.training.budget', string="Budget")
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    session_ids = fields.One2many('hr.training.session', 'plan_id', string="Sessions")
    planned_session_count = fields.Integer(
        string="Planned Sessions", compute='_compute_progress', store=True)
    done_session_count = fields.Integer(
        string="Delivered Sessions", compute='_compute_progress', store=True)
    achievement_pct = fields.Float(
        string="Achievement %", compute='_compute_progress', store=True, digits=(5, 2),
        help="Delivered sessions divided by planned sessions.")
    planned_cost = fields.Monetary(
        string="Planned Cost", currency_field='currency_id', compute='_compute_progress', store=True)
    actual_cost = fields.Monetary(
        string="Actual Cost", currency_field='currency_id', compute='_compute_progress', store=True)
    participant_count = fields.Integer(string="Participants", compute='_compute_progress', store=True)
    total_hours = fields.Float(string="Training Hours", compute='_compute_progress', store=True)

    state = fields.Selection(
        selection=[
            ('draft', "Draft"),
            ('confirmed', "Confirmed"),
            ('in_progress', "In Progress"),
            ('done', "Done"),
            ('cancelled', "Cancelled"),
        ],
        string="Status", default='draft', required=True, tracking=True)

    @api.depends('plan_type', 'year', 'month')
    def _compute_dates(self):
        for record in self:
            if not record.year:
                continue
            if record.plan_type == 'monthly' and record.month:
                month = int(record.month)
                last_day = calendar.monthrange(record.year, month)[1]
                record.date_from = fields.Date.to_date('%s-%02d-01' % (record.year, month))
                record.date_to = fields.Date.to_date('%s-%02d-%02d' % (record.year, month, last_day))
            else:
                record.date_from = fields.Date.to_date('%s-01-01' % record.year)
                record.date_to = fields.Date.to_date('%s-12-31' % record.year)

    @api.constrains('plan_type', 'month')
    def _check_month(self):
        for record in self:
            if record.plan_type == 'monthly' and not record.month:
                raise ValidationError(_("A monthly plan must name its month."))

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_from and record.date_to and record.date_to < record.date_from:
                raise ValidationError(_("The plan must end after it starts."))

    @api.depends('session_ids.state', 'session_ids.total_cost', 'session_ids.duration_hours',
                 'session_ids.seats_taken')
    def _compute_progress(self):
        for record in self:
            sessions = record.session_ids.filtered(lambda s: s.state != 'cancelled')
            done = sessions.filtered(lambda s: s.state == 'done')
            record.planned_session_count = len(sessions)
            record.done_session_count = len(done)
            record.achievement_pct = (
                (len(done) / len(sessions)) * 100.0 if sessions else 0.0)
            record.planned_cost = sum(sessions.mapped('total_cost'))
            record.actual_cost = sum(done.mapped('total_cost'))
            record.participant_count = sum(sessions.mapped('seats_taken'))
            record.total_hours = sum(
                session.duration_hours * session.seats_taken for session in done)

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

    def action_view_sessions(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('hr_training.action_hr_training_session')
        action['domain'] = [('plan_id', '=', self.id)]
        action['context'] = {
            'default_plan_id': self.id,
            'default_company_id': self.company_id.id,
        }
        return action
