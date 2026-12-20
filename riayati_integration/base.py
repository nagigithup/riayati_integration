"""Controllers shared by the six original mapping documents."""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, today

from . import access as acl
from . import audit
from .rules import active, normalize


def require(condition, message=None):
    if not condition:
        frappe.throw(message or _("Review the linked records and required identity fields."))


def fixed(doc, *keys):
    old = doc.get_doc_before_save()
    if old and any((old.get(k) or "") != (doc.get(k) or "") for k in keys):
        frappe.throw(_("Mapping identifiers cannot be changed."))


def valid_dates(doc):
    if doc.valid_from and doc.valid_until:
        require(
            getdate(doc.valid_from) <= getdate(doc.valid_until), _("The end date precedes the start date.")
        )


def stamp(doc):
    doc.recorded_by = frappe.session.user
    doc.recorded_at = now_datetime()


def code(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value)


class Scoped(Document):
    def db_set(self, *args, **kwargs):
        # Require a full, validated save for changes to integration documents.
        acl.deny(self.doctype, "Write")

    def validate_share(self, *args):
        acl.deny(self.doctype, "Share")

    def on_trash(self):
        if not frappe.flags.in_uninstall:
            acl.deny(self.doctype, "Delete")

    def onload(self):
        audit.decision(
            "Read",
            self.doctype,
            True,
            self.name if self.doctype == acl.FACILITY else self.get("facility"),
            self.name,
        )

    def before_validate(self):
        # Also run for programmatic saves using ignore_permissions.
        if self.doctype in acl.ADMIN_ONLY or self.doctype == acl.ASSIGNMENT:
            if not acl.administrator():
                acl.deny(self.doctype, "Write")
        elif self.doctype == acl.FACILITY:
            if not acl.administrator():
                if self.is_new():
                    acl.deny(self.doctype, "Create")
                acl.authorize(self.name, kind=self.doctype, action="Write")
        else:
            # Only the private, context-guarded training ledger accepts staff handoffs.
            acl.authorize(
                self.get("facility"), manage=self.doctype != acl.RUN, kind=self.doctype, action="Write"
            )
        fixed(self, "facility")
        if self.doctype in {acl.CONSENT, acl.ASSIGNMENT, acl.EVENT, acl.LOG} and not self.is_new():
            acl.deny(self.doctype, "Write")

    def _validate_links(self):
        # Frappe normally checks existence before validate. Check facility first
        # so a rejected cross-facility link doesn't disclose a title or value.
        facility = self.get("facility")
        if facility:
            if self.doctype not in (acl.ASSIGNMENT, acl.GRANT):
                acl.authorize(facility, manage=self.doctype != acl.RUN, kind=self.doctype, action="Write")
            for df in self.meta.fields:
                name = self.get(df.fieldname)
                if df.fieldtype == "Link" and name and df.options in acl.SCOPED:
                    if not isinstance(name, str) or not frappe.db.exists(
                        df.options, {"name": name, "facility": facility}
                    ):
                        acl.deny(self.doctype, "Link")
            if self.doctype not in (acl.ASSIGNMENT, acl.GRANT):
                for field, kind in (
                    ("patient", "Patient"),
                    ("practitioner", "Healthcare Practitioner"),
                    ("encounter", "Patient Encounter"),
                ):
                    if self.get(field):
                        acl.source_scope(acl.linked(acl.FACILITY, facility), kind, self.get(field))
        elif self.doctype in acl.SCOPED:
            require(False, _("Select a facility first."))
        super()._validate_links()

    def on_update(self):
        audit.changed(self)


