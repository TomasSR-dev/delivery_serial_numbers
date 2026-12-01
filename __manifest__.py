{
    "name": "Sériové čísla pri výdaji",
    "version": "19.0.1.4.0",
    "summary": "Sériové čísla sa zadávajú až pri dodaní zákazníkovi, bez sledovania na sklade",
    "description": """
Jednoduché sledovanie sériových čísel (SN) nezávislé od skladového sledovania Odoo:
- na produkte checkbox „SN pri výdaji“ (produkt nechaj ako „bez sledovania“),
- SN sa zadávajú len na dodacom liste (a pri vratke), ručne alebo skenerom,
- pri potvrdení dodania sa kontroluje počet SN voči množstvu a duplicity,
- SN sa tlačia na dodacom liste a na faktúre/dobropise,
- zoznam SN s vyhľadávaním: komu, kedy, ktorým dodacím listom a objednávkou.
""",
    "category": "Inventory/Inventory",
    "author": "Praklima",
    "license": "LGPL-3",
    "depends": ["sale_stock"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/product_views.xml",
        "views/delivery_serial_views.xml",
        "views/stock_move_views.xml",
        "views/stock_picking_views.xml",
        "report/report_templates.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "delivery_serial_numbers/static/src/serial_kit_enter.js",
        ],
    },
    "installable": True,
    "application": False,
}
