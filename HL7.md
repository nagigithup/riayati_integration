# Offline HL7 engine · 0.3.0

This page describes the original ADT cases. The separately enabled [clinical exercise](CLINICAL.md) uses pinned synthetic Healthcare fixtures and adds ORU R01.

[العربية](HL7_AR.md) · [Versioned register and field matrix](MESSAGE_SPEC.md) · [Requirements](REQUIREMENTS.md)

Follow the [presentation guide](DEMO.md) to rehearse the six examples. The monitor labels every session **OFFLINE SIMULATION MODE**. A simulated acceptance has no external effect. No clinical system, live service, credentials, listener, worker or sandbox is involved.

## Architecture and permissions

1. A **Riayati Administrator** controls **Riayati Simulation Settings**. Its switches are independent of the existing readiness setting. Both simulation and demo data default to off.
2. A **Riayati Manager** with an active Manager grant can configure one **Riayati Message Profile** per facility and event. The profile fixes the reference version. The built-in Administrator retains framework privileges. Reviewers cannot run the monitor, preview or retry. Provisioning alone grants no simulation operations.
3. The message service accepts only a facility key, an event, a bounded numerical series, a case and a response scenario. The synthetic factory accepts no patient or visit keys. The only facility data rendered is the explicitly synthetic license. No Healthcare documents are read or changed by the engine. Ordinary chart and patient permissions stay intact.
4. **Riayati Message** holds state, a random control ID, frozen generation time, builder revision, idempotency key, snapshot fingerprint and structured findings. Each transition appends a **Riayati Message Attempt** with actor, time and sequence. Only a simulation increments the attempt counter. The timeline retains earlier findings.
5. Local database rows are the entire queue. POST operations authorize the session and facility, take database locks, check the expected timeline sequence and persist changes together in the request transaction. Duplicate requests resolve to the same message for the same facility, event, case, scenario, series and revision. Unique indexes also guard control IDs, profile scope and step numbers. A new series represents a separate synthetic run. The [dedicated demonstration](DEMO.md) reserves series 10000 and above for reset.
6. The builder reconstructs the same versioned case before queueing, simulation and preview. A changed fingerprint prevents use. Only an authorized, uncached preview returns HL7 text. No raw wire or ACK is stored in message documents, audit records or job arguments. Keep browser diagnostics private. Existing application audit rules cover decisions and changed field names.

## Profiles and examples

A04 represents outpatient check-in. A08 changes the name in the same current episode when the facility, series, case and scenario match. The two events share the synthetic MRN and visit, with distinct control IDs. No automatic activity follows a real appointment or encounter.

The builder emits UTF-8 text with carriage-return segment boundaries. It escapes field, component, repetition, escape and subcomponent separators at the value level. PID-3 contains separate MRN and identity repetitions. Timestamps originate from aware UTC and use Dubai local minutes. MSH-11 is fixed to T. The profile does not support production selection.

| Data | Local mapping |
| --- | --- |
| Header and event | MSH-4 license, MSH-7 time, MSH-9 ADT event and structure, MSH-10 control ID, EVN-1/2 trigger and time |
| Person | PID-3 identifiers, PID-5 name, PID-7/8 birth and sex, PID-11 address, PID-13 contact, PID-15 language |
| Viewing decision and contact | PD1-11 explicit per-visit decision, optional NK1 contact |
| Outpatient visit | PV1-2/3 class and location, PV1-7 attending license, PV1-19 visit, PV1-44 start, PV2-3 reason |
| Synthetic coding | AL1-2/3 allergy, PR1-3/5/20 procedure, DG1-6 blocked pending clarification |

Illustrative fragments for synthetic facility SIM-01 follow. They are not complete messages or receiver-approved examples.

```text
MSH|^~\&|OFFLINE|SIM-01|||202601011200||ADT^A04^ADT_A01|DEMO01|T|2.5.1||||||UNICODE UTF-8
PID|1||MEXAMPLE^^^SIM-01^MRN~DEMO12345^^^INTNL^PPN||Example^Demo
PD1|||||||||||0^Global OptIn
EVN|A08|202601011215
PID|1||MEXAMPLE^^^SIM-01^MRN~DEMO12345^^^INTNL^PPN||Example^Demo Corrected
```

