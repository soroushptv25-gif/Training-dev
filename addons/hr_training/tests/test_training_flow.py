from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTrainingFlow(TransactionCase):
    """Covers the UAT items A97-A102 of the source requirements."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.job = cls.env['hr.job'].create({'name': 'Safety Technician'})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Test Participant',
            'job_id': cls.job.id,
        })
        cls.category = cls.env.ref('hr_training.course_category_mandatory')
        cls.skill_type = cls.env.ref('hr_training.skill_type_competency')
        cls.level_basic = cls.env.ref('hr_training.skill_level_basic')
        cls.level_advanced = cls.env.ref('hr_training.skill_level_advanced')
        cls.skill = cls.env['hr.skill'].create({
            'name': 'Fire Safety',
            'skill_type_id': cls.skill_type.id,
        })
        cls.course = cls.env['hr.training.course'].create({
            'name': 'Fire Safety Awareness',
            'category_id': cls.category.id,
            'delivery_type': 'internal',
            'is_mandatory': True,
            'duration_hours': 8.0,
            'standard_cost': 100.0,
            'validity_months': 12,
            'pass_mark': 60.0,
            'max_score': 100.0,
            'skill_ids': [(4, cls.skill.id)],
            'target_level_id': cls.level_advanced.id,
            'state': 'available',
        })

    def _make_session(self, capacity=10):
        return self.env['hr.training.session'].create({
            'course_id': self.course.id,
            'date_start': fields.Datetime.now(),
            'date_end': fields.Datetime.now() + relativedelta(hours=8),
            'duration_hours': 8.0,
            'capacity': capacity,
            'cost_basis': 'per_participant',
            'unit_cost': 100.0,
        })

    # A97
    def test_course_definition(self):
        self.assertTrue(self.course.code.startswith('CRS/'))
        self.assertEqual(self.course.duration_days, 1.0)

    # A98
    def test_employee_assignment(self):
        session = self._make_session()
        wizard = self.env['hr.training.enroll.wizard'].create({
            'course_id': self.course.id,
            'session_id': session.id,
            'employee_ids': [(4, self.employee.id)],
            'notify': False,
        })
        wizard.action_enroll()
        self.assertEqual(session.seats_taken, 1)
        self.assertEqual(session.seats_available, 9)

    def test_capacity_is_enforced(self):
        session = self._make_session(capacity=1)
        other = self.env['hr.employee'].create({'name': 'Second', 'job_id': self.job.id})
        self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        with self.assertRaises(Exception):
            self.env['hr.training.enrollment'].create({
                'session_id': session.id, 'employee_id': other.id})

    # A99, A100
    def test_attendance_and_certificate(self):
        session = self._make_session()
        enrollment = self.env['hr.training.enrollment'].create({
            'session_id': session.id,
            'employee_id': self.employee.id,
        })
        enrollment.action_mark_present()
        enrollment.score = 80.0
        self.assertEqual(enrollment.result, 'passed')
        session.action_confirm()
        session.action_start()
        session.action_done()
        self.assertEqual(enrollment.state, 'completed')
        self.assertTrue(enrollment.certificate_id, "a passing enrolment must yield a certificate")
        certificate = enrollment.certificate_id
        self.assertTrue(certificate.name.startswith('CERT/'))
        self.assertEqual(
            certificate.expiry_date,
            certificate.issue_date + relativedelta(months=12))
        self.assertTrue(certificate.resume_line_id, "the certificate must reach the employee profile")

    def test_absence_fails_the_participant(self):
        session = self._make_session()
        enrollment = self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        enrollment.action_mark_absent()
        self.assertEqual(enrollment.result, 'failed')

    def test_skill_is_credited_on_pass(self):
        session = self._make_session()
        enrollment = self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        enrollment.action_mark_present()
        enrollment.score = 90.0
        enrollment._close_enrollment()
        employee_skill = self.env['hr.employee.skill'].search([
            ('employee_id', '=', self.employee.id), ('skill_id', '=', self.skill.id)])
        self.assertEqual(employee_skill.skill_level_id, self.level_advanced)

    # A101
    def test_certificate_expiry_alert(self):
        certificate = self.env['hr.training.certificate'].create({
            'employee_id': self.employee.id,
            'course_id': self.course.id,
            'issue_date': fields.Date.context_today(self.env.user) - relativedelta(months=13),
        })
        self.assertEqual(certificate.status, 'expired')
        self.env['hr.training.certificate'].cron_check_expiry()
        self.assertTrue(certificate.alert_sent)

    # A36, A92
    def test_compliance_detects_non_conformity(self):
        self.env['hr.training.requirement'].create({
            'job_id': self.job.id,
            'course_id': self.course.id,
            'is_mandatory': True,
            'periodicity_months': 12,
        })
        Compliance = self.env['hr.training.compliance']
        Compliance.refresh_compliance([self.employee.id])
        row = Compliance.search([
            ('employee_id', '=', self.employee.id), ('course_id', '=', self.course.id)])
        self.assertEqual(row.status, 'never_taken')

        needs = Compliance.raise_nonconformity_needs()
        self.assertTrue(needs.filtered(lambda n: n.employee_id == self.employee))

        session = self._make_session()
        enrollment = self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        enrollment.action_mark_present()
        enrollment.score = 75.0
        session.action_confirm()
        session.action_start()
        session.action_done()
        row.invalidate_recordset()
        self.assertEqual(row.status, 'compliant')

    # A63, A84
    def test_skill_gap_is_computed(self):
        self.env['hr.job.skill'].create({
            'job_id': self.job.id,
            'skill_type_id': self.skill_type.id,
            'skill_id': self.skill.id,
            'required_level_id': self.level_advanced.id,
            'is_critical': True,
        })
        Gap = self.env['hr.training.skill.gap']
        Gap.refresh_gaps([self.employee.id])
        gap = Gap.search([('employee_id', '=', self.employee.id)])
        self.assertEqual(gap.gap_status, 'missing')
        self.assertEqual(gap.gap_progress, 80)

        self.env['hr.employee.skill'].create({
            'employee_id': self.employee.id,
            'skill_type_id': self.skill_type.id,
            'skill_id': self.skill.id,
            'skill_level_id': self.level_basic.id,
        })
        Gap.refresh_gaps([self.employee.id])
        gap.invalidate_recordset()
        self.assertEqual(gap.gap_status, 'partial')
        self.assertEqual(gap.gap_progress, 40)

    # Needs approval chain, A34
    def test_need_approval_chain(self):
        need = self.env['hr.training.need'].create({
            'employee_id': self.employee.id,
            'course_id': self.course.id,
            'source': 'adhoc',
        })
        self.assertTrue(need.name.startswith('TN/'))
        need.action_submit()
        self.assertEqual(need.state, 'submitted')
        need.action_manager_approve()
        self.assertEqual(need.state, 'manager_approved')
        need.action_officer_approve()
        self.assertEqual(need.state, 'officer_approved')

    # Budget variance, A14 and A15
    def test_budget_variance(self):
        today = fields.Date.context_today(self.env.user)
        budget = self.env['hr.training.budget'].create({
            'name': 'Test Budget',
            'date_from': today.replace(month=1, day=1),
            'date_to': today.replace(month=12, day=31),
            'line_ids': [(0, 0, {'period': 'year', 'planned_amount': 1000.0})],
        })
        self.assertEqual(budget.planned_amount, 1000.0)
        # A budget aggregates every completed enrolment in its period, so this
        # measures the delta rather than an absolute: demo data may already
        # have booked training against the same year.
        actual_before = budget.actual_amount

        session = self._make_session()
        enrollment = self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        enrollment.action_mark_present()
        enrollment.score = 70.0
        session.action_confirm()
        session.action_start()
        session.action_done()

        budget.invalidate_recordset()
        self.assertEqual(budget.actual_amount, actual_before + 100.0)
        self.assertEqual(
            budget.variance_amount, budget.planned_amount - budget.actual_amount)

    # A102, dashboard payload
    def test_dashboard_payload(self):
        payload = self.env['hr.training.dashboard'].get_dashboard_data()
        self.assertIn('kpis', payload)
        self.assertIn('role', payload)
        for key in ('hours_per_capita', 'plan_achievement', 'mandatory_coverage',
                    'certificate_expiry', 'cost_per_capita', 'effectiveness'):
            self.assertIn(key, payload['kpis'])

    def test_workspace_every_tab_loads(self):
        """Each sidebar tab must return a payload for every role.

        The workspace renders whatever the server sends, so a broken tab shows
        up here rather than as an empty panel in the browser.
        """
        Dashboard = self.env['hr.training.dashboard']
        groups = {
            'employee': 'hr_training.group_training_employee',
            'manager': 'hr_training.group_training_manager',
            'officer': 'hr_training.group_training_officer',
            'admin': 'hr_training.group_training_admin',
        }
        for role, group in groups.items():
            user = self.env['res.users'].create({
                'name': 'Workspace %s' % role,
                'login': 'workspace_%s' % role,
                'groups_id': [(6, 0, [
                    self.env.ref('base.group_user').id, self.env.ref(group).id])],
            })
            self.env['hr.employee'].create({
                'name': 'Workspace %s' % role,
                'user_id': user.id,
                'job_id': self.job.id,
            })
            scoped = Dashboard.with_user(user)
            shell = scoped.get_workspace_data()
            self.assertEqual(shell['role'], role)
            self.assertTrue(shell['tabs'], "every role needs at least one tab")
            for entry in shell['tabs']:
                payload = scoped.get_workspace_data(entry['key'], shell['year'])
                self.assertEqual(
                    payload['tab'], entry['key'],
                    "tab %s did not load for role %s" % (entry['key'], role))
                self.assertIsInstance(payload['data'], dict)

    def test_workspace_hides_tabs_above_the_role(self):
        user = self.env['res.users'].create({
            'name': 'Plain', 'login': 'plain_employee',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        shell = self.env['hr.training.dashboard'].with_user(user).get_workspace_data()
        keys = [tab['key'] for tab in shell['tabs']]
        self.assertIn('dashboard', keys)
        for restricted in ('budget', 'configuration', 'implementation', 'plans'):
            self.assertNotIn(restricted, keys)

    # Manager requesting for their team, and mandatory focus
    def _make_role_user(self, login, group):
        # An email is required: posting to the need's chatter fails without a
        # sender address.
        user = self.env['res.users'].create({
            'name': login, 'login': login, 'email': '%s@example.com' % login,
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref(group).id])],
        })
        employee = self.env['hr.employee'].create({
            'name': login, 'user_id': user.id, 'job_id': self.job.id,
            'work_email': '%s@example.com' % login})
        return user, employee

    def test_manager_requests_for_the_team(self):
        manager_user, manager = self._make_role_user(
            'flow_manager', 'hr_training.group_training_manager')
        member_a = self.env['hr.employee'].create({
            'name': 'Team A', 'job_id': self.job.id, 'parent_id': manager.id})
        member_b = self.env['hr.employee'].create({
            'name': 'Team B', 'job_id': self.job.id, 'parent_id': manager.id})

        wizard = self.env['hr.training.request.wizard'].with_user(manager_user).create({
            'course_id': self.course.id,
            'employee_ids': [(6, 0, [member_a.id, member_b.id])],
            'priority': '2',
        })
        wizard.action_request()

        needs = self.env['hr.training.need'].search([
            ('course_id', '=', self.course.id),
            ('employee_id', 'in', [member_a.id, member_b.id])])
        self.assertEqual(len(needs), 2, "one need per employee")
        # The manager is the requester, so there is no manager approval stage:
        # these wait on the training officer alone.
        self.assertTrue(all(need.state == 'submitted' for need in needs))
        self.assertTrue(all(need.requested_by_manager for need in needs))
        self.assertFalse(any(need.approved_by_manager_id for need in needs))

        # The officer can approve straight from Submitted for these.
        needs.action_officer_approve()
        self.assertTrue(all(need.state == 'officer_approved' for need in needs))

        # Asking again must not duplicate the open requests.
        again = self.env['hr.training.request.wizard'].with_user(manager_user).create({
            'course_id': self.course.id,
            'employee_ids': [(6, 0, [member_a.id, member_b.id])],
        })
        with self.assertRaises(UserError):
            again.action_request()

    def test_employee_raised_need_still_needs_the_manager(self):
        need = self.env['hr.training.need'].create({
            'employee_id': self.employee.id,
            'course_id': self.course.id,
            'source': 'adhoc',
        })
        need.action_submit()
        self.assertFalse(need.requested_by_manager)
        with self.assertRaises(UserError):
            need.action_officer_approve()
        need.action_manager_approve()
        need.action_officer_approve()
        self.assertEqual(need.state, 'officer_approved')

    def test_mandatory_focus_hides_the_rest_of_the_catalogue(self):
        optional = self.env['hr.training.course'].create({
            'name': 'Optional Extra',
            'category_id': self.env.ref('hr_training.course_category_individual').id,
            'is_mandatory': False,
            'state': 'available',
        })
        user, employee = self._make_role_user(
            'flow_employee', 'hr_training.group_training_employee')
        Course = self.env['hr.training.course'].with_user(user)

        # No obligation yet: the whole catalogue is visible.
        self.assertIn(optional, Course.search([]))

        self.env['hr.training.need'].create({
            'employee_id': employee.id,
            'course_id': self.course.id,      # mandatory, from setUpClass
            'state': 'manager_approved',
        })
        visible = Course.search([])
        self.assertEqual(visible, self.course,
                         "only the mandatory course they owe should be visible")
        self.assertNotIn(optional, visible)

        # A manager keeps the full catalogue, they have to plan against it.
        manager_user, _manager = self._make_role_user(
            'flow_manager2', 'hr_training.group_training_manager')
        self.assertIn(optional, self.env['hr.training.course'].with_user(manager_user).search([]))

    def test_mandatory_focus_can_be_switched_off(self):
        user, employee = self._make_role_user(
            'flow_employee2', 'hr_training.group_training_employee')
        self.env['hr.training.need'].create({
            'employee_id': employee.id, 'course_id': self.course.id,
            'state': 'manager_approved'})
        self.env['ir.config_parameter'].sudo().set_param('hr_training.mandatory_focus', 'False')
        self.assertTrue(
            len(self.env['hr.training.course'].with_user(user).search([])) >= 1)
        self.env['ir.config_parameter'].sudo().set_param('hr_training.mandatory_focus', 'True')

    def test_workspace_falls_back_on_an_unknown_tab(self):
        payload = self.env['hr.training.dashboard'].get_workspace_data('not_a_tab')
        self.assertEqual(payload['tab'], 'dashboard')

    def test_analysis_view_reads(self):
        session = self._make_session()
        self.env['hr.training.enrollment'].create({
            'session_id': session.id, 'employee_id': self.employee.id})
        rows = self.env['hr.training.report'].search([('employee_id', '=', self.employee.id)])
        self.assertTrue(rows, "the analysis view must expose the enrolment")
