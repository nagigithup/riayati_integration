"""Optional on-site handoffs. Staff can complete one native task, never select a patient."""

import json
import secrets
from datetime import timedelta

import frappe
from frappe.utils import now_datetime, today

from .. import access as acl, audit
from ..hl7 import service
from ..hl7.records import persist
from ..rules import active
from . import source
from .source import check

TASKS = {3: "reception", 4: "gp", 5: "dentist"}
FLOW = (
    "register",
    "identity",
    "consent",
    "reception",
    "gp",
    "dentist",
    "confirm_visits",
    "interactive_first",
    "correct",
    "interactive_corrected",
    "update",
    "interactive_update",
    "interactive_result",
)


def role(pin):
    user = frappe.session.user
    roles = set(frappe.get_roles())
    for key, entry in (pin.team or {}).items():
        if user == entry["user"] and user.endswith("@example.test"):
            check(
                set(entry["roles"]) <= roles
                and "System Manager" not in roles
                and acl.ADMIN not in roles
                and (acl.MANAGER in roles) == (key == "manager")
            )
            return key
    acl.deny(acl.RUN)


def staff_panel(pin):
    actor = role(pin)
    check(actor in TASKS.values() and service.configuration(lock=True).demo_enabled)
    acl.authorize(pin.facility, manage=False, kind=acl.RUN)
    return dict(
        staff=actor,
        dental=source.chart_enabled(
            frappe._dict(
                enable_dental_adapter=frappe.db.get_value(acl.FACILITY, pin.facility, "enable_dental_adapter")
            ),
            pin,
        ),
    )


def rotate(run, r):
    r.ticket = secrets.token_urlsafe(16) if run.stage in TASKS else None


def code(run, r):
    return f"{run.series_no}.{r.ticket}"


def _assignment(pin, actor):
    staff = frappe._dict(pin.team[actor])
    hp = acl.linked("Healthcare Practitioner", staff.practitioner, lock=True)
    m = frappe.db.get_value(
        acl.PROVIDER,
        dict(
            name=staff.provider,
            facility=pin.facility,
            practitioner=hp.name,
            authorized=1,
            authority="DHA",
            license_no="SIM-GP-03" if actor == "gp" else "SIM-DENT-01",
            specialty="General" if actor == "gp" else "Dental",
        ),
        ["valid_from", "valid_until"],
        as_dict=True,
        for_update=True,
    )
    check(
        m
        and active(m.valid_from, m.valid_until, today())
        and hp.status == "Active"
        and hp.user_id == staff.user
        and hp.last_name == "Clinician"
        and pin.facility in acl.grants(staff.user)
    )
    return hp


