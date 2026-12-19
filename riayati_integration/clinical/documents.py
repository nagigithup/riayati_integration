"""Normalized, closed training examples. Local content never enters the ORU encoder."""

from dataclasses import dataclass
from datetime import date, timedelta

from .model import Report


@dataclass(frozen=True, repr=False)
class Entry:
    section: str
    key: str
    role: str
    category: str = ""
    quantity: str = ""
    unit: str = ""
    reference: str = ""
    status: str = ""
    order: str = ""
    tooth: str = ""
    surface: str = ""


def compose(report: Report):
    day = date.fromisoformat(report.admitted[:8])
    entries = (
        Entry("encounter", "gp", "consultation"),
        Entry("diagnoses", "assessment", "primary", "Diagnosis"),
        Entry("diagnoses", "sensitivity", "secondary", "Diagnosis"),
        Entry(
            "vitals",
            "pulse",
            "measurement",
            "Vital sign",
            report.result.value,
            report.result.unit,
            f"{report.result.low}–{report.result.high}",
            report.status,
        ),
        Entry("laboratory", "panel", "order", order="SIM-LAB-01"),
        Entry(
            "laboratory",
            "analyte",
            "result",
            "Laboratory",
            ("93", "93", "92")[report.version - 1],
            "mg/dL",
            "70–110",
            report.status,
            "SIM-LAB-01",
        ),
        Entry("radiology", "imaging", "report", status="Final", order="SIM-RAD-01"),
        Entry(
            "medications",
            "medication",
            "prescription",
            "Medication",
            "1",
            "tablet",
            status="Active",
            order="SIM-RX-01",
        ),
        Entry("allergies", "pollen", "reaction", "Allergy"),
        Entry("procedures", "exam", "performed", "Procedure"),
        Entry("dental", "sealant", "planned", "Dental procedure", tooth="16", surface="O"),
        Entry("notes", "note", "review"),
        Entry("referral", "specialist", "referral"),
        Entry("follow_up", "review", "target", quantity=(day + timedelta(days=7)).isoformat()),
    )
    return entries


def valid(report, entries):
    """Allow only the complete, revision-specific synthetic template."""
    return (
        not report.validate().findings
        and entries == compose(report)
        and len({entry.section for entry in entries}) == 12
        and {entry.order for entry in entries if entry.role == "order"}
        == {entry.order for entry in entries if entry.role == "result"}
    )
