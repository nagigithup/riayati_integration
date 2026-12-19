"""Disposable synthetic training data only. Run with the bench Python from sites."""

import unittest
from dataclasses import replace
from unittest.mock import patch

import frappe
from integration import insert, run, user
from riayati_integration import access as acl
from riayati_integration.clinical import api, context, documents, training
from riayati_integration.hl7 import service


class TrainingSite(unittest.TestCase):
    def setUp(self):
        self.assertFalse(frappe.conf.get("riayati_training"))
        frappe.set_user("Administrator")
        self.enterContext(patch.dict(frappe.conf, riayati_isolated_simulation=1, riayati_clinical_demo=1))
        self.addCleanup(self.rollback)
        self.user = user("clin", acl.MANAGER, "Physician")
        self.facility = insert(
            acl.FACILITY,
            facility_label="Synthetic GP",
            company=frappe.get_all("Company", pluck="name")[0],
            license_no="SIM-100",
            authority="TRAIN100",
            consent_mode="Require grant",
        ).name
        self.grant = insert(
            acl.GRANT, facility=self.facility, user=self.user, enabled=1, access_level="Manager"
        ).name
        frappe.get_single(acl.SIMULATION).update(
            dict(simulation_enabled=1, demo_enabled=1, retry_limit=2, backoff_seconds=1)
        ).save()
        self.pin = training.provision(self.facility, self.user)
        frappe.conf.riayati_training = self.pin
        frappe.set_user(self.user)

    def rollback(self):
        frappe.db.rollback()
        frappe.set_user("Administrator")


class Clinical(TrainingSite):
    def test_correction_sequence(self):
        f = self.facility
        self.assertRaises(frappe.ValidationError, api.generate, f, 1, 2)
        orders = []
        for n, status in enumerate("PFC", 1):
            created = api.generate(f, 1, n)
            self.assertEqual(created["status"], "Simulated Accepted")
            self.assertFalse(api.generate(f, 1, n)["created"])
            wire = service.preview(f, created["name"])["wire"]
            rows = [x.split("|") for x in wire[:-1].split("\r")]
            self.assertEqual([r[0] for r in rows], ["MSH", "PID", "PV1", "ORC", "OBR", "OBX"])
            self.assertEqual(rows[0][8], "ORU^R01^ORU_R01")
            self.assertEqual(rows[0][10:12], ["T", "2.5.1"])
            self.assertEqual(rows[3][29], "OBS")
            self.assertEqual((rows[4][25], rows[5][11]), (status, status))
            self.assertEqual(rows[5][5], ("74", "74", "72")[n - 1])
            self.assertEqual(rows[4][2:4], rows[3][2:4])
            orders.append(rows[3][2])
            review = api.review(f, 1)
            self.assertEqual(len(review["versions"]), n)
            self.assertEqual(len({r["section"] for r in review["rows"]}), 12)
            self.assertEqual(frappe.local.response_headers["Cache-Control"], "no-store")
        self.assertEqual(len(set(orders)), 1)
        self.assertIn("74", api.review(f, 1, 1)["rows"][3]["value"])
        self.assertIn("72", api.review(f, 1, 3)["rows"][3]["value"])
        self.assertRaises(frappe.ValidationError, api.review, f, 2, 1)

    def test_recheck_consent_and_scope(self):
        f = self.facility
        msg = api.generate(f, 1, 1)["name"]
        self.assertRaises(frappe.PermissionError, api.review, "unassigned")
        with patch.dict(frappe.conf, riayati_clinical_demo=0):
            self.assertRaises(frappe.PermissionError, service.preview, f, msg)
        frappe.set_user("Administrator")
        visit = frappe.get_doc(acl.VISIT, self.pin["visit"])
        insert(
            acl.CONSENT,
            facility=f,
            identity=visit.identity,
            patient=self.pin["patient"],
            encounter=visit.encounter,
            purpose="Caregiver viewing",
            scope="Local",
            status="Withdrawn",
            effective_from=frappe.utils.today(),
        )
        frappe.set_user(self.user)
        self.assertRaises(frappe.PermissionError, api.review, f)
        self.assertRaises(frappe.PermissionError, service.preview, f, msg)
        self.assertRaises(frappe.PermissionError, api.generate, f, 1, 2)

    def test_source_binding(self):
        f = self.facility
        for kind, name, field, value in [
            (acl.GRANT, self.grant, "enabled", 0),
            ("Vital Signs", self.pin["signs"][0], "encounter", "unknown"),
            ("Vital Signs", self.pin["signs"][0], "pulse", "75"),
            ("Patient Encounter", self.pin["encounter"], "patient", "unknown"),
            ("Healthcare Practitioner", self.pin["practitioner"], "status", "Disabled"),
            ("Patient", self.pin["patient"], "first_name", "changed"),
        ]:
            frappe.db.savepoint("source")
            frappe.db.set_value(kind, name, field, value)
            self.assertRaises(frappe.PermissionError, api.review, f)
            frappe.db.rollback(save_point="source")
        frappe.set_user("Administrator")
        self.assertRaises(frappe.PermissionError, api.review, f)

    def test_internal_documents(self):
        report = context.resolve(*service.scope(self.facility, lock=True))[0]
        rows = documents.compose(report)
        self.assertTrue(documents.valid(report, rows))
        self.assertFalse(documents.valid(report, rows[:-1]))
        for changes in [dict(value="bad"), dict(unit=""), dict(low=110), dict(measured="202302290100")]:
            invalid = replace(report, result=replace(report.result, **changes))
            self.assertTrue(invalid.validate().findings)
        for changes in [dict(visit="other"), dict(code="other"), dict(version=3), dict(status="Final")]:
            self.assertTrue(replace(report, **changes).validate().findings)

    def test_terminology(self):
        f = self.facility
        system = insert(
            acl.SYSTEM,
            facility=f,
            publisher="Synthetic",
            terminology="Other",
            edition="TEST",
            enabled=1,
            rights_confirmed=1,
        )

        def link(version):
            return insert(
                acl.CODE,
                facility=f,
                source_key="analyte",
                category="Laboratory",
                code_system=system.name,
                approved=1,
                target_code="SIM-LOCAL",
                mapping_version=version,
            )

        def mapped():
            return api.review(f)["rows"][5]["mapping"]

        self.assertIsNone(mapped())
        link("one")
        self.assertEqual(mapped()["code"], "SIM-LOCAL")
        link("two")
        self.assertIsNone(mapped())


if __name__ == "__main__":
    run()
