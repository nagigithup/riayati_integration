"""Offline examples for the synthetic profile. No site, jobs or network."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime

from riayati_integration.hl7 import ack, adt, synthetic

AT = datetime(2026, 1, 31, 21, 4, tzinfo=UTC)
CONTROL = "SIMULATION1"


class SyntheticADT(unittest.TestCase):
    def example(self, case="standard", event="A04"):
        return synthetic.snapshot("SIM-01", event, case, 1, "success")

    def test_snapshot(self):
        for event in adt.EVENTS:
            with self.subTest(event=event):
                result = adt.build(self.example(event=event), CONTROL, AT)
                self.assertFalse(result.findings)
                self.assertTrue(result.wire.endswith("\r"))
                self.assertNotIn("\n", result.wire)
                rows = {r[:3]: r.split("|") for r in result.wire[:-1].split("\r")}
                self.assertEqual(rows["MSH"][6], "202602010104")
                self.assertEqual(rows["MSH"][8:12], [f"ADT^{event}^ADT_A01", CONTROL, "T", "2.5.1"])
                self.assertEqual(rows["MSH"][17], "UNICODE UTF-8")
                self.assertEqual(rows["EVN"][1], event)
                self.assertEqual(len(rows["PID"][3].split("~")), 2)
                self.assertIn("افتراضي", rows["PID"][5])
                self.assertIn("\\F\\", rows["PID"][11])
                self.assertEqual(rows["PD1"][11], "0^Global OptIn")
                self.assertEqual(rows["PV1"][7].split("^")[8], "DHA")
                self.assertTrue(rows["PV1"][19].endswith("^^^SIM-01"))
                self.assertEqual(rows["PV1"][44], "202501010900")

    def test_optional_fields(self):
        for case, text in (("gcc", "^^^GCC^GCCID"), ("passport", "^^^INTNL^PPN")):
            self.assertIn(text, adt.build(self.example(case), CONTROL, AT).wire)
        wire = adt.build(self.example("outpatient"), CONTROL, AT).wire
        self.assertEqual(
            [r[:3] for r in wire[:-1].split("\r")],
            ["MSH", "EVN", "PID", "PD1", "NK1", "PV1", "PV2", "AL1", "PR1"],
        )
        self.assertNotIn("NK1|", adt.build(self.example(), CONTROL, AT).wire)

    def test_negative_examples(self):
        fields = {
            "missing_identity": "PID-3",
            "invalid_identity": "PID-3",
            "missing_provider": "PV1-7",
            "missing_consent": "PD1-11",
            "inconsistent": "PID-3.1",
            "unsupported_code": "PR1-3.3",
            "dental": "PR1-3",
            "diagnosis": "DG1-6",
        }
        for case, ref in fields.items():
            with self.subTest(case=case):
                result = adt.build(self.example(case), CONTROL, AT)
                self.assertFalse(result.wire)
                self.assertIn(ref, [i["ref"] for i in result.findings])

    def test_rejects_invalid_source_values(self):
        for updates in (
            dict(event="A31"),
            dict(version="unknown"),
            dict(facility=""),
            dict(birth="20250229"),
            dict(given="x" * 31),
            dict(street="a\rPID|bad"),
            dict(visit_facility="SIM-02"),
            dict(consent_visit="OTHER"),
            dict(authority="unknown"),
        ):
            self.assertFalse(adt.build(replace(self.example(), **updates), CONTROL, AT).wire)
        self.assertFalse(adt.build(self.example(), CONTROL, AT.replace(tzinfo=None)).wire)
        self.assertFalse(adt.build(self.example(), CONTROL * 2, AT).wire)

    def test_synthetic_responses(self):
        wire = adt.build(self.example(), CONTROL, AT).wire
        for scenario, code in (
            ("success", "AA"),
            ("error", "AE"),
            ("reject", "AR"),
            ("required", "AE"),
            ("invalid", "AE"),
            ("duplicate", "AR"),
        ):
            self.assertEqual(ack.simulate(wire, scenario, 1, AT), ack.Outcome(scenario, code))
        for scenario in ("malformed", "mismatch", "timeout", "temporary"):
            outcome = ack.simulate(wire, scenario, 1, AT)
            self.assertEqual(outcome.reason, scenario)
            self.assertFalse(outcome.ack)
            self.assertEqual(outcome.temporary, scenario in ("timeout", "temporary"))
        self.assertTrue(ack.simulate(wire, "recover", 1, AT).temporary)
        self.assertEqual(ack.simulate(wire, "recover", 2, AT).ack, "AA")

    def test_strict_acknowledgement(self):
        wire = adt.build(self.example(), CONTROL, AT).wire
        header = "MSH|^~\\&|SIMULATOR||||202602010104||ACK^A04^ACK|ABC|T|2.5.1\r"
        receipt = header + "MSA|AA|" + CONTROL + "\r"
        error = header + "MSA|AE|" + CONTROL + "\rERR||PID^1^3|IDENTIFIER^Simulation^LOCAL|E\r"
        self.assertEqual(ack.receive(receipt, "A04", CONTROL), ack.Outcome("success", "AA"))
        self.assertEqual(ack.receive(error, "A04", CONTROL), ack.Outcome("invalid", "AE"))
        for malformed in (
            header,
            receipt + receipt,
            receipt.replace("AA", "ZZ"),
            receipt.replace("|T|", "|P|"),
            receipt.replace("A04", "A08"),
            receipt.replace("^A04^ACK", "^A04"),
            receipt.replace("||||", "|x|||"),
            error.replace("|E\r", "\r"),
            error.replace("LOCAL", "OTHER"),
            receipt[:-1],
            receipt + "\n",
        ):
            self.assertEqual(ack.receive(malformed, "A04", CONTROL), ack.Outcome("malformed"))
        self.assertEqual(ack.simulate(wire.replace("|T|", "|P|"), "success", 1, AT), ack.Outcome("malformed"))

    def test_field_boundaries(self):
        src = self.example("outpatient")
        valid = replace(
            src, birth="20000229", given="x" * 30, allergies=src.allergies * 2, procedures=src.procedures * 2
        )
        wire = adt.build(valid, CONTROL, AT).wire
        for marker in ("AL1|2|", "PR1|2|", "20000229"):
            self.assertIn(marker, wire)
        for updates in (
            dict(given="x" * 28 + "|"),
            dict(kin=("", "", "MTH", "")),
            dict(admitted="202302290900"),
        ):
            self.assertFalse(adt.build(replace(valid, **updates), CONTROL, AT).wire)
