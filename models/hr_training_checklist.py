from odoo import _, api, fields, models


class HrTrainingChecklist(models.Model):
    """UAT and go-live checklist, sections 10 and 11 of the requirements.

    These lines describe the rollout project rather than a feature, so they are
    tracked as data instead of being wired into the application logic.
    """

    _name = 'hr.training.checklist'
    _description = "Implementation Checklist Item"
    _inherit = ['mail.thread']
    _order = 'phase, sequence, id'

    name = fields.Char(string="Item", required=True, translate=True)
    sequence = fields.Integer(string="Sequence", default=10)
    phase = fields.Selection(
        selection=[
            ('prerequisite', "Pre-Implementation"),
            ('uat', "Final Testing (UAT)"),
            ('signoff', "Sign-off"),
            ('golive', "Go-Live"),
        ],
        string="Phase", required=True, default='uat', index=True)
    description = fields.Text(string="Description")
    owner_id = fields.Many2one('res.users', string="Owner")
    due_date = fields.Date(string="Due")
    done_date = fields.Date(string="Completed On", readonly=True)
    result_note = fields.Text(string="Result / Evidence")
    reference = fields.Char(
        string="Requirement Ref.",
        help="Row of the source requirements sheet this item comes from.")

    status = fields.Selection(
        selection=[
            ('todo', "To Do"),
            ('in_progress', "In Progress"),
            ('passed', "Passed"),
            ('failed', "Failed"),
            ('blocked', "Blocked"),
            ('na', "Not Applicable"),
        ],
        string="Status", default='todo', required=True, tracking=True, index=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    def action_start(self):
        self.write({'status': 'in_progress'})

    def action_pass(self):
        self.write({'status': 'passed', 'done_date': fields.Date.context_today(self)})

    def action_fail(self):
        self.write({'status': 'failed'})

    def action_block(self):
        self.write({'status': 'blocked'})

    def action_reset(self):
        self.write({'status': 'todo', 'done_date': False})
