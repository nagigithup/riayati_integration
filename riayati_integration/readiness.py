"""Local observations only. No Healthcare write hooks or transport."""

from collections import Counter, defaultdict
from datetime import date

import frappe
from frappe import _
from frappe.utils import getdate, strip_html, today

from . import access as acl
from . import audit, dental
from .base import require
from .rules import active

# Shared predicates keep the aggregate cards and encounter checks consistent
# even for incomplete historical records. Do not return credentials to Desk.
IDENTITY_PRESENT = """
    i.verified=1 AND i.id_kind IN ('Emirates ID','Passport','GCC')
    AND COALESCE(TRIM(i.mrn),'')!='' AND COALESCE(TRIM(i.identifier),'')!=''
    AND COALESCE(TRIM(i.issuer),'')!='' AND COALESCE(TRIM(i.nationality),'')!=''
    AND COALESCE(i.patient_context,'')!='Unidentified'
    AND COALESCE(i.merge_state,'') NOT IN ('Proposed','Confirmed externally')
    AND (COALESCE(i.patient_context,'')!='Newborn' OR COALESCE(i.mother_identity,'')!='')
    AND NOT EXISTS (SELECT 1 FROM `tabRiayati Patient Identity` d
        WHERE d.facility=i.facility AND d.patient!=i.patient AND d.id_kind=i.id_kind
        AND d.identifier=i.identifier AND d.issuer=i.issuer)
"""
SEVERITIES = ("Blocking", "Warning", "Informational", "Unverified")
AREAS = (
    "demographics",
    "credentials",
    "facility",
    "encounter",
    "diagnosis",
    "vitals",
    "allergies",
    "medications",
    "procedures",
    "notes",
    "consent",
    "dental",
)


def labels():
    return dict(
        zip(
            AREAS,
            (
                _("Patient demographics"),
                _("Practitioner credentials"),
                _("Facility identification"),
                _("Encounter information"),
                _("Diagnosis"),
                _("Vital signs"),
                _("Allergies"),
                _("Medications"),
                _("Procedures"),
                _("Clinical notes"),
                _("Consent"),
                _("Dental procedures"),
            ),
            strict=True,
        )
    )


def guidance():
    return {
        "demographics": _("Review names, birth date, sex, identity verification and duplicate flags."),
        "credentials": _("Check practitioner status, user access and license validity today."),
        "facility": _("Review company, facility license and MRN authority."),
        "encounter": _("Check submission, date and links to the correct identity and practitioner."),
        "diagnosis": _("Check diagnoses and approved mappings for the encounter date."),
        "vitals": _("Review visible vital signs linked to this encounter."),
        "allergies": _("Review visit allergy keys and their mappings."),
        "medications": _("Check medication keys, review status and approved mappings."),
        "procedures": _("Check procedure keys, review status and approved mappings."),
        "notes": _("Review the encounter comment and visible linked clinical notes."),
        "consent": _("Check purpose, scope, decision, dates and evidence against local policy."),
        "dental": _("Review tooth, surface, treatment status and dental mappings."),
    }


def bounds(start, end):
    try:
        dates = [date.fromisoformat(str(d)) if d else None for d in (start, end)]
    except (ValueError, TypeError):
        frappe.throw(_("Choose valid dates."))
    require(not all(dates) or dates[0] <= dates[1], _("The end date precedes the start date."))
    return dates


def context(filters=None, detail=False):
    filters = frappe._dict(filters or {})
    permitted = acl.grants(manage=detail)
    action = "Findings" if detail else "Readiness"
    if not permitted and frappe.session.user != "Administrator":
        acl.deny(acl.VISIT, action)
    settings = frappe.get_single(acl.SETTINGS)
    key = filters.facility or settings.default_facility
    if not filters.facility and key not in permitted:
        key = next(iter(permitted)) if len(permitted) == 1 else None
    if key:
        acl.authorize(key, manage=detail, kind=acl.VISIT, action=action)
    if not settings.review_enabled:
        return None, _("Offline review is disabled.")
    if not key:
        return None, _("Select a facility first.")
    start, end = bounds(filters.from_date, filters.to_date)
    return Scope(frappe.get_doc(acl.FACILITY, key), start, end, detail), None


