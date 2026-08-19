from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models


class HrTrainingCertificate(models.Model):
    _name = 'hr.training.certificate'
    _description = "Training Certificate"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'expiry_date, issue_date desc, id desc'

    name = fields.Char(string="Certificate No.", copy=False, readonly=True, default="New")
    employee_id = fields.Many2one(
        'hr.employee', string="Employee", required=True, tracking=True, index=True)
    department_id = fields.Many2one(
        related='employee_id.department_id', string="Department", store=True, readonly=True)
    job_id = fields.Many2one(related='employee_id.job_id', string="Position", store=True, readonly=True)
    course_id = fields.Many2one(
        'hr.training.course', string="Course", required=True, tracking=True, index=True)
    session_id = fields.Many2one('hr.training.session', string="Session")
    enrollment_id = fields.Many2one('hr.training.enrollment', string="Enrolment")
    company_id = fields.Many2one(
        related='employee_id.company_id', string="Company", store=True, readonly=True)

    issue_date = fields.Date(
        string="Issued On", required=True, default=fields.Date.context_today, tracking=True)
    has_expiry = fields.Boolean(
        string="Expires", compute='_compute_expiry', store=True, readonly=False)
    expiry_date = fields.Date(
        string="Expires On", compute='_compute_expiry', store=True, readonly=False, tracking=True)
    days_to_expiry = fields.Integer(
        string="Days to Expiry", compute='_compute_status', store=True)
    is_revoked = fields.Boolean(string="Revoked", copy=False, tracking=True)
    status = fields.Selection(
        selection=[
            ('valid', "Valid"),
            ('expiring_soon', "Expiring Soon"),
            ('expired', "Expired"),
            ('revoked', "Revoked"),
        ],
        # No required=True: the column would be NOT NULL and the INSERT happens
        # before the compute runs. The compute always assigns a value.
        string="Status", compute='_compute_status', store=True,
        tracking=True, index=True)

    issuer = fields.Char(string="Issued By")
    institute_id = fields.Many2one(
        'res.partner', string="Institute", domain="[('is_company', '=', True)]")
    score = fields.Float(related='enrollment_id.score', string="Score", readonly=True)

    certificate_file = fields.Binary(string="Certificate File", attachment=True)
    certificate_filename = fields.Char(string="Filename")
    attachment_ids = fields.Many2many(
        'ir.attachment', 'hr_training_certificate_attachment_rel', 'certificate_id', 'attachment_id',
        string="Attachments")

    resume_line_id = fields.Many2one(
        'hr.resume.line', string="Resume Line", readonly=True, copy=False,
        help="Line created on the employee's Resume tab so the certificate shows "
             "on their profile.")
    alert_sent = fields.Boolean(string="Expiry Alert Sent", readonly=True, copy=False)
    note = fields.Text(string="Notes")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == "New":
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.training.certificate') or "New"
        certificates = super().create(vals_list)
        certificates._sync_resume_line()
        return certificates

    def write(self, vals):
        result = super().write(vals)
        if {'employee_id', 'course_id', 'issue_date', 'expiry_date'} & set(vals):
            self._sync_resume_line()
        return result

    @api.depends('course_id', 'issue_date')
    def _compute_expiry(self):
        for record in self:
            months = record.course_id.validity_months
            record.has_expiry = bool(months)
            if months and record.issue_date:
                record.expiry_date = record.issue_date + relativedelta(months=months)
            else:
                record.expiry_date = False

    @api.depends('expiry_date', 'has_expiry', 'is_revoked')
    def _compute_status(self):
        today = fields.Date.context_today(self)
        lead_days = self._alert_lead_days()
        for record in self:
            if record.is_revoked:
                record.days_to_expiry = 0
                record.status = 'revoked'
                continue
            if not record.has_expiry or not record.expiry_date:
                record.days_to_expiry = 0
                record.status = 'valid'
                continue
            delta = (record.expiry_date - today).days
            record.days_to_expiry = delta
            if delta < 0:
                record.status = 'expired'
            elif delta <= lead_days:
                record.status = 'expiring_soon'
            else:
                record.status = 'valid'

    @api.model
    def _alert_lead_days(self):
        return int(self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.certificate_alert_lead_days', 60))

    def _sync_resume_line(self):
        """Mirror the certificate onto the employee's Resume tab. A59."""
        line_type = self.env.ref(
            'hr_training.resume_type_certification', raise_if_not_found=False)
        ResumeLine = self.env['hr.resume.line'].sudo()
        for record in self:
            values = {
                'employee_id': record.employee_id.id,
                'name': record.course_id.name or record.name,
                'date_start': record.issue_date,
                'date_end': record.expiry_date or False,
                'description': _("Training certificate %s", record.name),
            }
            if line_type:
                values['line_type_id'] = line_type.id
            if record.resume_line_id:
                record.resume_line_id.write(values)
            else:
                record.resume_line_id = ResumeLine.create(values)

    # ------------------------------------------------------------------
    # Automation
    # ------------------------------------------------------------------
    @api.model
    def cron_check_expiry(self):
        """Recompute status and raise the expiry alert. A57."""
        certificates = self.sudo().search([('has_expiry', '=', True), ('status', '!=', 'revoked')])
        certificates._compute_status()
        lead_days = self._alert_lead_days()
        to_alert = certificates.filtered(
            lambda c: not c.alert_sent and c.status in ('expiring_soon', 'expired'))
        template = self.env.ref(
            'hr_training.mail_template_certificate_expiry', raise_if_not_found=False)
        for certificate in to_alert:
            certificate._schedule_expiry_activity()
            if template and certificate.employee_id.work_email:
                template.send_mail(certificate.id, force_send=False)
            certificate.alert_sent = True
        return True

    def _schedule_expiry_activity(self):
        self.ensure_one()
        recipients = self.env['res.users']
        setting = self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.certificate_alert_recipients', 'employee,manager,officer')
        parts = [part.strip() for part in setting.split(',')]
        if 'employee' in parts and self.employee_id.user_id:
            recipients |= self.employee_id.user_id
        if 'manager' in parts and self.employee_id.parent_id.user_id:
            recipients |= self.employee_id.parent_id.user_id
        if 'officer' in parts:
            group = self.env.ref('hr_training.group_training_officer', raise_if_not_found=False)
            if group:
                recipients |= group.users[:1]
        for user in recipients:
            self.activity_schedule(
                'mail.mail_activity_data_todo',
                date_deadline=self.expiry_date,
                user_id=user.id,
                summary=_("Certificate %(name)s expires on %(date)s",
                          name=self.name, date=self.expiry_date),
            )

    def action_revoke(self):
        self.write({'is_revoked': True})

    def action_set_valid(self):
        self.write({'is_revoked': False, 'alert_sent': False})

    def action_renew(self):
        """Enrol the holder into a fresh session of the same course."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Renew Certificate"),
            'res_model': 'hr.training.enroll.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_course_id': self.course_id.id,
                'default_employee_ids': [self.employee_id.id],
            },
        }

    def action_print(self):
        return self.env.ref('hr_training.action_report_training_certificate').report_action(self)
