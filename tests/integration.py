"""Run from bench/sites with the bench Python on a disposable *.localhost test site."""

import json
import socket
import sys
import unittest
from unittest.mock import patch

import frappe
from frappe.apps import get_apps
from frappe.desk import desktop, query_report
from frappe.utils import add_days, today

from riayati_integration.preview import check_visit
from riayati_integration.riayati.report.riayati_readiness.riayati_readiness import execute


def insert(kind, **fields):
    return frappe.get_doc({"doctype": kind, **fields}).insert()


def user(label, *roles):
    return insert(
        "User",
        email=f"qa-{label}@example.test",
        first_name="Synthetic",
        send_welcome_email=0,
        roles=[{"role": role} for role in roles],
    ).name


def patient(label):
    return insert("Patient", first_name="Synthetic", last_name=label, dob="2000-01-01", sex="Other")


def identity(facility, person, mrn, **kw):
    fields = dict(id_kind="Passport", issuer=" xx ", identifier=" sample-00 ", verified=1)
    return insert(
        "Riayati Patient Identity",
        facility=facility.name,
        patient=person.name,
        mrn=mrn,
        nationality=kw.pop("nationality", "United Arab Emirates"),
        **(fields | kw),
    )


def totals():
    return {r["measure"]: r["total"] for r in execute()[1]}


