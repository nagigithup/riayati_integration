"""Transaction-level simulation checks. Use a disposable local site with two synthetic companies."""

import unittest
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime, today
from integration import insert, run, user

from riayati_integration import access as acl
from riayati_integration.hl7 import monitor, records, service


class Simulation(unittest.TestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(self.cleanup)
        self.assertNotEqual(frappe.local.site, "riayati-demo.localhost")
        self.assertTrue(frappe.conf.allow_tests)
        self.enterContext(patch.dict(frappe.conf, riayati_isolated_simulation=1))
        self.operator = user("sim", acl.MANAGER)
        companies = frappe.get_all("Company", order_by="name", pluck="name", limit=2)
        self.centres = [
            insert(
                acl.FACILITY,
                facility_label=f"Training {i}",
                company=c,
                license_no=f"SIM-0{i}",
                authority=f"TRAIN0{i}",
            ).name
            for i, c in enumerate((companies[0], companies[0], companies[1]))
        ]
        self.f = self.centres[0]
        self.grant = insert(acl.GRANT, facility=self.f, user=self.operator, enabled=1, access_level="Manager")
        frappe.get_single(acl.SIMULATION).update(
            dict(simulation_enabled=1, demo_enabled=1, retry_limit=2, backoff_seconds=10)
        ).save()
        for centre in self.centres:
            for event in ("A04", "A08"):
                insert(acl.PROFILE, facility=centre, event_code=event, enabled=1)
        frappe.set_user(self.operator)
        self.series = 0

    def cleanup(self):
        frappe.db.rollback()
        frappe.set_user("Administrator")

    def build(self, scenario="success", case="standard", steps=3):
        self.series += 1
        name = service.draft(self.f, "A04", case, scenario, self.series)["name"]
        for i, op in enumerate(("validate", "queue", "simulate")[:steps], 1):
            service.change(self.f, name, i, op)
        return name

    def test_all_state_action_pairs(self):
        states = {
            "Draft": (self.build(steps=0), {"validate": "Ready"}),
            "Ready": (self.build(steps=1), {"queue": "Queued"}),
            "Queued": (self.build(steps=2), {"simulate": "Simulated Accepted"}),
            "Validation Failed": (
                self.build(case="missing_identity", steps=1),
                {"validate": "Validation Failed"},
            ),
            "Retry Pending": (self.build("timeout"), {"retry": "Queued"}),
            "Simulated Accepted": (self.build(), {}),
            "Simulated Rejected": (self.build("reject"), {}),
            "Failed": (self.build("mismatch"), {}),
            "Cancelled": (self.build(steps=0), {}),
        }
        service.change(self.f, states["Cancelled"][0], 1, "cancel")
        self.assertEqual(set(states), set(service.STATES))
        for status, (name, allowed) in states.items():
            if allowed:
                allowed["cancel"] = "Cancelled"
            before = monitor.timeline(self.f, name)
            self.assertEqual(set(before["actions"]), set(allowed))
            self.assertEqual(before["steps"][-1].status, status)
            for op in ("validate", "queue", "simulate", "retry", "cancel"):
                with self.subTest(state=status, operation=op):
                    frappe.db.savepoint("matrix")
                    try:
                        with patch.object(
                            service, "now_datetime", return_value=now_datetime() + timedelta(days=1)
                        ):
                            if op in allowed:
                                self.assertEqual(
                                    service.change(self.f, name, before["step"], op), allowed[op]
                                )
                            else:
                                self.assertRaises(
                                    frappe.ValidationError, service.change, self.f, name, before["step"], op
                                )
                        after = monitor.timeline(self.f, name)
                        self.assertEqual(after["step"], before["step"] + int(op in allowed))
                        self.assertEqual(after["steps"][: before["step"]], before["steps"])
                    finally:
                        frappe.db.rollback(save_point="matrix")

    def test_all_scenarios(self):
        cases = {
            "success": ("Simulated Accepted", "AA"),
            "error": ("Simulated Rejected", "AE"),
            "reject": ("Simulated Rejected", "AR"),
            "required": ("Simulated Rejected", "AE"),
            "invalid": ("Simulated Rejected", "AE"),
            "duplicate": ("Simulated Rejected", "AR"),
            "mismatch": ("Failed", ""),
            "malformed": ("Failed", ""),
            "temporary": ("Retry Pending", ""),
            "timeout": ("Retry Pending", ""),
            "recover": ("Retry Pending", ""),
        }
        self.assertEqual(set(cases), set(service.ack.SCENARIOS))
        for scenario, (state, code) in cases.items():
            with self.subTest(scenario=scenario):
                name = self.build(scenario)
                doc = frappe.get_doc(acl.MESSAGE, name)
                self.assertEqual((doc.status, doc.ack_code or "", doc.attempt_count), (state, code, 1))
                self.assertEqual(bool(doc.next_retry), state == "Retry Pending")
                self.assertRaises(frappe.ValidationError, service.change, self.f, name, 4, "retry")
                if scenario == "recover":
                    with patch.object(service, "now_datetime", return_value=doc.next_retry):
                        self.assertEqual(service.change(self.f, name, 4, "retry"), "Queued")
                        self.assertEqual(service.change(self.f, name, 5, "simulate"), "Simulated Accepted")
                    self.assertEqual(monitor.timeline(self.f, name)["steps"][-1].ack_code, "AA")

    def test_limit_and_backoff(self):
        for limit in (0, 2, 5):
            frappe.set_user("Administrator")
            frappe.get_single(acl.SIMULATION).update(dict(retry_limit=limit, backoff_seconds=1200)).save()
            frappe.set_user(self.operator)
            now = now_datetime().replace(microsecond=0)
            with patch.object(service, "now_datetime", return_value=now):
                name = self.build("temporary")
            for n in range(limit):
                doc = frappe.get_doc(acl.MESSAGE, name)
                now += timedelta(seconds=min(3600, 1200 * (2**n)))
                self.assertEqual(doc.next_retry, now)
                with patch.object(service, "now_datetime", return_value=now):
                    service.change(self.f, name, doc.step_no, "retry")
                    service.change(self.f, name, doc.step_no + 1, "simulate")
            doc = frappe.get_doc(acl.MESSAGE, name)
            self.assertEqual(
                (doc.status, doc.retry_count, doc.attempt_count, doc.next_retry),
                ("Failed", limit, limit + 1, None),
            )

    def test_ledger_rollback(self):
        name = self.build(steps=0)
        self.assertEqual(
            service.draft(self.f, "A04", "standard", "success", 1), dict(name=name, created=False)
        )
        original = monitor.timeline(self.f, name)
        frappe.db.savepoint("before_step")

        def fail_on_history(doc):
            if doc.doctype == acl.ATTEMPT:
                raise RuntimeError("simulated transaction failure")
            records.persist(doc)

        with patch.object(service, "persist", side_effect=fail_on_history):
            self.assertRaises(RuntimeError, service.change, self.f, name, 1, "validate")
        frappe.db.rollback(save_point="before_step")
        self.assertEqual(monitor.timeline(self.f, name), original)
        self.assertEqual(service.change(self.f, name, 1, "validate"), "Ready")
        self.assertRaises(frappe.ValidationError, service.change, self.f, name, 1, "cancel")
        for kind in (acl.MESSAGE, acl.ATTEMPT):
            doc = frappe.get_doc(
                kind, name if kind == acl.MESSAGE else frappe.db.get_value(kind, {"message": name}, "name")
            )
            self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
            self.assertRaises(frappe.PermissionError, doc.delete)

    def test_manager_scope(self):
        for centre in self.centres:
            frappe.set_user("Administrator")
            service.demonstration(centre, 1)
        for other in self.centres[1:]:
            target = frappe.db.get_value(acl.MESSAGE, {"facility": other}, "name")
            frappe.set_user(self.operator)
            self.assertRaises(frappe.PermissionError, monitor.overview, other, today(), today())
            self.assertRaises(frappe.PermissionError, service.draft, other, "A04", "standard", "success", 4)
            for fn in (monitor.timeline, service.preview):
                for centre in (other, self.f):
                    self.assertRaises(frappe.PermissionError, fn, centre, target)
            self.assertRaises(frappe.PermissionError, service.change, self.f, target, 1, "cancel")
            self.assertFalse(frappe.get_doc(acl.MESSAGE, target).has_permission("read"))
        for kind in (acl.PROFILE, acl.MESSAGE, acl.ATTEMPT):
            self.assertEqual(set(frappe.get_list(kind, pluck="facility", limit=0)), {self.f})
        self.assertEqual([r["value"] for r in monitor.setup()["facilities"]], [self.f])
        for values in (
            {"enabled": 0},
            {"enabled": 1, "valid_until": add_days(today(), -1)},
            {"valid_until": None, "access_level": "Reviewer"},
        ):
            frappe.db.set_value(acl.GRANT, self.grant.name, values)
            self.assertRaises(frappe.PermissionError, monitor.setup)
            self.assertRaises(frappe.PermissionError, service.demonstration, self.f, 2)
        for role in (acl.REVIEWER, acl.ADMIN, acl.MANAGER):
            frappe.set_user("Administrator")
            account = user(f"sim-{role.split()[-1]}", role)
            if role == acl.REVIEWER:
                insert(acl.GRANT, user=account, facility=self.f, access_level="Reviewer", enabled=1)
            frappe.set_user(account)
            self.assertRaises(frappe.PermissionError, monitor.setup)
            self.assertRaises(frappe.PermissionError, service.demonstration, self.f, 2)

    def test_isolation(self):
        for flag, value in (
            ("riayati_isolated_simulation", 0),
            ("allow_tests", 0),
            ("production_site", 1),
            ("is_production", 1),
        ):
            with patch.dict(frappe.conf, {flag: value}):
                self.assertFalse(monitor.setup()["enabled"])
                self.assertRaises(frappe.PermissionError, self.build)
        with patch.object(frappe.local, "site", "clinical.example.invalid"):
            self.assertFalse(records.isolated())
        self.assertRaises(frappe.PermissionError, service.reset_demo, self.f, 0)
        self.assertRaises(frappe.ValidationError, service.demonstration, self.f, 10000)
        frappe.set_user("Administrator")
        frappe.get_single(acl.SIMULATION).update(dict(simulation_enabled=0)).save()
        self.assertFalse(monitor.setup()["enabled"])
        self.assertRaises(frappe.PermissionError, self.build)

    def test_no_patient_input_or_payload_persistence(self):
        self.assertRaises(frappe.ValidationError, self.build, case="Patient-0001")
        self.assertRaises(
            TypeError, service.draft, self.f, "A04", "standard", "success", 2, patient="Patient-0001"
        )
        with patch("frappe.enqueue") as jobs, patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
            name = self.build()
            self.assertIn("MSH|", service.preview(self.f, name)["wire"])
            self.assertEqual(frappe.local.response_headers["Cache-Control"], "no-store")
            self.assertNotIn("tabPatient", str(sql.call_args_list))
            for kind in (acl.MESSAGE, acl.ATTEMPT, acl.LOG):
                data = str(frappe.get_all(kind, fields=["*"], limit=0))
                for marker in (
                    "MSH|",
                    "PID|",
                    "MSA|",
                    "افتراضي",
                    "SIM-DENT-01",
                    "simulation@example.invalid",
                    "784200000000000",
                ):
                    self.assertNotIn(marker, data)
            jobs.assert_not_called()

    def test_counts_pagination_and_filters(self):
        for index in range(1, 7):
            self.assertEqual(service.demonstration(self.f, index), 6)
            self.assertEqual(service.demonstration(self.f, index), 0)
        rows = frappe.db.sql(
            "select name, status, event_code, retry_count,control_id from `tabRiayati Message` where facility=%s",
            self.f,
        )
        self.assertEqual(len(set(row[4] for row in rows)), 36)
        for event in ("", "A04", "A08"):
            for state in ("", *service.STATES):
                subset = [r for r in rows if (not state or r[1] == state) and (not event or r[2] == event)]
                result = monitor.overview(self.f, today(), today(), event, state)
                self.assertEqual(result["counts"], Counter(r[1] for r in subset))
                self.assertEqual(result["total"], len(subset))
                self.assertEqual(result["retries"], sum(r[3] for r in subset))
                page = result["rows"]
                if len(subset) > 30:
                    page += monitor.overview(self.f, today(), today(), event, state, 30)["rows"]
                self.assertCountEqual([row.name for row in page], [r[0] for r in subset])
        yesterday = add_days(today(), -1)
        self.assertEqual(monitor.overview(self.f, yesterday, yesterday)["total"], 0)

    def test_recheck_before_queue_and_preview(self):
        name = self.build(steps=1)
        expected = service.preview(self.f, name)["wire"]
        frappe.db.set_value(acl.FACILITY, self.f, "license_no", "SIM-ALT")
        self.assertRaises(frappe.ValidationError, service.preview, self.f, name)
        self.assertEqual(service.change(self.f, name, 2, "queue"), "Validation Failed")
        frappe.db.set_value(acl.FACILITY, self.f, "license_no", "SIM-00")
        self.assertEqual(service.change(self.f, name, 3, "validate"), "Ready")
        self.assertEqual(service.preview(self.f, name)["wire"], expected)
        frappe.db.set_value(acl.FACILITY, self.f, "license_no", "TEST-ORDINARY")
        self.assertRaises(frappe.ValidationError, self.build)
        self.assertRaises(frappe.ValidationError, service.preview, self.f, name)
        frappe.db.set_value(acl.FACILITY, self.f, "license_no", "SIM-00")
        profile = frappe.db.get_value(acl.MESSAGE, name, "profile")
        frappe.db.set_value(acl.PROFILE, profile, "enabled", 0)
        self.assertRaises(frappe.ValidationError, self.build)
        self.assertEqual(service.change(self.f, name, 4, "queue"), "Validation Failed")
        self.assertRaises(frappe.ValidationError, service.preview, self.f, name)

    def test_demo_gates_and_policy(self):
        for limit, delay in ((-1, 2), (6, 1), (0, 0), (1, 3601)):
            self.assertRaises(
                frappe.ValidationError, records.policy, frappe._dict(retry_limit=limit, backoff_seconds=delay)
            )
        with patch.dict(
            frappe.conf,
            riayati_demo_reset=1,
            riayati_demo_operator=self.operator,
            riayati_demo_facility=self.f,
        ):
            self.assertRaises(frappe.PermissionError, service.reset_demo, self.f, 0)
        frappe.set_user("Administrator")
        frappe.get_single(acl.SIMULATION).update(dict(demo_enabled=0)).save()
        frappe.set_user(self.operator)
        self.assertRaises(frappe.PermissionError, service.demonstration, self.f, 1)
        self.assertRaises(frappe.PermissionError, self.build, case="gcc")
        self.assertEqual(monitor.timeline(self.f, self.build())["steps"][-1].ack_code, "AA")
        frappe.db.set_value(acl.GRANT, self.grant.name, "valid_from", add_days(today(), 1))
        self.assertRaises(frappe.PermissionError, monitor.setup)
        frappe.db.set_value(acl.GRANT, self.grant.name, "valid_from", None)
        frappe.db.set_value("User", self.operator, "enabled", 0)
        self.assertRaises(frappe.PermissionError, monitor.setup)
        frappe.set_user("Guest")
        self.assertRaises(frappe.PermissionError, monitor.setup)


if __name__ == "__main__":
    run()
