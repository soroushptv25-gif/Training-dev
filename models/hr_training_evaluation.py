from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrTrainingEvaluation(models.Model):
    """Bridge between a training session and a survey response.

    Four evaluation types come out of the requirements: the end-of-course exam,
    the satisfaction survey, the instructor evaluation and the delayed
    effectiveness evaluation. They differ only in who answers and when, so they
    share one model.
    """

    _name = 'hr.training.evaluation'
    _description = "Training Evaluation"
    _inherit = ['mail.thread']
    _order = 'eval_date desc, id desc'

    name = fields.Char(string="Name", compute='_compute_name', store=True)
    eval_type = fields.Selection(
        selection=[
            ('exam', "End-of-Course Exam"),
            ('satisfaction', "Satisfaction Survey"),
            ('instructor', "Instructor Evaluation"),
            ('effectiveness', "Effectiveness Evaluation"),
        ],
        string="Type", required=True, default='satisfaction', index=True)

    session_id = fields.Many2one(
        'hr.training.session', string="Session", required=True, ondelete='cascade', index=True)
    course_id = fields.Many2one(
        related='session_id.course_id', string="Course", store=True, readonly=True, index=True)
    enrollment_id = fields.Many2one('hr.training.enrollment', string="Enrolment", ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', string="Employee", index=True)
    department_id = fields.Many2one(
        related='employee_id.department_id', string="Department", store=True, readonly=True)
    instructor_id = fields.Many2one(
        'hr.training.instructor', string="Instructor", index=True, ondelete='cascade')
    evaluator_id = fields.Many2one('res.users', string="Evaluator")
    company_id = fields.Many2one(
        related='session_id.company_id', string="Company", store=True, readonly=True)

    survey_id = fields.Many2one('survey.survey', string="Survey")
    user_input_id = fields.Many2one('survey.user_input', string="Response", readonly=True)

    eval_date = fields.Date(string="Evaluation Date", default=fields.Date.context_today)
    due_date = fields.Date(string="Due")
    score = fields.Float(string="Score", digits=(6, 2))
    score_pct = fields.Float(string="Score %", digits=(5, 2))
    rating = fields.Selection(
        selection=[('1', "1"), ('2', "2"), ('3', "3"), ('4', "4"), ('5', "5")],
        string="Rating",
        help="Quick 1-5 rating for when no survey is attached.")
    comment = fields.Text(string="Comment")

    state = fields.Selection(
        selection=[
            ('pending', "Pending"),
            ('sent', "Sent"),
            ('done', "Done"),
            ('expired', "Expired"),
        ],
        string="Status", default='pending', required=True, index=True, tracking=True)

    @api.depends('eval_type', 'session_id', 'employee_id', 'instructor_id')
    def _compute_name(self):
        labels = dict(self._fields['eval_type'].selection)
        for record in self:
            subject = record.employee_id.name or record.instructor_id.name or ''
            record.name = "%s - %s%s" % (
                record.session_id.name or '',
                labels.get(record.eval_type, ''),
                " (%s)" % subject if subject else '')

    @api.onchange('rating')
    def _onchange_rating(self):
        if self.rating:
            self.score_pct = int(self.rating) * 20.0
            self.score = float(self.rating)

    @api.model
    def _generate_for_session(self, session):
        """Create the pending evaluation rows a finished session calls for."""
        course = session.course_id
        delay_days = int(self.env['ir.config_parameter'].sudo().get_param(
            'hr_training.effectiveness_delay_days', 60))
        today = fields.Date.context_today(self)
        values = []
        participants = session.enrollment_ids.filtered(
            lambda e: e.state not in ('cancelled', 'draft'))

        existing = self.search([('session_id', '=', session.id)])
        existing_keys = {
            (row.eval_type, row.enrollment_id.id, row.instructor_id.id) for row in existing
        }

        for enrollment in participants:
            for eval_type, survey in (
                ('exam', course.exam_survey_id),
                ('satisfaction', course.satisfaction_survey_id),
            ):
                if (eval_type, enrollment.id, False) in existing_keys:
                    continue
                values.append({
                    'eval_type': eval_type,
                    'session_id': session.id,
                    'enrollment_id': enrollment.id,
                    'employee_id': enrollment.employee_id.id,
                    'evaluator_id': enrollment.employee_id.user_id.id,
                    'survey_id': survey.id if survey else False,
                    'due_date': today + relativedelta(days=7),
                })
            # Effectiveness is judged by the line manager, well after the course.
            if ('effectiveness', enrollment.id, False) not in existing_keys:
                values.append({
                    'eval_type': 'effectiveness',
                    'session_id': session.id,
                    'enrollment_id': enrollment.id,
                    'employee_id': enrollment.employee_id.id,
                    'evaluator_id': enrollment.employee_id.parent_id.user_id.id,
                    'survey_id': course.effectiveness_survey_id.id
                    if course.effectiveness_survey_id else False,
                    'due_date': today + relativedelta(days=delay_days),
                })

        if session.instructor_id:
            for enrollment in participants:
                if ('instructor', enrollment.id, session.instructor_id.id) in existing_keys:
                    continue
                values.append({
                    'eval_type': 'instructor',
                    'session_id': session.id,
                    'enrollment_id': enrollment.id,
                    'employee_id': enrollment.employee_id.id,
                    'instructor_id': session.instructor_id.id,
                    'evaluator_id': enrollment.employee_id.user_id.id,
                    'survey_id': course.instructor_survey_id.id
                    if course.instructor_survey_id else False,
                    'due_date': today + relativedelta(days=7),
                })

        return self.create(values) if values else self

    def action_send(self):
        """Mail the survey link, or just raise a to-do when there is no survey."""
        template = self.env.ref(
            'hr_training.mail_template_evaluation_request', raise_if_not_found=False)
        for record in self:
            if record.survey_id and record.evaluator_id.partner_id:
                answer = record.survey_id.sudo()._create_answer(
                    partner=record.evaluator_id.partner_id)
                record.user_input_id = answer
            if template and record.evaluator_id:
                template.send_mail(record.id, force_send=False)
            record.state = 'sent'
        return True

    def action_open_survey(self):
        self.ensure_one()
        if not self.user_input_id:
            raise UserError(_("No survey response has been created for this evaluation."))
        return self.user_input_id.action_display_results()

    def action_mark_done(self):
        for record in self:
            if record.user_input_id and record.user_input_id.state == 'done':
                record.score = record.user_input_id.scoring_total
                record.score_pct = record.user_input_id.scoring_percentage
            elif record.rating:
                record.score_pct = int(record.rating) * 20.0
                record.score = float(record.rating)
            record.state = 'done'
            record.eval_date = fields.Date.context_today(record)
        self.mapped('instructor_id')._compute_rating()
        return True

    @api.model
    def cron_collect_responses(self):
        """Pull finished survey answers back into the evaluation records."""
        pending = self.sudo().search([
            ('state', '=', 'sent'),
            ('user_input_id.state', '=', 'done'),
        ])
        pending.action_mark_done()
        overdue = self.sudo().search([
            ('state', 'in', ('pending', 'sent')),
            ('due_date', '<', fields.Date.context_today(self)),
        ])
        overdue.write({'state': 'expired'})
        return True