class Mapping(Scoped):
    def validate(self):
        fixed(
            self,
            "patient",
            "mrn",
            "encounter",
            "visit_id",
            "authority",
            "company",
            "practitioner",
            "identity",
            "provider",
        )
        if self.doctype == acl.SETTINGS:
            if self.review_enabled:
                require(self.default_facility)
            if self.default_facility:
                acl.linked(acl.FACILITY, self.default_facility)
            return
        if self.doctype == acl.FACILITY:
            acl.linked("Company", self.company, lock=True)
            if self.consent_mode in ("Record decision", "Require grant"):
                require((self.consent_scope or "").strip())
            return
        facility = acl.linked(acl.FACILITY, self.facility)
        if self.doctype == acl.PROVIDER:
            acl.source_scope(facility, "Healthcare Practitioner", self.practitioner)
            p = acl.linked("Healthcare Practitioner", self.practitioner)
            require(self.valid_from and self.valid_until)
            valid_dates(self)
            if self.authorized:
                require(
                    p.status == "Active"
                    and p.user_id
                    and frappe.db.get_value("User", p.user_id, "enabled")
                    and active(self.valid_from, self.valid_until, today()),
                    _("Authorization requires an active practitioner, enabled user and current license."),
                )
        elif self.doctype == acl.IDENTITY:
            self._identity(facility)
        elif self.doctype == acl.VISIT:
            visit = acl.linked("Patient Encounter", self.encounter, lock=True)
            acl.source_scope(facility, "Patient Encounter", visit.name)
            identity = acl.linked(acl.IDENTITY, self.identity, self.facility)
            provider = acl.linked(acl.PROVIDER, self.provider, self.facility)
            require(
                visit.patient == identity.patient
                and visit.practitioner == provider.practitioner
                and visit.company == facility.company
                and visit.docstatus != 2
            )
            if self.allergy_review == "Recorded":
                keys = [key.strip() for key in (self.allergy_keys or "").splitlines() if key.strip()]
                require(
                    keys and all(code(key) for key in keys), _("Provide local allergy keys for this visit.")
                )
                self.allergy_keys = "\n".join(dict.fromkeys(keys))
            else:
                self.allergy_keys = None
        elif self.doctype == acl.ISSUE and self.encounter:
            require(acl.linked("Patient Encounter", self.encounter, lock=True).company == facility.company)
            acl.source_scope(facility, "Patient Encounter", self.encounter)

    def _identity(self, facility):
        acl.source_scope(facility, "Patient", self.patient)
        patient = acl.linked("Patient", self.patient, lock=True)
        if self.is_new():
            require(
                not frappe.db.exists(acl.IDENTITY, dict(facility=self.facility, patient=self.patient)),
                _("A primary identity already exists for this patient at this facility."),
            )
        try:
            self.identifier = normalize(self.id_kind, self.identifier)
        except ValueError:
            frappe.throw(_("Invalid identifier format."))
        self.issuer = "AE" if self.id_kind == "Emirates ID" else (self.issuer or "").strip().upper()
        if self.id_kind == "Exception":
            require(code(self.exception_reason) and not self.verified)
        else:
            require(self.nationality and self.patient_context != "Unidentified")
            self.exception_reason = None
            require(self.issuer, _("An issuer is required for this identifier."))
        if self.birth_order:
            require(self.patient_context == "Newborn" and self.birth_order > 0)
        if self.mother_identity:
            mother = acl.linked(acl.IDENTITY, self.mother_identity, self.facility)
            require(self.patient_context == "Newborn" and mother.patient != self.patient)
        if self.change_reason:
            require(code(self.change_reason), _("Enter a correction or review reason code."))
        if self.merge_state and self.merge_state != "None":
            other = acl.linked(acl.IDENTITY, self.merge_target, self.facility)
            require(
                other.patient != self.patient and code(self.change_reason),
                _("Provide a different identity and a review reason code."),
            )
        else:
            require(not self.merge_target)
        old = self.get_doc_before_save()
        if old and any(
            (old.get(k) or "") != (self.get(k) or "")
            for k in (
                "identifier",
                "issuer",
                "id_kind",
                "patient_context",
                "mother_identity",
                "merge_target",
                "merge_state",
                "birth_order",
                "nationality",
                "exception_reason",
            )
        ):
            require(code(self.change_reason), _("Enter a correction or review reason code."))
            if old.verified:
                require(not self.verified, _("Clear verification before correcting an identity."))
        if self.verified:
            require(patient.dob and patient.last_name and patient.first_name)
            require(self.merge_state not in ("Proposed", "Confirmed externally"))

    def on_update(self):
        super().on_update()
        if self.doctype != acl.IDENTITY:
            return
        old = self.get_doc_before_save()
        event = "Created" if not old else "Corrected"
        if old and (old.merge_state != self.merge_state or old.merge_target != self.merge_target):
            event = "Merge review"
        elif old and self.verified and not old.verified:
            event = "Verified"
        # History cannot be submitted via the document API. Write a minimal,
        # server-owned snapshot with no raw old or new identifier.
        row = frappe.get_doc(
            dict(
                doctype=acl.EVENT,
                identity=self.name,
                facility=self.facility,
                related_identity=self.merge_target,
                event_type=event,
                reason_code=self.change_reason,
                merge_state=self.merge_state,
                old_kind=old.id_kind if old else None,
                new_kind=self.id_kind,
            )
        )
        stamp(row)
        row.db_insert()
