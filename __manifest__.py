{
    "name": "Dashboard BLTI - Integrated KPI Dashboard",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "summary": "KPI Dashboard for Sales, Purchase, Inventory, Invoicing, Project",
    "depends": [
        "web", 
        "sale", 
        "purchase", 
        "stock", 
        "account", 
        "hr_expense", 
        "project"
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/actions.xml",
        "views/dashboard_menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "dashboard_blti/static/src/js/management_dashboard.js",
            "dashboard_blti/static/src/xml/management_dashboard.xml",
            "dashboard_blti/static/src/scss/management_dashboard.scss",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}