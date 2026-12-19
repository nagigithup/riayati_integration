import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

from .rules import active, normalize


def linked(kind, name):
    doc = frappe.get_doc(kind, name)
    doc.check_permission("read")
    return doc


def require(condition):
    if not condition:
        frappe.throw(_("Review the linked records and required identity fields."))


class Mapping(Document):
    def validate(self):
        old = self.get_doc_before_save()
        for field in (
            "facility",
            "patient",
            "mrn",
            "encounter",
            "visit_id",
            "authority",
            "company",
            "practitioner",
            "identity",
            "provider",
        ):
            if old and self.get(field) != old.get(field):
                frappe.throw(_("Mapping identifiers cannot be changed."))
        if self.doctype == "Riayati Settings":
            if self.review_enabled:
                require(self.default_facility)
            if self.default_facility:
                linked("Riayati Facility Mapping", self.default_facility)
            return
        if self.doctype == "Riayati Facility Mapping":
            linked("Company", self.company)
            return
        require(self.get("facility"))
        facility = linked("Riayati Facility Mapping", self.facility)
        if self.doctype == "Riayati Practitioner Mapping":
            p = linked("Healthcare Practitioner", self.practitioner)
            require(self.valid_from and self.valid_until and str(self.valid_from) <= str(self.valid_until))
            if self.authorized:
                require(
                    p.get("status") == "Active"
                    and p.get("user_id")
                    and frappe.db.get_value("User", p.user_id, "enabled")
                    and active(self.valid_from, self.valid_until, today())
                )
        elif self.doctype == "Riayati Patient Identity":
            patient = linked("Patient", self.patient)
            try:
                self.identifier = normalize(self.id_kind, self.identifier)
            except ValueError:
                frappe.throw(_("Invalid identifier format."))
            self.issuer = "AE" if self.id_kind == "Emirates ID" else (self.issuer or "").strip().upper()
            require(self.issuer)
            if self.id_kind == "Exception":
                require((self.exception_reason or "").strip() and not self.verified)
            if (
                old
                and old.verified
                and any(old.get(k) != self.get(k) for k in ("id_kind", "identifier", "issuer"))
            ):
                require(not self.verified)
            if self.verified:
                require(patient.get("dob") and patient.get("last_name") and patient.get("first_name"))
        elif self.doctype == "Riayati Visit Mapping":
            visit = linked("Patient Encounter", self.encounter)
            identity = linked("Riayati Patient Identity", self.identity)
            provider = linked("Riayati Practitioner Mapping", self.provider)
            require(
                visit.patient == identity.patient
                and visit.practitioner == provider.practitioner
                and self.facility == identity.facility == provider.facility
            )
            require(visit.company == facility.company and visit.docstatus != 2)
        elif self.doctype == "Riayati Readiness Issue":
            if self.get("encounter"):
                require(linked("Patient Encounter", self.encounter).company == facility.company)
