"""Optional offline viewer checks. Training sites only."""

from datetime import UTC, datetime, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import frappe
from clinical_checks import TrainingSite
from frappe.sessions import hash_sid
from integration import run
from riayati_integration import access as acl
from riayati_integration import demo
from riayati_integration.hl7 import service
from riayati_integration.viewer import api, protocol


class Exchange(TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.ident = protocol.Principal("SIM-GP", "SIM-TEST", "SIMMRN", "synthetic")
        self.exchange = protocol.issue(self.ident, self.now, 60, 5)

    def test_response_expiry_and_replay(self):
        self.assertRaises(
            ValueError,
            protocol.verify,
            self.exchange,
            self.ident,
            self.now - timedelta(seconds=2),
            api.consume,
        )
        self.assertRaises(
            ValueError,
            protocol.verify,
            self.exchange,
            self.ident,
            self.now + timedelta(seconds=61),
            api.consume,
        )
        self.assertRaises(
            ValueError,
            protocol.verify,
            self.exchange,
            self.ident,
            self.now + timedelta(minutes=6),
            api.consume,
        )
        self.assertGreater(protocol.verify(self.exchange, self.ident, self.now, api.consume), self.now)
        self.assertRaises(ValueError, protocol.verify, self.exchange, self.ident, self.now, api.consume)

    def test_audience_and_correlation(self):
        with patch.object(protocol, "AUDIENCE", "urn:local:different"):
            self.assertRaises(ValueError, protocol.verify, self.exchange, self.ident, self.now, api.consume)
        self.assertRaises(
            ValueError, protocol.verify, ("different", *self.exchange[1:]), self.ident, self.now, api.consume
        )
        other = protocol.Principal("SIM-GP", "SIM-OTHER", "SIMMRN", "synthetic")
        self.assertRaises(ValueError, protocol.verify, self.exchange, other, self.now, api.consume)


class Viewer(TrainingSite):
    def setUp(self):
        super().setUp()
        self.assertFalse(api.available()["available"])
        frappe.conf.riayati_local_viewer = 1
        frappe.set_user("Administrator")
        frappe.get_single(acl.SIMULATION).update(
            dict(
                viewer_enabled=1,
                certificate_mode="Ephemeral training",
                certificate_minutes=5,
                viewer_seconds=45,
                simulated_sources=2,
            )
        ).save()
        frappe.set_user(self.user)
        frappe.session.sid = uuid4().hex
        frappe.db.sql(
            "insert into `tabSessions` (sid,user,lastupdate,status) values(%s,%s,now(),'Active')",
            (hash_sid(frappe.session.sid), self.user),
        )

    def test_authorized_launch(self):
        self.assertTrue(api.available()["available"])
        self.assertRaises(frappe.PermissionError, api.read, self.facility)
        self.assertEqual(set(api.launch(self.facility)), {"expires"})
        response = api.read(self.facility)
        self.assertEqual(response["indicator"], dict(flag=True, num_sources=2))
        self.assertEqual(len(response["document"]["rows"]), 14)
        self.assertNotIn("Assertion", str(response))
        api.close(self.facility)
        self.assertRaises(frappe.PermissionError, api.read, self.facility)

    def test_viewer_access_does_not_grant_presenter_access(self):
        api.launch(self.facility)
        with patch.dict(
            frappe.conf,
            riayati_demo_reset=1,
            riayati_demo_operator=self.user,
            riayati_demo_facility=self.facility,
        ):
            self.assertRaises(frappe.PermissionError, demo.overview)
            self.assertRaises(frappe.PermissionError, demo.language, "ar")
            self.assertRaises(frappe.PermissionError, service.reset_demo, self.facility, 0)
            self.assertRaises(
                frappe.PermissionError, service.draft, self.facility, "A04", "guided", "success", 9999
            )

    def test_patient_binding_and_desk_session(self):
        api.launch(self.facility)
        with patch.dict(self.pin, patient="SIM-OTHER"):
            self.assertRaises(frappe.PermissionError, api.read, self.facility)
        with patch.dict(frappe.session, sid=uuid4().hex):
            self.assertRaises(frappe.PermissionError, api.read, self.facility)
        self.assertEqual(api.read(self.facility)["document"]["visit"], "SIMVISIT01")
        api.close(self.facility)

    def test_session_expiry(self):
        api.launch(self.facility)
        principal, _ = api.authorized(self.facility)
        frappe.cache.set(api.storage("viewer", principal.binding), "1", ex=2)
        self.assertRaises(frappe.PermissionError, api.read, self.facility)
        frappe.db.sql(
            "update `tabSessions` set lastupdate='2001-01-01' where sid=%s", hash_sid(frappe.session.sid)
        )
        self.assertRaises(frappe.PermissionError, api.launch, self.facility)

    def test_invalid_settings(self):
        settings = frappe.get_single(acl.SIMULATION)
        for key, value in (
            ("certificate_minutes", 4),
            ("viewer_seconds", 0),
            ("certificate_mode", "Disabled"),
            ("simulated_sources", 5),
            ("demo_enabled", 0),
        ):
            self.assertFalse(api.enabled(frappe._dict(settings.as_dict()).update({key: value})))
        with patch.dict(frappe.conf, riayati_local_viewer=0):
            self.assertRaises(frappe.PermissionError, api.launch, self.facility)
        with patch.object(protocol, "supported", return_value=False):
            self.assertFalse(api.available()["available"])

    def test_cannot_substitute_facility_or_practitioner(self):
        self.assertRaises(frappe.PermissionError, api.launch, "other")
        api.launch(self.facility)
        frappe.db.set_value(acl.GRANT, self.grant, "enabled", 0)
        self.assertRaises(frappe.PermissionError, api.read, self.facility)
        frappe.set_user("Guest")
        self.assertFalse(api.available()["available"])
        self.assertRaises(frappe.PermissionError, api.read, self.facility)


if __name__ == "__main__":
    run()
