"""Facility authorization for app documents, link searches and service entry points."""

import frappe
from frappe import _
from frappe.utils import today

from . import audit

FACILITY = "Riayati Facility Mapping"
GRANT = "Riayati Facility Access"
ASSIGNMENT = "Riayati Encounter Assignment"
SETTINGS = "Riayati Settings"
LOG = "Riayati Access Log"
EVENT = "Riayati Identity Event"
CONSENT = "Riayati Patient Consent"
IDENTITY = "Riayati Patient Identity"
PROVIDER = "Riayati Practitioner Mapping"
VISIT = "Riayati Visit Mapping"
ISSUE = "Riayati Readiness Issue"
SYSTEM = "Riayati Code System"
CODE = "Riayati Code Mapping"
ADMIN = "Riayati Administrator"
MANAGER = "Riayati Manager"
REVIEWER = "Riayati Reviewer"
SIMULATION = "Riayati Simulation Settings"
PROFILE = "Riayati Message Profile"
MESSAGE = "Riayati Message"
ATTEMPT = "Riayati Message Attempt"
RUN = "Riayati Demo Run"
LEDGER = {MESSAGE, ATTEMPT, RUN}
ADMIN_ONLY = {GRANT, SETTINGS, LOG, SIMULATION}
SCOPED = {
    RUN,
    PROFILE,
    MESSAGE,
    ATTEMPT,
    IDENTITY,
    PROVIDER,
    VISIT,
    ISSUE,
    CONSENT,
    EVENT,
    CODE,
    SYSTEM,
    ASSIGNMENT,
}
PROTECTED = ADMIN_ONLY | SCOPED | {FACILITY}


