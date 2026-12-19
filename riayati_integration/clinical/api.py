"""Permission-scoped normalized previews and one revision per explicit action."""

import frappe
from frappe import _
from frappe.utils import getdate

from .. import access as acl, audit
from ..base import require
from ..hl7 import service

from . import context, documents, model


def captions():
    return {
        "gp": _("General practice consultation"),
        "assessment": _("Primary assessment · synthetic fatigue"),
        "sensitivity": _("Secondary assessment · seasonal sensitivity"),
        "pulse": _("Heart rate"),
        "panel": _("Laboratory order · synthetic panel"),
        "analyte": _("Laboratory result · sample analyte"),
        "imaging": _("Radiology · synthetic report, no images"),
        "medication": _("Prescription · example medication"),
        "pollen": _("Pollen sensitivity · sneezing"),
        "exam": _("Procedure · outpatient examination"),
        "sealant": _("Dental example · planned sealant, FDI"),
        "note": _("Clinical note · measurements reviewed"),
        "specialist": _("Referral · allergy review"),
        "review": _("Follow-up date"),
    }


def mapping(facility, entry, day):
    if not entry.category:
        return None
    candidates = frappe.get_list(
        acl.CODE,
        filters=dict(facility=facility, category=entry.category, source_key=entry.key, approved=1),
        fields=["name"],
        limit=0,
    )
    matches = []
    for item in candidates:
        code = acl.linked(acl.CODE, item.name, facility, lock=True)
        system = acl.linked(acl.SYSTEM, code.code_system, facility, lock=True)
        if (
            code.approved
            and code.target_code
            and system.enabled
            and system.rights_confirmed
            and all(
                (not x.valid_from or x.valid_from <= day) and (not x.valid_until or x.valid_until >= day)
                for x in (code, system)
            )
        ):
            matches.append(
                dict(
                    system=system.terminology,
                    edition=system.edition,
                    code=code.target_code,
                    version=code.mapping_version,
                )
            )
    return matches[0] if len(matches) == 1 else None


def project(report, facility):
    rows = documents.compose(report)
    require(documents.valid(report, rows), _("Review the clinical document."))
    labels = captions()
    result = []
    for item in rows:
        # Local cross-references are separate from the profile's single vital identifier.
        code = mapping(facility, item, getdate(report.admitted[:8]))
        value = " ".join(
            x
            for x in (
                item.quantity,
                item.unit,
                f"({item.reference})" if item.reference else "",
                item.tooth,
                item.surface,
            )
            if x
        )
        result.append(
            dict(
                section=item.section,
                label=labels[item.key],
                value=value,
                status=_(item.status) if item.status else "",
                order=item.order,
                mapping=code,
                projection="ORU R01 · 8867-4"
                if item.key == "pulse"
                else _("Internal only · mapping pending"),
            )
        )
    return result


def scoped(facility, series):
    source, settings = service.scope(facility, lock=True, action="Preview")
    require(1 <= series <= 9999, _("Choose a series from 1 to 9999."))
    reports = context.resolve(source, settings)
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return source, settings, reports


def history(facility, series):
    return {
        item.case_key: item
        for item in frappe.get_list(
            acl.MESSAGE,
            filters=dict(facility=facility, event_code="R01", series_no=series, revision=model.REVISION),
            fields=["name", "case_key", "status", "step_no", "creation", "control_id"],
            limit=3,
        )
    }


@frappe.whitelist(methods=["POST"])
def review(facility: str, series: int = 1, version: int = 0):
    source, settings, reports = scoped(facility, series)
    existing = history(facility, series)
    versions = []
    for idx, case in enumerate(model.CASES):
        row = existing.get(case)
        if not row or row.status != "Simulated Accepted":
            break
        saved = service.message_for(source, row.name, lock=True)
        require(
            not service.render(saved, source, settings, lock=True).findings, _("Review the previous result.")
        )
        versions.append(
            dict(
                version=idx + 1,
                status=_(model.STATES[idx]),
                message=row.name,
                control=row.control_id,
                created=row.creation,
            )
        )
    require(0 <= version <= len(versions), _("Review the result version."))
    report = reports[(version or len(versions) or 1) - 1]
    audit.decision("Preview", acl.VISIT, True, facility, frappe.conf.riayati_training["visit"])
    return dict(
        versions=versions,
        selected=version or len(versions),
        visit=report.visit,
        mrn=report.mrn,
        rows=project(report, facility),
        next_status=_(model.STATES[len(versions)]) if len(versions) < 3 else "",
    )


@frappe.whitelist(methods=["POST"])
def generate(facility: str, series: int, version: int):
    source, settings, reports = scoped(facility, series)
    require(1 <= version <= len(reports), _("Review the result version."))
    item, created = service.create(source, settings, "R01", model.CASES[version - 1], "success", series)
    if created:
        for operation in ("validate", "queue", "simulate"):
            service.transition(item, source, settings, operation)
            if item.status == "Validation Failed":
                break
    return {"name": item.name, "status": item.status, "created": created}
