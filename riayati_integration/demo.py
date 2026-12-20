"""Read the actual six demonstration cases and the operator's own authorized history."""

import frappe
from frappe import _
from . import access as acl
from .base import require
from .clinical import api as clinical, model
from .hl7 import service, monitor
from .viewer import api as viewer


def scope():
    facility = frappe.conf.get("riayati_demo_facility")
    if not facility or frappe.local.site != "riayati-demo.localhost":
        acl.deny(acl.MESSAGE)
    source, settings = service.scope(facility, lock=True)
    if not service.can_reset(source, settings):
        acl.deny(acl.MESSAGE)
    viewer.session_key()
    frappe.local.response_headers["Cache-Control"] = "no-store"
    return source, settings


@frappe.whitelist(methods=["POST"])
def language(locale: str):
    scope()
    require(locale in ("en", "ar"))
    frappe.db.set_value("User", frappe.session.user, "language", locale)
    frappe.clear_cache(user=frappe.session.user)
    return locale


@frappe.whitelist(methods=["POST"])
def overview():
    source, settings = scope()
    facility = source.name
    current = service.latest_run(facility, lock=True)
    if not current:
        service.start_guided(source, settings)
        current = service.latest_run(facility, lock=True)
    require(10000 <= current <= 19998, _("Start a supported demonstration series."))
    series = 19999 - current
    review = clinical.review(facility, series)
    names = monitor.cases()
    messages = frappe.get_list(
        acl.MESSAGE,
        filters={"facility": facility, "series_no": current},
        fields=[
            "name",
            "case_key",
            "event_code",
            "status",
            "step_no",
            "retry_count",
            "ack_code",
            "sim_scenario",
        ],
        order_by="creation asc",
        limit=0,
    )
    for item in messages:
        item.label = names[item.case_key]
        item.caption = _(item.status)
    practice = frappe.get_list(
        acl.MESSAGE,
        filters={"facility": facility, "series_no": series, "case_key": "guided"},
        fields=["name", "status", "step_no", "ack_code"],
        limit=1,
    )
    target = practice[0] if practice else None
    if target:
        target.caption = _(target.status)
    ids = [m.name for m in messages] + [v["message"] for v in review["versions"]]
    if target:
        ids.append(target.name)
    history = frappe.get_list(
        acl.ATTEMPT,
        filters={"facility": facility, "message": ["in", ids]},
        fields=["creation", "transition", "status", "ack_code", "step_no"],
        order_by="creation desc",
        limit=50,
    )
    for row in history:
        row.caption = _(row.status)
    return dict(
        facility=facility,
        run=current,
        interactive=frappe.conf.get("riayati_interactive_link") == 1,
        series=series,
        review=review,
        practice=target,
        cases=messages,
        history=history,
        viewer=viewer.enabled(settings),
        identity=model.IDENTIFIER,
        provider=model.PROVIDER,
        day=frappe.conf.riayati_training["day"],
        dental=bool(frappe.get_hooks("riayati_dental_adapter")),
    )