def administrator(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or ADMIN in frappe.get_roles(user)


def grants(user=None, manage=False):
    user = user or frappe.session.user
    if user == "Administrator":
        return set(frappe.get_all(FACILITY, pluck="name"))
    roles = frappe.get_roles(user)
    if MANAGER not in roles and (manage or REVIEWER not in roles):
        return set()
    levels = ["Manager"] if manage else ["Manager", "Reviewer"]
    return {
        r[0]
        for r in frappe.db.sql(
            """
        SELECT g.facility FROM `tabRiayati Facility Access` g
        JOIN `tabUser` u ON u.name=g.user AND u.enabled=1
        WHERE g.user=%s AND g.enabled=1 AND g.access_level IN %s
        AND (g.valid_from IS NULL OR g.valid_from<=%s)
        AND (g.valid_until IS NULL OR g.valid_until>=%s)
        """,
            (user, tuple(levels), today(), today()),
        )
    }


def deny(kind, action="Read"):
    audit.decision(action, kind, False)
    frappe.throw(_("You do not have access to this Riayati operation."), frappe.PermissionError)


def authorize(facility, manage=True, kind=FACILITY, action="Read"):
    if not isinstance(facility, str) or facility not in grants(manage=manage):
        deny(kind, action)
    audit.decision(action, kind, True, facility)
    return facility


def _allowed(doc, ptype, user):
    kind = doc.doctype
    if user == "Administrator":
        return True
    if ptype in ("share", "delete", "export", "print", "email", "import", "submit", "cancel", "amend"):
        return False
    if kind == RUN:
        return False
    if kind in ADMIN_ONLY:
        return administrator(user) and (kind != LOG or ptype in (None, "read", "select"))
    if kind == FACILITY:
        if administrator(user):
            return True
        if ptype == "create":
            return False
        return doc.name in grants(user, manage=ptype not in ("select", "report"))
    if kind == ASSIGNMENT and administrator(user):
        return True
    if kind in (ASSIGNMENT, EVENT) and ptype not in (None, "select", "read"):
        return False
    if kind in LEDGER and ptype not in (None, "select", "read"):
        return False
    if kind == CONSENT and ptype == "write":
        return False
    allowed = grants(user, manage=True)
    if not doc.get("facility") and doc.is_new() and ptype == "create":
        return bool(allowed)
    if doc.get("facility") not in allowed:
        return False
    # A client can submit a document with an altered facility in the request.
    if not doc.is_new() and ptype in ("write", "create"):
        return frappe.db.get_value(kind, doc.name, "facility") == doc.facility
    return True


def has_permission(doc, ptype=None, user=None, **kwargs):
    user = user or frappe.session.user
    ok = _allowed(doc, ptype, user)
    action = {"read": "Read", "write": "Write", "select": "Select", "create": "Create"}.get(
        ptype, "Permission"
    )
    audit.decision(
        action, doc.doctype, ok, doc.name if doc.doctype == FACILITY else doc.get("facility"), doc.name
    )
    return ok


def query(user=None, doctype=None):
    if doctype == RUN:
        return "1=0"
    user = user or frappe.session.user
    if doctype not in PROTECTED:
        return "1=0"
    if user == "Administrator" or (doctype in ADMIN_ONLY | {FACILITY, ASSIGNMENT} and administrator(user)):
        audit.decision("List", doctype, True)
        return ""
    if doctype in ADMIN_ONLY:
        audit.decision("List", doctype, False)
        return "1=0"
    # A user with the Manager role may list full facility records only for
    # management grants. Dashboard selectors expose review grants separately.
    managed = doctype != FACILITY or MANAGER in frappe.get_roles(user)
    names = grants(user, manage=managed)
    audit.decision("List", doctype, bool(names))
    if not names:
        return "1=0"
    column = "name" if doctype == FACILITY else "facility"
    return f"`tab{doctype}`.`{column}` IN ({','.join(frappe.db.escape(name) for name in names)})"


def prevent_share(doc, method=None):
    if doc.share_doctype in PROTECTED:
        deny(doc.share_doctype, "Share")


def linked(kind, name, facility=None, lock=False):
    if not isinstance(name, str) or not name:
        deny(kind)
    if kind in SCOPED:
        if not facility or not frappe.db.exists(kind, {"name": name, "facility": facility}):
            deny(kind)
    doc = frappe.get_doc(kind, name, for_update=lock)
    if not doc.has_permission("read"):
        deny(kind)
    if kind in SCOPED and doc.facility != facility:
        deny(kind)
    return doc


def encounter_condition(facility, company):
    """A company alone can only route encounters when it has just one mapping.

    Existing v0.1 visit mappings remain authoritative. A second facility never
    inherits a company's unassigned encounters.
    """
    clause = """
        e.company=%(company)s AND (
        EXISTS (SELECT 1 FROM `tabRiayati Encounter Assignment` a
                WHERE a.encounter=e.name AND a.facility=%(facility)s)
        OR (NOT EXISTS (SELECT 1 FROM `tabRiayati Encounter Assignment` a WHERE a.encounter=e.name)
            AND (EXISTS (SELECT 1 FROM `tabRiayati Visit Mapping` v
                         WHERE v.encounter=e.name AND v.facility=%(facility)s)
              OR (NOT EXISTS (SELECT 1 FROM `tabRiayati Facility Mapping` f
                              WHERE f.company=e.company AND f.name!=%(facility)s)
                  AND NOT EXISTS (SELECT 1 FROM `tabRiayati Visit Mapping` v WHERE v.encounter=e.name)))))
    """
    return clause, dict(facility=facility, company=company)


def source_scope(facility, kind, name):
    if not isinstance(name, str) or not name:
        deny(kind)
    column = {"Patient": "patient", "Healthcare Practitioner": "practitioner", "Patient Encounter": "name"}[
        kind
    ]
    clause, args = encounter_condition(facility.name, facility.company)
    args["source"] = name
    if kind != "Patient Encounter":
        table = IDENTITY if kind == "Patient" else PROVIDER
        if frappe.db.exists(table, {"facility": facility.name, column: name}):
            return
        if frappe.session.user == "Administrator" or frappe.db.count(FACILITY) == 1:
            return
    if not frappe.db.sql(
        f"""SELECT 1 FROM `tabPatient Encounter` e
           WHERE e.`{column}`=%(source)s AND e.docstatus<2 AND {clause} LIMIT 1""",
        args,
    ):
        deny(kind)


def protect_files(doc, method=None):
    # Evidence is a reference to a separately governed local archive. A public
    # upload, or a File still owned by a revoked user, would bypass this policy.
    if doc.attached_to_doctype in PROTECTED:
        deny(doc.attached_to_doctype, "Attach")
