"""Additional parser checks with the independent_hl7.py optional dependencies."""

from datetime import UTC, datetime
from unittest.mock import patch

from independent_hl7 import check
from riayati_integration.clinical import model
from riayati_integration.hl7 import ack


def verify():
    at = datetime(2026, 2, 2, 9, tzinfo=UTC)
    orders = set()
    for index, phase in enumerate(("Preliminary", "Final", "Corrected"), 1):
        report = model.Report(
            "SIM-1",
            index,
            phase,
            "SIMVISIT01",
            "SIMMRN01",
            "SIM-GP-01",
            "202602020800",
            model.Observation("pulse", ("74", "74", "72")[index - 1], "bpm", 60, 100, "202602020805"),
            "8867-4",
            "4.2",
        )
        key = f"VITAL{index:015}"
        wire = model.build(report, 1, key, at).wire
        result = check(wire, "ORU_R01")
        assert result["MSH.F10"] == key and result["MSH.F9.R1.C2"] == "R01"
        assert result["PV1.F19"] == "SIMVISIT01" and result["PID.F3"] == "SIMMRN01"
        assert result["ORC.F28"] == "N" and result["ORC.F29"] == "OBS"
        assert result["OBR.F2"] == result["ORC.F2"] and result["OBR.F3"] == result["ORC.F3"]
        orders.add(result["OBR.F2"])
        assert result["OBR.F25"] == result["OBX.F11"] == phase[0]
        assert result["OBX.F3"] == "8867-4" and result["OBX.F3.R1.C3"] == "LOINC"
        assert result["OBX.F5"] == report.result.value and result["OBX.F6"] == "bpm"
        assert result["OBX.F7"] == "60-100" and result["OBX.F14"] == "202602020805"
        with patch.object(ack, "receive", wraps=ack.receive) as capture:
            assert ack.simulate(wire, "success", 1, at).ack == "AA"
        reply = check(capture.call_args.args[0], "ACK")
        assert reply["MSA.F2"] == key and reply["MSH.F9.R1.C2"] == "R01"
        print(phase, "ORU and ACK PASS")
    assert len(orders) == 1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    verify()
