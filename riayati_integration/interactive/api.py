"""POST-only guided actions. All record selection is server-side and per presenter."""

import json
import frappe
from frappe import _
from frappe.utils import get_time
from .. import access as acl, audit
from ..base import require
from ..hl7 import service, monitor
from ..hl7.records import persist, synthetic_facility
from ..viewer import api as viewer
from . import messages, source, team
from .provision import SITE
from .source import check

FLOW = (
    "register",
    "identity",
    "consent",
    "appointment",
    "visit",
    "vitals",
    "diagnosis",
    "drug",
    "procedure",
    "lab",
    "dental",
    "interactive_first",
    "correct",
    "interactive_corrected",
    "update",
    "interactive_update",
    "interactive_result",
)


def site_pin():
    pin = frappe._dict(frappe.conf.get("riayati_journey") or {})
    check(
        frappe.local.site == SITE
        and frappe.conf.get("riayati_interactive_demo") == 1
        and frappe.conf.get("riayati_clinical_demo") == 1
        and frappe.conf.get("mute_emails") == 1
        and frappe.conf.get("pause_scheduler") == 1
        and isinstance(pin.operator, str)
        and pin.operator.endswith("@example.test")
        and not frappe.conf.get("riayati_training")
    )
    viewer.session_key()
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return pin


def gate():
    pin = site_pin()
    if pin.operator == frappe.session.user:
        check({acl.MANAGER, "Physician", "Laboratory User"}.issubset(frappe.get_roles()))
    else:
        check(team.role(pin) == "manager")
        pin.update(
            operator=frappe.session.user,
            coordinator=True,
            practitioner=pin.team["gp"]["practitioner"],
            provider=pin.team["gp"]["provider"],
        )
    f, settings = service.scope(pin.facility, lock=True)
    check(
        settings.demo_enabled
        and synthetic_facility(f)
        and f.license_no == "SIM-JOURNEY"
        and f.per_visit
        and f.consent_mode == "Require grant"
        and f.consent_scope == "Local"
        and f.consent_purpose == "Caregiver viewing"
        and not f.require_evidence
        and frappe.db.count(acl.FACILITY) == 1
    )
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return f, settings, pin


def session_ref():
    return service.digest("journey:" + viewer.session_key())


def latest(f):
    return (
        frappe.db.get_value(
            acl.RUN,
            dict(facility=f.name, owner=frappe.session.user, session_ref=session_ref()),
            "series_no",
            order_by="series_no desc",
            for_update=True,
        )
        or 0
    )


def current(series=None):
    f, settings, pin = gate()
    number = latest(f)
    if series is not None:
        check(series == number)
    if number:
        run = frappe.get_doc(acl.RUN, dict(series_no=number), for_update=True)
        check(run.owner == pin.operator and run.facility == f.name and run.session_ref == session_ref())
        r = frappe._dict(json.loads(run.bindings))
    else:
        run = frappe._dict(series_no=0, stage=0)
        r = frappe._dict()
    return f, settings, pin, run, r, source.load(f, pin, run, r)


def document(f, pin, r, s):
    rows = []

    def add(section, label, value):
        rows.append(dict(section=section, label=label, value=value))

    if r.patient:
        add("encounter", _("Patient"), s.patient.patient_name)
        add("encounter", _("Local medical record number"), s.patient.uid)
        add("encounter", _("Print language"), _("Arabic") if s.patient.language == "ar" else _("English"))
    if r.identity:
        add("encounter", _("Synthetic Emirates ID"), s.identity.identifier)
    if r.consent:
        add("encounter", _("Patient consent"), _("Granted"))
    if r.appointment:
        a = s.appointment
        add("encounter", _("Appointment"), f"{a.appointment_date} · {get_time(a.appointment_time):%H:%M}")
    if r.gp_visit:
        add("encounter", _("GP encounter"), s.gp_visit.visit_id)
        add("encounter", _("Practitioner"), s.mapping.license_no)
        add("encounter", _("GP submission"), _("Submitted") if s.gp.docstatus else _("Draft"))
    if r.vitals:
        add("vitals", _("Heart rate"), f"{s.vitals.pulse} bpm")
    if r.diagnosis:
        add("diagnoses", _("Diagnosis"), s.gp.diagnosis[0].diagnosis)
    if r.drug:
        add("medications", _("Prescription"), s.gp.drug_prescription[0].drug_code)
    if r.procedure:
        add(
            "procedures",
            _("Clinical procedure"),
            s.procedure.procedure_template + " · " + _(s.procedure.status),
        )
    if r.lab:
        item = s.lab.normal_test_items[0]
        add("laboratory", s.lab.template, item.result_value + " · " + _(item.lab_test_uom))
    if r.dental and not pin.coordinator:
        add("dental", _("Dental submission"), _("Submitted") if s.dental.docstatus else _("Draft"))
        row = source.chart(f, pin, r)
        add("dental", _("Dental encounter"), s.dental_visit.visit_id)
        add(
            "dental",
            _("Dental treatment"),
            " · ".join(["FDI " + row["tooth"], _(row["surface"]), _(row["status"]), row["procedure"]]),
        )
    return dict(
        mrn=s.patient.uid if r.patient else "",
        visit=s.gp_visit.visit_id if s.gp_visit else "",
        rows=rows,
        patient=s.patient.patient_name if r.patient else "",
        versions=[],
        selected=0,
        interactive=True,
    )


