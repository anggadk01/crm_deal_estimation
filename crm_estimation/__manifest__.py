{
    'name': 'CRM Deal Estimation',
    'category': 'Sales/CRM',
    'summary': 'Estimation lines, high-value deal control, dashboard and customer portal for CRM',
    'depends': ['crm', 'portal', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'security/crm_estimation_security.xml',
        'data/ir_sequence_data.xml',
        'data/ir_cron_data.xml',
        'views/crm_stage_views.xml',
        'views/crm_lead_views.xml',
        'views/crm_estimation_dashboard_views.xml',
        'views/portal_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'crm_estimation/static/src/js/*.js',
            'crm_estimation/static/src/xml/*.xml',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
