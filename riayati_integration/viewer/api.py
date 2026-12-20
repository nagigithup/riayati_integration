"""Server-only local launch. No browser-supplied SAML, patient identifier or destination."""

import json
from datetime import UTC, datetime

import frappe
from frappe.sessions import get_expired_threshold, hash_sid

from .. import access as acl, audit
from ..clinical import api as clinical
from ..clinical import context
from ..hl7 import service
from . import protocol


def enabled(settings):
    return (
        frappe.conf.get("riayati_local_viewer") == 1
        and settings.viewer_enabled
        and settings.certificate_mode == "Ephemeral training"
        and all(
            isinstance(value, int)
            for value in (settings.certificate_minutes, settings.viewer_seconds, settings.simulated_sources)
        )
        and 5 <= settings.certificate_minutes <= 30
        and 30 <= settings.viewer_seconds <= 300
        and 0 <= settings.simulated_sources <= 4
        and settings.demo_enabled
        and settings.simulation_enabled
        and protocol.supported()
    )


def session_key():
    current = hash_sid(frappe.session.sid)
    if (
        not current
        or current == "Guest"
        or not frappe.db.sql(
            """SELECT 1 FROM `tabSessions`
               WHERE sid=%s AND user=%s AND status='Active' AND lastupdate>%s""",
            (current, frappe.session.user, get_expired_threshold()),
        )
    ):
        acl.deny(acl.VISIT, "Viewer")
    return current


def authorized(facility, journey=0):
    frappe.local.response_headers["Cache-Control"] = "no-store"
    current = session_key()
    source, settings = service.scope(facility, lock=True, action="Viewer")
    if not enabled(settings):
        acl.deny(acl.VISIT, "Viewer")
    if journey:
        from ..interactive.api import current as training_context

        f, _, config, run, refs, docs = training_context(journey)
        if not refs.gp_visit or f.name != facility:
            acl.deny(acl.VISIT, "Viewer")
        pin = dict(patient=refs.patient, encounter=refs.gp, practitioner=config.practitioner)
        provider, mrn = docs.mapping.license_no, docs.identity.mrn
    else:
        report = context.resolve(source, settings)[0]
        pin = frappe.conf.riayati_training
        provider, mrn = report.provider, report.mrn
    binding = service.digest(
        json.dumps(
            [
                current,
                journey,
                frappe.session.user,
                facility,
                pin["patient"],
                pin["encounter"],
                pin["practitioner"],
                str(settings.modified),
                str(source.modified),
                source.license_no,
            ]
        )
    )
    return protocol.Principal(provider, source.license_no, mrn, binding), settings


def storage(namespace, value):
    return frappe.cache.make_key("riayati:" + namespace + ":" + service.digest(value))


def consume(assertion):
    return frappe.cache.set(storage("assertion", assertion), b"used", ex=330, nx=True)


def session_data(principal):
    expires = frappe.cache.get(storage("viewer", principal.binding))
    if not expires or int(expires) <= datetime.now(UTC).timestamp():
        acl.deny(acl.VISIT, "Viewer")
    return int(expires)


@frappe.whitelist(methods=["POST"])
def available(journey: int = 0):
    frappe.local.response_headers["Cache-Control"] = "no-store"
    if journey:
        facility = (frappe.conf.get("riayati_journey") or {}).get("facility")
        if not facility:
            return {"available": False}
        authorized(facility, journey)
        return {"available": True, "facility": facility}
    pin = frappe.conf.get("riayati_training") or {}
    facility = pin.get("facility")
    if not facility or not context.configured(facility) or not enabled(frappe.get_single(acl.SIMULATION)):
        return {"available": False}
    authorized(facility)
    return {"available": True, "facility": facility}


@frappe.whitelist(methods=["POST"])
def launch(facility: str, journey: int = 0):
    principal, settings = authorized(facility, journey)
    try:
        exchange = protocol.issue(
            principal, datetime.now(UTC), settings.viewer_seconds, settings.certificate_minutes
        )
        until = protocol.verify(exchange, principal, datetime.now(UTC), consume)
        ok = frappe.cache.set(
            storage("viewer", principal.binding), str(int(until.timestamp())), ex=settings.viewer_seconds
        )
    except Exception:
        # Never include the assertion, certificate or generated attributes in an error.
        ok = False
    if not ok:
        acl.deny(acl.VISIT, "Viewer")
    audit.decision("Launch", acl.VISIT, True, facility)
    return {"expires": int(until.timestamp())}


@frappe.whitelist(methods=["POST"])
def read(facility: str, series: int = 1, version: int = 0, journey: int = 0):
    principal, settings = authorized(facility, journey)
    expires = session_data(principal)
    if journey:
        from ..interactive.api import current, document

        if series != journey or version:
            acl.deny(acl.VISIT, "Viewer")
        f, _, pin, _, refs, docs = current(journey)
        result = document(f, pin, refs, docs)
        day = docs.gp.encounter_date
    else:
        result = clinical.review(facility, series, version)
        day = frappe.conf.riayati_training["day"]
    session_data(principal)
    audit.decision("View", acl.VISIT, True, facility)
    return dict(
        document=result,
        day=day,
        expires=expires,
        remaining=max(0, int(expires - datetime.now(UTC).timestamp())),
        indicator=dict(flag=bool(settings.simulated_sources), num_sources=settings.simulated_sources),
    )


@frappe.whitelist(methods=["POST"])
def close(facility: str, journey: int = 0):
    principal, _settings = authorized(facility, journey)
    frappe.cache.delete(storage("viewer", principal.binding))
    audit.decision("Close", acl.VISIT, True, facility)
