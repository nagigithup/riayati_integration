"""Separate permission decisions from changes that only exist if their transaction commits."""

from contextlib import closing
import re

import frappe
from frappe.utils import now_datetime

_INSERT = """INSERT INTO `tabRiayati Access Log`
(name,creation,modified,modified_by,owner,docstatus,idx,actor,recorded_at,facility,
`action`,decision,resource_type,resource_key,changed_fields)
VALUES (%s,%s,%s,%s,%s,0,0,%s,%s,%s,%s,%s,%s,%s,%s)"""


def _key(value):
    # Only app-generated opaque document keys, never patient, MRN or encounter names.
    return value if isinstance(value, str) and re.fullmatch(r"[a-z0-9]{10}", value) else None


def _row(action, decision, kind, facility=None, key=None, changes=None):
    when = now_datetime()
    actor = frappe.session.user
    return (
        frappe.generate_hash(length=20),
        when,
        when,
        actor,
        actor,
        actor,
        when,
        _key(facility),
        action,
        decision,
        kind,
        _key(key),
        changes,
    )


def _flush(rows):
    # MariaDB. GET and rejected requests roll back their normal transaction. Never
    # commit the caller's pending work just to preserve an access decision.
    with closing(frappe.db.get_connection()) as connection:
        with closing(connection.cursor()) as cursor:
            cursor.executemany(_INSERT, list(rows))
        connection.commit()


def decision(action, kind, allowed, facility=None, key=None):
    if frappe.flags.in_install or frappe.flags.in_migrate:
        return
    event = _row(
        action,
        "Allowed" if allowed else "Denied",
        kind,
        facility if allowed else None,
        key if allowed else None,
    )
    if not getattr(frappe.local, "request", None):
        _flush([event])
        return
    # Deduplicate framework checks of the same record within one request.
    pending = getattr(frappe.local, "riayati_decisions", None)
    if pending is None:
        frappe.local.riayati_decisions = pending = {}
    pending[event[7:]] = event


def after_request(response=None, **kwargs):
    resource = getattr(frappe.local, "riayati_resource", None)
    if resource and response is not None:
        decision("Request", resource, response.status_code < 400)
    rows = getattr(frappe.local, "riayati_decisions", None)
    if rows:
        _flush(rows.values())
        rows.clear()


def changed(doc):
    old = doc.get_doc_before_save()
    fields = sorted(
        f.fieldname
        for f in doc.meta.fields
        if f.fieldtype not in frappe.model.no_value_fields
        and (not old or old.get(f.fieldname) != doc.get(f.fieldname))
    )
    facility = doc.name if doc.doctype == "Riayati Facility Mapping" else doc.get("facility")
    frappe.db.sql(
        _INSERT,
        _row("Update" if old else "Create", "Allowed", doc.doctype, facility, doc.name, ",".join(fields)),
    )


def capture_request():
    """Cover REST resources and administrator reads that skip permission hooks."""
    from .access import PROTECTED

    request = getattr(frappe.local, "request", None)
    if not request:
        return
    kind = frappe.form_dict.get("doctype")
    for prefix in ("/api/resource/", "/api/v2/document/"):
        if request.path.startswith(prefix):
            kind = request.path[len(prefix) :].split("/", 1)[0]
    if isinstance(kind, str) and kind in PROTECTED:
        frappe.local.riayati_resource = kind
