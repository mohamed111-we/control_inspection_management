# -*- coding: utf-8 -*-
{
    'name': "Inspection Management",

    'summary': "Inspection Management",

    'description': """
 This module allows management of inspection.
    """,

    'author': "My Company",
    'website': "https://www.yourcompany.com",
    'category': 'Uncategorized',
    'version': '18.0.0.1',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'hr', 'web'],

    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/mail_templates.xml',
        'data/cron_job.xml',
        'data/seq_inspection_resource.xml',
        'views/inspectors_views.xml',
        'views/violations.xml',
        'views/penalties.xml',
        'views/resource_categorey.xml',
        'views/inspection_resource_view.xml',
        'views/inspection_type_views.xml',
        'views/inspection_plan_views.xml',
        'views/inspection_visit_views.xml',
        'views/report_template_preview.xml',
        'views/inspection_manager_view.xml',
        'views/menus.xml',
        'reports/visit_details_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'control_inspection_management/static/src/js/geo_picker.js',
            'control_inspection_management/static/src/xml/geo_picker.xml',
            'control_inspection_management/static/src/css/geo_picker.css',
        ],
    },

}
