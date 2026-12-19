"""Versioned, reproducible examples. No user-defined patient inputs."""

from dataclasses import replace
from hashlib import sha256

from .adt import Coding, Snapshot

CASES = (
    "standard",
    "passport",
    "gcc",
    "outpatient",
    "missing_identity",
    "missing_provider",
    "missing_consent",
    "invalid_identity",
    "inconsistent",
    "unsupported_code",
    "dental",
    "diagnosis",
)
# Running the same batch twice must never advance a pending retry.
DEMO = (
    ("A04", "standard", "success"),
    ("A08", "standard", "success"),
    ("A04", "outpatient", "reject"),
    ("A04", "missing_identity", "success"),
    ("A04", "missing_provider", "success"),
    ("A04", "passport", "recover"),
)


def snapshot(facility, event, case, series, scenario):
    """A04 and A08 in a series describe the same fictitious current visit."""
    if case not in CASES:
        raise ValueError("case")
    suffix = sha256(f"{facility}/{series}/{case}/{scenario}".encode()).hexdigest()[:11].upper()
    mrn, visit = "M" + suffix, "V" + suffix
    admit = "202501010900"
    base = Snapshot(
        event=event,
        facility=facility,
        mrn=mrn,
        visit=visit,
        visit_facility=facility,
        visit_mrn=mrn,
        visit_provider="SIM-DENT-01",
        identity_kind="Emirates ID",
        identifier="784200000000000",
        family="افتراضي",
        given="تجريبي" if event == "A04" else "تجريبي مصحح",
        birth="20000101",
        sex="U",
        street="Simulation | Block A & B",
        city="Dubai",
        state="Dubai",
        country="ARE",
        email="simulation@example.invalid",
        language=("ara", "Arabic"),
        decision="in",
        consent_visit=visit,
        provider="SIM-DENT-01",
        physician_family="Example",
        authority="DHA",
        specialty="General",
        admitted=admit,
        reason="Demo visit",
    )
    variants = {
        "standard": {},
        "passport": dict(
            identity_kind="Passport",
            identifier="DEMO12345",
            family="Example",
            given="Demo" if event == "A04" else "Demo Corrected",
            language=("eng", "English"),
        ),
        "gcc": dict(
            identity_kind="GCC",
            identifier="DEMO123",
            mother="Example",
            nationality=("ARE", "United Arab Emirates"),
            decision="out",
        ),
        "outpatient": dict(
            kin=("Example", "Parent", "MTH", "kin@example.invalid"),
            allergies=(
                Coding("SIM-SCT", "Demo allergen", "SCT", allergen_type=("EA", "Environmental Allergy")),
            ),
            procedures=(Coding("SIM-C4", "Demo procedure", "C4", performed=admit, action="A"),),
        ),
        "missing_identity": dict(identifier=""),
        "invalid_identity": dict(identifier="BAD"),
        "missing_provider": dict(provider="", visit_provider=""),
        "missing_consent": dict(decision=""),
        "inconsistent": dict(visit_mrn="OTHER"),
        "unsupported_code": dict(
            procedures=(Coding("SIM-OTHER", "Demo", "OTHER", performed=admit, action="A"),)
        ),
        "dental": dict(
            procedures=(Coding("SIM-CDT", "Demo dental", "CDT", dental=True, performed=admit, action="A"),)
        ),
        "diagnosis": dict(
            diagnoses=(Coding("SIM-I10C", "Demo diagnosis", "I10C", diagnosis_type="Primary"),)
        ),
    }
    return replace(base, **variants[case])
