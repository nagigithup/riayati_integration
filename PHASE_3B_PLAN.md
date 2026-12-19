# Verification checklist · 0.3.0

## Release checks on 19 December 2026

Isolated v16 sites ran Frappe 16.63.2, ERPNext 16.62.0 and Healthcare 16.9.0 on MariaDB. The fresh install and the 0.2.1 upgrade passed. Two migrations retained the original fields and permissions of 4,983 synthetic records including the settings singleton and access log. All 17 DocTypes and the simulation uniqueness indexes matched on four sites.

The release run passed 15 offline tests, 18 integration and readiness tests on each of two sites, 10 simulation tests on each of two sites and 32 additional provider, chart and booking checks. These are 103 executions, including repeated suites. Separate checks exercised real concurrent transactions, simulated a history-write failure and reconciled the monitor with database rows. All 45 state/action combinations and eleven ACK scenarios were covered. Independent parsers hl7 and hl7apy accepted eight synthetic ADT snapshots and 48 matching simulated acknowledgements after adding the ACK structure and error severity. The DG1-6 conflict remains blocking. Chromium checks covered English and Arabic at 1520 and 390 pixels, with RTL, reset, findings, preview, filters and manual recovery.

These are local simulation checks only. There was no receiver, certification, live transmission or clinical validation. [Reproducible commands](CONTRIBUTING.md) cover the repository tests. The following broader checklist can also guide future reviews.

## Environment
Use disposable local synthetic sites, a private database, loopback-only access, no external workers, no real patient data and no live endpoints.

## 1. Reference and encoding checks

- Retain the public source references and archive digest from [the profile register](MESSAGE_SPEC.md). Ask a profile reviewer to resolve DG1-6, VIP, the event matrix, RA interpretation and local terminology assumptions.
- Run the existing offline tests and the new cases in tests/test_hl7.py. Parse successful messages independently using a local HL7 parser and compare each field with an independently transcribed matrix. Verify ADT_A01 order, omitted optional fields, no forbidden segments, CR termination, MSH-1/2 handling, forced T mode and 2.5.1.
- Compare A04 and A08 for the same series. Expect the same MRN, facility, visit and attending practitioner, a changed name and distinct MSH-10. Include English and Arabic, all five separators, control characters, UTF-8 round trips, exact and over-limit lengths, leap dates, invalid dates and Dubai midnight rollover.
- Cover EID digits, passport, GCC and its additional demographics, missing and invalid identity, license and authority, absent facility, different patient, different facility, wrong practitioner, consent in/out/missing and wrong visit. Check every finding reference. Verify no rejected snapshot yields a wire preview.
- Include each optional contact and coding block, two rows of the same type and missing required components. Confirm unsupported events, unknown editions, real terminology input, unresolved DG1 and unconfirmed numbering are rejected. Verify no dental conversion or defaults from real visits.

## 2. Installation, isolation and authorization

- Use a clean install, a synthetic copy of the 0.2.1 baseline and an independent site with no chart provider. Compare original field values, permissions and indexes after two migrations. Check all 17 DocTypes and both new composite unique constraints.
- Remove each gate independently. Check non-local names, missing flags, disabled simulation, disabled demo, missing or disabled profiles and a non-synthetic license. Verify the readiness switch cannot turn simulation on. Exercise fresh settings defaults and policy bounds.
- Use two facilities in one Company and one in another. Verify named Managers, Reviewers, provisioning administrator, built-in Administrator, Guest, disabled accounts, expired, future, revoked and downgraded grants. Verify list, form, link, REST, monitor, preview, queue, retry, demo and direct method permissions. Check forged facility, owner, message, step, status and document flags. Reject direct writes, deletions, sharing and attachments.
- Run original readiness, consent, identity, terminology, audit and optional dental regressions. Compare chart and booking results against the previously documented baseline. Keep legacy exceptions separate.

## 3. Queue and fault injection

- Run a new six-message demonstration. Independently expect two simulated accepts, one simulated reject, two validation failures and one retry pending. Rerun with the same series and expect no new records or attempts. After the delay, requeue and simulate the passport case. Expect three accepts, one executed retry and the same control ID and fingerprint for both attempts.
- Exercise every permitted transition and refuse invalid transitions. Cancel from all nonterminal states. Retry before and after the deadline. Change policy while pending and confirm the attempt cap still holds. Verify retry counts at limits 0, 1 and 5, doubling delays and the one-hour cap. Leave the site idle and confirm no spontaneous state change.
- Use separate transactions to race duplicate requests, two operators on one timeline step, preview and revocation, and retry against cancellation. Force an exception between message and attempt writes. Verify rollback, no duplicate controls, no partial history and stale-write rejection. Repeat after process restart and after an intentionally changed synthetic snapshot.
- Check matching AA, AE and AR, simulated required-field, identifier and duplicate errors, persistent timeout, temporary fault, recovery, missing MSA, duplicate segments, unknown code, malformed ERR and wrong MSA-2. Only a complete matching success may count as accepted. No transport is part of the test.

## 4. Desk, privacy and release review

- Use authenticated Chromium sessions in English and Arabic at desktop and narrow mobile widths. Review RTL alignment, logical keyboard order, code direction, escaping, long identifiers, scrolling and preview removal when selection or facility changes. Capture synthetic screenshots.
- Compare date boundaries, status and event filters, pagination beyond 30 rows, counts, retries and per-message timeline against separate database counts. Include empty states and stale responses after rapid facility switching.
- Instrument outbound calls, processed jobs, file creation, application and error logs, browser storage, audit rows and database fields. Use synthetic canaries. Expect no clinical body or ACK outside transient generation and authorized preview. Allow structured audit decisions and opaque references. Verify no changes to Healthcare records.
- Record defects and rerun affected groups. Review source, translations, permissions and secrets again. Keep verification and publication decisions separate.
