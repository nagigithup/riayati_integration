"""Manager-only local mapping preview."""

import frappe
from frappe.utils import today

from . import access as acl
from .base import require
from .rules import active


def check_visit(mapping_name):
    if not isinstance(mapping_name, str):
        acl.deny(acl.VISIT)
    facility_id = frappe.db.get_value(acl.VISIT, mapping_name, "facility")
    acl.authorize(facility_id, kind=acl.VISIT, action="Preview")
    settings = frappe.get_single(acl.SETTINGS)
    require(settings.review_enabled and settings.default_facility == facility_id)
    mapping = acl.linked(acl.VISIT, mapping_name, facility_id)
    facility = acl.linked(acl.FACILITY, facility_id)
    acl.source_scope(facility, "Patient Encounter", mapping.encounter)
    visit = acl.linked("Patient Encounter", mapping.encounter)
    provider = acl.linked(acl.PROVIDER, mapping.provider, facility_id)
    identity = acl.linked(acl.IDENTITY, mapping.identity, facility_id)
    patient = acl.linked("Patient", identity.patient)
    practitioner = acl.linked("Healthcare Practitioner", provider.practitioner)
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
