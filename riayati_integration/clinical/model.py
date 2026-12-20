"""Offline training documents. Only the vital observation has a wire projection."""

from dataclasses import dataclass, replace
from datetime import datetime
from hashlib import sha256
import re

from ..hl7 import adt, synthetic

VERSION = "RYT-HIE-ICD-002/4.2"
REVISION = "vital-sim-1"
CASES = ("pulse_preliminary", "pulse_final", "pulse_corrected")
STATES = ("Preliminary", "Final", "Corrected")
PULSES = ("74", "74", "72")
IDENTIFIER = "784200000000000"
MRN = "SIMMRN01"
VISIT = "SIMVISIT01"
PROVIDER = "SIM-GP-01"


@dataclass(frozen=True, repr=False)
class Observation:
    key: str
    value: str
    unit: str
    low: int
    high: int
    measured: str

    def valid(self):
        return (
            self.key == "pulse"
            and self.unit == "bpm"
            and bool(re.fullmatch("[1-9][0-9]{0,2}", self.value))
            and 0 < self.low < self.high
            and adt.valid_date(self.measured, "%Y%m%d%H%M")
        )


@dataclass(frozen=True, repr=False)
class Report:
    facility: str
    version: int
    status: str
    visit: str
    mrn: str
    provider: str
    admitted: str
    result: Observation
    code: str
    edition: str

    def validate(self, source=None):
        issues = adt.Result()
        if self.version not in (1, 2, 3) or self.status != STATES[self.version - 1]:
            issues.issue("OBX-11", "revision")
        expected = (VISIT, MRN, PROVIDER) if source is None else (source.visit, source.mrn, source.provider)
        if (self.visit, self.mrn, self.provider) != expected or (
            source and (source.facility, source.admitted) != (self.facility, self.admitted)
        ):
            issues.issue("PV1-19", "relationship")
        if self.code != "8867-4" or not self.edition:
            issues.issue("OBX-3", "terminology")
        if not self.result.valid():
            issues.issue("OBX-5", "measurement")
        if not adt.valid_date(self.admitted, "%Y%m%d%H%M") or self.result.measured < self.admitted:
            issues.issue("OBX-14", "date")
        return issues


def build(doc: Report, series: int, control: str, at: datetime, *, source: adt.Snapshot | None = None):
    out = doc.validate(source)
    if out.findings:
        return out
    # Share the bounded synthetic demographics and PV1 encoder. No ADT-only segments.
    base = source if source else admission(doc, series)
    shared = adt.build(base, control, at)
    if shared.findings:
        return shared
    sent = adt.timestamp(at)
    if doc.result.measured > sent:
        out.issue("OBX-14", "date")
        return out
    parts = {r[:3]: r + "\r" for r in shared.wire.strip("\r").split("\r")}
    order = sha256(f"{doc.facility}/{doc.visit}/{series}".encode()).hexdigest()[:14].upper()
    test = doc.code + "^Heart Rate^LOINC"
    status = doc.status[0]
    out.wire = "".join(
        [
            parts["MSH"].replace("ADT^A04^ADT_A01", "ORU^R01^ORU_R01"),
            parts["PID"],
            parts["PV1"],
            adt.segment("ORC", {1: "RE", 2: "P" + order, 3: "F" + order, 28: "N^Normal", 29: "OBS"}),
            adt.segment(
                "OBR",
                {
                    1: "1",
                    2: "P" + order,
                    3: "F" + order,
                    4: test,
                    7: doc.result.measured,
                    22: sent,
                    25: status,
                },
            ),
            adt.segment(
                "OBX",
                {
                    1: "1",
                    2: "NM",
                    3: test,
                    5: doc.result.value,
                    6: "bpm^Beats per minute",
                    7: f"{doc.result.low}-{doc.result.high}",
                    11: status,
                    14: doc.result.measured,
                },
            ),
        ]
    )
    return out


def admission(doc: Report, series: int):
    return replace(
        synthetic.snapshot(doc.facility, "A04", "standard", series, "success"),
        identifier=IDENTIFIER,
        visit=doc.visit,
        consent_visit=doc.visit,
        mrn=doc.mrn,
        visit_mrn=doc.mrn,
        provider=doc.provider,
        visit_provider=doc.provider,
        admitted=doc.admitted,
    )