class Scope:
    def __init__(self, facility, start, end, detail):
        self.facility = facility
        self.key = facility.name
        self.start, self.end = start, end
        self.detail = detail
        self.where, self.params = acl.encounter_condition(self.key, facility.company)
        self.where += " AND e.docstatus<2"
        for key, op, value in (("start", ">=", start), ("end", "<=", end)):
            if value:
                self.where += f" AND e.encounter_date {op} %({key})s"
                self.params[key] = value
        self.params["day"] = today()

    def count(self, query):
        return frappe.db.sql(query, self.params)[0][0]

    def cohort(self, field, table):
        sql = f"SELECT DISTINCT e.{field} FROM `tabPatient Encounter` e WHERE {self.where}"
        if not self.start and not self.end:
            sql += f" UNION SELECT {field} FROM `tab{table}` WHERE facility=%(facility)s"
        return sql

    def issues(self):
        # Date-filtered reviews use the linked visit date, or creation date for a standalone issue.
        clause = ""
        for k, op, v in (("start", ">=", self.start), ("end", "<=", self.end)):
            if v:
                clause += f" AND DATE(i.creation) {op} %({k})s"
        return frappe.db.sql(
            f"""SELECT i.name,i.encounter,i.severity,i.category
                FROM `tabRiayati Readiness Issue` i
                WHERE i.facility=%(facility)s AND i.resolution='Open'
                AND ((COALESCE(i.encounter,'')='' {clause}) OR EXISTS (
                    SELECT 1 FROM `tabPatient Encounter` e WHERE e.name=i.encounter AND {self.where}))""",
            self.params,
            as_dict=True,
        )

    def measures(self):
        patients = self.cohort("patient", acl.IDENTITY)
        practitioners = self.cohort("practitioner", acl.PROVIDER)
        count = self.count
        return dict(
            patients=count(f"SELECT COUNT(*) FROM ({patients}) p"),
            practitioners=count(f"""SELECT COUNT(*) FROM `tabHealthcare Practitioner` p
                JOIN ({practitioners}) s ON s.practitioner=p.name WHERE p.status='Active'"""),
            missing=count(f"""SELECT COUNT(*) FROM ({patients}) p WHERE NOT EXISTS (
                SELECT 1 FROM `tabRiayati Patient Identity` i WHERE i.patient=p.patient
                AND i.facility=%(facility)s AND {IDENTITY_PRESENT})"""),
            incomplete=count(f"""SELECT COUNT(*) FROM `tabPatient` p JOIN ({patients}) s ON p.name=s.patient
                WHERE dob IS NULL OR COALESCE(TRIM(sex),'')='' OR COALESCE(TRIM(first_name),'')='' OR COALESCE(TRIM(last_name),'')=''"""),
            inactive=count(f"""SELECT COUNT(*) FROM `tabHealthcare Practitioner` p
                JOIN ({practitioners}) s ON s.practitioner=p.name WHERE p.status='Active'
                AND NOT EXISTS (SELECT 1 FROM `tabRiayati Practitioner Mapping` m
                JOIN `tabUser` u ON u.name=p.user_id AND u.enabled=1
                WHERE m.practitioner=p.name AND m.authorized=1 AND m.facility=%(facility)s
                AND COALESCE(TRIM(m.license_no),'')!='' AND COALESCE(TRIM(m.authority),'')!=''
                AND COALESCE(TRIM(m.specialty),'')!='' AND %(day)s BETWEEN m.valid_from AND m.valid_until)"""),
            unmapped=count(f"""SELECT COUNT(*) FROM `tabPatient Encounter` e
                WHERE {self.where} AND NOT EXISTS (
                SELECT 1 FROM `tabRiayati Visit Mapping` m
                JOIN `tabRiayati Patient Identity` i ON i.name=m.identity
                JOIN `tabRiayati Practitioner Mapping` p ON p.name=m.provider
                WHERE m.encounter=e.name AND m.facility=%(facility)s
                AND i.facility=m.facility AND p.facility=m.facility
                AND COALESCE(TRIM(m.visit_id),'')!='' AND i.patient=e.patient AND p.practitioner=e.practitioner)"""),
            duplicates=count(f"""SELECT COUNT(*) FROM (SELECT 1 FROM `tabRiayati Patient Identity` i
                JOIN ({patients}) s ON s.patient=i.patient WHERE facility=%(facility)s AND id_kind!='Exception'
                AND COALESCE(identifier,'')!=''
                GROUP BY issuer,id_kind,identifier HAVING COUNT(DISTINCT i.patient)>1) d"""),
        )

    def _codes(self):
        rows = frappe.db.sql(
            """SELECT m.category,m.source_key,m.valid_from,m.valid_until,s.terminology,
                s.valid_from AS since,s.valid_until AS until_date
            FROM `tabRiayati Code Mapping` m JOIN `tabRiayati Code System` s ON s.name=m.code_system
            WHERE s.facility=m.facility AND m.facility=%s AND s.enabled=1 AND s.rights_confirmed=1
            AND m.approved=1 AND COALESCE(TRIM(m.target_code),'')!=''
            AND (m.category!='Dental numbering' OR (m.numbering_confirmed=1 AND s.terminology='UNS'))""",
            self.key,
            as_dict=True,
        )
        index = defaultdict(list)
        for row in rows:
            index[(row.category, row.source_key)].append(row)
        return index

    def matches(self, category, key, day, terminology=None):
        return sum(
            1
            for r in self.codes.get((category, key), ())
            if (terminology is None or r.terminology == terminology)
            and (not r.valid_from or r.valid_from <= day)
            and (not r.since or r.since <= day)
            and (not r.valid_until or r.valid_until >= day)
            and (not r.until_date or r.until_date >= day)
        )

    def coding(self, keys, day):
        if not keys:
            return "Unassessed"
        missing = False
        for category, key in keys:
            matches = self.matches(category, key, day)
            if matches > 1:
                return "Unverified"
            if not matches:
                missing = True
        return "Missing" if missing else "Pass"

    def consent(self, row):
        f = self.facility
        if not f.consent_purpose or not f.consent_scope:
            return "Unverified", "Unknown"
        events = frappe.db.sql(
            """SELECT status,expires_on,evidence_reference,encounter
              FROM `tabRiayati Patient Consent` WHERE facility=%s AND patient=%s
              AND purpose=%s AND scope=%s AND effective_from<=%s
              AND (COALESCE(encounter,'')='' OR encounter=%s)
              ORDER BY recorded_at DESC,name DESC LIMIT 1""",
            (self.key, row.patient, f.consent_purpose, f.consent_scope, today(), row.name),
            as_dict=True,
        )
        if not events:
            return ("Unverified" if f.consent_mode == "Unconfirmed" else "Missing"), "Unknown"
        event = events[0]
        status = event.status
        if status == "Granted" and event.expires_on and event.expires_on < getdate():
            status = "Expired"
        if f.consent_mode not in ("Require grant", "Record decision"):
            return "Unverified", status
        if f.per_visit and event.encounter != row.name:
            return "Missing", status
        if f.require_evidence and not event.evidence_reference:
            return "Missing", status
        if status == "Expired" or (f.consent_mode == "Require grant" and status != "Granted"):
            return "Missing", status
        return "Pass", status

    def encounters(self, encounter=None):
        where, params = self.where, self.params.copy()
        if encounter is not None:
            where += " AND e.name=%(encounter)s"
            params["encounter"] = encounter
        return frappe.db.sql(
            f"""SELECT e.name,e.encounter_date,e.patient,e.practitioner,e.docstatus,
            m.name AS mapping, COALESCE(TRIM(m.visit_id),'')!='' AS has_visit_id,m.allergy_review,m.allergy_keys,m.medication_review,m.procedure_review,m.dental_review,
            ({IDENTITY_PRESENT}) AS verified,i.id_kind,i.patient_context,i.mother_identity,
            i.patient AS mapped_patient,p.practitioner AS mapped_practitioner,
            p.authorized, (COALESCE(TRIM(p.license_no),'')!='' AND COALESCE(TRIM(p.authority),'')!=''
             AND COALESCE(TRIM(p.specialty),'')!='') AS has_license,p.valid_from,p.valid_until,
            hp.status AS practitioner_status,u.enabled AS enabled_user,
            (pt.dob IS NOT NULL AND COALESCE(TRIM(pt.first_name),'')!='' AND
             COALESCE(TRIM(pt.last_name),'')!='' AND COALESCE(pt.sex,'')!='') AS demographics
            FROM `tabPatient Encounter` e
            LEFT JOIN `tabRiayati Visit Mapping` m ON m.encounter=e.name AND m.facility=%(facility)s
            LEFT JOIN `tabRiayati Patient Identity` i ON i.name=m.identity AND i.facility=m.facility
            LEFT JOIN `tabRiayati Practitioner Mapping` p ON p.name=m.provider AND p.facility=m.facility
            LEFT JOIN `tabHealthcare Practitioner` hp ON hp.name=e.practitioner
            LEFT JOIN `tabUser` u ON u.name=hp.user_id
            LEFT JOIN `tabPatient` pt ON pt.name=e.patient
            WHERE {where} ORDER BY e.encounter_date DESC,e.name""",
            params,
            as_dict=True,
        )

    def evaluate(self, row):
        f = self.facility
        result = {area: "Unassessed" for area in AREAS}
        result["facility"] = check(all((v or "").strip() for v in (f.company, f.license_no, f.authority)))
        consistent = (
            row.mapping and row.patient == row.mapped_patient and row.practitioner == row.mapped_practitioner
        )
        result["encounter"] = check(
            consistent and row.has_visit_id and row.docstatus == 1 and row.encounter_date
        )
        result["demographics"] = check(
            row.demographics and row.verified and row.patient == row.mapped_patient
        )
        if row.id_kind == "Exception" or (row.patient_context == "Newborn" and not row.mother_identity):
            result["demographics"] = "Unverified"
        result["credentials"] = check(
            row.practitioner == row.mapped_practitioner
            and row.authorized
            and row.has_license
            and row.practitioner_status == "Active"
            and row.enabled_user
            and active(row.valid_from, row.valid_until, today())
        )
        result["consent"], status = self.consent(row)
        dental_check = dental.Assessment(issues={"source"})
        if f.rule_dental == "Off":
            dental_check = dental.Assessment(issues={"disabled"})
        elif row.dental_review == "Not applicable":
            dental_check = dental.Assessment("Not applicable")
        result["dental"] = dental_check.state
        # Clinical observations require source read access. Missing privileges
        # cannot be interpreted as a negative clinical finding.
        if not consistent or not row.encounter_date or not self.can_read(row):
            return result, status, dental_check
        audit.decision("Readiness", acl.VISIT, True, self.key, row.mapping)
        encounter = frappe.get_doc("Patient Encounter", row.name)
        if (encounter.patient, encounter.practitioner, encounter.company) != (
            row.patient,
            row.practitioner,
            f.company,
        ):
            result["encounter"] = "Missing"
            return result, status, dental_check
        day = getdate(row.encounter_date)
        dx = [("Diagnosis", r.diagnosis) for r in encounter.diagnosis]
        result["diagnosis"] = self.coding(dx, day) if dx else "Missing"
        meds = [("Medication", r.medication or r.drug_code) for r in encounter.drug_prescription]
        proc = [("Procedure", r.procedure) for r in encounter.procedure_prescription]
        for area, keys, review in (
            ("medications", meds, row.medication_review),
            ("procedures", proc, row.procedure_review),
        ):
            if keys:
                result[area] = "Unverified" if review == "None reported" else self.coding(keys, day)
            elif review == "None reported":
                result[area] = "Not applicable"
            elif review == "Recorded":
                result[area] = "Missing"
        if f.rule_notes == "Off":
            pass
        elif strip_html(encounter.encounter_comment or "").strip():
            result["notes"] = "Pass"
        elif frappe.has_permission("Clinical Note", "read"):
            notes = frappe.get_list(
                "Clinical Note",
                filters={
                    "reference_doc": "Patient Encounter",
                    "reference_name": row.name,
                    "patient": row.patient,
                    "docstatus": ["!=", 2],
                },
                fields=["note", "fdar_data", "fdar_action", "fdar_response"],
                limit=0,
            )
            result["notes"] = check(
                any(strip_html(value or "").strip() for note in notes for value in note.values())
            )
        if row.allergy_review == "None known":
            result["allergies"] = "Pass"
        elif row.allergy_review == "Recorded":
            keys = [("Allergy", k) for k in (row.allergy_keys or "").splitlines() if k]
            result["allergies"] = self.coding(keys, day) if keys else "Unverified"
        if f.rule_vitals != "Off" and frappe.has_permission("Vital Signs", "read"):
            vital = frappe.get_list(
                "Vital Signs",
                filters={
                    "encounter": row.name,
                    "patient": row.patient,
                    "company": f.company,
                    "docstatus": ["!=", 2],
                },
                fields=[
                    "pulse",
                    "temperature",
                    "respiratory_rate",
                    "bp_systolic",
                    "bp_diastolic",
                    "height",
                    "weight",
                ],
                limit=0,
            )
            result["vitals"] = check(
                any(any(value and str(value).strip() for value in v.values()) for v in vital)
            )
        if f.rule_dental != "Off" and row.dental_review != "Not applicable":
            dental_check = dental.read(
                f,
                encounter,
                lambda category, key, system: self.matches(category, key, day, system) == 1,
                recorded=row.dental_review == "Recorded",
            )
            result["dental"] = dental_check.state
        return result, status, dental_check

    def classify(self, area, state):
        policy = self.facility.get("rule_" + area) or "Unverified"
        if policy == "Off":
            return "Unassessed", None
        if state == "Unverified":
            return state, "Unverified"
        if state == "Missing":
            level = policy if policy in SEVERITIES else "Unverified"
            return ("Unverified" if level == "Unverified" else state), level
        return state, None

    def can_read(self, row):
        return (
            frappe.has_permission("Patient Encounter", "read", doc=row.name)
            and frappe.has_permission("Patient", "read", doc=row.patient)
            and frappe.has_permission("Healthcare Practitioner", "read", doc=row.practitioner)
            and (
                not row.mapping
                or not self.detail
                or frappe.has_permission(acl.VISIT, "read", doc=row.mapping)
            )
        )

    def collect(self):
        self.codes = self._codes()
        stats = {area: Counter() for area in AREAS}
        severity = Counter()
        consent = Counter()
        dental_totals = Counter()
        messages = dental.reasons()
        findings = []
        names = labels()
        help_text = guidance()
        encounters = self.encounters()
        for row in encounters:
            if self.detail and not self.can_read(row):
                continue
            states, status, dental_check = self.evaluate(row)
            dental_check.count(dental_totals)
            consent[status] += 1
            for area, state in states.items():
                state, level = self.classify(area, state)
                stats[area][state] += 1
                if level:
                    severity[level] += 1
                if self.detail and state not in ("Pass", "Not applicable"):
                    hint = help_text[area]
                    if area == "dental":
                        hint = dental_check.guidance(messages) or hint
                    elif state == "Unassessed":
                        hint = _("Check rule settings, source access and available visit evidence.")
                    findings.append(
                        dict(
                            area=area,
                            category=names[area],
                            dental_reasons=sorted(dental_check.issues) if area == "dental" else [],
                            guidance=hint,
                            severity=level or "Unassessed",
                            encounter=row.name,
                            mapping=row.mapping,
                            visit_date=row.encounter_date,
                        )
                    )
        for issue in self.issues():
            level = issue.severity or "Warning"
            severity[level] += 1
            if self.detail and frappe.has_permission(acl.ISSUE, "read", doc=issue.name):
                if issue.encounter and not frappe.has_permission(
                    "Patient Encounter", "read", doc=issue.encounter
                ):
                    continue
                findings.append(
                    dict(
                        area="manual",
                        category=_(issue.category),
                        guidance=_("Review the open manual issue."),
                        severity=level,
                        issue=issue.name,
                        encounter=issue.encounter,
                    )
                )
        return dict(
            areas=stats,
            severity=severity,
            consent=consent,
            encounters=len(encounters),
            dental=dental_totals,
            dental_labels={k: v[0] for k, v in messages.items()},
        ), findings


