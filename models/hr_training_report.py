from odoo import fields, models, tools


class HrTrainingReport(models.Model):
    """Denormalised enrolment view powering the HR reports and the dashboard.

    One row per enrolment, so hours, cost, score and pass rate can be pivoted by
    employee, department, position, course, category, instructor or period
    without joining at read time.
    """

    _name = 'hr.training.report'
    _description = "Training Analysis"
    _auto = False
    _rec_name = 'employee_id'
    _order = 'date_start desc'

    employee_id = fields.Many2one('hr.employee', string="Employee", readonly=True)
    department_id = fields.Many2one('hr.department', string="Department", readonly=True)
    job_id = fields.Many2one('hr.job', string="Position", readonly=True)
    manager_id = fields.Many2one('hr.employee', string="Manager", readonly=True)
    course_id = fields.Many2one('hr.training.course', string="Course", readonly=True)
    category_id = fields.Many2one('hr.training.course.category', string="Category", readonly=True)
    delivery_type = fields.Selection(
        selection=[('internal', "Internal"), ('external', "External")],
        string="Delivery", readonly=True)
    is_mandatory = fields.Boolean(string="Mandatory", readonly=True)
    session_id = fields.Many2one('hr.training.session', string="Session", readonly=True)
    instructor_id = fields.Many2one('hr.training.instructor', string="Instructor", readonly=True)
    plan_id = fields.Many2one('hr.training.plan', string="Training Plan", readonly=True)
    company_id = fields.Many2one('res.company', string="Company", readonly=True)
    currency_id = fields.Many2one('res.currency', string="Currency", readonly=True)

    date_start = fields.Datetime(string="Session Date", readonly=True)
    year = fields.Integer(string="Year", readonly=True)
    month = fields.Integer(string="Month", readonly=True)

    attendance_status = fields.Selection(
        selection=[
            ('pending', "Pending"),
            ('present', "Present"),
            ('partial', "Partial"),
            ('absent', "Absent"),
        ],
        string="Attendance", readonly=True)
    result = fields.Selection(
        selection=[('pending', "Pending"), ('passed', "Passed"), ('failed', "Failed")],
        string="Result", readonly=True)
    state = fields.Char(string="Enrolment Status", readonly=True)

    attended_hours = fields.Float(string="Hours", readonly=True)
    planned_hours = fields.Float(string="Planned Hours", readonly=True)
    cost = fields.Monetary(string="Cost", currency_field='currency_id', readonly=True)
    score = fields.Float(string="Score", readonly=True)
    enrolled_count = fields.Integer(string="Enrolments", readonly=True)
    passed_count = fields.Integer(string="Passed", readonly=True)
    absent_count = fields.Integer(string="Absences", readonly=True)
    certificate_count = fields.Integer(string="Certificates", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(
            """
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    e.id                                  AS id,
                    e.employee_id                         AS employee_id,
                    e.department_id                       AS department_id,
                    e.job_id                              AS job_id,
                    e.manager_id                          AS manager_id,
                    e.course_id                           AS course_id,
                    c.category_id                         AS category_id,
                    c.delivery_type                       AS delivery_type,
                    c.is_mandatory                        AS is_mandatory,
                    e.session_id                          AS session_id,
                    s.instructor_id                       AS instructor_id,
                    s.plan_id                             AS plan_id,
                    s.company_id                          AS company_id,
                    comp.currency_id                      AS currency_id,
                    s.date_start                          AS date_start,
                    EXTRACT(YEAR FROM s.date_start)::int  AS year,
                    EXTRACT(MONTH FROM s.date_start)::int AS month,
                    e.attendance_status                   AS attendance_status,
                    e.result                              AS result,
                    e.state                               AS state,
                    COALESCE(e.attended_hours, 0)         AS attended_hours,
                    COALESCE(s.duration_hours, 0)         AS planned_hours,
                    COALESCE(e.cost, 0)                   AS cost,
                    COALESCE(e.score, 0)                  AS score,
                    1                                     AS enrolled_count,
                    CASE WHEN e.result = 'passed' THEN 1 ELSE 0 END          AS passed_count,
                    CASE WHEN e.attendance_status = 'absent' THEN 1 ELSE 0 END AS absent_count,
                    CASE WHEN e.certificate_id IS NOT NULL THEN 1 ELSE 0 END AS certificate_count
                  FROM hr_training_enrollment e
                  JOIN hr_training_session s ON s.id = e.session_id
                  JOIN hr_training_course c  ON c.id = s.course_id
             LEFT JOIN res_company comp      ON comp.id = s.company_id
                 WHERE e.state <> 'cancelled'
            )
            """ % self._table
        )
