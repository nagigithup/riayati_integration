"""POST operations on a local, manually drained queue. No commits or scheduled jobs."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime, today

from .. import access as acl
from .. import audit
from ..interactive import messages as interactive
from ..base import require
from . import ack, adt, synthetic
from ..clinical import context, model
from .records import PROFILES, isolated, persist, policy, synthetic_facility

STATES = (
    "Draft",
    "Validation Failed",
    "Ready",
    "Queued",
    "Simulated Accepted",
    "Simulated Rejected",
    "Retry Pending",
    "Failed",
    "Cancelled",
)
ACTIONS = {
    "Draft": ("validate", "cancel"),
    "Validation Failed": ("validate", "cancel"),
    "Ready": ("queue", "cancel"),
    "Queued": ("simulate", "cancel"),
    "Retry Pending": ("retry", "cancel"),
}


def configuration(lock=False):
    if not isolated():
        acl.deny(acl.MESSAGE)
    settings = frappe.get_doc(acl.SIMULATION, acl.SIMULATION, for_update=lock)
    if not settings.simulation_enabled:
        acl.deny(acl.MESSAGE)
    policy(settings)
    return settings


def scope(facility, *, lock=False, action="Read"):
    acl.authorize(facility, kind=acl.MESSAGE, action=action)
    settings = configuration(lock)
    # Serialize creation and state changes per facility, including duplicate requests.
    source = acl.linked(acl.FACILITY, facility, lock=lock)
    if lock and frappe.session.user != "Administrator":
        grant = frappe.db.get_value(
            acl.GRANT,
            {"facility": facility, "user": frappe.session.user},
            ["enabled", "access_level", "valid_from", "valid_until"],
            as_dict=True,
            for_update=True,
        )
        if not (
            grant
            and grant.enabled
            and grant.access_level == "Manager"
            and (not grant.valid_from or str(grant.valid_from) <= today())
            and (not grant.valid_until or str(grant.valid_until) >= today())
        ):
            acl.deny(acl.MESSAGE, action)
    return source, settings


def message_for(source, name, *, lock=False):
    if not name or not frappe.db.get_value(
        acl.MESSAGE, {"name": name, "facility": source.name}, "name", for_update=lock
    ):
        acl.deny(acl.MESSAGE)
    doc = frappe.get_doc(acl.MESSAGE, name, for_update=lock)
    if doc.facility != source.name or not doc.has_permission("read"):
        acl.deny(acl.MESSAGE)
    if doc.case_key in interactive.CASES:
        from ..interactive.api import latest, gate

        if latest(gate()[0]) != doc.series_no:
            acl.deny(acl.MESSAGE)
    if frappe.local.site == "riayati-demo.localhost" and frappe.conf.get("riayati_demo_reset") == 1:
        active = latest_run(source.name)
        if (doc.series_no >= 10000 and doc.series_no != active) or (
            (doc.case_key == "guided" or doc.event_code == "R01") and doc.series_no != 19999 - active
        ):
            acl.deny(acl.MESSAGE)
    return doc


def profile_for(source, event, *, lock):
    name = frappe.db.get_value(
        acl.PROFILE, {"facility": source.name, "event_code": event}, "name", for_update=lock
    )
    if not name:
        return None
    profile = acl.linked(acl.PROFILE, name, source.name, lock=lock)
    if not profile.enabled or profile.specification != PROFILES.get(event) or profile.event_code != event:
        return None
    return profile


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def revision(event):
    return model.REVISION if event == "R01" else adt.REVISION


def cases(event):
    if event == "R01":
        return model.CASES
    if event == "A04":
        return (*synthetic.CASES, "guided")
    return synthetic.CASES


def render(doc, source, settings, *, lock=False):
    result = adt.Result()
    profile = profile_for(source, doc.event_code, lock=lock)
    if not profile or profile.name != doc.profile or doc.revision != revision(doc.event_code):
        result.issue("MSH-9", "profile")
    if not synthetic_facility(source):
        result.issue("MSH-4", "facility")
    exercise = doc.case_key in interactive.CASES
    if (not exercise and doc.case_key not in cases(doc.event_code)) or doc.sim_scenario not in ack.SCENARIOS:
        result.issue("MSH-9", "profile")
    if doc.case_key != "standard" and not settings.demo_enabled:
        result.issue("MSH-9", "demo")
    if result.findings:
        return result
    at = datetime.fromisoformat(doc.generated_utc)
    if exercise:
        result = interactive.render(doc, source, at)
    elif doc.event_code == "R01":
        report = context.resolve(source, settings)[model.CASES.index(doc.case_key)]
        result = model.build(report, doc.series_no, doc.control_id, at)
    elif doc.case_key == "guided":
        if not can_reset(source, settings):
            acl.deny(acl.MESSAGE)
        result = adt.build(
            model.admission(context.resolve(source, settings)[0], doc.series_no), doc.control_id, at
        )
    else:
        snapshot = synthetic.snapshot(
            source.license_no, doc.event_code, doc.case_key, doc.series_no, doc.sim_scenario
        )
        result = adt.build(snapshot, doc.control_id, at)
    if doc.artifact_digest and digest(result.wire) != doc.artifact_digest:
        result.issue("MSH-10", "changed")
        result.wire = ""
    return result


def record(doc, operation, state, *, outcome="", code="", findings=None, due=None):
    doc.update(
        {
            "status": state,
            "step_no": (doc.step_no or 0) + 1,
            "outcome": outcome,
            "ack_code": code,
            "findings": json.dumps(findings or [], separators=(",", ":")),
            "next_retry": due,
        }
    )
    persist(doc)
    step = frappe.new_doc(acl.ATTEMPT)
    step.update(
        {
            "facility": doc.facility,
            "message": doc.name,
            "step_no": doc.step_no,
            "transition": operation,
            "status": state,
            "attempt_no": doc.attempt_count,
            "outcome": outcome,
            "ack_code": code,
            "findings": doc.findings,
            "next_retry": due,
        }
    )
    persist(step)


def create(source, settings, event, case, scenario, series, *, reserved=False, journey=False):
    require(event in PROFILES, _("MSH-9 · Enable the matching 4.2 profile for this facility."))
    require(
        (interactive.CASES.get(case) == (event, scenario) if journey else case in cases(event))
        and scenario in ack.SCENARIOS
        and isinstance(series, int)
        and (10000 <= series <= 2147483647 if reserved else 1 <= series <= 9999),
        _("Choose a supported event, case, scenario and series from 1 to 9999."),
    )
    require(synthetic_facility(source), _("Select a synthetic facility with a SIM- license."))
    if case != "standard" and not settings.demo_enabled:
        acl.deny(acl.MESSAGE, "Create")
    if case == "guided":
        if (
            not can_reset(source, settings)
            or scenario != "success"
            or series != 19999 - latest_run(source.name, lock=True)
        ):
            acl.deny(acl.MESSAGE)
        context.resolve(source, settings)
    if event == "R01" and not journey:
        context.resolve(source, settings)
        require(scenario == "success", _("Use the clinical exercise for result revisions."))
        pos = model.CASES.index(case)
        if pos:
            previous = frappe.db.get_value(
                acl.MESSAGE,
                {
                    "facility": source.name,
                    "event_code": event,
                    "series_no": series,
                    "revision": model.REVISION,
                    "case_key": model.CASES[pos - 1],
                },
                ["name", "status"],
                as_dict=True,
                for_update=True,
            )
            require(
                previous and previous.status == "Simulated Accepted", _("Complete the previous result first.")
            )
            prior = message_for(source, previous.name, lock=True)
            require(not render(prior, source, settings, lock=True).findings, _("Review the previous result."))
    key = digest(json.dumps([source.name, event, case, scenario, series, revision(event)]))
    existing = frappe.db.get_value(acl.MESSAGE, {"request_key": key}, "name", for_update=True)
    if existing:
        return message_for(source, existing, lock=True), False
    profile = profile_for(source, event, lock=True)
    require(profile, _("MSH-9 · Enable the matching 4.2 profile for this facility."))
    doc = frappe.new_doc(acl.MESSAGE)
    doc.update(
        {
            "facility": source.name,
            "event_code": event,
            "profile": profile.name,
            "revision": revision(event),
            "case_key": case,
            "series_no": series,
            "sim_scenario": scenario,
            "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "control_id": uuid4().hex[:20].upper(),
            "request_key": key,
            "step_no": 0,
            "attempt_count": 0,
            "retry_count": 0,
        }
    )
    record(doc, "create", "Draft")
    return doc, True


def transition(doc, source, settings, operation):
    require(
        operation in ACTIONS.get(doc.status, ()), _("This operation is unavailable in the current state.")
    )
    if operation == "cancel":
        record(doc, operation, "Cancelled")
        return
    if operation == "retry":
        require(
            doc.next_retry and get_datetime(doc.next_retry) <= now_datetime(), _("Wait for the retry delay.")
        )
    if operation in ("retry", "simulate") and doc.attempt_count > settings.retry_limit:
        record(doc, operation, "Failed", outcome="limit")
        return
    result = render(doc, source, settings, lock=True)
    if result.findings:
        record(doc, operation, "Validation Failed", findings=result.findings)
        return
    if operation == "validate":
        doc.artifact_digest = digest(result.wire)
        record(doc, operation, "Ready")
    elif operation in ("queue", "retry"):
        record(doc, operation, "Queued")
    else:
        doc.attempt_count += 1
        doc.retry_count = doc.attempt_count - 1
        response = ack.simulate(result.wire, doc.sim_scenario, doc.attempt_count, datetime.now(UTC))
        due = None
        if response.temporary and doc.retry_count < settings.retry_limit:
            delay = min(3600, settings.backoff_seconds * (2**doc.retry_count))
            due = now_datetime() + timedelta(seconds=delay)
            state = "Retry Pending"
        elif response.ack == "AA":
            state = "Simulated Accepted"
        elif response.ack in ("AE", "AR"):
            state = "Simulated Rejected"
        else:
            state = "Failed"
        refs = {
            "required": "PID-5",
            "invalid": "PID-3",
            "duplicate": "MSH-10",
            "malformed": "MSA-1",
            "mismatch": "MSA-2",
        }
        findings = []
        if response.reason in refs:
            findings.append({"ref": refs[response.reason], "reason": "ack_" + response.reason})
        record(doc, operation, state, outcome=response.reason, code=response.ack, due=due, findings=findings)


@frappe.whitelist(methods=["POST"])
def draft(facility: str, event: str, case: str, scenario: str, series: int):
    source, settings = scope(facility, lock=True, action="Create")
    doc, created = create(source, settings, event, case, scenario, series)
    return {"name": doc.name, "created": created}


@frappe.whitelist(methods=["POST"])
def change(facility: str, message: str, step: int, operation: str):
    source, settings = scope(facility, lock=True, action="Write")
    doc = message_for(source, message, lock=True)
    if doc.case_key in interactive.CASES:
        acl.deny(acl.MESSAGE, "Write")
    require(doc.step_no == step, _("The message changed. Refresh the timeline."))
    transition(doc, source, settings, operation)
    return doc.status


@frappe.whitelist(methods=["POST"])
def preview(facility: str, message: str):
    source, settings = scope(facility, lock=True, action="Preview")
    doc = message_for(source, message, lock=True)
    require(
        doc.artifact_digest and doc.status not in ("Cancelled", "Validation Failed"),
        _("Validate a complete message before preview."),
    )
    result = render(doc, source, settings, lock=True)
    require(
        not result.findings and result.wire, _("Preview is unavailable. Review the profile and settings.")
    )
    audit.decision("Preview", acl.MESSAGE, True, facility, message)
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return {"simulation": True, "wire": result.wire}


@frappe.whitelist(methods=["POST"])
def demonstration(facility: str, series: int):
    source, settings = scope(facility, lock=True, action="Create")
    if not settings.demo_enabled:
        acl.deny(acl.MESSAGE, "Create")
    return batch(source, settings, series)


def batch(source, settings, series, *, reserved=False):
    created = 0
    for event, case, scenario in synthetic.DEMO:
        doc, fresh = create(source, settings, event, case, scenario, series, reserved=reserved)
        if fresh:
            created += 1
            for operation in ("validate", "queue", "simulate"):
                transition(doc, source, settings, operation)
                if doc.status == "Validation Failed":
                    break
    return created


def can_reset(source, settings):
    """Supplement the normal Manager ACL with a dedicated, local demo allowlist."""
    return bool(
        isolated()
        and frappe.local.site == "riayati-demo.localhost"
        and frappe.conf.get("riayati_demo_reset") == 1
        and frappe.conf.get("riayati_demo_operator") == frappe.session.user
        and frappe.conf.get("riayati_demo_facility") == source.name
        and synthetic_facility(source)
        and settings.simulation_enabled
        and settings.demo_enabled
    )


def latest_run(facility, *, lock=False):
    from ..interactive.api import session_ref

    return (
        frappe.db.get_value(
            acl.RUN,
            dict(
                facility=facility,
                owner=frappe.session.user,
                session_ref=session_ref(),
                series_no=[">=", 10000],
            ),
            "series_no",
            order_by="series_no desc",
            for_update=lock,
        )
        or 0
    )


def allocated(facility, *, lock=False):
    return (
        frappe.db.get_value(
            acl.MESSAGE,
            {"facility": facility, "series_no": [">=", 10000]},
            "series_no",
            order_by="series_no desc",
            for_update=lock,
        )
        or 0
    )


@frappe.whitelist(methods=["POST"])
def reset_demo(facility: str, previous: int):
    """Create a new current series atomically, preserving every earlier attempt."""
    source, settings = scope(facility, lock=True, action="Create")
    if not can_reset(source, settings):
        acl.deny(acl.MESSAGE, "Create")
    current = latest_run(facility, lock=True)
    require(current == previous, _("The demonstration changed. Refresh the monitor."))
    return start_guided(source, settings)


def start_guided(source, settings):
    from ..interactive.api import session_ref

    if not can_reset(source, settings):
        acl.deny(acl.RUN)
    number = max(9999, allocated(source.name, lock=True)) + 1
    require(number <= 19998)
    run = frappe.new_doc(acl.RUN)
    run.update(
        dict(facility=source.name, series_no=number, stage=0, session_ref=session_ref(), bindings="{}")
    )
    persist(run)
    return batch(source, settings, number, reserved=True)
