{
    'name': 'Training & Development',
    'version': '17.0.1.0.0',
    'category': 'Human Resources/Training',
    'summary': 'Training needs, plans, sessions, attendance, certificates, skills and budget.',
    'description': """
Training & Development
======================

End-to-end training management on top of Employees, Skills Management and Surveys:

* Course catalogue (internal / external, mandatory, refresher, managerial, skill-based)
* Training matrix per position, with automatic non-conformity detection
* Annual and ad-hoc training needs assessment with a manager approval chain
* Annual / monthly training plans, sessions, capacity and notifications
* Attendance, scoring, pass/fail and certificate issuance with expiry alerts
* Skill gaps against the job profile, and Individual Development Plans
* Course, instructor, satisfaction and effectiveness evaluation
* Training budget with actual vs. planned variance
* HR reports and a role-aware dashboard

Online learning (LMS) is deliberately out of scope.
""",
    'author': 'Soroush',
    'license': 'LGPL-3',
    'depends': [
        'hr',
        'hr_skills',
        'survey',
        'mail',
        'web',
    ],
    'data': [
        'security/hr_training_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence.xml',
        'data/hr_training_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron.xml',
        'views/hr_training_course_views.xml',
        'views/hr_training_requirement_views.xml',
        'views/hr_training_instructor_views.xml',
        'views/hr_training_budget_views.xml',
        'views/hr_training_need_views.xml',
        'views/hr_training_compliance_views.xml',
        'views/hr_training_plan_views.xml',
        'views/hr_training_session_views.xml',
        'views/hr_training_enrollment_views.xml',
        'views/hr_training_certificate_views.xml',
        'views/hr_training_skill_gap_views.xml',
        'views/hr_training_idp_views.xml',
        'views/hr_training_evaluation_views.xml',
        'views/hr_training_checklist_views.xml',
        'views/hr_training_report_views.xml',
        'views/hr_job_skill_views.xml',
        'views/hr_career_path_views.xml',
        'views/hr_employee_views.xml',
        'views/hr_training_dashboard_views.xml',
        'wizard/hr_training_enroll_wizard_views.xml',
        'wizard/hr_training_request_wizard_views.xml',
        'report/hr_training_certificate_report.xml',
        'views/hr_training_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'hr_training/static/src/scss/hr_training.scss',
            'hr_training/static/src/scss/hr_training_views.scss',
            'hr_training/static/src/js/**/*.js',
            'hr_training/static/src/js/**/*.xml',
        ],
    },
    'demo': [
        'demo/hr_training_demo.xml',
    ],
    'application': True,
    'installable': True,
}
