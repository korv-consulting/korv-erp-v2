{
    'name': 'Custom Brand',
    'version': '1.0',
    'summary': 'Modifie le titre de l\'onglet et la favicon pour KORV',
    'depends': ['web'],
    'data': [
        'views/web_layout_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'custom_brand/static/src/js/title_override.js',
        ],
    },
    'installable': True,
    'license': 'LGPL-3',
}