class TestIntegration(unittest.TestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(self.cleanup_site)
        self.facilities = []
        for index, company in enumerate(frappe.get_all("Company", order_by="name", pluck="name", limit=2)):
            self.facilities.append(
                insert(
                    "Riayati Facility Mapping",
                    company=company,
                    license_no=f"TEST-L{index}",
                    authority=f"TEST-A{index}",
                )
            )
        self.a, self.b = self.facilities
        self.settings = frappe.get_single("Riayati Settings")
        self.settings.update(dict(default_facility=self.a.name, review_enabled=1)).save()

    def cleanup_site(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        frappe.clear_messages()

    def test_require_facility(self):
        self.settings.default_facility = None
        with self.assertRaises(frappe.ValidationError):
            self.settings.save()
        with self.assertRaises(frappe.ValidationError):
            insert("Riayati Readiness Issue", category="Identity review")

    def test_identifiers(self):
        person = patient("Alpha")
        source = person.modified
        row = identity(self.a, person, "TEST-001", id_kind="Emirates ID", identifier="٧٨٤-٢٠٠٠-٠٠٠٠٠٠٠-٠")
        self.assertEqual((row.identifier, row.issuer), ("784200000000000", "AE"))
        row.mrn = "TEST-002"
        with self.assertRaises(frappe.ValidationError):
            row.save()
        row.reload()
        self.assertEqual(row.mrn, "TEST-001")
        row.identifier = "784200000000001"
        with self.assertRaises(frappe.ValidationError):
            row.save()
        self.assertEqual(str(person.reload().modified), str(source))
        with self.assertRaises(frappe.ValidationError):
            identity(self.a, patient("Invalid"), "TEST-003", id_kind="Exception", exception_reason="TEST")
        exc = identity(
            self.a, patient("Exception"), "TEST-004", id_kind="Exception", exception_reason="TEST", verified=0
        )
        self.assertFalse(exc.identifier)

    def test_duplicate_and_facility_scope(self):
        one, two = patient("One"), patient("Two")
        first = identity(self.a, one, "TEST-1")
        self.assertEqual(first.identifier, "SAMPLE-00")
        identity(self.b, two, "TEST-2", verified=0)
        insert("Riayati Readiness Issue", facility=self.b.name, category="Dental coding")
        self.assertEqual(totals()["Duplicate identity groups"], 0)
        self.assertEqual(totals()["Patients needing identity review"], 0)
        self.assertEqual(totals()["Open dental coding issues (manual)"], 0)
        identity(self.a, two, "TEST-3", issuer="XX", identifier="SAMPLE-00")
        self.assertEqual(totals()["Duplicate identity groups"], 1)
        self.settings.default_facility = self.b.name
        self.settings.save()
        self.assertEqual(totals()["Duplicate identity groups"], 0)
        self.assertEqual(totals()["Patients needing identity review"], 1)
        self.assertEqual(totals()["Open dental coding issues (manual)"], 1)

    def test_practitioner_and_encounter(self):
        clinician = user("clinician", "Physician")
        doc = insert(
            "Healthcare Practitioner", first_name="Synthetic Practitioner", user_id=clinician, status="Active"
        )
        provider = dict(
            facility=self.a.name,
            practitioner=doc.name,
            license_no="TEST-L",
            authority="TEST-A",
            specialty="TEST",
            valid_from=add_days(today(), -10),
            valid_until=add_days(today(), -1),
            authorized=1,
        )
        with self.assertRaises(frappe.ValidationError):
            insert("Riayati Practitioner Mapping", **provider)
        provider["valid_until"] = today()
        mapping = insert("Riayati Practitioner Mapping", **provider)
        person = patient("Visit")
        record = identity(self.a, person, "TEST-A")
        other = identity(self.b, person, "TEST-B")
        wrong = identity(self.a, patient("Mismatch"), "TEST-C")
        visit_type = insert(
            "Appointment Type",
            appointment_type="Synthetic consultation",
            allow_booking_for="Practitioner",
            default_duration=30,
        )
        visit = insert(
            "Patient Encounter",
            company=self.a.company,
            patient=person.name,
            practitioner=doc.name,
            appointment_type=visit_type.name,
        )
        if frappe.db.count("Riayati Facility Mapping", {"company": self.a.company}) > 1:
            insert("Riayati Encounter Assignment", facility=self.a.name, encounter=visit.name)
        source = visit.modified
        fields = dict(facility=self.a.name, encounter=visit.name, visit_id="TEST-V", provider=mapping.name)
        for row, error in ((wrong, frappe.ValidationError), (other, frappe.PermissionError)):
            with self.assertRaises(error):
                insert("Riayati Visit Mapping", identity=row.name, **fields)
        with self.assertRaises(frappe.PermissionError):
            insert(
                "Riayati Readiness Issue",
                facility=self.b.name,
                encounter=visit.name,
                category="Clinical coding",
            )
        linked = insert("Riayati Visit Mapping", identity=record.name, **fields)
        checks = check_visit(linked.name)
        for key in ("same_facility", "same_patient", "same_provider", "provider_active", "identity_verified"):
            self.assertTrue(checks[key])
        self.assertFalse(checks["transmission_enabled"])
        self.assertEqual(str(visit.reload().modified), str(source))
        linked.visit_id = "TEST-CHANGED"
        with self.assertRaises(frappe.ValidationError):
            linked.save()
        frappe.db.set_value(visit.doctype, visit.name, "patient", wrong.patient)
        self.assertFalse(check_visit(linked.name)["same_patient"])
        self.assertEqual(totals()["Visits without mapping"], 1)
        frappe.db.set_value(visit.doctype, visit.name, "patient", person.name)
        self.assertEqual(totals()["Visits without mapping"], 0)
        frappe.db.set_value(mapping.doctype, mapping.name, "valid_until", add_days(today(), -1))
        self.assertFalse(check_visit(linked.name)["provider_active"])
        self.assertEqual(totals()["Practitioners without active authorization"], 1)
        self.settings.default_facility = self.b.name
        self.settings.save()
        with self.assertRaises(frappe.ValidationError):
            check_visit(linked.name)

    def test_permissions_and_desk(self):
        manager = user("manager", "Riayati Manager")
        reviewer = user("reviewer", "Riayati Reviewer")
        outsider = user("other", "Employee")
        record = identity(self.a, patient("Private"), "TEST-MRN")
        for account, level in ((manager, "Manager"), (reviewer, "Reviewer")):
            insert(
                "Riayati Facility Access", user=account, access_level=level, facility=self.a.name, enabled=1
            )
        for account in (manager, reviewer):
            frappe.set_user(account)
            # A Desk request has a single user. Reset request-scoped app and permission caches.
            frappe.local.request_cache.clear()
            self.assertTrue(frappe.db.exists("Sidebar", "Riayati"))
            self.assertIn("/desk/riayati", [app["route"] for app in get_apps()])
            self.assertFalse(frappe.has_permission("Riayati Settings", "read"))
            self.assertFalse(frappe.has_permission("Riayati Settings", "write"))
            page = desktop.get_desktop_page(json.dumps(dict(name="Riayati", title="Riayati", public=1)))
            links = {i["link_to"] for i in page["shortcuts"]["items"]}
            self.assertIn("Riayati Readiness", links)
            self.assertNotIn("Riayati Settings", links)
            with self.assertRaises(frappe.PermissionError):
                execute({"facility": self.b.name})
            self.assertEqual("Riayati Patient Identity" in links, account == manager)
            rows = query_report.run("Riayati Readiness", filters={})["result"]
            self.assertEqual(len(rows), 8)
            self.assertNotIn(record.identifier, str(rows))
            self.assertNotIn(record.mrn, str(rows))
        for dt in (
            "Riayati Patient Identity",
            "Riayati Practitioner Mapping",
            "Riayati Visit Mapping",
            "Riayati Readiness Issue",
            "Riayati Facility Mapping",
        ):
            self.assertFalse(frappe.has_permission(dt, "read"))
        with self.assertRaises(frappe.PermissionError):
            record.check_permission("read")
        with self.assertRaises(frappe.PermissionError):
            check_visit("unused")
        frappe.set_user(outsider)
        frappe.local.request_cache.clear()
        with self.assertRaises(frappe.PermissionError):
            query_report.run("Riayati Readiness", filters={})
        self.assertFalse(frappe.has_permission("Riayati Settings", "read"))
        self.assertNotIn("/desk/riayati", [app["route"] for app in get_apps()])

    def test_disabled_and_translation(self):
        self.settings.review_enabled = 0
        self.settings.save()
        self.assertEqual(execute()[1], [])
        for lang, expected in (("ar", "جاهزية رعايتي"), ("en", "Riayati Readiness")):
            self.assertEqual(frappe._("Riayati Readiness", lang=lang), expected)


def run():
    site = sys.argv.pop(1)
    if not site.endswith(".localhost") or "/" in site:
        raise SystemExit("Use a local test site")
    frappe.init(site=site, sites_path=".")
    if not frappe.conf.allow_tests:
        raise SystemExit("Test site required")
    connect = socket.socket.connect

    def local_only(sock, address):
        if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1", "localhost"}:
            raise AssertionError("External connections forbidden")
        return connect(sock, address)

    with (
        patch.object(socket.socket, "connect", local_only),
        patch("frappe.sendmail"),
        patch("frappe.enqueue"),
    ):
        frappe.connect()
        frappe.flags.in_test = True
        try:
            unittest.main()
        finally:
            frappe.destroy()


if __name__ == "__main__":
    run()
