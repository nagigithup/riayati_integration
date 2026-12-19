app_name = "riayati_integration"
app_title = "Riayati Integration"
app_publisher = "Nagi Albashra"
app_description = "Unofficial offline readiness for Frappe Healthcare"
app_email = "137625184+nagigithup@users.noreply.github.com"
app_license = "MIT"
required_apps = ["erpnext", "healthcare"]
before_install = "riayati_integration.install.create_roles"
before_migrate = "riayati_integration.install.create_roles"
app_home = "/desk/riayati"
add_to_apps_screen = [
    {
        "name": app_name,
        "title": app_title,
        "route": app_home,
        "logo": "/assets/riayati_integration/riayati.svg",
        "has_permission": "riayati_integration.install.can_access",
    }
]
