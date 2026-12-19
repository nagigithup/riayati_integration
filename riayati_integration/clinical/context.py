"""Resolve only site-pinned training records and recheck every source permission."""

import frappe
from frappe.utils import getdate, today
from .. import access as acl
from ..hl7.records import isolated, synthetic_facility
from ..readiness import Scope
from ..rules import active
from . import model


def configured(facility):
    pin = frappe.conf.get("riayati_training") or {}
    return (
        isolated()
        and frappe.conf.get("riayati_clinical_demo") == 1
        and pin.get("facility") == facility
        and pin.get("operator") == frappe.session.user
    )


def check(condition):
    if not condition:
        acl.deny(acl.VISIT)


def resolve(f, settings):
    check(
        configured(f.name) and settings.simulation_enabled and settings.demo_enabled and synthetic_facility(f)
    )
    acl.authorize(f.name, kind=acl.VISIT)
    check("Physician" in frappe.get_roles())
    pin = frappe._dict(frappe.conf.riayati_training)
    check(f.consent_mode == "Require grant" and f.per_visit and f.consent_purpose == "Caregiver viewing")
    v = acl.linked(acl.VISIT, pin.visit, f.name, lock=True)
    check(v.encounter == pin.encounter and v.visit_id == model.VISIT and v.allergy_keys == "SIM-POLLEN")
    encounter = acl.linked("Patient Encounter", v.encounter, lock=True)
    acl.source_scope(f, "Patient Encounter", encounter.name)
    check(
        encounter.patient == pin.patient
        and encounter.practitioner == pin.practitioner
        and encounter.docstatus != 2
        and encounter.company == f.company
        and encounter.encounter_comment == "SIM-REVIEW"
        and str(encounter.encounter_date) == pin.day
        and str(encounter.encounter_time) == "10:00:00"
    )
    identity = acl.linked(acl.IDENTITY, v.identity, f.name, lock=True)
    provider = acl.linked(acl.PROVIDER, v.provider, f.name, lock=True)
    check(
        identity.patient == pin.patient
        and identity.mrn == model.MRN
        and identity.verified
        and identity.id_kind == "Emirates ID"
        and identity.identifier == model.IDENTIFIER
    )
    check(
        provider.practitioner == pin.practitioner
        and provider.authorized
        and provider.authority == "DHA"
        and provider.license_no == model.PROVIDER
        and active(provider.valid_from, provider.valid_until, today())
    )
    hp = acl.linked("Healthcare Practitioner", pin.practitioner, lock=True)
    check(hp.status == "Active" and hp.user_id == frappe.session.user)
    p = acl.linked("Patient", pin.patient, lock=True)
    check(p.first_name == "تجريبي" and p.last_name == "افتراضي" and str(p.dob) == "2000-01-01")
    scope = Scope(f, None, None, True)
    check(scope.consent(encounter) == ("Pass", "Granted"))
    check(isinstance(pin.signs, list) and len(set(pin.signs)) == len(pin.signs) == 3)
    observations = []
    for idx, name in enumerate(pin.signs):
        signs = acl.linked("Vital Signs", name, lock=True)
        check(
            signs.encounter == v.encounter
            and signs.patient == identity.patient
            and signs.docstatus != 2
            and str(signs.signs_date) == pin.day
            and str(signs.signs_time) == "10:05:00"
            and str(signs.pulse) == model.PULSES[idx]
            and signs.company == f.company
        )
        observations.append(
            model.Observation(
                "pulse", str(signs.pulse), "bpm", 60, 100, signs.signs_date.strftime("%Y%m%d") + "1005"
            )
        )
    return [
        model.Report(
            f.license_no,
            n + 1,
            model.STATES[n],
            v.visit_id,
            identity.mrn,
            provider.license_no,
            getdate(pin.day).strftime("%Y%m%d") + "1000",
            obs,
            "8867-4",
            "ORU 4.2 §4.7.1",
        )
        for n, obs in enumerate(observations)
    ]
