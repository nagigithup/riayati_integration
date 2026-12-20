"""Facility-scoped monitor projections. The wire preview has its own POST endpoint."""

import json
from datetime import datetime, time, timedelta

import frappe
from frappe import _

from .. import access as acl
from .. import audit
from ..base import require
from ..readiness import bounds
from . import ack, synthetic
from ..clinical import context
from .records import PROFILES, isolated, synthetic_facility
from .service import ACTIONS, STATES, can_reset, latest_run, message_for, scope

PAGE_SIZE = 30


def reasons():
    return {
        "revision": _("Review the result version."),
        "measurement": _("Review the value, unit and reference range."),
        "ack_required": _("Simulated error. Review the required patient name."),
        "ack_invalid": _("Simulated error. Check the identifier and authority."),
        "ack_duplicate": _("Simulated duplicate. Inspect the original control ID."),
        "ack_malformed": _("Invalid simulated reply. Inspect the ACK structure."),
        "ack_mismatch": _("The simulated reply does not reference this message."),
        "required": _("Supply the required synthetic field."),
        "format": _("Correct the format or remove control characters."),
        "length": _("Shorten the encoded field to the documented limit."),
        "date": _("Check the date, timezone and visit chronology."),
        "identifier": _("Use a valid identifier for the selected type."),
        "identity": _("Provide a valid synthetic Emirates ID, GCC ID or passport."),
        "provider": _("Check the attending license and its authority."),
        "consent": _("Record the viewing decision for this visit."),
        "relationship": _("Match the visit to the same facility, MRN and practitioner."),
        "terminology": _("Review the supported code system and synthetic reference."),
        "numbering": _("Confirm the dental numbering reference without converting the source tooth."),
        "diagnosis": _("Resolve the conflicting diagnosis type length in the profile before simulation."),
        "facility": _("Select a synthetic facility with a SIM- license."),
        "profile": _("Check the event, enabled profile and builder version."),
        "changed": _("The snapshot changed. Create a new series."),
        "demo": _("Enable demonstration fixtures on the isolated site."),
    }


def cases():
    return {
        "interactive_first": _("Interactive registration"),
        "interactive_corrected": _("Corrected registration"),
        "interactive_update": _("Preferred language update"),
        "interactive_result": _("Interactive heart rate"),
        "guided": _("Guided check-in"),
        "pulse_preliminary": _("Preliminary heart rate"),
        "pulse_final": _("Final heart rate"),
        "pulse_corrected": _("Corrected heart rate"),
        "standard": _("Synthetic outpatient"),
        "passport": _("Passport example"),
        "gcc": _("GCC identity and opt-out"),
        "outpatient": _("Visit with kin, allergy and procedure"),
        "missing_identity": _("Missing identity"),
        "missing_provider": _("Missing practitioner license"),
        "missing_consent": _("Missing visit decision"),
        "invalid_identity": _("Invalid identity"),
        "inconsistent": _("Inconsistent visit"),
        "unsupported_code": _("Unsupported terminology"),
        "dental": _("Unconfirmed dental numbering"),
        "diagnosis": _("Unresolved diagnosis type"),
    }


def scenarios():
    return {
        "success": _("Successful acceptance"),
        "error": _("Application error"),
        "reject": _("Application rejection"),
        "required": _("Missing mandatory field"),
        "invalid": _("Invalid identifier"),
        "duplicate": _("Duplicate message"),
        "timeout": _("Timeout"),
        "temporary": _("Temporary failure"),
        "malformed": _("Malformed acknowledgement"),
        "mismatch": _("Mismatched control ID"),
        "recover": _("Timeout then acceptance"),
        "limit": _("Retry limit reached"),
    }