## Try the demonstration

Use only a disposable, isolated MariaDB development site with a name ending in .localhost. Keep outgoing email, external integrations and workers off. Prepare Frappe Healthcare v16 with synthetic company data. Install this local app checkout or migrate an existing disposable site to synchronize the four DocTypes, monitor, permissions and indexes. Clear the site cache and restart local processes that have cached previous code.

On that test site only, use integer flags in site_config.json. A production marker (production_site or is_production) disables the service. Never set test flags on a clinical site.

```sh
SITE=simulator.localhost
bench --site "$SITE" set-config -p allow_tests 1
bench --site "$SITE" set-config -p riayati_isolated_simulation 1
bench --site "$SITE" migrate
bench --site "$SITE" clear-cache
```

1. Create a synthetic **Riayati Facility Mapping** for the demo company. Use license SIM-01 and a unique MRN authority such as DEMO-A. A license must begin with SIM- and contain 1–11 further uppercase letters, digits or hyphens. Never copy a real facility record.
2. Issue a named Manager grant under **Riayati Facility Access**. In **Riayati Simulation Settings**, enable isolated simulation and allow demonstration fixtures. Set a retry limit of at least one and a short delay, for example five seconds.
3. As the Manager, save two enabled profiles for that facility, one for A04 and one for A08. Open **Riayati Message Monitor** and choose that facility and today's dates. Use **Run demonstration** with series 1. Running the same series again leaves existing rows untouched.
4. The six expected messages are two simulated accepts for registration and correction, one simulated reject for an outpatient with coded examples, two failed validations for missing identity and license, and a passport case waiting after timeout. Open that timeline after the delay, select **Requeue retry** and then **Simulate once**. Expect the third acceptance and one retry. Nothing runs on a timer.
5. For manual exploration select **Create draft**, choose series 2, an event, case and ACK scenario. Select **Validate**, **Queue** and **Simulate once** in sequence. Preview a validated message. Compare a missing-identity case with a valid case forced to receive a negative simulated ACK.
6. Disable simulation after review, remove the site flag and secure or dispose of the isolated environment under your retention policy. Switching off simulation preserves metadata. Revoke grants to remove document access.

## Errors and recovery

Draft → Ready → Queued → Simulated Accepted or Simulated Rejected. An invalid snapshot enters Validation Failed with segment and field guidance. Restore configuration and revalidate, or cancel and choose a corrected synthetic case in a new series. Pending work can be cancelled. Terminal outcomes are immutable.

Only timeout and temporary failure can enter Retry Pending. The first delay is configurable from 1 to 3600 seconds. Subsequent delays double to a ceiling of one hour. The retry limit is 0–5 in addition to the first simulation. Only a new simulation increments the retry count. Retry exhaustion, malformed ACKs and mismatched references enter Failed. The service never promotes an unknown reply to success. A stale timeline must be refreshed.

Filters and totals use message creation dates in site time, inclusive. Counts reflect current states. Retries count executed attempts after the first. Total generated includes drafts and validation failures. The scenario labels are synthetic outcomes. No received clinical ACK is implied.

## Dependencies and future boundary

Confirm the facility-specific version, identifiers, onboarding namespaces, terminology editions and rights, VIP handling, diagnosis length, PR1 and AL1 vocabulary, UTC offsets, byte lengths, ACK dialect, timeouts, duplicate rules, audit retention and acceptance criteria. See the [register](MESSAGE_SPEC.md). There is no approved FDI conversion.

A future transport adapter would accept validated immutable bytes, an authorized destination reference and a correlation ID. It would return a bounded receipt, typed temporary fault or permanent fault. Its caller would validate correlation and own retries and auditing. A production transport requires a separately authorized design and a different queue. This simulator exposes no transport plug-in or destination configuration. Its synthetic cases must never be forwarded.
