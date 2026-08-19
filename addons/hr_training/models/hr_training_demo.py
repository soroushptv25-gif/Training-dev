from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class HrTrainingDemo(models.AbstractModel):
    """Builds a working sample of the whole module.

    Records are pushed through the real workflow rather than written in their
    final state: sessions are closed, which issues the certificates, credits
    the skills and refreshes compliance. That way the derived tabs (Analysis,
    Certificates, Skills, Compliance) hold data that is genuinely consistent
    with the transactions, and the demo doubles as an end-to-end smoke test.
    """

    _name = 'hr.training.demo'
    _description = "Training Demo Data"

    _FLAG = 'hr_training.demo_loaded'

    # ------------------------------------------------------------------
    @api.model
    def generate(self):
        param = self.env['ir.config_parameter'].sudo()
        if param.get_param(self._FLAG):
            return False

        env = self.env(context=dict(
            self.env.context,
            tracking_disable=True,
            mail_create_nolog=True,
            mail_notrack=True,
            mail_auto_subscribe_no_notify=True,
        ))
        builder = _Builder(env)
        builder.run()
        param.set_param(self._FLAG, '1')
        return True


class _Builder:
    """Plain helper so the generation reads top to bottom."""

    def __init__(self, env):
        self.env = env
        self.today = fields.Date.context_today(env['res.users'].browse(env.uid))
        self.year = self.today.year
        self.jobs = env['hr.job'].search([], limit=6)
        self.employees = env['hr.employee'].search([('job_id', '!=', False)], limit=20)
        self.skill_type = env.ref('hr_training.skill_type_competency')
        self.levels = {
            'novice': env.ref('hr_training.skill_level_novice'),
            'basic': env.ref('hr_training.skill_level_basic'),
            'intermediate': env.ref('hr_training.skill_level_intermediate'),
            'advanced': env.ref('hr_training.skill_level_advanced'),
            'expert': env.ref('hr_training.skill_level_expert'),
        }
        self.categories = {
            'mandatory': env.ref('hr_training.course_category_mandatory'),
            'refresher': env.ref('hr_training.course_category_refresher'),
            'individual': env.ref('hr_training.course_category_individual'),
            'managerial': env.ref('hr_training.course_category_managerial'),
            'skill': env.ref('hr_training.course_category_skill'),
        }

    # ------------------------------------------------------------------
    def run(self):
        if not self.employees or not self.jobs:
            return
        self.build_skills()
        self.build_institutes()
        self.build_instructors()
        self.build_courses()
        self.build_job_profiles()
        self.build_requirements()
        self.build_career_paths()
        self.build_budgets()
        self.build_campaigns()
        self.build_needs()
        self.build_plans()
        self.build_sessions()
        self.build_expiry_samples()
        self.build_idps()
        self.refresh_analytics()

    def job(self, index):
        return self.jobs[index % len(self.jobs)]

    def employee(self, index):
        return self.employees[index % len(self.employees)]

    # ------------------------------------------------------------------
    def build_skills(self):
        names = [
            "Workplace Safety", "First Aid", "Team Leadership", "Negotiation",
            "Data Analysis", "Customer Service", "Project Management", "Quality Control",
        ]
        self.skills = self.env['hr.skill'].create([{
            'name': name,
            'skill_type_id': self.skill_type.id,
            'sequence': (index + 1) * 10,
        } for index, name in enumerate(names)])

    def build_institutes(self):
        self.institutes = self.env['res.partner'].create([
            {'name': "Meridian Training Institute", 'is_company': True,
             'email': "contact@meridian-training.example.com"},
            {'name': "Northgate Safety Academy", 'is_company': True,
             'email': "info@northgate-safety.example.com"},
        ])

    def build_instructors(self):
        Instructor = self.env['hr.training.instructor']
        values = []
        for index, spec in enumerate([
            ("Internal - Safety", 'internal', 0, [0, 1], 0.0),
            ("Internal - Leadership", 'internal', 1, [2, 3], 0.0),
            ("Internal - Quality", 'internal', 2, [7, 4], 0.0),
        ]):
            label, kind, employee_index, skill_indexes, rate = spec
            employee = self.employee(employee_index)
            values.append({
                'name': employee.name,
                'instructor_type': kind,
                'employee_id': employee.id,
                'email': employee.work_email,
                'specialty_skill_ids': [(6, 0, [self.skills[i].id for i in skill_indexes])],
                'hourly_rate': rate,
            })
        values += [{
            'name': "Dr. Amelia Hart",
            'instructor_type': 'external',
            'partner_id': self.env['res.partner'].create({
                'name': "Dr. Amelia Hart", 'email': "a.hart@meridian-training.example.com"}).id,
            'institute_id': self.institutes[0].id,
            'specialty_skill_ids': [(6, 0, [self.skills[6].id, self.skills[3].id])],
            'hourly_rate': 180.0,
        }, {
            'name': "Marcus Feld",
            'instructor_type': 'external',
            'partner_id': self.env['res.partner'].create({
                'name': "Marcus Feld", 'email': "m.feld@northgate-safety.example.com"}).id,
            'institute_id': self.institutes[1].id,
            'specialty_skill_ids': [(6, 0, [self.skills[0].id, self.skills[1].id])],
            'hourly_rate': 150.0,
        }]
        self.instructors = Instructor.create(values)

    def build_courses(self):
        specs = [
            # name, category, delivery, mandatory, hours, cost, validity, skill, level
            ("Workplace Safety Essentials", 'mandatory', 'internal', True, 8.0, 120.0, 12, 0, 'intermediate'),
            ("First Aid at Work", 'mandatory', 'external', True, 16.0, 340.0, 24, 1, 'advanced'),
            ("Leading a Team", 'managerial', 'internal', False, 24.0, 600.0, 0, 2, 'advanced'),
            ("Negotiation Skills", 'skill', 'external', False, 12.0, 420.0, 0, 3, 'intermediate'),
            ("Data Analysis Foundations", 'individual', 'internal', False, 20.0, 260.0, 0, 4, 'basic'),
        ]
        values = []
        for index, (name, category, delivery, mandatory, hours, cost,
                    validity, skill_index, level) in enumerate(specs):
            instructor = self.instructors[index % len(self.instructors)]
            values.append({
                'name': name,
                'category_id': self.categories[category].id,
                'delivery_type': delivery,
                'is_mandatory': mandatory,
                'duration_hours': hours,
                'standard_cost': cost,
                'cost_basis': 'per_participant',
                'validity_months': validity,
                'pass_mark': 60.0,
                'max_score': 100.0,
                'skill_ids': [(6, 0, [self.skills[skill_index].id])],
                'target_level_id': self.levels[level].id,
                'instructor_ids': [(6, 0, [instructor.id])],
                'institute_id': instructor.institute_id.id or False,
                'state': 'available',
                'description': "<p>%s. Sample course generated for testing.</p>" % name,
            })
        self.courses = self.env['hr.training.course'].create(values)

    def build_job_profiles(self):
        values = []
        for index in range(5):
            values.append({
                'job_id': self.job(index).id,
                'skill_type_id': self.skill_type.id,
                'skill_id': self.skills[index].id,
                'required_level_id': self.levels[
                    ['intermediate', 'advanced', 'advanced', 'intermediate', 'basic'][index]].id,
                'is_critical': index < 2,
            })
        self.job_skills = self.env['hr.job.skill'].create(values)

    def build_requirements(self):
        values = []
        for index in range(5):
            values.append({
                'job_id': self.job(index).id,
                'course_id': self.courses[index % len(self.courses)].id,
                'is_mandatory': index < 3,
                'periodicity_months': [12, 24, 0, 0, 36][index],
                'grace_days': 15,
                'due_within_days_of_hire': 90 if index == 0 else 0,
            })
        self.requirements = self.env['hr.training.requirement'].create(values)

    def build_career_paths(self):
        values = []
        for index in range(5):
            source, target = self.job(index), self.job(index + 1)
            if source == target:
                continue
            values.append({
                'name': "%s to %s" % (source.name, target.name),
                'from_job_id': source.id,
                'to_job_id': target.id,
                'min_years_in_role': 2.0 + index,
                'required_course_ids': [(6, 0, [self.courses[index % len(self.courses)].id])],
                'skill_ids': [(0, 0, {
                    'skill_type_id': self.skill_type.id,
                    'skill_id': self.skills[index].id,
                    'required_level_id': self.levels['advanced'].id,
                })],
            })
        self.career_paths = self.env['hr.career.path'].create(values)

    def build_budgets(self):
        Budget = self.env['hr.training.budget']
        departments = self.employees.mapped('department_id')[:5]
        self.budgets = Budget
        for offset, amounts in enumerate([
            (30000.0, 'confirmed'), (42000.0, 'confirmed'), (48000.0, 'draft'),
        ]):
            total, state = amounts
            year = self.year - 1 + offset
            lines = []
            for index in range(5):
                department = departments[index] if index < len(departments) else False
                lines.append((0, 0, {
                    'department_id': department.id if department else False,
                    'category_id': list(self.categories.values())[index].id,
                    'period': ['year', 'q1', 'q2', 'q3', 'q4'][index],
                    'planned_amount': round(total / 5.0, 2),
                }))
            self.budgets |= Budget.create({
                'name': "Training Budget %s" % year,
                'date_from': fields.Date.to_date('%s-01-01' % year),
                'date_to': fields.Date.to_date('%s-12-31' % year),
                'state': state,
                'line_ids': lines,
            })

    def build_campaigns(self):
        Campaign = self.env['hr.training.need.campaign']
        specs = [
            ("Annual Needs Assessment %s" % self.year, self.year, 'annual', 'review'),
            ("Competency Review %s" % self.year, self.year, 'competency', 'open'),
            ("Performance Follow-up %s" % self.year, self.year, 'performance', 'open'),
            ("Position Requirements %s" % self.year, self.year, 'position', 'draft'),
            ("Annual Needs Assessment %s" % (self.year - 1), self.year - 1, 'annual', 'closed'),
        ]
        self.campaigns = Campaign.create([{
            'name': name,
            'year': year,
            'source': source,
            'state': state,
            'date_from': fields.Date.to_date('%s-01-01' % year),
            'date_to': fields.Date.to_date('%s-03-31' % year),
        } for name, year, source, state in specs])

    def build_needs(self):
        Need = self.env['hr.training.need']
        states = ['draft', 'submitted', 'submitted', 'manager_approved',
                  'officer_approved', 'officer_approved', 'planned', 'done',
                  'rejected', 'submitted', 'officer_approved', 'manager_approved']
        self.needs = Need
        for index, state in enumerate(states):
            employee = self.employee(index)
            values = {
                'employee_id': employee.id,
                'course_id': self.courses[index % len(self.courses)].id,
                'campaign_id': self.campaigns[index % 4].id,
                'source': self.campaigns[index % 4].source,
                'priority': ['0', '1', '2'][index % 3],
                'state': state,
                'requested_date': self.today - relativedelta(days=10 + index * 3),
                'target_date': self.today + relativedelta(days=30 + index * 5),
                'justification': "Sample training need generated for testing.",
            }
            if state == 'rejected':
                values['rejection_reason'] = "Covered by an internal briefing instead."
            self.needs |= Need.create(values)

    def build_plans(self):
        Plan = self.env['hr.training.plan']
        self.plans = Plan.create([
            {'name': "Annual Training Plan %s" % self.year, 'plan_type': 'annual',
             'year': self.year, 'state': 'in_progress',
             'budget_id': self.budgets[1].id if len(self.budgets) > 1 else False},
        ] + [
            {'name': "Monthly Plan %s-%02d" % (self.year, month), 'plan_type': 'monthly',
             'year': self.year, 'month': str(month), 'state': state}
            for month, state in [(3, 'done'), (5, 'done'), (9, 'confirmed'), (11, 'draft')]
        ])

    def build_sessions(self):
        Session = self.env['hr.training.session']
        Enrollment = self.env['hr.training.enrollment']
        annual_plan = self.plans[0]

        # Five delivered sessions, walked through the real workflow.
        delivered = [
            (0, 120, 12, [0, 1, 2, 3, 4, 5], "Main training room"),
            (1, 95, 10, [2, 3, 6, 7, 8], "Northgate Academy"),
            (2, 70, 8, [1, 4, 9, 10], "Meeting room B"),
            (3, 45, 10, [5, 6, 11, 12, 13], "Meridian Institute"),
            (4, 25, 12, [0, 7, 14, 15, 16], "Training lab"),
        ]
        self.sessions = Session
        for course_index, days_ago, capacity, participants, location in delivered:
            course = self.courses[course_index]
            start = fields.Datetime.to_datetime(
                '%s 09:00:00' % (self.today - relativedelta(days=days_ago)))
            session = Session.create({
                'course_id': course.id,
                'plan_id': annual_plan.id,
                'instructor_id': course.instructor_ids[:1].id,
                'institute_id': course.institute_id.id,
                'date_start': start,
                'date_end': start + relativedelta(hours=int(course.duration_hours)),
                'duration_hours': course.duration_hours,
                'location': location,
                'capacity': capacity,
                'cost_basis': 'per_participant',
                'unit_cost': course.standard_cost,
                'state': 'in_progress',
                'notification_sent': True,
            })
            for order, employee_index in enumerate(participants):
                # One absentee and one near-miss per session keeps the reports honest.
                if order == 0 and course_index % 2 == 0:
                    attendance, hours, score = 'absent', 0.0, 0.0
                elif order == 1:
                    attendance, hours, score = 'partial', course.duration_hours / 2, 55.0
                else:
                    attendance, hours, score = 'present', course.duration_hours, 70.0 + order * 4
                Enrollment.create({
                    'session_id': session.id,
                    'employee_id': self.employee(employee_index).id,
                    'attendance_status': attendance,
                    'attended_hours': hours,
                    'score': min(score, course.max_score),
                    'state': 'attended',
                })
            session.action_done()
            session.action_confirm_attendance()
            self.sessions |= session

        # Three upcoming ones so the Sessions and Plans tabs are not all history.
        for course_index, days_ahead, capacity, participants in [
            (0, 12, 15, [3, 8, 9, 12]),
            (2, 26, 10, [1, 5, 14]),
            (4, 40, 12, [2, 6, 10, 17, 18]),
        ]:
            course = self.courses[course_index]
            start = fields.Datetime.to_datetime(
                '%s 09:00:00' % (self.today + relativedelta(days=days_ahead)))
            session = Session.create({
                'course_id': course.id,
                'plan_id': annual_plan.id,
                'instructor_id': course.instructor_ids[:1].id,
                'institute_id': course.institute_id.id,
                'date_start': start,
                'date_end': start + relativedelta(hours=int(course.duration_hours)),
                'duration_hours': course.duration_hours,
                'location': "Main training room",
                'capacity': capacity,
                'cost_basis': 'per_participant',
                'unit_cost': course.standard_cost,
                'state': 'confirmed',
                'notification_sent': True,
            })
            Enrollment.create([{
                'session_id': session.id,
                'employee_id': self.employee(employee_index).id,
                'state': 'confirmed',
            } for employee_index in participants])
            self.sessions |= session

        # Evaluations for the delivered sessions, with roughly two thirds
        # answered so the effectiveness KPI and the score bars mean something.
        for session in self.sessions.filtered(lambda s: s.state == 'done')[:3]:
            session.action_send_evaluations()
        self.answer_evaluations()

    def answer_evaluations(self):
        pending = self.env['hr.training.evaluation'].search([('state', '=', 'pending')])
        for index, evaluation in enumerate(pending):
            if index % 3 == 2:
                continue  # a third stays outstanding, as it would in practice
            evaluation.rating = str(3 + (index % 3))
            evaluation.score_pct = int(evaluation.rating) * 20.0
            evaluation.score = float(evaluation.rating)
            evaluation.state = 'done'
            evaluation.eval_date = self.today - relativedelta(days=index % 20)
        self.env['hr.training.instructor'].search([])._compute_rating()

    def build_expiry_samples(self):
        """Back-dated certificates so every expiry state is represented.

        Training delivered in the last few months all yields valid
        certificates, which leaves the expiry alert and its KPI with nothing to
        show. These are issued against older training on purpose.
        """
        Certificate = self.env['hr.training.certificate']
        course = self.courses[0]          # 12 month validity
        long_course = self.courses[1]     # 24 month validity
        samples = [
            (course, 15, False),          # issued 15 months ago -> expired
            (course, 13, False),          # expired, second holder
            (course, 11, False),          # expires within the alert window
            (long_course, 23, False),     # expires within the alert window
            (long_course, 6, True),       # valid, then revoked by hand
        ]
        self.expiry_certificates = Certificate
        for index, (target_course, months_ago, revoke) in enumerate(samples):
            certificate = Certificate.create({
                'employee_id': self.employee(index + 5).id,
                'course_id': target_course.id,
                'issue_date': self.today - relativedelta(months=months_ago),
                'issuer': target_course.institute_id.name or "Internal training unit",
                'institute_id': target_course.institute_id.id,
                'note': "Back-dated sample so the expiry states can be tested.",
            })
            if revoke:
                certificate.action_revoke()
            self.expiry_certificates |= certificate
        # Recompute against today and raise the activities/mails the cron would.
        self.env['hr.training.certificate'].cron_check_expiry()

    def build_idps(self):
        Idp = self.env['hr.training.idp']
        self.idps = Idp
        for index in range(5):
            employee = self.employee(index)
            idp = Idp.create({
                'employee_id': employee.id,
                'year': self.year,
                'date_from': fields.Date.to_date('%s-01-01' % self.year),
                'date_to': fields.Date.to_date('%s-12-31' % self.year),
                'target_job_id': self.job(index + 1).id,
                'state': ['confirmed', 'in_progress', 'in_progress', 'done', 'draft'][index],
                'objective': "<p>Sample development plan generated for testing.</p>",
                'line_ids': [(0, 0, {
                    'skill_type_id': self.skill_type.id,
                    'skill_id': self.skills[(index + offset) % len(self.skills)].id,
                    'current_level_id': self.levels['basic'].id,
                    'target_level_id': self.levels['advanced'].id,
                    'course_id': self.courses[(index + offset) % len(self.courses)].id,
                    'target_date': self.today + relativedelta(months=2 + offset),
                    'progress': [0.0, 50.0, 100.0][offset],
                    'status': ['not_started', 'in_progress', 'achieved'][offset],
                }) for offset in range(3)],
            })
            self.idps |= idp

    def refresh_analytics(self):
        self.env['hr.training.compliance'].refresh_compliance()
        self.env['hr.training.skill.gap'].refresh_gaps()
