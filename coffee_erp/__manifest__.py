{
    'name': 'Ethiopian Coffee Export ERP',
    'version': '18.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Coffee shipment tracking, validation rules, and audit logs',
    'author': 'Yonatan Tewodros',
    'depends': ['base', 'hr', 'hr_attendance', 'mail','purchase','account'],
    'data': [
        'security/coffee_security.xml',
        'security/ir.model.access.csv',
        'views/coffee_shipment_views.xml',
    ],
    'installable': True,
    'application': True,
}