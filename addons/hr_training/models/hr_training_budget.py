from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrTrainingBudget(models.Model):
    _name = 'hr.training.budget'
    _description = "Training Budget"
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char(string="Name", required=True, tracking=True)
    date_from = fields.Date(string="From", required=True, tracking=True)
    date_to = fields.Date(string="To", required=True, tracking=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string="Currency", readonly=True)

    line_ids = fields.One2many('hr.training.budget.line', 'budget_id', string="Budget Lines")
    plan_ids = fields.One2many('hr.training.plan', 'budget_id', string="Training Plans")

    planned_amount = fields.Monetary(
        string="Planned", currency_field='currency_id', compute='_compute_planned', store=True)
    # Actuals aggregate enrolments, which are not in this model's dependency
    # graph. Storing them would leave the figures stale the moment a course is
    # completed, so they are computed on read.
    committed_amount = fields.Monetary(
        string="Committed", currency_field='currency_id', compute='_compute_amounts',
        help="Cost of sessions that are confirmed or running but not finished yet.")
    actual_amount = fields.Monetary(
        string="Actual", currency_field='currency_id', compute='_compute_amounts',
        help="Cost of completed enrolments in the budget period.")
    variance_amount = fields.Monetary(
        string="Variance", currency_field='currency_id', compute='_compute_amounts',
        help="Planned minus actual. Negative means the budget is overspent.")
    variance_pct = fields.Float(string="Variance %", compute='_compute_amounts', digits=(5, 2))
    consumption_pct = fields.Float(string="Consumed %", compute='_compute_amounts', digits=(5, 2))

    state = fields.Selection(
        selection=[('draft', "Draft"), ('confirmed', "Confirmed"), ('closed', "Closed")],
        string="Status", default='draft', required=True, tracking=True)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_to < record.date_from:
                raise ValidationError(_("The budget end date must follow the start date."))

    @api.depends('line_ids.planned_amount')
    def _compute_planned(self):
        for record in self:
            record.planned_amount = sum(record.line_ids.mapped('planned_amount'))

    @api.depends('planned_amount', 'date_from', 'date_to', 'company_id')
    def _compute_amounts(self):
        for record in self:
            record.actual_amount = record._read_enrollment_cost(
                [('state', '=', 'completed')])
            record.committed_amount = record._read_enrollment_cost(
                [('state', 'in', ('registered', 'confirmed', 'attended'))])
            record.variance_amount = record.planned_amount - record.actual_amount
            record.variance_pct = (
                (record.variance_amount / record.planned_amount) * 100.0
                if record.planned_amount else 0.0)
            record.consumption_pct = (
                (record.actual_amount / record.planned_amount) * 100.0
                if record.planned_amount else 0.0)

    def _read_enrollment_cost(self, extra_domain):
        """Sum enrolment cost falling inside the budget window."""
        self.ensure_one()
        if not (self.date_from and self.date_to):
            return 0.0
        domain = [
            ('session_date_start', '>=', fields.Datetime.to_datetime(self.date_from)),
            ('session_date_start', '<=', fields.Datetime.to_datetime(self.date_to).replace(
                hour=23, minute=59, second=59)),
            ('company_id', '=', self.company_id.id),
        ] + extra_domain
        groups = self.env['hr.training.enrollment'].sudo()._read_group(
            domain, groupby=[], aggregates=['cost:sum'])
        return (groups[0][0] or 0.0) if groups else 0.0

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_view_variance(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'hr_training.action_hr_training_budget_line')
        action['domain'] = [('budget_id', '=', self.id)]
        action['context'] = {'default_budget_id': self.id}
        return action


class HrTrainingBudgetLine(models.Model):
    _name = 'hr.training.budget.line'
    _description = "Training Budget Line"
    _order = 'budget_id, period, department_id'

    budget_id = fields.Many2one(
        'hr.training.budget', string="Budget", required=True, ondelete='cascade', index=True)
    department_id = fields.Many2one('hr.department', string="Department")
    category_id = fields.Many2one('hr.training.course.category', string="Course Category")
    period = fields.Selection(
        selection=[
            ('year', "Full Year"),
            ('q1', "Q1"), ('q2', "Q2"), ('q3', "Q3"), ('q4', "Q4"),
        ],
        string="Period", required=True, default='year')
    planned_amount = fields.Monetary(string="Planned", currency_field='currency_id')
    actual_amount = fields.Monetary(
        string="Actual", currency_field='currency_id', compute='_compute_actual')
    variance_amount = fields.Monetary(
        string="Variance", currency_field='currency_id', compute='_compute_actual')
    variance_pct = fields.Float(string="Variance %", compute='_compute_actual', digits=(5, 2))
    company_id = fields.Many2one(related='budget_id.company_id', store=True, string="Company")
    currency_id = fields.Many2one(related='budget_id.currency_id', string="Currency", readonly=True)
    note = fields.Char(string="Notes")

    _sql_constraints = [
        ('positive_planned', 'CHECK(planned_amount >= 0)', "A planned amount cannot be negative."),
    ]

    _PERIOD_MONTHS = {
        'q1': (1, 3), 'q2': (4, 6), 'q3': (7, 9), 'q4': (10, 12),
    }

    @api.depends('budget_id.date_from', 'budget_id.date_to', 'department_id',
                 'category_id', 'period', 'planned_amount')
    def _compute_actual(self):
        for record in self:
            record.actual_amount = record._read_actual()
            record.variance_amount = record.planned_amount - record.actual_amount
            record.variance_pct = (
                (record.variance_amount / record.planned_amount) * 100.0
                if record.planned_amount else 0.0)

    def _read_actual(self):
        self.ensure_one()
        budget = self.budget_id
        if not (budget.date_from and budget.date_to):
            return 0.0
        date_from, date_to = budget.date_from, budget.date_to
        months = self._PERIOD_MONTHS.get(self.period)
        if months:
            year = date_from.year
            date_from = fields.Date.to_date('%s-%02d-01' % (year, months[0]))
            last_day = 31 if months[1] in (3, 12) else 30
            date_to = fields.Date.to_date('%s-%02d-%02d' % (year, months[1], last_day))
        domain = [
            ('state', '=', 'completed'),
            ('session_date_start', '>=', fields.Datetime.to_datetime(date_from)),
            ('session_date_start', '<=', fields.Datetime.to_datetime(date_to).replace(
                hour=23, minute=59, second=59)),
        ]
        if self.department_id:
            domain.append(('department_id', '=', self.department_id.id))
        if self.category_id:
            domain.append(('category_id', '=', self.category_id.id))
        groups = self.env['hr.training.enrollment'].sudo()._read_group(
            domain, groupby=[], aggregates=['cost:sum'])
        return (groups[0][0] or 0.0) if groups else 0.0
