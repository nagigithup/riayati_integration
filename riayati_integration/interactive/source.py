"""Only use native documents created by this presenter on the isolated journey site."""

from datetime import timedelta
from uuid import uuid4
import frappe
from frappe import _
from frappe.utils import add_days, get_datetime, getdate, now_datetime, today

from .. import access as acl
from ..base import require
from ..readiness import Scope
from ..rules import active
from .provision import DRUG, DX, PROCEDURE, LAB, insert

NAMES = {"en": ("Training", "Training One"), "ar": ("تدريب", "تدريب أول")}
PULSES = ("72", "78", "84")
RESULTS = ("4", "6", "8")


def check(condition):
    if not condition:
        acl.deny(acl.RUN)


def read(kind, name, owner=None):
    doc = acl.linked(kind, name, lock=True)
    check(doc.owner == (owner or frappe.session.user) and doc.docstatus != 2)
    return doc


def grant(f, refs, encounter=None):
    return insert(
        acl.CONSENT,
        facility=f.name,
        identity=refs.identity,
        patient=refs.patient,
        encounter=encounter,
        purpose=f.consent_purpose,
        scope=f.consent_scope,
        status="Granted",
        effective_from=today(),
    ).name


def consent(f, r, enc=None):
    key = frappe.db.get_value(
        acl.CONSENT,
        dict(
            facility=f.name,
            patient=r.patient,
            purpose=f.consent_purpose,
            scope=f.consent_scope,
            encounter=enc or ["is", "not set"],
            effective_from=["<=", today()],
        ),
        "name",
        order_by="recorded_at desc, name desc",
        for_update=True,
    )
    check(key)
    decision = acl.linked(acl.CONSENT, key, f.name, lock=True)
    check(
        decision.identity == r.identity
        and decision.status == "Granted"
        and (not decision.expires_on or decision.expires_on >= getdate())
    )
    if enc:
        check(
            Scope(f, None, None, True).consent(frappe._dict(name=enc, patient=r.patient))
            == ("Pass", "Granted")
        )


def provider(f, pin):
    mapping = acl.linked(acl.PROVIDER, pin.provider, f.name, lock=True)
    hp = acl.linked("Healthcare Practitioner", pin.practitioner, lock=True)
    check(
        mapping.authorized
        and active(mapping.valid_from, mapping.valid_until, today())
        and mapping.license_no == ("SIM-GP-03" if pin.coordinator else "SIM-GP-02")
        and mapping.authority == "DHA"
        and mapping.specialty == "General"
        and mapping.practitioner == hp.name
        and hp.user_id == (pin.team["gp"]["user"] if pin.coordinator else frappe.session.user)
        and hp.status == "Active"
        and hp.last_name == "Clinician"
    )
    return hp, mapping


