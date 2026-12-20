"""Run only on a provisioned isolated journey site. All new training records roll back."""

from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.sessions import hash_sid
from frappe.utils import now_datetime
from integration import run

from riayati_integration import access as acl
from riayati_integration.hl7 import monitor, service
from riayati_integration.interactive import api, messages, source
from riayati_integration.interactive.provision import SITE
from riayati_integration.viewer import api as viewer


class Journey(TestCase):
    def setUp(self):
        self.assertEqual(frappe.local.site, SITE)
        self.pin = frappe._dict(frappe.conf.riayati_journey)
        self.addCleanup(self.rollback)
        frappe.set_user(self.pin.operator)
        frappe.session.sid = uuid4().hex
        frappe.db.sql(
            "insert into `tabSessions` (sid,user,lastupdate,status) values(%s,%s,now(),'Active')",
            (hash_sid(frappe.session.sid), self.pin.operator),
        )
        self.facility = self.pin.facility
        self.before = api.latest(api.gate()[0])

    def rollback(self):
        frappe.db.rollback()
        frappe.set_user("Administrator")

    def start(self, until="interactive_first", dental="55"):
        options = dict(vitals="84", diagnosis="SIM-REVIEW", lab="8", dental=dental)
        state = api.advance(self.before, 0, "register", "ar")
        for action in api.FLOW[1:]:
            if action == until:
                break
            state = api.advance(state["series"], state["stage"], action, options.get(action, ""))
        self.assertEqual(state["action"], until)
        return state

    def test_gate(self):
        for key, value in (
            ("riayati_interactive_demo", 0),
            ("riayati_isolated_simulation", 0),
            ("production_site", 1),
            ("mute_emails", 0),
            ("pause_scheduler", 0),
        ):
            with patch.dict(frappe.conf, {key: value}):
                self.assertRaises(frappe.PermissionError, api.overview)
        self.assertFalse(frappe.has_permission(acl.RUN, "read"))
        self.assertFalse(frappe.has_permission(acl.RUN, "write"))
        self.assertRaises(
            frappe.ValidationError, service.draft, self.facility, "A04", "interactive_first", "reject", 1
        )
        frappe.set_user("Guest")
        self.assertRaises(frappe.PermissionError, api.overview)

    def test_stale_and_untrusted_choices(self):
        self.assertRaises(frappe.ValidationError, api.advance, self.before, 0, "register", "arbitrary")
        state = self.start("vitals")
        self.assertRaises(frappe.PermissionError, api.advance, self.before, 0, "register", "en")
        self.assertRaises(frappe.ValidationError, api.advance, state["series"], 1, "identity")
        self.assertRaises(frappe.ValidationError, api.advance, state["series"], 5, "vitals", "99")
        self.assertRaises(frappe.PermissionError, api.preview, state["series"], "other")
        self.assertRaises(frappe.PermissionError, api.current, state["series"] + 1)

    def test_grant_and_consent(self):
        state = self.start("vitals")
        n = state["series"]
        viewer.launch(self.facility, n)
        self.assertEqual(viewer.read(self.facility, n, 0, n)["document"], state["document"])
        self.assertRaises(frappe.PermissionError, viewer.read, self.facility, n + 1, 0, n)
        f, _, _, _, refs, _ = api.current(n)
        source.insert(
            acl.CONSENT,
            facility=f.name,
            patient=refs.patient,
            identity=refs.identity,
            encounter=refs.gp,
            purpose=f.consent_purpose,
            scope=f.consent_scope,
            status="Withdrawn",
            effective_from=frappe.utils.today(),
        )
        self.assertRaises(frappe.PermissionError, viewer.read, self.facility, n, 0, n)
        self.assertRaises(frappe.PermissionError, api.advance, n, 5, "vitals", "72")

    def test_revoked_and_substituted(self):
        state = self.start("appointment")
        n = state["series"]
        p = state["links"]["patient"]
        frappe.db.set_value("Patient", p, "first_name", "SIM-OTHER")
        self.assertRaises(frappe.PermissionError, api.current, n)
        frappe.db.set_value("Patient", p, "first_name", source.NAMES["ar"][0])
        self.assertEqual(api.current(n)[4].patient, p)
        grant = frappe.db.get_value(acl.GRANT, dict(user=self.pin.operator, facility=self.facility))
        frappe.db.set_value(acl.GRANT, grant, "enabled", 0)
        self.assertRaises(frappe.PermissionError, api.overview)

    def test_absent_chart(self):
        with patch.dict(frappe.conf.riayati_journey, writer=None):
            state = self.start(dental="skip")
            self.assertFalse(state["dental"])
            self.assertNotIn("dental", state["links"])

    def test_finalization(self):
        state = self.start()
        n = state["series"]
        self.assertTrue(state["can_submit"])
        result = api.finalize(n)
        self.assertTrue(result["finalized"])
        for kind in ("gp", "dental"):
            self.assertEqual(frappe.db.get_value("Patient Encounter", state["links"][kind], "docstatus"), 1)
        self.assertRaises(frappe.ValidationError, api.finalize, n)
        self.assertRaises(
            frappe.PermissionError,
            frappe.get_attr(self.pin.writer),
            encounter=state["links"]["dental"],
            tooth_code="16",
            finding_or_procedure="SIM-SEAL",
            status="Planned",
        )
        run = api.current(n)[3]
        self.assertRaises(frappe.PermissionError, run.save, ignore_permissions=True)
        self.assertRaises(frappe.PermissionError, run.delete)

    def login(self, user, sid=None):
        frappe.set_user(user)
        frappe.local.request_cache.clear()
        frappe.session.sid = sid or uuid4().hex
        if sid is None:
            frappe.db.sql(
                "insert into tabSessions (sid,user,lastupdate,status) values(%s,%s,now(),'Active')",
                (hash_sid(frappe.session.sid), user),
            )
        return frappe.session.sid

    def test_session_isolation_and_reset(self):
        one = frappe.session.sid
        first = self.start("vitals")
        self.assertRaises(frappe.ValidationError, api.finalize, first["series"])
        self.login(self.pin.operator)
        self.assertEqual(api.overview()["series"], 0)
        second = api.advance(0, 0, "register", "en")
        self.assertNotEqual(first["series"], second["series"])
        self.assertRaises(frappe.PermissionError, api.current, first["series"])
        self.login(self.pin.operator, one)
        self.assertEqual(api.overview()["document"], first["document"])
        third = api.advance(first["series"], 5, "register", "ar")
        self.assertGreater(third["series"], second["series"])
        self.assertRaises(frappe.PermissionError, api.current, first["series"])
        self.assertTrue(frappe.db.exists("Patient", first["links"]["patient"]))

    def test_role_handoff(self):
        if not self.pin.team:
            self.skipTest("Optional roles not provisioned")
        users = {k: v["user"] for k, v in self.pin.team.items()}
        manager = self.login(users["manager"])
        d = api.overview()
        for a in ("register", "identity", "consent"):
            d = api.advance(d["series"], d["stage"], a, "en" if a == "register" else "")
        self.login(users["gp"])
        self.assertRaises(frappe.PermissionError, api.handoff, d["handoff"], "78")
        for k, value in (("reception", ""), ("gp", "72"), ("dentist", "16")):
            self.login(users[k])
            self.assertNotIn("document", api.overview())
            self.assertRaises(frappe.PermissionError, api.advance, d["series"], d["stage"], k)
            self.assertTrue(api.handoff(d["handoff"], value)["completed"])
            self.assertRaises(frappe.PermissionError, api.handoff, d["handoff"], value)
            self.login(users["manager"], manager)
            d = api.overview()
        self.assertFalse(d["viewer"])
        self.assertRaises(frappe.PermissionError, viewer.launch, self.facility, d["series"])
        d = api.advance(d["series"], d["stage"], "confirm_visits")
        self.assertTrue(d["viewer"])
        self.assertNotIn("dental", d["links"])
        self.assertFalse(any(x["section"] == "dental" for x in d["document"]["rows"]))
        self.assertFalse(frappe.has_permission("Patient Encounter", "submit"))

    def test_same_visit(self):
        state = self.start()
        n = state["series"]
        wires = []
        for action in api.FLOW[state["stage"] :]:
            if action not in messages.CASES:
                state = api.advance(n, state["stage"], action)
                continue
            step = 0
            for op in ["draft", "validate", "queue", "simulate"] + (
                ["retry", "simulate"] if action == "interactive_result" else []
            ):
                if op == "retry":
                    self.assertEqual(state["items"][-1]["status"], "Retry Pending")
                    with patch.object(
                        service, "now_datetime", return_value=now_datetime() + timedelta(seconds=5)
                    ):
                        state = api.advance(n, state["stage"], action, op, step)
                else:
                    state = api.advance(n, state["stage"], action, op, step)
                step = state["items"][-1]["step"]
                if op == "validate":
                    wires.append(api.preview(n, action)["wire"])
        self.assertEqual(state["action"], "done")
        today = frappe.utils.today()
        visible = monitor.overview(self.facility, today, today)
        self.assertEqual(visible["total"], 4)
        self.assertEqual({row.series_no for row in visible["rows"]}, {n})
        self.assertEqual([item["code"] for item in state["items"]], ["AR", "AA", "AA", "AA"])
        self.assertEqual(sum(len(m["steps"]) for m in state["items"]), 18)
        self.assertEqual(wires, [api.preview(n, k)["wire"] for k in messages.CASES])
        for wire in wires:
            self.assertIn(state["document"]["mrn"] + "^^^", wire)
            self.assertIn(state["document"]["visit"] + "^^^", wire)
            self.assertIn("|T|2.5.1", wire)
            self.assertNotIn("DG1|", wire)
            self.assertNotIn("SIM-ANALYTE", wire)
        self.assertNotIn("تدريب أول", wires[0])
        self.assertIn("تدريب أول", wires[1])
        self.assertIn("eng^English", wires[2])
        self.assertIn("|84|bpm", wires[3])
        self.assertEqual(
            frappe.db.get_value("Clinical Procedure", state["links"]["procedure"], "status"), "Completed"
        )
        self.assertEqual(frappe.db.get_value("Lab Test", state["links"]["lab"], "docstatus"), 1)
        self.assertNotEqual(state["links"]["gp"], state["links"]["dental"])
        self.assertTrue(any("FDI 55" in row["value"] for row in state["document"]["rows"]))
        viewer.launch(self.facility, n)
        self.assertEqual(viewer.read(self.facility, n, 0, n)["document"], state["document"])
        viewer.close(self.facility, n)
        api.advance(n, state["stage"], "register", "en")
        self.assertEqual(monitor.overview(self.facility, today, today)["total"], 0)
        self.assertRaises(frappe.PermissionError, monitor.timeline, self.facility, visible["rows"][0].name)
        self.assertTrue(frappe.db.exists(acl.MESSAGE, visible["rows"][0].name))


if __name__ == "__main__":
    run()
