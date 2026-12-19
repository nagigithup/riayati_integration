import frappe
from frappe import _

from . import access as acl


def create_roles():
    for role in (acl.ADMIN, acl.MANAGER, acl.REVIEWER):
        if not frappe.db.exists("Role", role):
            frappe.get_doc(dict(doctype="Role", role_name=role, desk_access=1)).insert(
                ignore_permissions=True
            )


def prepare_upgrade():
    # Frappe ORs specific shares with permission query conditions. Never
    # silently delete an existing grant or upgrade into a partially scoped site.
    if frappe.db.exists("DocShare", {"share_doctype": ["in", list(acl.PROTECTED)]}):
        frappe.throw(_("Remove existing Riayati document shares before applying facility permissions."))
    create_roles()


def finish_upgrade():
    frappe.db.add_unique(acl.GRANT, ["facility", "user"], "riayati_facility_user")
    frappe.db.add_unique(acl.PROFILE, ["facility", "event_code"], "riayati_sim_profile")
    frappe.db.add_unique(acl.ATTEMPT, ["message", "step_no"], "riayati_sim_step")
    for report in ("Riayati Readiness", "Riayati Findings"):
        if frappe.db.exists("Report", report):
            frappe.db.set_value(
                "Report",
                report,
                {"prepared_report": 0, "disable_prepared_report_automation": 1},
                update_modified=False,
            )


def can_access():
    return acl.administrator() or bool(acl.grants())
