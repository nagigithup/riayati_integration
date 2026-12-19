"""Local, non-whitelisted mapping check. Never builds a wire message."""

import frappe
from frappe.utils import today

from .base import linked, require
from .rules import active


def check_visit(mapping_name):
    frappe.only_for("Riayati Manager")
    settings = frappe.get_single("Riayati Settings")
    require(settings.review_enabled)
    mapping = linked("Riayati Visit Mapping", mapping_name)
    require(mapping.facility == settings.default_facility)
    visit = linked("Patient Encounter", mapping.encounter)
    provider = linked("Riayati Practitioner Mapping", mapping.provider)
    identity = linked("Riayati Patient Identity", mapping.identity)
    facility = linked("Riayati Facility Mapping", mapping.facility)
    patient = linked("Patient", identity.patient)
    practitioner = linked("Healthcare Practitioner", provider.practitioner)
    return {
        "same_facility": mapping.facility == provider.facility == identity.facility
        and visit.company == facility.company,
        "same_patient": visit.patient == identity.patient,
        "same_provider": visit.practitioner == provider.practitioner,
        "identity_verified": bool(identity.verified),
        "demographics_present": bool(patient.first_name and patient.last_name and patient.dob),
        "provider_active": bool(
            provider.authorized
            and practitioner.status == "Active"
            and practitioner.user_id
            and frappe.db.get_value("User", practitioner.user_id, "enabled")
            and active(provider.valid_from, provider.valid_until, today())
        ),
        "submitted": visit.docstatus == 1,
        "transmission_enabled": False,
    }