@frappe.whitelist(methods=["POST"])
def setup():
    if not isolated() or not frappe.get_single(acl.SIMULATION).simulation_enabled:
        return {"enabled": False}
    access = acl.grants(manage=True)
    if not access:
        acl.deny(acl.MESSAGE, "List")
    audit.decision("List", acl.MESSAGE, True)
    demo = bool(frappe.get_single(acl.SIMULATION).demo_enabled)
    facilities = frappe.get_list(
        acl.FACILITY,
        filters={"name": ["in", list(access)]},
        fields=["name", "facility_label", "license_no", "authority"],
        order_by="facility_label,name",
        limit=0,
    )
    examples, outcomes = cases(), scenarios()
    return {
        "enabled": True,
        "demo": demo,
        "presentation": frappe.conf.get("riayati_interactive_demo") == 1
        or (frappe.local.site == "riayati-demo.localhost" and frappe.conf.get("riayati_demo_reset") == 1),
        "facilities": [
            {"value": f.name, "label": f.facility_label or f.name}
            for f in facilities
            if synthetic_facility(f)
        ],
        "states": [{"value": k, "label": _(k)} for k in STATES],
        "cases": [{"value": k, "label": examples[k]} for k in synthetic.CASES if demo or k == "standard"],
        "scenarios": [{"value": k, "label": outcomes[k]} for k in ack.SCENARIOS],
    }


@frappe.whitelist(methods=["POST"])
def overview(
    facility: str,
    from_date: str,
    to_date: str,
    event: str = "",
    status: str = "",
    start: int = 0,
    demo_only: int = 0,
):
    source, settings = scope(facility, action="List")
    reset = can_reset(source, settings)
    series = latest_run(facility) if reset else 0
    first, last = bounds(from_date, to_date)
    require(first and last and last.year < 9999 and start >= 0, _("Choose valid dates."))
    filters = [
        ["facility", "=", facility],
        ["creation", ">=", datetime.combine(first, time.min)],
        ["creation", "<", datetime.combine(last + timedelta(days=1), time.min)],
    ]
    if frappe.conf.get("riayati_interactive_demo") == 1:
        from ..interactive.api import current

        run = current()[3]
        filters.append(["series_no", "=", run.series_no])
        filters.append(["case_key", "like", "interactive_%"])
    elif reset:
        filters.append(["series_no", "in", [series] if demo_only or not series else [series, 19999 - series]])
    if event:
        require(event in PROFILES, _("Unsupported message profile."))
        filters.append(["event_code", "=", event])
    if status:
        require(status in STATES, _("Choose a valid message status."))
        filters.append(["status", "=", status])
    groups = frappe.get_list(
        acl.MESSAGE,
        filters=filters,
        fields=["status", {"COUNT": "*", "as": "total"}, {"SUM": "retry_count", "as": "retries"}],
        group_by="status",
        order_by="status",
        limit=0,
    )
    rows = frappe.get_list(
        acl.MESSAGE,
        filters=filters,
        fields=[
            "name",
            "control_id",
            "event_code",
            "status",
            "creation",
            "retry_count",
            "case_key",
            "series_no",
        ],
        order_by="creation desc, name desc",
        offset=start,
        limit=PAGE_SIZE,
    )
    examples = cases()
    for row in rows:
        row["example"] = examples.get(row.case_key, "")
    return {
        "clinical": bool(settings.demo_enabled and context.configured(facility)),
        "reset_allowed": reset,
        "active_run": series,
        "counts": {r.status: int(r.total) for r in groups},
        "total": sum(int(r.total) for r in groups),
        "retries": sum(int(r.retries or 0) for r in groups),
        "rows": rows,
        "page_size": PAGE_SIZE,
    }


@frappe.whitelist(methods=["POST"])
def timeline(facility: str, message: str):
    source, settings = scope(facility)
    doc = message_for(source, message)
    steps = frappe.get_list(
        acl.ATTEMPT,
        filters={"facility": facility, "message": message},
        fields=[
            "step_no",
            "creation",
            "owner",
            "transition",
            "status",
            "attempt_no",
            "outcome",
            "ack_code",
            "findings",
            "next_retry",
        ],
        order_by="step_no asc",
        limit=0,
    )
    guidance, outcomes = reasons(), scenarios()
    for step in steps:
        step["outcome"] = outcomes.get(step.outcome, "")
        step["findings"] = [
            {"ref": x["ref"], "hint": guidance[x["reason"]]} for x in json.loads(step.findings or "[]")
        ]
    return {
        "steps": steps,
        "step": doc.step_no,
        "control_id": doc.control_id,
        "actions": () if doc.case_key.startswith("interactive_") else ACTIONS.get(doc.status, ()),
        "event": doc.event_code,
        "scenario": outcomes.get(doc.sim_scenario),
        "limit": settings.retry_limit,
        "preview": bool(doc.artifact_digest and doc.status not in ("Cancelled", "Validation Failed")),
    }
