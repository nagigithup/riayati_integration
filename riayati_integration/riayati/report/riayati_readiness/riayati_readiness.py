from collections import Counter

from frappe import _

from riayati_integration.readiness import context


def execute(filters=None):
    columns = [
        dict(fieldname="measure", label=_("Measure"), fieldtype="Data", width=390),
        dict(fieldname="total", label=_("Count"), fieldtype="Int", width=100),
    ]
    scope, message = context(filters)
    if not scope:
        return columns, [], message
    measures = scope.measures()
    issues = Counter(i.category for i in scope.issues())
    rows = [
        (_("Patients needing identity review"), measures["missing"]),
        (_("Incomplete demographics"), measures["incomplete"]),
        (_("Practitioners without active authorization"), measures["inactive"]),
        (_("Visits without mapping"), measures["unmapped"]),
        (_("Duplicate identity groups"), measures["duplicates"]),
        (_("Open clinical coding issues (manual)"), issues["Clinical coding"]),
        (_("Open dental coding issues (manual)"), issues["Dental coding"]),
        (_("Open identity issues (manual)"), issues["Identity review"]),
    ]
    return columns, [dict(measure=label, total=value) for label, value in rows]
