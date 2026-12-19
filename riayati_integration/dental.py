"""Optional dental provider. Only counts and fixed reason keys leave this module."""

import re
from dataclasses import dataclass, field

import frappe
from frappe import _

from . import access as acl
from . import audit

SURFACES = {"Mesial", "Distal", "Buccal", "Labial", "Lingual", "Palatal", "Occlusal", "Incisal"}
STATES = {"Existing Finding", "Planned", "In Progress", "Completed", "Cancelled"}
FDI = re.compile(r"(?:[1-4][1-8]|[5-8][1-5])")


def reasons():
    """Labels and next steps are fixed text, never provider messages."""
    return {
        "procedure": (
            _("Missing procedure codes"),
            _("Check the procedure key and its approved mapping on the visit date."),
        ),
        "finding": (
            _("Missing finding codes"),
            _("Check the finding key and its approved mapping on the visit date."),
        ),
        "tooth": (
            _("Missing or invalid tooth information"),
            _("Review the original FDI tooth number and dentition."),
        ),
        "surface": (
            _("Invalid tooth surfaces"),
            _("Select a supported tooth surface or leave it blank when inapplicable."),
        ),
        "numbering": (
            _("Missing numbering mappings"),
            _("Verify numbering provenance and an approved tooth mapping. Do not infer a conversion."),
        ),
        "status": (_("Invalid treatment status"), _("Check the treatment status in the source chart.")),
        "empty": (
            _("Empty dental visits"),
            _("No active entries were returned. Review applicability and the visit record."),
        ),
        "unavailable": (
            _("Adapter unavailable"),
            _("Check the facility switch and local adapter registration."),
        ),
        "source": (
            _("Dental source unavailable"),
            _("Check the visit links and assigned practitioner access."),
        ),
        "error": (_("Adapter needs review"), _("Check the provider configuration and returned fields.")),
        "disabled": (_("Dental check disabled"), _("Review the facility dental rule.")),
    }


@dataclass
class Assessment:
    state: str = "Unassessed"
    issues: set[str] = field(default_factory=set)
    expected: int = 0
    mapped: int = 0

    def guidance(self, messages):
        return " ".join(hint for key, (_, hint) in messages.items() if key in self.issues)

    def count(self, totals):
        if self.state == "Not applicable":
            totals["inapplicable"] += 1
            return
        totals["assessed" if self.state in ("Pass", "Missing") else "unassessed"] += 1
        totals.update(self.issues)
        totals["expected"] += self.expected
        totals["mapped"] += self.mapped


def _inspect(rows, facility, visit, mapped, recorded):
    result = Assessment()
    active = False
    for row in rows:
        if any(
            row.get(key) != value
            for key, value in (
                ("encounter", visit.name),
                ("patient", visit.patient),
                ("practitioner", visit.practitioner),
                ("facility", facility.name),
            )
        ):
            # Discard the whole batch, including counts accumulated before the mismatch.
            audit.decision("Dental", acl.VISIT, False)
            return Assessment(issues={"source"})
        if row.get("status") == "Cancelled":
            continue
        active = True
        if row.get("status") not in STATES:
            result.issues.add("status")
        if row.get("surface") and row["surface"] not in SURFACES:
            result.issues.add("surface")

        tooth = str(row.get("tooth") or "")
        converted = row.get("source_numbering_system", "FDI") != "FDI"
        if row.get("numbering_system") != "FDI" or row.get("conversion_confirmed", not converted) is not True:
            result.issues.add("numbering")
        elif not FDI.fullmatch(tooth):
            result.issues.add("tooth")
        else:
            dentition = "Permanent" if tooth[0] in "1234" else "Primary"
            if row.get("dentition", dentition) != dentition:
                result.issues.add("tooth")
            # Native FDI-only providers may omit a target. Never calculate or
            # output a converted number, even when a local crosswalk is approved.
            if "numbering_target" in row and (
                row["numbering_target"] != "UNS" or not mapped("Dental numbering", "FDI:" + tooth, "UNS")
            ):
                result.issues.add("numbering")

        for kind, category in (("procedure", "Dental procedure"), ("finding", "Dental finding")):
            key = row.get(kind)
            expected = "finding" if row.get("status") == "Existing Finding" else "procedure"
            if not key and kind != expected:
                continue
            result.expected += 1
            system = row.get(kind + "_system")
            if isinstance(key, str) and key.strip() and mapped(category, key.strip(), system):
                result.mapped += 1
            else:
                result.issues.add(kind)
    if not active:
        return Assessment("Missing" if recorded else "Unassessed", {"empty"})
    if result.issues.intersection({"numbering", "finding", "procedure"}):
        return result
    result.state = "Missing" if result.issues else "Pass"
    return result


def read(facility, visit, mapped, *, recorded=False):
    """Resolve only a trusted hook. The provider also enforces its own chart permissions."""
    providers = frappe.get_hooks("riayati_dental_adapter") or []
    if not facility.enable_dental_adapter or not providers:
        return Assessment(issues={"unavailable"})
    if len(providers) != 1:
        return Assessment("Unverified", {"error"})
    if facility.name not in acl.grants(manage=True):
        return Assessment(issues={"source"})
    try:
        acl.source_scope(facility, "Patient Encounter", visit.name)
        if not (
            facility.has_permission("read")
            and visit.has_permission("read")
            and frappe.has_permission("Patient", "read", doc=visit.patient)
            and frappe.has_permission("Healthcare Practitioner", "read", doc=visit.practitioner)
        ):
            return Assessment(issues={"source"})
        rows = frappe.get_attr(providers[0])(facility=facility.name, encounter=visit.name)
        if rows is None:
            audit.decision("Dental", acl.VISIT, False)
            return Assessment(issues={"source"})
        return _inspect(rows, facility, visit, mapped, recorded)
    except frappe.PermissionError:
        audit.decision("Dental", acl.VISIT, False)
        return Assessment(issues={"source"})
    except Exception:
        # Adapter errors may contain source text. Do not log or echo exceptions.
        return Assessment("Unverified", {"error"})
