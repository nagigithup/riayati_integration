"""Offline Desk endpoints. Always derive the caller from the authenticated session."""

import frappe

from . import access as acl
from . import audit, readiness


@frappe.whitelist()
def facilities():
    keys = acl.grants()
    if not keys and frappe.session.user != "Administrator":
        acl.deny(acl.FACILITY, "List")
    audit.decision("List", acl.FACILITY, True)
    rows = frappe.get_all(
        acl.FACILITY,
        filters={"name": ["in", list(keys)]},
        fields=["name", "facility_label"],
        order_by="facility_label,name",
    )
    settings = frappe.get_single(acl.SETTINGS)
    default = settings.default_facility
    return {
        "review_enabled": bool(settings.review_enabled),
        "facilities": [dict(value=r.name, label=r.facility_label or r.name) for r in rows],
        "default": default if default in keys else None,
    }


@frappe.whitelist()
def dashboard(facility: str, from_date: str | None = None, to_date: str | None = None):
    scope, message = readiness.context(dict(facility=facility, from_date=from_date, to_date=to_date))
    if not scope:
        return {"message": message}
    result, _rows = scope.collect()
    result["measures"] = scope.measures()
    result["labels"] = readiness.labels()
    result["drill"] = scope.key in acl.grants(manage=True)
    return result


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def source_links(doctype, txt, searchfield, start, page_len, filters, **kwargs):
    """Use normal Healthcare permissions as well as the selected facility."""
    filters = frappe.parse_json(filters) or {}
    key = filters.get("facility")
    if not key:
        return []
    if doctype not in ("Patient Encounter", "Healthcare Practitioner", "Patient"):
        acl.deny(acl.FACILITY, "Select")
    acl.authorize(key, kind=doctype, action="Select")
    facility = acl.linked(acl.FACILITY, key)
    clause, args = acl.encounter_condition(key, facility.company)
    conditions = {"name": ["like", f"%{txt}%"]}
    if doctype == "Patient Encounter" or (
        frappe.session.user != "Administrator" and frappe.db.count(acl.FACILITY) > 1
    ):
        field, table = {
            "Patient Encounter": ("name", None),
            "Patient": ("patient", acl.IDENTITY),
            "Healthcare Practitioner": ("practitioner", acl.PROVIDER),
        }[doctype]
        args["text"] = f"%{txt}%"
        sql = f"SELECT e.`{field}` FROM `tabPatient Encounter` e WHERE e.docstatus<2 AND {clause} AND e.`{field}` LIKE %(text)s"
        if table:
            sql += f" UNION SELECT `{field}` FROM `tab{table}` WHERE facility=%(facility)s AND `{field}` LIKE %(text)s"
        names = [r[0] for r in frappe.db.sql(sql, args)]
        if not names:
            return []
        conditions["name"] = ["in", names]
    return frappe.get_list(
        doctype, filters=conditions, fields=["name"], as_list=True, start=start, limit=min(50, int(page_len))
    )