def load(f, pin, run, r):
    hp, mapping = provider(f, pin)
    s = frappe._dict(hp=hp, mapping=mapping)
    if not r.patient:
        return s
    n = run.series_no
    p = s.patient = read("Patient", r.patient)
    acl.source_scope(f, "Patient", p.name)
    check(
        r.language in NAMES
        and p.first_name == NAMES[r.language][int(bool(r.corrected))]
        and p.last_name == f"SIM{n:05}"
        and str(p.dob) == "2000-01-01"
        and p.sex == "Other"
        and p.uid == f"SIMJ{n:05}"
        and p.email == f"training{n}@example.invalid"
        and not p.mobile
        and not p.invite_user
        and p.language == (other(r.language) if r.updated else r.language)
        and p.status == "Active"
    )
    addr = s.address = read("Address", r.address)
    check(
        addr.address_line1 == f"Training Block {n}"
        and addr.city == addr.state == "Dubai"
        and addr.country == "United Arab Emirates"
        and any(x.link_doctype == "Patient" and x.link_name == p.name for x in addr.links)
    )
    if r.identity:
        i = s.identity = acl.linked(acl.IDENTITY, r.identity, f.name, lock=True)
        check(
            i.patient == p.name
            and i.mrn == p.uid
            and i.verified
            and i.id_kind == "Emirates ID"
            and i.identifier == eid(n)
            and i.merge_state in ("None", None, "")
        )
    if r.consent:
        consent(f, r)

    def native(kind, key, actor):
        return read(kind, r[key], pin.team[actor]["user"] if pin.coordinator else None)

    if r.appointment:
        a = s.appointment = native("Patient Appointment", "appointment", "reception")
        check(
            a.patient == p.name
            and a.practitioner == hp.name
            and a.company == f.company
            and a.appointment_type == "SIM-GP"
            and a.status != "Cancelled"
        )
    for key in ("gp", "dental"):
        if not r.get(key):
            continue
        doc = s[key] = native("Patient Encounter", key, "dentist" if key == "dental" else "gp")
        acl.source_scope(f, "Patient Encounter", doc.name)
        check(
            doc.docstatus == int(bool(r.finalized))
            and doc.patient == p.name
            and doc.company == f.company
            and doc.practitioner
            == (pin.team["dentist"]["practitioner"] if pin.coordinator and key == "dental" else hp.name)
            and doc.appointment_type == "SIM-" + key.upper()
            and doc.encounter_comment == "SIM-" + key.upper()
            and (key != "gp" or doc.appointment == r.appointment)
        )
        if pin.coordinator and not r.get(key + "_visit"):
            check(run.stage in (5, 6))
            continue
        v = s[key + "_visit"] = acl.linked(acl.VISIT, r[key + "_visit"], f.name, lock=True)
        check(
            v.identity == r.identity
            and v.provider
            == (pin.team["dentist"]["provider"] if pin.coordinator and key == "dental" else mapping.name)
            and v.encounter == doc.name
            and v.visit_id == key.upper() + p.uid
        )
        consent(f, r, doc.name)
    if r.vitals:
        v = s.vitals = native("Vital Signs", "vitals", "gp")
        check(
            v.encounter == r.gp
            and v.patient == p.name
            and v.company == f.company
            and str(v.pulse) in PULSES
            and v.docstatus == 1
        )
    if r.diagnosis:
        check(len(s.gp.diagnosis) == 1 and s.gp.diagnosis[0].diagnosis in DX)
    if r.drug:
        check(len(s.gp.drug_prescription) == 1 and s.gp.drug_prescription[0].drug_code == DRUG)
    if r.procedure:
        proc = s.procedure = native("Clinical Procedure", "procedure", "gp")
        check(
            proc.patient == p.name
            and proc.practitioner == hp.name
            and proc.company == f.company
            and proc.procedure_template == PROCEDURE
            and len(s.gp.procedure_prescription) == 1
            and proc.prescription == s.gp.procedure_prescription[0].name
        )
    if r.lab:
        lab = s.lab = native("Lab Test", "lab", "gp")
        check(
            lab.patient == p.name
            and lab.company == f.company
            and lab.practitioner == hp.name
            and lab.template == LAB
            and lab.docstatus == 1
            and len(s.gp.lab_test_prescription) == 1
            and lab.prescription == s.gp.lab_test_prescription[0].name
            and len(lab.normal_test_items) == 1
            and lab.normal_test_items[0].result_value in RESULTS
            and lab.normal_test_items[0].lab_test_uom == "Score"
        )
    return s


def eid(n):
    return f"7842000000{n:05}"


def other(language):
    return "ar" if language == "en" else "en"


def register(r, n, language):
    require(language in NAMES)
    r.language = language
    p = insert(
        "Patient",
        first_name=NAMES[language][0],
        last_name=f"SIM{n:05}",
        sex="Other",
        dob="2000-01-01",
        uid=f"SIMJ{n:05}",
        email=f"training{n}@example.invalid",
        invite_user=0,
        language=language,
        country="United Arab Emirates",
    )
    r.patient = p.name
    r.address = insert(
        "Address",
        address_title=p.uid,
        address_type="Personal",
        address_line1=f"Training Block {n}",
        city="Dubai",
        state="Dubai",
        country="United Arab Emirates",
        links=[dict(link_doctype="Patient", link_name=p.name)],
    ).name


def book(f, pin, r):
    when = now_datetime() + timedelta(minutes=5)
    if pin.slots:
        slots = frappe.get_attr(pin.slots)
        for day in (today(), add_days(today(), 1)):
            rows = slots(pin.practitioner, day, "SIM-GP", patient=r.patient, service_unit=pin.room)["slots"]
            if rows:
                when = get_datetime(f"{day} {rows[0]['time']}")
                break
        else:
            frappe.throw(_("No training appointment slot is available."))
    r.appointment = insert(
        "Patient Appointment",
        patient=r.patient,
        company=f.company,
        practitioner=pin.practitioner,
        appointment_type="SIM-GP",
        appointment_for="Practitioner",
        service_unit=pin.room,
        appointment_date=when.date(),
        appointment_time=when.time(),
        duration=20,
    ).name


def encounter(f, pin, r, s, key):
    kind = "SIM-" + key.upper()
    doc = insert(
        "Patient Encounter",
        patient=r.patient,
        company=f.company,
        practitioner=pin.practitioner,
        appointment_type=kind,
        appointment=r.appointment if key == "gp" else None,
        encounter_comment=kind,
        submit_orders_on_save=0,
    )
    r[key] = doc.name
    if not pin.staff:
        link_visit(f, pin, r, s, key)


def link_visit(f, pin, r, s, key):
    doc = acl.linked("Patient Encounter", r[key], lock=True)
    r[key + "_visit"] = insert(
        acl.VISIT,
        facility=f.name,
        identity=r.identity,
        provider=pin.team["dentist"]["provider"] if pin.coordinator and key == "dental" else pin.provider,
        encounter=doc.name,
        visit_id=key.upper() + s.patient.uid,
        dental_review="Recorded" if key == "dental" else "Not applicable",
    ).name
    grant(f, r, doc.name)


