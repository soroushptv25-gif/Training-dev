from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    training_department_id = fields.Many2one(
        'hr.department', string="Training Department",
        config_parameter='hr_training.training_department_id',
        help="The unit that owns the training process. Requirement A9.")
    hours_per_training_day = fields.Float(
        string="Hours per Training Day", default=8.0,
        config_parameter='hr_training.hours_per_training_day')
    certificate_alert_lead_days = fields.Integer(
        string="Certificate Alert Lead Time (days)", default=60,
        config_parameter='hr_training.certificate_alert_lead_days',
        help="How far ahead of expiry the certificate alert is raised. A57.")
    certificate_alert_recipients = fields.Char(
        string="Certificate Alert Recipients", default='employee,manager,officer',
        config_parameter='hr_training.certificate_alert_recipients',
        help="Comma-separated list among employee, manager, officer.")
    compliance_due_soon_days = fields.Integer(
        string="Compliance Warning Lead Time (days)", default=30,
        config_parameter='hr_training.compliance_due_soon_days')
    effectiveness_delay_days = fields.Integer(
        string="Effectiveness Evaluation Delay (days)", default=60,
        config_parameter='hr_training.effectiveness_delay_days',
        help="Days after a course before the manager is asked to judge its "
             "effectiveness. Requirement A68.")
    auto_issue_certificate = fields.Boolean(
        string="Issue Certificates Automatically", default=True,
        config_parameter='hr_training.auto_issue_certificate',
        help="Create the certificate as soon as a participant passes.")
    need_requires_officer_approval = fields.Boolean(
        string="Training Officer Approval Required", default=True,
        config_parameter='hr_training.need_requires_officer_approval',
        help="Uncheck to let a manager approval send a need straight to planning.")

    mandatory_focus = fields.Boolean(
        string="Focus on Mandatory Training", default=True,
        config_parameter='hr_training.mandatory_focus',
        help="While an employee owes mandatory training, hide the rest of the "
             "catalogue from them so the obligation is the only thing on offer.")

    def action_refresh_training_analytics(self):
        self.env['hr.training.compliance'].refresh_compliance()
        self.env['hr.training.skill.gap'].refresh_gaps()
        return True