def check(condition):
    return "Pass" if condition else "Missing"


def dental_facility(visit, requested=None):
    """Resolve routing on the server. No default facility fallback for a chart."""
    managed = acl.grants(manage=True)
    if not managed or (requested is not None and requested not in managed):
        return None
    if not frappe.get_single(acl.SETTINGS).review_enabled or visit.docstatus == 2:
        return None
    if not (
        visit.has_permission("read")
        and frappe.has_permission("Patient", "read", doc=visit.patient)
        and frappe.has_permission("Healthcare Practitioner", "read", doc=visit.practitioner)
    ):
        return None
    allowed = [requested] if requested else list(managed)
    candidates = frappe.get_list(
        acl.FACILITY,
        filters={
            "company": visit.company,
            "name": ["in", allowed],
            "enable_dental_adapter": 1,
        },
        fields=["name", "rule_dental"],
        limit=0,
    )
    for facility in candidates:
        if facility.rule_dental == "Off":
            continue
        clause, args = acl.encounter_condition(facility.name, visit.company)
        args["encounter"] = visit.name
        if not frappe.db.sql(
            f"""SELECT 1 FROM `tabPatient Encounter` e
            WHERE e.name=%(encounter)s AND e.docstatus<2 AND {clause}""",
            args,
        ):
            continue
        mapping = frappe.db.get_value(acl.VISIT, {"encounter": visit.name, "facility": facility.name}, "name")
        if mapping and not frappe.has_permission(acl.VISIT, "read", doc=mapping):
            return None
        audit.decision("Dental", acl.VISIT, True, facility.name, mapping)
        return facility.name
    return None


