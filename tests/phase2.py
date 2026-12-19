"""Run from bench/sites on a disposable, empty synthetic site after installation."""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import today, add_days
from frappe.desk import query_report
from frappe.desk.form.load import getdoc
from frappe.desk.search import search_link

from integration import user, insert, identity, patient, run
from riayati_integration import access as acl, api, readiness, dental


def switch(name="Administrator"):
    frappe.set_user(name)
    frappe.local.request_cache.clear()


def facility(label, company):
    return insert(
        acl.FACILITY,
        company=company,
        license_no="QA-L" + label,
        authority="QA-A" + label,
        facility_label=label,
        consent_mode="Require grant",
        rule_consent="Blocking",
    )


class PhaseTwo(unittest.TestCase):
    def setUp(self):
        switch()
        self.addCleanup(self.cleanup)
        co = frappe.get_all("Company", pluck="name", order_by="name", limit=2)
        self.a = facility("A", co[0])
        self.b = facility("B", co[0])
        self.c = facility("C", co[1])
        self.key = self.a.name
        self.settings = (
            frappe.get_single(acl.SETTINGS).update(dict(review_enabled=1, default_facility=self.key)).save()
        )
        self.p = patient("Alpha")
        self.i = identity(self.a, self.p, "SYN-QA1")
        self.clinician = user("clinician", "Physician", acl.MANAGER)
        self.hp = insert(
            "Healthcare Practitioner", first_name="Doctor QA", user_id=self.clinician, status="Active"
        )
        self.pr = insert(
            acl.PROVIDER,
            facility=self.key,
            practitioner=self.hp.name,
            authority="QA",
            license_no="SYN-L",
            specialty="SYN",
            valid_from=add_days(today(), -1),
            valid_until=today(),
            authorized=1,
        )
        self.at = insert(
            "Appointment Type",
            appointment_type="Test clinical",
            allow_booking_for="Practitioner",
            default_duration=30,
        )
        self.v = self.encounter(self.a, self.p)
        self.assignment = insert(acl.ASSIGNMENT, facility=self.key, encounter=self.v.name)
        self.vm = insert(
            acl.VISIT,
            facility=self.key,
            encounter=self.v.name,
            provider=self.pr.name,
            identity=self.i.name,
            visit_id="QA-V",
        )

    def cleanup(self):
        switch()
        frappe.db.rollback()
        frappe.clear_messages()

    def encounter(self, fac, p):
        return insert(
            "Patient Encounter",
            company=fac.company,
            patient=p.name,
            practitioner=self.hp.name,
            appointment_type=self.at.name,
        )

    def consent(self, status="Granted", **kw):
        return insert(
            acl.CONSENT,
            **(
                dict(
                    facility=self.key,
                    identity=self.i.name,
                    patient=self.p.name,
                    encounter=self.v.name,
                    purpose="Caregiver viewing",
                    scope="Local",
                    effective_from=today(),
                    status=status,
                )
                | kw
            ),
        )

    def grant(self, u, level="Manager", **kw):
        return insert(acl.GRANT, facility=self.key, user=u, access_level=level, enabled=1, **kw)

    def dash(self, **kwargs):
        return api.dashboard(self.key, **kwargs)

    def states(self):
        return {k: next(iter(v)) for k, v in self.dash()["areas"].items()}

    def system(self, **kw):
        return insert(
            acl.SYSTEM,
            **(
                dict(
                    facility=self.key,
                    publisher="Synthetic",
                    terminology="Other",
                    edition="QA",
                    enabled=1,
                    rights_confirmed=1,
                )
                | kw
            ),
        )

    def mapping(self, sys, category, key, **kw):
        return insert(
            acl.CODE,
            **(
                dict(
                    facility=self.key,
                    code_system=sys.name,
                    category=category,
                    source_key=key,
                    target_code="QA-CODE",
                    mapping_version="1",
                    approved=1,
                )
                | kw
            ),
        )

    def test_scoped_access(self):
        self.grant(self.clinician)
        others = []
        for fac in (self.b, self.c):
            p = patient(fac.facility_label)
            i = identity(fac, p, "ID-" + fac.facility_label)
            e = self.encounter(fac, p)
            insert(acl.ASSIGNMENT, facility=fac.name, encounter=e.name)
            insert(acl.ISSUE, facility=fac.name, encounter=e.name, category="Dental coding")
            others.append((fac, i, e))
        self.encounter(self.a, patient("Unassigned"))
        switch(self.clinician)
        self.assertEqual([x["value"] for x in api.facilities()["facilities"]], [self.key])
        self.assertEqual(self.dash()["encounters"], 1)
        self.assertTrue(self.dash()["drill"])
        self.assertEqual(frappe.get_list(acl.IDENTITY, pluck="name"), [self.i.name])
        self.assertEqual([x["value"] for x in search_link(acl.IDENTITY, "")], [self.i.name])
        for kind, expected in (("Patient", self.p.name), ("Patient Encounter", self.v.name)):
            self.assertEqual(
                [r[0] for r in api.source_links(kind, "", "name", 0, 20, {"facility": self.key})], [expected]
            )
        for fac, i, e in others:
            self.assertFalse(frappe.has_permission(acl.IDENTITY, "read", doc=i.name))
            for func, args in [
                (getdoc, (acl.IDENTITY, i.name)),
                (api.dashboard, (fac.name,)),
                (api.source_links, ("Patient", "", "name", 0, 20, dict(facility=fac.name))),
            ]:
                with self.assertRaises(frappe.PermissionError):
                    func(*args)
            with self.assertRaises(frappe.PermissionError):
                insert(acl.ISSUE, facility=self.key, encounter=e.name, category="Identity review")
            with self.assertRaises(frappe.PermissionError):
                self.consent(identity=i.name)
            with self.assertRaises(frappe.PermissionError):
                i.facility = self.key
                i.save(ignore_permissions=True)
            for report in ("Riayati Findings", "Riayati Readiness"):
                with self.assertRaises(frappe.PermissionError):
                    query_report.run(report, filters=dict(facility=fac.name))
                results = query_report.run(report, filters=dict(facility=self.key))["result"]
                self.assertNotIn(e.name, str(results))
                self.assertNotIn(i.name, str(results))
        self.assertNotIn(self.i.identifier, str(self.dash()))
        self.assertNotIn(self.i.mrn, str(self.dash()))

    def test_revocation_and_roles(self):
        reviewer = user("review", acl.REVIEWER)
        admin = user("provision", acl.ADMIN, "System Manager")
        switch(admin)
        self.assertTrue(frappe.has_permission(acl.SETTINGS, "write"))
        self.assertTrue(frappe.has_permission(acl.LOG, "read"))
        with self.assertRaises(frappe.PermissionError):
            self.dash()
        g = self.grant(reviewer, "Reviewer", valid_from=today(), valid_until=today())
        switch(reviewer)
        self.assertFalse(self.dash()["drill"])
        self.assertFalse(self.i.has_permission("read"))
        self.assertFalse(frappe.has_permission(acl.LOG, "read"))
        with self.assertRaises(frappe.PermissionError):
            readiness.context(dict(facility=self.key), detail=True)
        for kw in [
            dict(enabled=0),
            dict(enabled=1, valid_from=None, valid_until=add_days(today(), -1)),
            dict(valid_from=add_days(today(), 1), valid_until=None),
        ]:
            switch(admin)
            g.update(kw).save()
            switch(reviewer)
            with self.assertRaises(frappe.PermissionError):
                self.dash()
            self.assertFalse(self.a.has_permission("select"))
        switch(self.clinician)
        self.assertFalse(self.i.has_permission("read"))
        self.assertEqual(frappe.get_list(acl.IDENTITY, pluck="name"), [])
        with self.assertRaises(frappe.PermissionError):
            self.dash()

    def test_history(self):
        prev = None
        for status in ("Granted", "Declined", "Withdrawn", "Expired", "Granted"):
            doc = self.consent(
                status,
                represented_by="Guardian",
                representative="REF-1",
                evidence_type="Paper",
                evidence_reference="ARCHIVE-1",
            )
            self.assertEqual(doc.previous_consent or None, prev)
            self.assertTrue(doc.recorded_at)
            self.assertEqual(doc.recorded_by, "Administrator")
            self.assertEqual(self.dash()["consent"], {status: 1})
            self.assertEqual(self.states()["consent"], "Pass" if status == "Granted" else "Missing")
            prev = doc.name
        with self.assertRaises(frappe.ValidationError):
            self.consent(represented_by="Representative")
        self.consent(
            represented_by="Representative",
            representative="REF-2",
            effective_from=add_days(today(), -3),
            expires_on=add_days(today(), -1),
        )
        self.assertEqual(self.dash()["consent"], {"Expired": 1})
        self.consent(effective_from=add_days(today(), 1))
        self.consent("Withdrawn", encounter=None)
        self.assertEqual(self.dash()["consent"], {"Withdrawn": 1})
        with self.assertRaises(frappe.PermissionError):
            doc.save()
        self.a.update(dict(consent_mode="Unconfirmed")).save()
        self.assertEqual(self.states()["consent"], "Unverified")
        self.a.update(dict(consent_mode="Record decision", require_evidence=1)).save()
        self.consent("Declined")
        self.assertEqual(self.states()["consent"], "Missing")
        self.consent("Declined", evidence_type="Digital", evidence_reference="REF-1")
        self.assertEqual(self.states()["consent"], "Pass")

    def test_audit(self):
        self.grant(self.clinician)
        self.consent(evidence_type="Digital", evidence_reference="PRIVATE-DOC")
        logs = frappe.get_all(
            acl.LOG, filters=dict(resource_type=acl.CONSENT, action="Create", facility=self.key), fields=["*"]
        )
        self.assertTrue(logs)
        self.assertIn("evidence_reference", logs[0].changed_fields)
        for text in ("PRIVATE-DOC", self.p.name, self.i.identifier, self.i.mrn):
            self.assertNotIn(text, str(logs))
        log = frappe.get_doc(acl.LOG, logs[0].name)
        for action in (lambda: log.save(), lambda: log.db_set("actor", "Guest"), lambda: log.delete()):
            with self.assertRaises(frappe.PermissionError):
                action()
        switch(self.clinician)
        with self.assertRaises(frappe.PermissionError):
            getdoc(acl.LOG, log.name)
        with self.assertRaises(frappe.PermissionError):
            log.save()
        with self.assertRaises(frappe.PermissionError):
            log.delete()
        with self.assertRaises(frappe.PermissionError):
            api.dashboard(self.b.name)
        switch()
        with self.assertRaises(frappe.PermissionError):
            frappe.share.add(acl.IDENTITY, self.i.name, self.clinician, read=1)
        with self.assertRaises(frappe.PermissionError):
            insert(
                "File",
                file_name="sample.txt",
                content=b"sample",
                attached_to_doctype=acl.IDENTITY,
                attached_to_name=self.i.name,
                is_private=1,
            )

    def test_identity(self):
        mother = self.i
        snapshot = self.p.modified
        for label in ("Newborn", "Visitor", "Emergency", "Unidentified"):
            kw = dict(
                patient_context=label,
                verified=0,
                id_kind="Exception",
                exception_reason="SYN",
                nationality=None,
            )
            if label == "Newborn":
                kw.update(mother_identity=mother.name, birth_order=2)
            child = identity(self.a, patient(label), "QA-" + label, **kw)
            self.assertFalse(child.identifier)
            with self.assertRaises(frappe.ValidationError):
                child.update(dict(verified=1)).save()
        other = identity(
            self.a, patient("Guest"), "QA-G", id_kind="GCC", patient_context="Visitor", identifier="QA-١٢٣"
        )
        self.assertEqual(other.identifier, "QA-123")
        with self.assertRaises(frappe.ValidationError):
            mother.update(dict(identifier="NEW", change_reason="SYN")).save()
        mother.reload().update(dict(identifier="NEW", change_reason="CORRECTION", verified=0)).save()
        mother.update(dict(verified=1)).save()
        mother.update(
            dict(merge_target=other.name, merge_state="Proposed", verified=0, change_reason="POSSIBLE")
        ).save()
        self.assertIn(
            "Merge review", frappe.get_all(acl.EVENT, filters=dict(identity=mother.name), pluck="event_type")
        )
        self.assertEqual(str(self.p.reload().modified), str(snapshot))
        with self.assertRaises(frappe.ValidationError):
            mother.update(dict(patient=other.patient)).save()
        self.assertEqual(self.states()["demographics"], "Missing")

    def test_individual_checks(self):
        results = self.states()
        self.assertEqual(set(results), set(readiness.AREAS))
        self.assertEqual(self.dash()["consent"], {"Unknown": 1})
        for area in ("diagnosis", "vitals", "notes", "consent", "encounter"):
            self.assertEqual(results[area], "Missing", area)
        for area in ("allergies", "medications", "procedures", "dental"):
            self.assertEqual(results[area], "Unassessed", area)
        for area in ("demographics", "credentials", "facility"):
            self.assertEqual(results[area], "Pass", area)
        for dt, name, key, area in [
            (acl.FACILITY, self.key, "license_no", "facility"),
            (acl.PROVIDER, self.pr.name, "license_no", "credentials"),
            (acl.IDENTITY, self.i.name, "identifier", "demographics"),
            (acl.PROVIDER, self.pr.name, "specialty", "credentials"),
            (acl.VISIT, self.vm.name, "visit_id", "encounter"),
            ("Patient", self.p.name, "sex", "demographics"),
        ]:
            old = frappe.db.get_value(dt, name, key)
            frappe.db.set_value(dt, name, key, "")
            with self.subTest(area=area, field=key):
                self.assertEqual(self.states()[area], "Missing")
            frappe.db.set_value(dt, name, key, old)
        self.vm.reload().update(
            dict(
                medication_review="Recorded",
                procedure_review="Recorded",
                allergy_review="Recorded",
                allergy_keys="SYN-A",
            )
        ).save()
        for area in ("medications", "procedures", "allergies"):
            self.assertEqual(self.states()[area], "Missing", area)
        self.vm.reload().update(
            dict(
                medication_review="None reported",
                procedure_review="None reported",
                allergy_review="None known",
            )
        ).save()
        insert("Vital Signs", patient=self.p.name, company=self.a.company, encounter=self.v.name, pulse="72")
        dx = insert("Diagnosis", diagnosis="QA Finding")
        self.mapping(self.system(), "Diagnosis", dx.name)
        self.v.append("diagnosis", dict(diagnosis=dx.name))
        self.v.encounter_comment = "Synthetic note"
        self.v.save()
        self.v.submit()
        self.consent()
        result = self.states()
        for area in ("allergies", "diagnosis", "vitals", "notes", "consent", "encounter"):
            self.assertEqual(result[area], "Pass", area)
        for area in ("procedures", "medications"):
            self.assertEqual(result[area], "Not applicable")
        self.assertEqual(self.dash(from_date=add_days(today(), 1))["encounters"], 0)
        with self.assertRaises(frappe.ValidationError):
            self.dash(from_date=today(), to_date=add_days(today(), -1))

    def test_severity(self):
        for level in readiness.SEVERITIES:
            self.a.update(dict(rule_notes=level)).save()
            detail = readiness.context(dict(facility=self.key), detail=True)[0].collect()[1]
            self.assertEqual([row["severity"] for row in detail if row["area"] == "notes"], [level])
        self.a.update({"rule_" + area: "Off" for area in readiness.AREAS}).save()
        self.assertEqual(set(self.states().values()), {"Unassessed"})
        self.assertFalse(self.dash()["severity"])
        self.settings.update(dict(review_enabled=0)).save()
        self.assertEqual(list(self.dash()), ["message"])

    def test_clinical_keys(self):
        # Use transient encounter child rows to avoid initiating clinical orders.
        cs = self.system()
        self.mapping(cs, "Medication", "QA-M")
        self.mapping(cs, "Procedure", "QA-P")
        self.mapping(cs, "Allergy", "QA-A")
        self.vm.update(dict(allergy_review="Recorded", allergy_keys="QA-A")).save()
        self.v.append("drug_prescription", dict(medication="QA-M"))
        self.v.append("procedure_prescription", dict(procedure="QA-P"))
        get_doc = frappe.get_doc

        def encounter(*a, **kw):
            if a == ("Patient Encounter", self.v.name):
                return self.v
            return get_doc(*a, **kw)

        with patch.object(frappe, "get_doc", side_effect=encounter):
            results = self.states()
            for key in ("medications", "procedures", "allergies"):
                self.assertEqual(results[key], "Pass")
            self.v.drug_prescription[0].medication = "UNMAPPED"
            self.assertEqual(self.states()["medications"], "Missing")

    def test_coding(self):
        with self.assertRaises(frappe.ValidationError):
            self.system(rights_confirmed=0)
        locked = self.system(enabled=0, rights_confirmed=0)
        with self.assertRaises(frappe.ValidationError):
            self.mapping(locked, "Medication", "QA-M")
        cs = self.system(edition="2")

        def assess():
            scope = readiness.context(dict(facility=self.key))[0]
            scope.codes = scope._codes()
            return scope.coding([("Medication", "QA-M"), ("Procedure", "QA-P")], frappe.utils.getdate())

        self.mapping(cs, "Procedure", "QA-P")
        m = self.mapping(cs, "Medication", "QA-M", approved=0)
        self.assertEqual(assess(), "Missing")
        m.update(dict(approved=1, valid_until=add_days(today(), -1))).save()
        self.assertEqual(assess(), "Missing")
        m.update(dict(valid_until=today())).save()
        self.assertEqual(assess(), "Pass")
        cs.update(dict(valid_from=add_days(today(), 1))).save()
        self.assertEqual(assess(), "Missing")
        cs.update(dict(valid_from=today())).save()
        self.mapping(cs, "Medication", "QA-M", mapping_version="2")
        self.assertEqual(assess(), "Unverified")
        with self.assertRaises(frappe.ValidationError):
            m.update(dict(target_code="EDIT")).save()

    def test_dental_numbering(self):
        self.a.update(dict(enable_dental_adapter=1, rule_dental="Warning")).save()
        self.mapping(self.system(), "Dental procedure", "PROC")
        system = self.system(terminology="UNS")
        row = dict(
            facility=self.key,
            encounter=self.v.name,
            patient=self.p.name,
            practitioner=self.hp.name,
            numbering_system="FDI",
            numbering_target="UNS",
            tooth="85",
            status="Planned",
            procedure="PROC",
        )
        hooks = frappe.get_hooks
        with (
            patch.object(
                frappe,
                "get_hooks",
                side_effect=lambda key=None, *a, **kw: ["riayati_integration.dental.fixture"]
                if key == "riayati_dental_adapter"
                else hooks(key, *a, **kw),
            ),
            patch.object(dental, "fixture", create=True, return_value=[row]),
        ):
            self.assertEqual(self.dash()["dental"]["numbering"], 1)
            with self.assertRaises(frappe.ValidationError):
                self.mapping(system, "Dental numbering", "FDI:85")
            with self.assertRaises(frappe.ValidationError):
                self.mapping(system, "Dental numbering", "FDI:86", numbering_confirmed=1)
            self.mapping(
                system, "Dental numbering", "FDI:85", numbering_confirmed=1, valid_until=add_days(today(), -1)
            )
            self.assertEqual(self.states()["dental"], "Unassessed")
            for version in ("2", "3"):
                self.mapping(
                    system,
                    "Dental numbering",
                    "FDI:85",
                    mapping_version=version,
                    numbering_confirmed=1,
                    valid_from=today(),
                    valid_until=today(),
                )
                expected = "Pass" if version == "2" else "Unassessed"
                self.assertEqual(self.states()["dental"], expected)
            self.assertEqual(row["tooth"], "85")

    def test_dental_counts_and_scope(self):
        row = dict(
            facility=self.key,
            encounter=self.v.name,
            patient=self.p.name,
            practitioner=self.hp.name,
            numbering_system="FDI",
            tooth="11",
            status="Existing Finding",
        )

        def inspect(rows, recorded=False):
            return dental._inspect(rows, self.a, self.v, lambda *args: True, recorded)

        self.assertEqual(inspect([]).state, "Unassessed")
        self.assertEqual(inspect([], recorded=True).state, "Missing")
        assessment = inspect([row, row | dict(status="Completed"), row | dict(status="Cancelled")])
        self.assertEqual(assessment.issues, {"finding", "procedure"})
        self.assertEqual((assessment.mapped, assessment.expected), (0, 2))
        self.assertEqual(assessment.state, "Unassessed")
        for field in ("encounter", "patient", "practitioner", "facility"):
            with self.subTest(field=field):
                batch = inspect([row | dict(finding="KEY"), row | {field: "Other"}])
                self.assertEqual(batch.issues, {"source"})
                self.assertEqual((batch.mapped, batch.expected), (0, 0))

    def test_dentition(self):
        self.a.update(dict(enable_dental_adapter=1, rule_dental="Warning")).save()
        self.assertEqual(self.states()["dental"], "Unassessed")
        cs = self.system()
        self.mapping(cs, "Dental procedure", "PROC")
        self.mapping(cs, "Dental finding", "FIND")
        base = dict(
            facility=self.key,
            encounter=self.v.name,
            patient=self.p.name,
            practitioner=self.hp.name,
            numbering_system="FDI",
            tooth="11",
            surface="Mesial",
            status="Completed",
            procedure="PROC",
            finding="FIND",
        )
        rows = []
        hooks = frappe.get_hooks
        with (
            patch.object(
                frappe,
                "get_hooks",
                side_effect=lambda key=None, *a, **kw: ["riayati_integration.dental.fixture"]
                if key == "riayati_dental_adapter"
                else hooks(key, *a, **kw),
            ),
            patch.object(dental, "fixture", create=True, return_value=rows),
        ):
            for group in (("11", "48"), ("51", "85"), ("23", "64")):
                rows[:] = [base | dict(tooth=x) for x in group]
                self.assertEqual(self.states()["dental"], "Pass")
            for field, value in (
                ("numbering_system", "UNS"),
                ("numbering_system", None),
                ("source_numbering_system", "UNS"),
                ("conversion_confirmed", False),
            ):
                rows[:] = [base | {field: value}]
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.states()["dental"], "Unassessed")
            for field, value in (
                ("tooth", "19"),
                ("tooth", "56"),
                ("surface", "Unknown"),
                ("status", "Unknown"),
            ):
                rows[:] = [base | {field: value}]
                self.assertEqual(self.states()["dental"], "Missing")
            rows[:] = [base | dict(status="Cancelled")]
            self.assertEqual(self.states()["dental"], "Unassessed")
            rows[:] = [base | dict(facility=self.b.name)]
            self.assertEqual(self.states()["dental"], "Unassessed")


if __name__ == "__main__":
    run()
