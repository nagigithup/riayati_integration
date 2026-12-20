"""One-time console setup on a new, isolated demonstration site. No web methods."""

import frappe
from frappe.utils import add_days, today
from .. import access as acl
from ..hl7.records import isolated

SITE = "riayati-journey.localhost"
DRUG = "SIM-TRAINING-TABLET"
LAB = "SIM-ANALYTE"
PROCEDURE = "SIM-EXAM"
DX = ("SIM-FATIGUE", "SIM-REVIEW")


def insert(kind, **values):
    return frappe.get_doc(dict(doctype=kind, **values)).insert()


def setup(operator):
    if not (
        frappe.local.site == SITE
        and isolated()
        and frappe.conf.mute_emails
        and frappe.conf.riayati_interactive_demo == 1
        and frappe.session.user == "Administrator"
        and operator.endswith("@example.test")
        and not frappe.conf.get("riayati_journey")
        and not frappe.db.count("Patient")
        and not frappe.db.count(acl.FACILITY)
        and {acl.MANAGER, "Physician", "Laboratory User"}.issubset(frappe.get_roles(operator))
    ):
        acl.deny(acl.RUN)
    company = frappe.db.get_single_value("Global Defaults", "default_company")
    facility = insert(
        acl.FACILITY,
        company=company,
        facility_label="Training Clinic",
        license_no="SIM-JOURNEY",
        authority="TRAINING",
        per_visit=1,
        consent_mode="Require grant",
        consent_scope="Local",
        enable_dental_adapter=1,
    )
    insert(acl.GRANT, facility=facility.name, user=operator, enabled=1, access_level="Manager")
    for event in ("A04", "A08", "R01"):
        insert(acl.PROFILE, facility=facility.name, event_code=event, enabled=1)
    frappe.get_single(acl.SETTINGS).update(dict(default_facility=facility.name, review_enabled=1)).save()
    frappe.get_single(acl.SIMULATION).update(
        dict(
            simulation_enabled=1,
            demo_enabled=1,
            retry_limit=2,
            backoff_seconds=1,
            viewer_enabled=1,
            certificate_mode="Ephemeral training",
            certificate_minutes=10,
            viewer_seconds=180,
            simulated_sources=0,
        )
    ).save()
    unit_type = insert("Healthcare Service Unit Type", service_unit_type="SIM-Room", allow_appointments=1)
    room = insert(
        "Healthcare Service Unit",
        healthcare_service_unit_name="SIM-01",
        service_unit_type=unit_type.name,
        company=company,
        parent_healthcare_service_unit=frappe.db.get_value(
            "Healthcare Service Unit", dict(company=company, is_group=1), "name"
        ),
    )
    schedule = insert(
        "Practitioner Schedule",
        schedule_name="SIM-Training",
        time_slots=[
            dict(day=day, from_time="00:01:00", to_time="23:59:00", duration=20)
            for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        ],
    )
    hp = insert(
        "Healthcare Practitioner",
        first_name="Demo",
        last_name="Clinician",
        status="Active",
        user_id=operator,
        practitioner_schedules=[dict(schedule=schedule.name, service_unit=room.name)],
    )
    mapping = insert(
        acl.PROVIDER,
        facility=facility.name,
        practitioner=hp.name,
        authority="DHA",
        license_no="SIM-GP-02",
        specialty="General",
        authorized=1,
        valid_from=add_days(today(), -1),
        valid_until=add_days(today(), 365),
    )
    for key in ("SIM-GP", "SIM-DENTAL"):
        insert(
            "Appointment Type", appointment_type=key, allow_booking_for="Practitioner", default_duration=20
        )
    for label in DX:
        insert("Diagnosis", diagnosis=label)
    insert("Item", item_code=DRUG, item_name=DRUG, item_group="Drug", stock_uom="Nos", is_stock_item=0)
    insert(
        "Clinical Procedure Template",
        template=PROCEDURE,
        description=PROCEDURE,
        item_group="Services",
        item_code=PROCEDURE,
        is_billable=0,
        consume_stock=0,
    )
    insert(
        "Lab Test Template",
        lab_test_name=LAB,
        lab_test_code=LAB,
        lab_test_group="Laboratory",
        department="Biochemistry",
        lab_test_template_type="Single",
        lab_test_uom="Score",
        lab_test_normal_range="1-10",
        is_billable=0,
    )
    return dict(
        operator=operator, facility=facility.name, practitioner=hp.name, provider=mapping.name, room=room.name
    )


def setup_team(reception_role, dental_role):
    """One-time opt-in. Never called on install, migrate or over HTTP."""
    from frappe.permissions import add_permission, update_permission_property
    from .source import check

    pin = frappe._dict(frappe.conf.get("riayati_journey") or {})
    check(
        frappe.local.site == SITE
        and isolated()
        and frappe.session.user == "Administrator"
        and frappe.conf.riayati_interactive_demo == 1
        and frappe.conf.mute_emails == 1
        and frappe.conf.pause_scheduler == 1
        and pin.operator
        and not pin.team
        and frappe.db.count(acl.FACILITY) == 1
        and frappe.db.get_value(acl.FACILITY, pin.facility, "license_no") == "SIM-JOURNEY"
    )
    manager_role = "Training Visit Coordinator"
    check(not frappe.db.exists("Role", manager_role))
    insert("Role", role_name=manager_role, desk_access=1)
    # The coordinator can register and correct the patient and read visit sources.
    # No practitioner, chart, prescribing or encounter write rights.
    for kind in (
        "Patient",
        "Patient Appointment",
        "Patient Encounter",
        "Vital Signs",
        "Clinical Procedure",
        "Lab Test",
        "Healthcare Practitioner",
        "Company",
    ):
        add_permission(kind, manager_role)
    for right in ("write", "create"):
        update_permission_property("Patient", manager_role, 0, right, 1)
    level = frappe.get_meta("Patient").get_field("uid").permlevel
    if level:
        add_permission("Patient", manager_role, level)
        update_permission_property("Patient", manager_role, level, "write", 1)
    team = {}
    for key, roles in {
        "reception": [reception_role, acl.REVIEWER],
        "gp": ["Physician", "Laboratory User", acl.REVIEWER],
        "dentist": ["Physician", dental_role, acl.REVIEWER],
        "manager": [manager_role, acl.MANAGER],
    }.items():
        user = insert(
            "User",
            email=f"training-{key}@example.test",
            first_name="Training",
            last_name=key.title(),
            language="en",
            send_welcome_email=0,
            roles=[dict(role=role) for role in roles],
        )
        insert(
            acl.GRANT,
            facility=pin.facility,
            user=user.name,
            enabled=1,
            access_level="Manager" if key == "manager" else "Reviewer",
        )
        entry = team[key] = dict(user=user.name, roles=roles)
        if key in ("gp", "dentist"):
            hp = insert(
                "Healthcare Practitioner",
                first_name=key.title(),
                last_name="Clinician",
                status="Active",
                user_id=user.name,
                practitioner_schedules=[dict(schedule="SIM-Training", service_unit=pin.room)],
            )
            mapping = insert(
                acl.PROVIDER,
                facility=pin.facility,
                practitioner=hp.name,
                authority="DHA",
                license_no="SIM-GP-03" if key == "gp" else "SIM-DENT-01",
                specialty="General" if key == "gp" else "Dental",
                authorized=1,
                valid_from=add_days(today(), -1),
                valid_until=add_days(today(), 365),
            )
            entry.update(practitioner=hp.name, provider=mapping.name)
    return team