def authorized_message(f, run, key, r):
    check(key in messages.CASES and r.get(key))
    doc = service.message_for(f, r[key], lock=True)
    check(doc.case_key == key and doc.series_no == run.series_no)
    return doc


def state():
    f, settings, pin, run, r, s = current()
    flow = team.FLOW if pin.coordinator else FLOW
    action = flow[run.stage] if run.stage < len(flow) else "done"
    items = []
    for key in messages.CASES:
        if not r.get(key):
            continue
        doc = authorized_message(f, run, key, r)
        trail = monitor.timeline(f.name, doc.name)
        items.append(
            dict(
                key=key,
                label=monitor.cases()[key],
                event=doc.event_code,
                control=doc.control_id,
                status=doc.status,
                caption=_(doc.status),
                step=doc.step_no,
                code=doc.ack_code,
                preview=trail["preview"],
                steps=[
                    dict(
                        time=x.creation,
                        status=_(x.status),
                        code=x.ack_code,
                        outcome=x.outcome,
                        findings=x.findings,
                    )
                    for x in trail["steps"]
                ],
            )
        )
    audit.decision("Read", acl.RUN, True, f.name, run.name)
    return dict(
        series=run.series_no,
        stage=run.stage,
        action=action,
        total=len(flow),
        coordinator=bool(pin.coordinator),
        handoff=team.code(run, r) if pin.coordinator and run.stage in team.TASKS else None,
        items=items,
        can_submit=bool(not pin.coordinator and run.stage >= 11 and not r.finalized),
        finalized=bool(r.finalized),
        facility=_(f.facility_label),
        dental=source.chart_enabled(f, pin),
        viewer=bool(r.gp_visit and viewer.enabled(settings)),
        document=document(f, pin, r, s)
        if not pin.coordinator or run.stage not in (3, 4, 5, 6)
        else {"rows": []},
        links={
            key: r[key]
            for key in (
                "patient",
                "identity",
                "consent",
                "appointment",
                "gp",
                "vitals",
                "procedure",
                "lab",
                "dental",
            )
            if r.get(key) and (not pin.coordinator or (run.stage not in (3, 4, 5, 6) and key != "dental"))
        },
    )


@frappe.whitelist(methods=["POST"])
def overview():
    pin = site_pin()
    if pin.operator != frappe.session.user and team.role(pin) != "manager":
        return team.staff_panel(pin)
    return state()


@frappe.whitelist(methods=["POST"])
def handoff(ticket: str, value: str = ""):
    return team.perform(site_pin(), ticket, value)


@frappe.whitelist(methods=["POST"])
def language(locale: str):
    overview()
    require(locale in ("ar", "en"))
    frappe.db.set_value("User", frappe.session.user, "language", locale)
    frappe.clear_cache(user=frappe.session.user)


@frappe.whitelist(methods=["POST"])
def preview(series: int, key: str):
    f, _, _, run, r, _ = current(series)
    doc = authorized_message(f, run, key, r)
    return service.preview(f.name, doc.name)


def save(run, r):
    run.bindings = json.dumps(r, separators=(",", ":"))
    persist(run)


@frappe.whitelist(methods=["POST"])
def advance(series: int, stage: int, action: str, value: str = "", step: int = 0):
    if action == "register":
        f, settings, pin = gate()
        check(series == latest(f) and 0 <= series < 9999)
        source.provider(f, pin)
        run = frappe.new_doc(acl.RUN)
        # Allocation is global under the facility lock, visibility is per login.
        last = frappe.db.get_value(acl.RUN, {}, "series_no", order_by="series_no desc", for_update=True) or 0
        require(last < 9999)
        run.update(dict(series_no=last + 1, facility=f.name, stage=0, session_ref=session_ref()))
        r = frappe._dict()
        source.act(f, pin, run, r, None, action, value)
    else:
        f, settings, pin, run, r, s = current(series)
        flow = team.FLOW if pin.coordinator else FLOW
        require(
            series and run.stage == stage and 0 < stage < len(flow) and flow[stage] == action,
            _("Refresh the training journey before continuing."),
        )
        if pin.coordinator and stage in team.TASKS:
            acl.deny(acl.RUN)
        if pin.coordinator and action == "confirm_visits":
            team.confirm(f, pin, r, s)
        elif action in messages.CASES:
            event, scenario = messages.CASES[action]
            if not r.get(action):
                require(value == "draft" and not step)
                doc, created = service.create(f, settings, event, action, scenario, series, journey=True)
                require(created)
                r[action] = doc.name
                save(run, r)
                return state()
            doc = authorized_message(f, run, action, r)
            require(doc.step_no == step and value in ("validate", "queue", "simulate", "retry"))
            service.transition(doc, f, settings, value)
            if doc.status not in ("Simulated Rejected", "Simulated Accepted"):
                return state()
            require(doc.ack_code == ("AR" if scenario == "reject" else "AA"))
        else:
            source.act(f, pin, run, r, s, action, value)
    run.stage += 1
    if pin.coordinator:
        team.rotate(run, r)
    save(run, r)
    return state()


@frappe.whitelist(methods=["POST"])
def finalize(series: int):
    f, _, pin, run, r, s = current(series)
    require(not pin.coordinator and run.stage >= 11 and not r.finalized)
    if r.dental:
        source.chart(f, pin, r)
    source.submit_gp(s)
    if r.dental:
        source.submit_encounter(s.dental)
    r.finalized = True
    save(run, r)
    return state()
