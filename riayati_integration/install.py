import frappe


def create_roles():
    for role in ("Riayati Manager", "Riayati Reviewer"):
        if not frappe.db.exists("Role", role):
            frappe.get_doc(dict(doctype="Role", role_name=role, desk_access=1)).insert(
                ignore_permissions=True
            )


def can_access():
    return bool({"Riayati Manager", "Riayati Reviewer"}.intersection(frappe.get_roles()))
