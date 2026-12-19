import frappe
from frappe import _
from frappe.utils import getdate

from . import access as acl
from .dental import FDI
from .base import Scoped, code, fixed, require, stamp, valid_dates


class History(Scoped):
    def before_insert(self):
        acl.deny(self.doctype, "Create")

    def validate(self):
        acl.deny(self.doctype, "Write")


class Grant(Scoped):
    def validate(self):
        fixed(self, "user")
        valid_dates(self)
        acl.linked(acl.FACILITY, self.facility, lock=True)
        require(self.user not in ("Guest", "Administrator"))
        if self.enabled:
            account = acl.linked("User", self.user)
            require(account.enabled and account.user_type == "System User")
            roles = frappe.get_roles(self.user)
            require(
                acl.MANAGER in roles or (self.access_level == "Reviewer" and acl.REVIEWER in roles),
                _("Assign the matching Riayati role before enabling access."),
            )
        require(
            not frappe.db.exists(
                acl.GRANT, dict(user=self.user, facility=self.facility, name=["!=", self.name])
            ),
            _("Edit the existing facility grant for this user."),
        )


class Assignment(Scoped):
    def validate(self):
        facility = acl.linked(acl.FACILITY, self.facility)
        visit = acl.linked("Patient Encounter", self.encounter, lock=True)
        require(visit.company == facility.company and visit.docstatus != 2)
        for kind in (acl.VISIT, acl.ISSUE, acl.CONSENT):
            require(
                not frappe.db.exists(kind, {"encounter": visit.name, "facility": ["!=", self.facility]}),
                _("An existing record binds this encounter to a different facility."),
            )
        stamp(self)


class Consent(Scoped):
    def validate(self):
        facility = acl.linked(acl.FACILITY, self.facility)
        identity = acl.linked(acl.IDENTITY, self.identity, self.facility, lock=True)
        require(identity.patient == self.patient)
        acl.linked("Patient", self.patient)
        if self.encounter:
            visit = acl.linked("Patient Encounter", self.encounter, lock=True)
            acl.source_scope(facility, "Patient Encounter", self.encounter)
            require(
                visit.patient == self.patient and visit.company == facility.company and visit.docstatus != 2
            )
        self.scope = (self.scope or "").strip()
        require(self.scope and self.effective_from)
        if self.expires_on:
            require(
                getdate(self.expires_on) >= getdate(self.effective_from),
                _("The end date precedes the start date."),
            )
        if self.represented_by != "Patient":
            require(code(self.representative), _("Provide a local guardian or representative reference."))
        else:
            self.representative = None
        if self.evidence_reference or self.evidence_type:
            require(
                self.evidence_type and code(self.evidence_reference),
                _("Use a document type and an opaque local reference."),
            )
        # One chronological chain per patient, facility, purpose, scope and visit.
        rows = frappe.db.sql(
            """SELECT name FROM `tabRiayati Patient Consent`
              WHERE facility=%s AND patient=%s AND purpose=%s AND scope=%s
              AND COALESCE(encounter,'')=%s ORDER BY recorded_at DESC,name DESC LIMIT 1 FOR UPDATE""",
            (self.facility, self.patient, self.purpose, self.scope, self.encounter or ""),
            as_dict=True,
        )
        self.previous_consent = rows[0].name if rows else None
        stamp(self)


class CodeSystem(Scoped):
    def validate(self):
        fixed(self, "terminology", "edition", "publisher")
        acl.linked(acl.FACILITY, self.facility, lock=True)
        valid_dates(self)
        require(
            not self.enabled or self.rights_confirmed,
            _("Confirm usage rights before enabling a code system."),
        )
        require(
            not frappe.db.exists(
                self.doctype,
                dict(
                    facility=self.facility,
                    terminology=self.terminology,
                    edition=self.edition,
                    publisher=self.publisher,
                    name=["!=", self.name],
                ),
            ),
            _("This edition already exists at this facility."),
        )


class CodeMapping(Scoped):
    def validate(self):
        fixed(self, "category", "source_key", "code_system", "mapping_version", "target_code")
        valid_dates(self)
        system = acl.linked(acl.SYSTEM, self.code_system, self.facility, lock=True)
        require(system.rights_confirmed, _("Confirm usage rights before entering mappings."))
        if self.category == "Dental numbering":
            source = self.source_key or ""
            require(
                system.terminology == "UNS" and source.startswith("FDI:") and FDI.fullmatch(source[4:]),
                _("Choose UNS and use a local key such as FDI:11."),
            )
            if self.approved:
                require(
                    self.numbering_confirmed and (self.target_code or "").strip(),
                    _("Confirm the reviewed tooth mapping before approval."),
                )
        else:
            self.numbering_confirmed = 0
        if self.approved:
            require(system.enabled, _("Enable this edition before approving mappings."))
        require(
            not frappe.db.exists(
                self.doctype,
                dict(
                    facility=self.facility,
                    code_system=self.code_system,
                    category=self.category,
                    source_key=self.source_key,
                    mapping_version=self.mapping_version,
                    name=["!=", self.name],
                ),
            ),
            _("This mapping version already exists."),
        )
