"""Render the same stored visit. Never call the prebuilt ADT example factory."""

from frappe.utils import get_time

from ..clinical import model
from ..hl7 import adt
from .source import NAMES, check

CASES = {
    "interactive_first": ("A04", "reject"),
    "interactive_corrected": ("A04", "success"),
    "interactive_update": ("A08", "success"),
    "interactive_result": ("R01", "recover"),
}


def stamp(day, time):
    return day.strftime("%Y%m%d") + get_time(time).strftime("%H%M")


def render(doc, f, at):
    from .api import current

    _, _, _, run, r, s = current(doc.series_no)
    check(
        run.facility == f.name
        and r.gp
        and r.lab
        and CASES[doc.case_key] == (doc.event_code, doc.sim_scenario)
    )
    p = s.patient
    first = doc.case_key == "interactive_first"
    registration = doc.event_code == "A04"
    check(first or r.corrected)
    check(registration or r.updated)
    # A correction stores the previous, verified native field before saving the new value.
    given = r.original if first and r.corrected else p.first_name
    lang = r.previous if registration and r.updated else p.language
    check(given == NAMES[r.language][0 if first else 1] and lang in NAMES)
    v = s.gp_visit
    x = adt.Snapshot(
        event="A04" if doc.event_code == "R01" else doc.event_code,
        facility=f.license_no,
        visit_facility=f.license_no,
        mrn=s.identity.mrn,
        visit_mrn=p.uid,
        visit=v.visit_id,
        identity_kind=s.identity.id_kind,
        identifier=s.identity.identifier,
        family=p.last_name,
        given=given,
        birth=p.dob.strftime("%Y%m%d"),
        sex="O",
        street=s.address.address_line1,
        city=s.address.city,
        state=s.address.state,
        country="ARE",
        email=p.email,
        language={"en": ("eng", "English"), "ar": ("ara", "Arabic")}[lang],
        decision="in",
        consent_visit=v.visit_id,
        provider=s.mapping.license_no,
        visit_provider=s.mapping.license_no,
        physician_family=s.hp.last_name,
        authority=s.mapping.authority,
        specialty=s.mapping.specialty,
        admitted=stamp(s.gp.encounter_date, s.gp.encounter_time),
        reason=s.gp.appointment_type,
    )
    if doc.event_code != "R01":
        return adt.build(x, doc.control_id, at)
    pulse = model.Observation(
        "pulse", str(s.vitals.pulse), "bpm", 60, 100, stamp(s.vitals.signs_date, s.vitals.signs_time)
    )
    report = model.Report(
        x.facility, 2, "Final", x.visit, x.mrn, x.provider, x.admitted, pulse, "8867-4", "ORU 4.2 §4.7.1"
    )
    return model.build(report, run.series_no, doc.control_id, at, source=x)
