"""Optional, trusted Python extension point. Adapters must enforce their own permissions."""

import re

import frappe

from . import access as acl

SURFACES = {"Mesial", "Distal", "Buccal", "Labial", "Lingual", "Palatal", "Occlusal", "Incisal"}
STATES = {"Existing Finding", "Planned", "In Progress", "Completed", "Cancelled"}


def read(facility, visit):
    """Return local mapping keys only. Never return notes or tooth data to Desk."""
    providers = frappe.get_hooks("riayati_dental_adapter") or []
    if not facility.enable_dental_adapter or not providers:
        return "Unassessed", []
    if len(providers) != 1:
        return "Unverified", []
    if facility.name not in acl.grants(manage=True):
        return "Unassessed", []
    acl.source_scope(facility, "Patient Encounter", visit.name)
    if not visit.has_permission("read") or not frappe.has_permission("Patient", "read", doc=visit.patient):
        return "Unassessed", []
    try:
        rows = frappe.get_attr(providers[0])(facility=facility.name, encounter=visit.name)
        if rows is None:
            return "Unassessed", []
        keys = []
        for row in rows:
            if (
                row.get("encounter") != visit.name
                or row.get("patient") != visit.patient
                or row.get("practitioner") != visit.practitioner
                or row.get("facility") != facility.name
            ):
                acl.deny(acl.VISIT, "Dental")
            if row.get("status") == "Cancelled":
                continue
            # A two-digit value can identify different teeth across systems.
            # Only a provider can attest to a conversion. Never infer it from shape.
            if row.get("numbering_system") != "FDI":
                return "Unassessed", []
            converted = row.get("source_numbering_system", "FDI") != "FDI"
            if row.get("conversion_confirmed", not converted) is not True:
                return "Unassessed", []
            if not re.fullmatch(r"(?:[1-4][1-8]|[5-8][1-5])", str(row.get("tooth", ""))):
                return "Invalid", []
            if row.get("surface") and row["surface"] not in SURFACES:
                return "Invalid", []
            if row.get("status") not in STATES:
                return "Invalid", []
            if not (row.get("procedure") or row.get("finding")):
                return "Invalid", []
            for key, category in (("procedure", "Dental procedure"), ("finding", "Dental finding")):
                if row.get(key):
                    if not isinstance(row[key], str) or not row[key].strip():
                        return "Invalid", []
                    keys.append((category, row[key]))
        return "Available", keys
    except frappe.PermissionError:
        return "Unassessed", []
    except Exception:
        # Adapter errors can contain source payloads. Do not copy into logs or reports.
        return "Unverified", []
