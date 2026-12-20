app_name = "riayati_integration"
app_title = "Riayati Integration"
app_publisher = "Nagi Albashra"
app_description = "Unofficial offline readiness for Frappe Healthcare"
app_email = "137625184+nagigithup@users.noreply.github.com"
app_license = "MIT"
required_apps = ["erpnext", "healthcare"]
before_install = "riayati_integration.install.create_roles"
before_migrate = "riayati_integration.install.prepare_upgrade"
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
after_install = "riayati_integration.install.finish_upgrade"
after_migrate = "riayati_integration.install.finish_upgrade"
before_request = ["riayati_integration.audit.capture_request"]
after_request = ["riayati_integration.audit.after_request"]
doc_events = {
    "DocShare": {"validate": "riayati_integration.access.prevent_share"},
    "File": {
        "before_insert": "riayati_integration.access.protect_files",
        "validate": "riayati_integration.access.protect_files",
    },
}

_protected = (
    "Riayati Settings",
    "Riayati Facility Mapping",
    "Riayati Practitioner Mapping",
    "Riayati Patient Identity",
    "Riayati Visit Mapping",
    "Riayati Readiness Issue",
    "Riayati Facility Access",
    "Riayati Encounter Assignment",
    "Riayati Patient Consent",
    "Riayati Identity Event",
    "Riayati Access Log",
    "Riayati Simulation Settings",
    "Riayati Message Profile",
    "Riayati Message",
    "Riayati Message Attempt",
    "Riayati Demo Run",
    "Riayati Code System",
    "Riayati Code Mapping",
)
permission_query_conditions = {dt: "riayati_integration.access.query" for dt in _protected}
has_permission = {dt: "riayati_integration.access.has_permission" for dt in _protected}
doctype_js = {
    dt: "public/links.js"
    for dt in (
        "Riayati Patient Identity",
        "Riayati Practitioner Mapping",
        "Riayati Visit Mapping",
        "Riayati Readiness Issue",
        "Riayati Patient Consent",
        "Riayati Code Mapping",
    )
}