def _context(pin, ticket, actor):
    # Only authorize a single-use handoff from a live manager session.
    number, _, token = ticket.partition(".")
    check(number.isascii() and number.isdigit() and len(number) <= 4 and len(token) == 22 and token.isascii())
    manager = pin.team["manager"]["user"]
    f = frappe.db.get_value(
        acl.FACILITY,
        dict(
            name=pin.facility,
            license_no="SIM-JOURNEY",
            per_visit=1,
            consent_mode="Require grant",
            consent_scope="Local",
            consent_purpose="Caregiver viewing",
            require_evidence=0,
        ),
        ["name", "company", "consent_scope", "consent_purpose", "enable_dental_adapter"],
        as_dict=True,
        for_update=True,
    )
    check(f and frappe.db.count(acl.FACILITY) == 1 and pin.facility in acl.grants(manager, manage=True))
    key = frappe.db.get_value(
        acl.RUN, dict(series_no=int(number), facility=f.name, owner=manager), "name", for_update=True
    )
    check(key)
    run = frappe.get_doc(acl.RUN, key, for_update=True)
    r = frappe._dict(json.loads(run.bindings))
    check(
        TASKS.get(run.stage) == actor
        and r.ticket
        and secrets.compare_digest(token, r.ticket)
        and now_datetime() - run.modified < timedelta(minutes=30)
        and frappe.db.get_value(
            acl.RUN,
            dict(session_ref=run.session_ref, owner=manager, facility=f.name),
            "name",
            order_by="series_no desc",
            for_update=True,
        )
        == key
    )
    from frappe.sessions import get_expired_threshold

    check(
        any(
            service.digest("journey:" + sid) == run.session_ref
            for (sid,) in frappe.db.sql(
                "select sid from tabSessions where user=%s and status='Active' and lastupdate>%s",
                (manager, get_expired_threshold()),
            )
        )
    )
    # Verify the effective consent internally. No clinical data is returned to staff.
    decision = frappe.db.get_value(
        acl.CONSENT,
        dict(
            facility=f.name,
            patient=r.patient,
            purpose=f.consent_purpose,
            scope=f.consent_scope,
            encounter=["is", "not set"],
            effective_from=["<=", today()],
        ),
        ["name", "status", "expires_on", "identity"],
        order_by="recorded_at desc, name desc",
        for_update=True,
        as_dict=True,
    )
    check(
        decision
        and decision.name == r.consent
        and decision.identity == r.identity
        and decision.status == "Granted"
        and (not decision.expires_on or str(decision.expires_on) >= today())
    )
    patient = source.read("Patient", r.patient, manager)
    check(
        patient.last_name == f"SIM{run.series_no:05}"
        and patient.first_name == source.NAMES[r.language][0]
        and patient.status == "Active"
        and not patient.mobile
        and patient.email == f"training{run.series_no}@example.invalid"
    )
    return f, run, r, patient


def perform(pin, ticket, value):
    panel = staff_panel(pin)
    actor = panel["staff"]
    f, run, r, patient = _context(pin, ticket, actor)
    hp = _assignment(pin, "dentist" if actor == "dentist" else "gp")
    pin.update(staff=True, practitioner=hp.name)
    s = frappe._dict(patient=patient)
    if actor == "reception":
        source.book(f, pin, r)
    elif actor == "gp":
        a = source.read("Patient Appointment", r.appointment, pin.team["reception"]["user"])
        check(
            a.patient == r.patient
            and a.practitioner == hp.name
            and a.company == f.company
            and a.appointment_type == "SIM-GP"
            and a.status != "Cancelled"
        )
        source.encounter(f, pin, r, s, "gp")
        s.gp = source.read("Patient Encounter", r.gp)
        for action, choice in (
            ("vitals", value),
            ("diagnosis", "SIM-REVIEW"),
            ("drug", ""),
            ("procedure", ""),
            ("lab", "6"),
        ):
            source.act(f, pin, run, r, s, action, choice)
        for kind, key in (
            ("Clinical Procedure", "procedure"),
            ("Lab Test", "lab"),
            ("Vital Signs", "vitals"),
        ):
            s[key] = source.read(kind, r[key])
        source.submit_gp(s)
        r.finalized = True
    elif source.chart_enabled(f, pin):
        check(value in ("16", "55"))
        source.encounter(f, pin, r, s, "dental")
        # The dentist has no integration management rights. Omit restricted coding keys.
        frappe.get_attr(pin.writer)(
            encounter=r.dental,
            tooth_code=value,
            finding_or_procedure="SIM-SEAL",
            status="Planned",
            surface="Occlusal",
            request_id=secrets.token_hex(16),
        )
        source.submit_encounter(source.read("Patient Encounter", r.dental))
    else:
        check(value == "skip")
    run.stage += 1
    rotate(run, r)
    run.bindings = json.dumps(r, separators=(",", ":"))
    persist(run)
    audit.decision("Write", acl.RUN, True, f.name, run.name)
    return dict(**panel, completed=True)


def confirm(f, pin, r, s):
    check(r.finalized and r.gp and s.gp.docstatus == 1)
    for key in ("gp", "dental"):
        if r.get(key):
            hp = _assignment(pin, "gp" if key == "gp" else "dentist")
            check(s[key].practitioner == hp.name and s[key].docstatus == 1)
            source.link_visit(f, pin, r, s, key)
