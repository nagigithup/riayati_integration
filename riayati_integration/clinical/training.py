"""Provision a new synthetic fixture from the bench console. No web entry point."""

import frappe
from frappe.utils import add_days, today

from .. import access as acl
from ..hl7.records import isolated, synthetic_facility
from . import model


def provision(facility, operator):
    if (
        not isolated()
        or frappe.session.user != "Administrator"
        or not operator.endswith("@example.test")
        or not frappe.conf.get("riayati_clinical_demo") == 1
        or frappe.conf.get("riayati_training")
        or facility not in acl.grants(operator, manage=True)
        or "Physician" not in frappe.get_roles(operator)
    ):
        acl.deny(acl.VISIT, "Create")
    f = acl.linked(acl.FACILITY, facility, lock=True)
    if (
        not synthetic_facility(f)
        or f.consent_mode != "Require grant"
        or not f.per_visit
        or not f.consent_scope
        or f.require_evidence
        or f.consent_purpose != "Caregiver viewing"
        or frappe.db.exists("Healthcare Practitioner", {"user_id": operator})
        or frappe.db.exists(acl.IDENTITY, {"facility": facility, "mrn": model.MRN})
    ):
        acl.deny(acl.VISIT, "Create")

    def add(kind, **data):
        return frappe.get_doc(dict(doctype=kind, **data)).insert().name

    p = add("Patient", first_name="تجريبي", last_name="افتراضي", sex="Other", dob="2000-01-01")
    hp = add("Healthcare Practitioner", first_name="Example", user_id=operator, status="Active")
    provider = add(
        acl.PROVIDER,
        facility=facility,
        practitioner=hp,
        authority="DHA",
        license_no=model.PROVIDER,
        specialty="General",
        authorized=1,
        valid_from=add_days(today(), -1),
        valid_until=add_days(today(), 365),
    )
    identity = add(
        acl.IDENTITY,
        facility=facility,
        patient=p,
        mrn=model.MRN,
        id_kind="Emirates ID",
        identifier=model.IDENTIFIER,
        verified=1,
        nationality="United Arab Emirates",
    )
    kind = add(
        "Appointment Type",
        appointment_type="Synthetic consultation " + facility,
        allow_booking_for="Practitioner",
        default_duration=20,
    )
    day = add_days(today(), -1)
    encounter = add(
        "Patient Encounter",
        patient=p,
        practitioner=hp,
        company=f.company,
        appointment_type=kind,
        encounter_date=day,
        encounter_time="10:00:00",
        encounter_comment="SIM-REVIEW",
    )
    add(acl.ASSIGNMENT, facility=facility, encounter=encounter)
    visit = add(
        acl.VISIT,
        facility=facility,
        encounter=encounter,
        provider=provider,
        identity=identity,
        visit_id=model.VISIT,
        allergy_review="Recorded",
        allergy_keys="SIM-POLLEN",
    )
    add(
        acl.CONSENT,
        facility=facility,
        identity=identity,
        patient=p,
        encounter=encounter,
        purpose=f.consent_purpose,
        scope=f.consent_scope,
        status="Granted",
        effective_from=day,
    )
    signs = [
        add(
            "Vital Signs",
            patient=p,
            encounter=encounter,
            company=f.company,
            pulse=v,
            signs_date=day,
            signs_time="10:05:00",
        )
        for v in model.PULSES
    ]
    if not frappe.db.exists(acl.PROFILE, {"facility": facility, "event_code": "R01"}):
        add(acl.PROFILE, facility=facility, event_code="R01", enabled=1)
    return dict(
        facility=facility,
        operator=operator,
        visit=visit,
        encounter=encounter,
        patient=p,
        practitioner=hp,
        signs=signs,
        day=day,
    )
