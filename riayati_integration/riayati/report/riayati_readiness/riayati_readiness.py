"""Aggregate checks for the configured facility. Never return source rows."""

import frappe
from frappe import _
from frappe.utils import today


def execute(filters=None):
    frappe.only_for(["Riayati Manager", "Riayati Reviewer"])
    columns = [
        dict(fieldname="measure", label=_("Measure"), fieldtype="Data", width=390),
        dict(fieldname="total", label=_("Count"), fieldtype="Int", width=100),
    ]
    settings = frappe.get_single("Riayati Settings")
    if not settings.review_enabled:
        return columns, [], _("Offline review is disabled.")
    facility = settings.default_facility
    company = facility and frappe.db.get_value("Riayati Facility Mapping", facility, "company")
    if not company:
        return columns, [], _("Missing default facility")
    params = {"facility": facility, "company": company, "day": today()}

    def count(query):
        return frappe.db.sql(query, params)[0][0]

    # Patients and practitioners are shared master records. Only include people
    # mapped here or seen in a non-cancelled encounter at this company.
    patients = """
        SELECT DISTINCT patient FROM `tabPatient Encounter`
        WHERE company=%(company)s AND docstatus<2
        UNION SELECT patient FROM `tabRiayati Patient Identity` WHERE facility=%(facility)s
    """
    rows = [
        (
            _("Patients needing identity review"),
            count(f"""
            SELECT COUNT(*) FROM ({patients}) p WHERE NOT EXISTS (
              SELECT 1 FROM `tabRiayati Patient Identity` i WHERE i.patient=p.patient
              AND i.facility=%(facility)s AND i.verified=1)"""),
        ),
        (
            _("Incomplete demographics"),
            count(f"""
            SELECT COUNT(*) FROM `tabPatient` p JOIN ({patients}) s ON p.name=s.patient
            WHERE dob IS NULL OR COALESCE(TRIM(first_name),'')=''
            OR COALESCE(TRIM(last_name),'')=''"""),
        ),
        (
            _("Practitioners without active authorization"),
            count("""
            SELECT COUNT(*) FROM `tabHealthcare Practitioner` p WHERE p.status='Active'
            AND (EXISTS (SELECT 1 FROM `tabPatient Encounter` e
                 WHERE e.practitioner=p.name AND e.company=%(company)s AND e.docstatus<2)
              OR EXISTS (SELECT 1 FROM `tabRiayati Practitioner Mapping` pm
                 WHERE pm.practitioner=p.name AND pm.facility=%(facility)s))
            AND NOT EXISTS (SELECT 1 FROM `tabRiayati Practitioner Mapping` m
            JOIN `tabUser` u ON u.name=p.user_id AND u.enabled=1
            WHERE m.practitioner=p.name AND m.authorized=1 AND m.facility=%(facility)s
            AND %(day)s BETWEEN m.valid_from AND m.valid_until)"""),
        ),
        (
            _("Visits without mapping"),
            count("""
            SELECT COUNT(*) FROM `tabPatient Encounter` v WHERE v.docstatus<2
            AND v.company=%(company)s AND NOT EXISTS (
            SELECT 1 FROM `tabRiayati Visit Mapping` m
            JOIN `tabRiayati Patient Identity` i ON i.name=m.identity
            JOIN `tabRiayati Practitioner Mapping` p ON p.name=m.provider
            WHERE m.encounter=v.name AND m.facility=%(facility)s
              AND i.facility=m.facility AND p.facility=m.facility
              AND i.patient=v.patient AND p.practitioner=v.practitioner)"""),
        ),
        (
            _("Duplicate identity groups"),
            count("""
            SELECT COUNT(*) FROM (SELECT 1 FROM `tabRiayati Patient Identity`
            WHERE facility=%(facility)s AND id_kind!='Exception'
            GROUP BY issuer,id_kind,identifier HAVING COUNT(DISTINCT patient)>1) d"""),
        ),
    ]
    for category, label in [
        ("Clinical coding", _("Open clinical coding issues (manual)")),
        ("Dental coding", _("Open dental coding issues (manual)")),
        ("Identity review", _("Open identity issues (manual)")),
    ]:
        rows.append(
            (
                label,
                frappe.db.count(
                    "Riayati Readiness Issue",
                    {"category": category, "resolution": "Open", "facility": facility},
                ),
            )
        )
    return columns, [dict(measure=k, total=v) for k, v in rows]
