"""Private simulation dialect. Receipt does not establish downstream processing."""

import re
from dataclasses import dataclass
from uuid import uuid4

from .adt import DELIMITERS, EVENTS, segment, timestamp, valid_date

# MSA and ERR values here are deterministic simulator choices, never remote observations.
ERRORS = {
    "error": ("AE", "APP", ""),
    "reject": ("AR", "REJECT", ""),
    "required": ("AE", "REQUIRED", "PID^1^5"),
    "invalid": ("AE", "IDENTIFIER", "PID^1^3"),
    "duplicate": ("AR", "DUPLICATE", "MSH^1^10"),
}
SCENARIOS = ("success", *ERRORS, "timeout", "temporary", "malformed", "mismatch", "recover")


@dataclass(frozen=True)
class Outcome:
    reason: str
    ack: str = ""
    temporary: bool = False


def receive(raw: str, event: str, control: str) -> Outcome:
    """Only accept our bounded MSH/MSA[/ERR] response. Never propagate untrusted text."""
    malformed = Outcome("malformed")
    if not isinstance(raw, str) or len(raw) > 2048 or not raw.endswith("\r") or "\n" in raw:
        return malformed
    rows = [row.split("|") for row in raw[:-1].split("\r")]
    if len(rows) not in (2, 3):
        return malformed
    header, msa = rows[:2]
    if (
        event not in (*EVENTS, "R01")
        or len(header) != 12
        or header[:3] != ["MSH", DELIMITERS, "SIMULATOR"]
        or any(header[i] for i in (3, 4, 5, 7))
        or header[8] != "ACK^" + event + "^ACK"
        or header[10:] != ["T", "2.5.1"]
        or not valid_date(header[6], "%Y%m%d%H%M")
        or not re.fullmatch(r"[A-Z0-9]{1,20}", header[9])
        or len(msa) != 3
        or msa[0] != "MSA"
        or not re.fullmatch(r"[A-Z0-9]{1,20}", msa[2])
    ):
        return malformed
    if msa[2] != control:
        return Outcome("mismatch")
    if msa[1] == "AA" and len(rows) == 2:
        return Outcome("success", "AA")
    if len(rows) == 3:
        for reason, (code, detail, location) in ERRORS.items():
            if msa[1] == code and rows[2] == ["ERR", "", location, detail + "^Simulation^LOCAL", "E"]:
                return Outcome(reason, code)
    return malformed


def simulate(wire, scenario, attempt, at):
    """Exactly one in-memory exchange per invocation. No callbacks or automatic retries."""
    if scenario not in SCENARIOS or not wire.endswith("\r"):
        return Outcome("malformed")
    header = wire.split("\r", 1)[0].split("|")
    if len(header) != 18 or header[:3] != ["MSH", DELIMITERS, "OFFLINE"] or header[10:12] != ["T", "2.5.1"]:
        return Outcome("malformed")
    event = next((e for e in EVENTS if header[8] == f"ADT^{e}^ADT_A01"), None)
    if header[8] == "ORU^R01^ORU_R01":
        event = "R01"
    if not event or not re.fullmatch(r"[A-Z0-9]{1,20}", header[9]):
        return Outcome("malformed")
    control = header[9]
    if scenario == "recover":
        scenario = "timeout" if attempt == 1 else "success"
    if scenario in ("timeout", "temporary"):
        return Outcome(scenario, temporary=True)
    response = segment(
        "MSH",
        {
            2: DELIMITERS,
            3: "SIMULATOR",
            7: timestamp(at),
            9: "ACK^" + event + "^ACK",
            10: uuid4().hex[:20].upper(),
            11: "T",
            12: "2.5.1",
        },
    )
    code, error, location = ERRORS.get(scenario, ("AA", "", ""))
    response += segment("MSA", {1: code, 2: "OTHER" if scenario == "mismatch" else control})
    if error:
        response += segment("ERR", {2: location, 3: error + "^Simulation^LOCAL", 4: "E"})
    return receive("MSH\r" if scenario == "malformed" else response, event, control)
