import frappe
from frappe import _

from riayati_integration.dental import reasons
from riayati_integration.readiness import context


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = [
        dict(fieldname="category", label=_("Check"), fieldtype="Data", width=210),
        dict(fieldname="severity", label=_("Severity"), fieldtype="Data", width=140),
        dict(fieldname="dental_issue", label=_("Dental review reason"), fieldtype="Data", width=250),
        dict(fieldname="guidance", label=_("Suggested review"), fieldtype="Data", width=410),
        dict(fieldname="visit_date", label=_("Encounter date"), fieldtype="Date", width=130),
        dict(
            fieldname="encounter",
            label=_("Encounter"),
            fieldtype="Link",
            options="Patient Encounter",
            width=180,
        ),
        dict(
            fieldname="mapping",
            label=_("Riayati Visit Mapping"),
            fieldtype="Link",
            options="Riayati Visit Mapping",
            width=165,
        ),
        dict(
            fieldname="issue",
            label=_("Riayati Readiness Issue"),
            fieldtype="Link",
            options="Riayati Readiness Issue",
            width=165,
        ),
    ]
    scope, message = context(filters, detail=True)
    if not scope:
        return columns, [], message
    _summary, rows = scope.collect()
    messages = reasons()
    result = []
    for row in rows:
        if filters.area and filters.area != row["area"]:
            continue
        if filters.severity and filters.severity != row["severity"]:
            continue
        issues = row.pop("dental_reasons", [])
        if filters.dental_reason and filters.dental_reason not in issues:
            continue
        row["dental_issue"] = " · ".join(label for key, (label, _hint) in messages.items() if key in issues)
        row["severity"] = frappe._(row["severity"])
        result.append(row)
    return columns, result, _("Only findings you are authorized to open are shown.")