def chart_enabled(f, pin):
    hooks = frappe.get_hooks("riayati_dental_adapter")
    return bool(
        f.enable_dental_adapter
        and pin.writer
        and len(hooks) == 1
        and hooks[0].split(".")[0] == pin.writer.split(".")[0]
    )


def chart(f, pin, r):
    check(chart_enabled(f, pin))
    events = frappe.get_attr(frappe.get_hooks("riayati_dental_adapter")[0])(
        facility=f.name, encounter=r.dental
    )
    check(events and len(events) == 1)
    row = events[0]
    check(
        row["patient"] == r.patient
        and row["encounter"] == r.dental
        and row["facility"] == f.name
        and row["practitioner"] == pin.practitioner
        and row["numbering_system"] == "FDI"
        and row["tooth"] in ("16", "55")
        and row["status"] == "Planned"
        and row["surface"] == "Occlusal"
        and row["procedure"] == "SIM-SEAL"
    )
    return row


def act(f, pin, run, r, s, action, value):
    if action == "register":
        register(r, run.series_no, value)
    elif action == "identity":
        r.identity = insert(
            acl.IDENTITY,
            facility=f.name,
            patient=r.patient,
            mrn=s.patient.uid,
            id_kind="Emirates ID",
            identifier=eid(run.series_no),
            verified=1,
            nationality="United Arab Emirates",
        ).name
    elif action == "consent":
        r.consent = grant(f, r)
    elif action == "appointment":
        book(f, pin, r)
    elif action == "visit":
        encounter(f, pin, r, s, "gp")
    elif action == "vitals":
        require(value in PULSES)
        r.vitals = (
            insert("Vital Signs", patient=r.patient, encounter=r.gp, company=f.company, pulse=value)
            .submit()
            .name
        )
    elif action == "diagnosis":
        require(value in DX)
        s.gp.append("diagnosis", dict(diagnosis=value))
        s.gp.save()
        r.diagnosis = True
    elif action == "drug":
        s.gp.append(
            "drug_prescription", dict(drug_code=DRUG, drug_name=DRUG, period="1 Day", dosage_form="Tablet")
        )
        s.gp.save()
        r.drug = True
    elif action == "procedure":
        s.gp.append("procedure_prescription", dict(procedure=PROCEDURE, no_of_sessions=1))
        s.gp.save()
        proc = insert(
            "Clinical Procedure",
            patient=r.patient,
            practitioner=pin.practitioner,
            company=f.company,
            procedure_template=PROCEDURE,
            prescription=s.gp.procedure_prescription[0].name,
            start_date=today(),
            start_time=now_datetime().time(),
        )
        check(not proc.consume_stock and not proc.items)
        proc.submit()
        check(proc.start_procedure() == "success")
        proc.complete_procedure()
        proc.reload()
        check(proc.status == "Completed")
        r.procedure = proc.name
    elif action == "lab":
        require(value in RESULTS)
        s.gp.append("lab_test_prescription", dict(lab_test_code=LAB))
        s.gp.save()
        lab = insert(
            "Lab Test",
            patient=r.patient,
            patient_sex=s.patient.sex,
            company=f.company,
            practitioner=pin.practitioner,
            template=LAB,
            prescription=s.gp.lab_test_prescription[0].name,
        )
        lab.normal_test_items[0].result_value = value
        lab.result_date = today()
        r.lab = lab.submit().name
    elif action == "dental":
        if chart_enabled(f, pin):
            require(value in ("16", "55"))
            encounter(f, pin, r, s, "dental")
            frappe.get_attr(pin.writer)(
                encounter=r.dental,
                tooth_code=value,
                finding_or_procedure="SIM-SEAL",
                status="Planned",
                surface="Occlusal",
                request_id=uuid4().hex,
                procedure_key="SIM-SEAL",
                finding_key="SIM-FINDING",
            )
            chart(f, pin, r)
        else:
            require(value == "skip")
    elif action == "correct":
        r.original = s.patient.first_name
        s.patient.first_name = NAMES[r.language][1]
        s.patient.save()
        r.corrected = True
    elif action == "update":
        r.previous = s.patient.language
        s.patient.language = other(r.language)
        s.patient.save()
        r.updated = True
    else:
        acl.deny(acl.RUN)


def submit_encounter(doc):
    require(doc.docstatus == 0)
    doc.check_permission("submit")
    doc.submit()
    check(doc.reload().docstatus == 1)


def submit_gp(s):
    require(
        s.vitals
        and s.gp.diagnosis
        and s.gp.drug_prescription
        and s.procedure
        and s.lab
        and s.procedure.status == "Completed"
        and s.procedure.docstatus == s.lab.docstatus == s.vitals.docstatus == 1
    )
    submit_encounter(s.gp)