def encounter_review(facility, encounter):
    """Non-whitelisted single-visit service for an authorized chart provider."""
    scope, _message = context({"facility": facility}, detail=True)
    if not scope or not isinstance(encounter, str) or not encounter:
        acl.deny(acl.VISIT, "Dental")
    rows = scope.encounters(encounter=encounter)
    if len(rows) != 1 or not scope.can_read(rows[0]):
        acl.deny(acl.VISIT, "Dental")
    visit = acl.linked("Patient Encounter", encounter)
    if dental_facility(visit, facility) != facility:
        acl.deny(acl.VISIT, "Dental")
    scope.codes = scope._codes()
    states, consent, assessment = scope.evaluate(rows[0])
    titles, hints = labels(), guidance()
    checks = []
    for area, raw in states.items():
        state, level = scope.classify(area, raw)
        hint = ""
        if state not in ("Pass", "Not applicable"):
            hint = hints[area]
            if scope.facility.get("rule_" + area) == "Off":
                hint = _("This check is disabled at this facility.")
            elif area == "dental":
                hint = assessment.guidance(dental.reasons()) or hint
            elif state == "Unassessed" and not rows[0].mapping:
                hint = _("Link this visit to its facility identity and practitioner first.")
        checks.append(dict(area=area, label=titles[area], state=state, severity=level, guidance=hint))
    return dict(checks=checks, consent=consent, mapped=assessment.mapped, expected=assessment.expected)
