"""Run separately with hl7==0.6.1 and hl7apy==1.3.5. Optional argument writes synthetic examples."""

import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import hl7
from hl7apy.parser import parse_message

from riayati_integration.hl7 import ack, adt, synthetic

AT = datetime(2026, 1, 31, 21, 4, 59, tzinfo=UTC)
# One-based field numbers and limits independently transcribed from the ADT register.
FIELDS = {
    "MSH": {1: 1, 2: 4, 3: 227, 4: 227, 7: 26, 9: 15, 10: 20, 11: 3, 12: 60, 18: 16},
    "EVN": {1: 3, 2: 26},
    "PID": {1: 4, 3: 250, 5: 100, 7: 26, 8: 1, 11: 250, 13: 250, 15: 250},
    "PD1": {11: 250},
    "NK1": {1: 4, 2: 250, 3: 250, 5: 250},
    "PV1": {2: 1, 3: 80, 7: 250, 19: 250, 44: 26},
    "PV2": {3: 250},
    "AL1": {1: 4, 2: 250, 3: 250},
    "PR1": {1: 4, 3: 250, 5: 26, 20: 20},
}


def check(wire, structure):
    assert wire.endswith("\r") and "\n" not in wire
    parsed = parse_message(wire)
    assert parsed.name == structure and parsed.version == "2.5.1" and parsed.validate()
    data = hl7.parse(wire.encode("utf-8"))
    assert data["MSH.F11"] == "T" and data["MSH.F12"] == "2.5.1"
    return data


def verify(directory=None):
    pairs = {}
    ids = set()
    for event in ("A04", "A08"):
        for case in ("standard", "passport", "gcc", "outpatient"):
            src = synthetic.snapshot("SIM-01", event, case, 11, "success")
            key = f"{len(ids) + 1:020d}"
            ids.add(key)
            wire = adt.build(src, key, AT).wire
            data = check(wire, "ADT_A01")
            expected = list(FIELDS) if case == "outpatient" else ["MSH", "EVN", "PID", "PD1", "PV1", "PV2"]
            assert [str(row[0]) for row in data] == expected
            for name in expected:
                for pos, maximum in FIELDS[name].items():
                    assert 0 < len(str(data[name][0][pos])) <= maximum
            assert str(data["MSH"][0][9]) == f"ADT^{event}^ADT_A01"
            assert data["MSH.F10"] == key and data["MSH.F18"] == "UNICODE UTF-8"
            assert data["MSH.F7"] == data["EVN.F2"] == "202602010104" and data["EVN.F1"] == event
            assert data["PID.F5.R1.C1"] == src.family and data["PID.F5.R1.C2"] == src.given
            assert data["PID.F11.R1.C1"] == src.street and data["PID.F13.R1.C4"] == src.email
            assert data["PID.F7"] == "20000101" and data["PID.F8"] == "U"
            assert data["PID.F15"] == src.language[0]
            assert data["PV1.F2"] == "O" and data["PV1.F7"] == "SIM-DENT-01" and data["PV1.F7.R1.C9"] == "DHA"
            assert data["PV1.F44"] == "202501010900" and data["PV2.F3"] == "Demo visit"
            assert data["PV1.F19.R1.C4"] == data["MSH.F4"] == data["PV1.F3.R1.C4"] == "SIM-01"
            assert str(data["PID"][0][3]).split("~") == [
                src.mrn + "^^^SIM-01^MRN",
                src.identifier + "^^^" + {"gcc": "GCC^GCCID", "passport": "INTNL^PPN"}.get(case, "ICA^EID"),
            ]
            assert data["PV1.F19"] == src.visit
            if event == "A04":
                pairs[case] = (src.mrn, src.visit, src.given)
            else:
                assert pairs[case][:2] == (src.mrn, src.visit) and pairs[case][2] != src.given
            assert data["PD1.F11"] == ("1" if case == "gcc" else "0")
            if case == "gcc":
                assert data["PID.F6"] == "Example" and data["PID.F28"] == "ARE"
            if case == "outpatient":
                assert data["NK1.F3"] == "MTH" and data["AL1.F3.R1.C3"] == "SCT"
                assert (
                    data["PR1.F3.R1.C3"] == "C4"
                    and data["PR1.F20"] == "A"
                    and data["PR1.F5"] == "202501010900"
                )
            name = f"{event}-{case}"
            if directory:
                (directory / (name + ".hl7")).write_bytes(wire.encode())
            for scenario, code in (
                ("success", "AA"),
                ("error", "AE"),
                ("reject", "AR"),
                ("required", "AE"),
                ("invalid", "AE"),
                ("duplicate", "AR"),
            ):
                with patch.object(ack, "receive", wraps=ack.receive) as capture:
                    assert ack.simulate(wire, scenario, 1, AT).ack == code
                raw = capture.call_args.args[0]
                reply = check(raw, "ACK")
                assert reply["MSA.F1"] == code and reply["MSA.F2"] == key and reply["MSH.F9.R1.C2"] == event
                assert reply["MSH.F10"] not in ids and len(reply["MSH.F10"]) == 20
                ids.add(reply["MSH.F10"])
                if code != "AA":
                    assert reply["ERR.F3"] and reply["ERR.F4"] == "E"
                if directory and (
                    (case == "standard" and scenario == "success")
                    or (case == "outpatient" and scenario in ("reject", "invalid"))
                ):
                    (directory / (name + "-" + code + ".hl7")).write_bytes(raw.encode())
            print(name, "ADT and six ACKs PASS")
    escaped = replace(src, street="|^~\\&")
    assert check(adt.build(escaped, "ESCAPE", AT).wire, "ADT_A01")["PID.F11.R1.C1"] == escaped.street
    for event in ("A04", "A08"):
        assert bool(adt.build(replace(src, event=event, reason=""), "PV2", AT).wire) == (event == "A04")
        diagnosis = synthetic.snapshot("SIM-01", event, "diagnosis", 1, "success")
        for value in ("Primary", "Secondary", "P", ""):
            result = adt.build(
                replace(diagnosis, diagnoses=(replace(diagnosis.diagnoses[0], diagnosis_type=value),)),
                "BLOCK",
                AT,
            )
            assert not result.wire and {"ref": "DG1-6", "reason": "diagnosis"} in result.findings
        for attr in (
            "mrn",
            "visit",
            "birth",
            "street",
            "city",
            "sex",
            "country",
            "family",
            "given",
            "provider",
            "admitted",
            "decision",
            "identifier",
            "email",
            "specialty",
            "physician_family",
        ):
            assert not adt.build(replace(src, event=event, **{attr: ""}), "ABSENT", AT).wire
    print("Escaping, PV2, DG1-6 and omissions PASS")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
