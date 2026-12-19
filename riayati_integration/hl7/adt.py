"""Bounded outpatient snapshot profile. No Frappe, database or I/O dependencies."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from ..rules import normalize

VERSION = "RYT-HIE-ICD-001/4.2"
REVISION = "outpatient-sim-1"
EVENTS = ("A04", "A08")
ZONE = ZoneInfo("Asia/Dubai")
DELIMITERS = r"^~\&"
ESCAPES = dict(zip("|" + DELIMITERS, ("F", "S", "R", "E", "T"), strict=True))
IDENTITIES = {"Emirates ID": ("ICA", "EID"), "Passport": ("INTNL", "PPN"), "GCC": ("GCC", "GCCID")}
DECISIONS = {"in": ("0", "Global OptIn"), "out": ("1", "Global OptOut")}


@dataclass(frozen=True, repr=False)
class Coding:
    key: str
    text: str
    system: str
    dental: bool = False
    numbering_confirmed: bool = False
    performed: str = ""
    allergen_type: tuple[str, str] = ("", "")
    diagnosis_type: str = ""
    action: str = ""


@dataclass(frozen=True, repr=False)
class Snapshot:
    event: str
    facility: str
    mrn: str
    visit: str
    visit_facility: str
    visit_mrn: str
    visit_provider: str
    identity_kind: str
    identifier: str
    family: str
    given: str
    birth: str
    sex: str
    street: str
    city: str
    state: str
    country: str
    email: str
    language: tuple[str, str]
    decision: str
    consent_visit: str
    provider: str
    physician_family: str
    authority: str
    specialty: str
    admitted: str
    reason: str = ""
    mother: str = ""
    nationality: tuple[str, str] = ("", "")
    kin: tuple[str, str, str, str] | None = None
    diagnoses: tuple[Coding, ...] = ()
    procedures: tuple[Coding, ...] = ()
    allergies: tuple[Coding, ...] = ()
    version: str = VERSION


@dataclass
class Result:
    # Text is returned to a separate authorized preview only. Never include it in repr.
    wire: str = field(default="", repr=False)
    findings: list[dict] = field(default_factory=list)

    def issue(self, ref, reason):
        item = {"ref": ref, "reason": reason}
        if item not in self.findings:
            self.findings.append(item)


def timestamp(at):
    if at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("timezone")
    return at.astimezone(ZONE).strftime("%Y%m%d%H%M")


def escape(value):
    return "".join("\\" + ESCAPES[c] + "\\" if c in ESCAPES else c for c in value)


def segment(name, fields):
    # Values have already been escaped at the leaf. MSH-1 is the separator itself.
    first = 2 if name == "MSH" else 1
    return name + "|" + "|".join(fields.get(i, "") for i in range(first, max(fields) + 1)) + "\r"


def valid_date(value, fmt):
    try:
        return datetime.strptime(value, fmt).strftime(fmt) == value
    except (ValueError, TypeError):
        return False


def build(s: Snapshot, control: str, at: datetime) -> Result:
    """Build a complete artifact or return only field references and reason keys."""
    out = Result()
    issue = out.issue
    if s.version != VERSION or s.event not in EVENTS:
        issue("MSH-9", "profile")
        return out
    try:
        sent = timestamp(at)
    except (ValueError, TypeError, AttributeError):
        issue("MSH-7", "date")
        return out

    def atom(ref, value, limit, required=True):
        if not isinstance(value, str) or not value.strip():
            if required:
                issue(ref, "required")
            return ""
        if value.strip() == '""' or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", value):
            issue(ref, "format")
            return ""
        encoded = escape(value)
        if len(encoded) > limit:
            issue(ref, "length")
        return encoded

    def composite(ref, values, maximum=250):
        parts = [atom(f"{ref}.{pos}", v, limit) if limit else "" for pos, (v, limit) in enumerate(values, 1)]
        encoded = "^".join(parts).rstrip("^")
        if len(encoded) > maximum:
            issue(ref, "length")
        return encoded

    gap = ("", 0)
    if not re.fullmatch(r"SIM-[A-Z0-9-]{1,11}", s.facility or ""):
        issue("MSH-4", "facility")
    if not re.fullmatch(r"[A-Z0-9]{1,20}", control or ""):
        issue("MSH-10", "identifier")
    if s.visit_facility != s.facility:
        issue("PV1-19.4", "relationship")
    if s.visit_mrn != s.mrn:
        issue("PID-3.1", "relationship")
    if s.visit_provider != s.provider:
        issue("PV1-7.1", "relationship")
    if not s.provider or s.authority not in ("MOHAP", "DHA", "DOH"):
        issue("PV1-7", "provider")
    for ref, value in (("PID-3.1", s.mrn), ("PV1-19.1", s.visit), ("PV1-7.1", s.provider)):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", value or ""):
            issue(ref, "identifier")
    if not valid_date(s.birth, "%Y%m%d") or s.birth > sent[:8]:
        issue("PID-7", "date")
    if (
        not valid_date(s.admitted, "%Y%m%d%H%M")
        or s.admitted > sent
        or (valid_date(s.birth, "%Y%m%d") and s.admitted[:8] < s.birth)
    ):
        issue("PV1-44", "date")
    if s.sex not in ("M", "F", "O", "U"):
        issue("PID-8", "terminology")
    if s.country != "ARE" or s.state != "Dubai":
        issue("PID-11", "terminology")
    if s.language not in (("ara", "Arabic"), ("eng", "English")):
        issue("PID-15", "terminology")
    if s.decision not in DECISIONS or s.consent_visit != s.visit:
        issue("PD1-11", "consent")
    if not re.fullmatch(r"[a-z0-9.-]+@example\.invalid", s.email or ""):
        issue("PID-13.4", "format")

    parts = [
        segment(
            "MSH",
            {
                2: DELIMITERS,
                3: "OFFLINE",
                4: atom("MSH-4", s.facility, 227),
                7: sent,
                9: f"ADT^{s.event}^ADT_A01",
                10: atom("MSH-10", control, 20),
                11: "T",
                12: "2.5.1",
                18: "UNICODE UTF-8",
            },
        ),
        segment("EVN", {1: s.event, 2: sent}),
    ]

    ids = [composite("PID-3", [(s.mrn, 15), gap, gap, (s.facility, 20), ("MRN", 5)])]
    try:
        authority, kind = IDENTITIES[s.identity_kind]
        identifier = normalize(s.identity_kind, s.identifier)
        ids.append(composite("PID-3", [(identifier, 15), gap, gap, (authority, 20), (kind, 5)]))
    except (KeyError, ValueError):
        issue("PID-3", "identity")
    pid = {
        1: "1",
        3: "~".join(ids),
        5: composite("PID-5", [(s.family, 194), (s.given, 30)], 100),
        7: atom("PID-7", s.birth, 26),
        8: atom("PID-8", s.sex, 1),
        11: composite("PID-11", [(s.street, 184), gap, (s.city, 50), (s.state, 50), gap, (s.country, 3)]),
        13: composite("PID-13", [gap, ("NET", 3), ("Internet", 8), (s.email, 199)]),
        15: composite("PID-15", [(s.language[0], 20), (s.language[1], 199)]),
    }
    if s.identity_kind == "GCC" or s.mother:
        pid[6] = composite("PID-6", [(s.mother, 194)])
    if s.identity_kind == "GCC" or any(s.nationality):
        pid[28] = composite("PID-28", [(s.nationality[0], 20), (s.nationality[1], 199)])
    parts.append(segment("PID", pid))
    if s.decision in DECISIONS:
        parts.append(segment("PD1", {11: "^".join(DECISIONS[s.decision])}))
    if s.kin is not None:
        family, given, relation, email = s.kin
        if relation != "MTH":
            issue("NK1-3.1", "terminology")
        if not re.fullmatch(r"[a-z0-9.-]+@example\.invalid", email or ""):
            issue("NK1-5.4", "format")
        parts.append(
            segment(
                "NK1",
                {
                    1: "1",
                    2: composite("NK1-2", [(family, 194), (given, 30)]),
                    3: composite("NK1-3", [(relation, 20), ("Mother", 199)]),
                    5: composite("NK1-5", [gap, ("NET", 3), ("Internet", 8), (email, 199)]),
                },
            )
        )
    parts.append(
        segment(
            "PV1",
            {
                2: "O",
                3: composite("PV1-3", [(s.specialty, 20), gap, gap, (s.facility, 227)], 80),
                7: composite(
                    "PV1-7", [(s.provider, 15), (s.physician_family, 194), *([gap] * 6), (s.authority, 227)]
                ),
                19: composite("PV1-19", [(s.visit, 15), gap, gap, (s.visit_facility, 227)]),
                44: atom("PV1-44", s.admitted, 26),
            },
        )
    )
    if s.reason or s.event == "A08":
        parts.append(segment("PV2", {3: composite("PV2-3", [(s.reason, 20)])}))

    # Standard ADT_A01 order. Local synthetic code markers are never clinical terminology.
    for seg, rows in (("AL1", s.allergies), ("DG1", s.diagnoses), ("PR1", s.procedures)):
        for n, row in enumerate(rows, 1):
            expected = {"AL1": "SCT", "DG1": "I10C", "PR1": "CDT" if row.dental else "C4"}[seg]
            ref = seg + "-3"
            if row.system != expected or row.key != "SIM-" + expected:
                issue(ref + ".3", "terminology")
            if row.dental and not row.numbering_confirmed:
                issue(ref, "numbering")
            limits = (100, 20, 199) if seg == "AL1" else (20, 199, 20)
            values = zip((row.key, row.text, row.system), limits, strict=True)
            fields = {1: atom(seg + "-1", str(n), 4), 3: composite(ref, values)}
            if seg == "AL1":
                if row.allergen_type != ("EA", "Environmental Allergy"):
                    issue("AL1-2", "terminology")
                fields[2] = composite("AL1-2", [(row.allergen_type[0], 20), (row.allergen_type[1], 199)])
            elif seg == "DG1":
                # p39 IS(2) conflicts with p40. Do not invent a two-letter classification.
                fields[6] = atom("DG1-6", row.diagnosis_type, 2)
                issue("DG1-6", "diagnosis")
            else:
                if (
                    not valid_date(row.performed, "%Y%m%d%H%M")
                    or not valid_date(s.admitted, "%Y%m%d%H%M")
                    or not s.admitted <= row.performed <= sent
                ):
                    issue("PR1-5", "date")
                if row.action != "A":
                    issue("PR1-20", "terminology")
                fields.update({5: atom("PR1-5", row.performed, 26), 20: atom("PR1-20", row.action, 20)})
            parts.append(segment(seg, fields))
    if not out.findings:
        out.wire = "".join(parts)
    return out
