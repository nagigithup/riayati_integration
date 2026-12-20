# Offline verification · 0.5.1

[العربية](VERIFICATION_AR.md) · [Run the checks](CONTRIBUTING.md) · [Demonstration](DEMO.md)

## 0.5.1 · 20 December 2026

All checks used synthetic records on isolated sites. See [interactive setup](INTERACTIVE_SETUP.md) and the [presentation script](INTERACTIVE_DEMO.md).

| Check | Result |
| --- | --- |
| Installation and upgrade | Clean 0.5.1 installation, upgrade from the published 0.5.0 tag, repeated migrations and comparison of existing records and permissions passed. All 18 app DocTypes were checked. Simulation stayed off by default. |
| Regression | 183 successful test executions. These include 15 offline checks, 41 server and viewer checks on each of three configurations, nine journey checks, 20 current booking and chart executions, 12 provider checks and four adapter tests. Counts include repeated configurations. |
| Separate legacy suite | 23 errors matched the previous test names and exceptions. The obsolete booking fixtures cannot be created after the upstream switch to Patient Appointment. These are excluded from the pass count. |
| Access and concurrency | Concurrent registration, session isolation, independent reset, retained history, stale requests, practitioner and facility restrictions, consent withdrawal, role handoffs, native encounter submission and denial of subsequent chart changes passed. Competing appointments for the same doctor or room were rejected. |
| HL7 | Two parsers checked eight ADTs, three ORUs and 51 simulated ACKs. Another 24 browser previews from six journeys were checked against the same visit, MRN and pulse. DG1 stays excluded pending resolution of DG1-6. |
| Browser | Both presentations, Arabic RTL and English, desktop and mobile, team handoffs, Clinical Viewer and native Dental Chart were exercised. The interactive monitor showed four messages before reset and zero after. The guided monitor showed six examples and ten with current practice included. An automated paced English desktop rehearsal took 600 seconds. |

Testing covers the offline training scope only. There was no live exchange or regulatory certification.

## Previous release · 0.5.0

Synthetic testing on 20 December 2026 used Python 3.14, MariaDB, Frappe 16.63.2, ERPNext 16.62.0 and Healthcare 16.9.0. The tests exercise the implemented local scope. No official conformance testing, external identity federation, network transport or performance qualification took place.

## Coverage

| Layer | Check |
| --- | --- |
| Installation | New 0.4.0 and 0.5.0 app installations, upgrades from 0.3.0 and 0.4.0, two final migration passes on seven isolated sites. Existing app data, relevant source documents, history and permissions were compared with pre-migration snapshots. |
| Permissions | Six QA schemas checked against all 17 DocTypes. Shared-company routing, restricted visits, role changes, consent chronology, privacy and mapping failures exercised with and without an optional dental provider. |
| Messaging | The state and action matrix, eleven scenarios, retry limits, idempotency, rollback, duplicate requests and competing operations were exercised. |
| Independent parsers | Python-hl7 0.6.1 and HL7apy 1.3.5 read eight ADTs, three vital ORUs and 51 associated local acknowledgements. Assertions cover the documented test subset. |
| Clinical | Three sequential versions, twelve model sections, unauthorized contexts, source changes, consent and terminology checks. |
| Viewer | Eight tests per configuration covering invalid settings, session and patient binding, authorization, correlation, expiry, replay, local source count and the separate presenter restriction. |
| Browser | Authenticated Chromium in Arabic and English at 1520 × 1160 and 390 × 844. Checked the fifteen steps, RTL, language reload, guided series, review, message preview, corrected result, history, viewer close and earlier version. |

## Interpretation

The optional provider's legacy booking screen has a separate pre-existing failing suite. The current booking and chart checks are tracked separately. An external facility must review its actual configuration, upstream permissions, licensing, privacy practices and required message profiles independently.

Synthetic results apply only to this release and these fixtures. A green simulated acknowledgement does not certify a payload or a facility. See [unresolved decisions](ONBOARDING.md).

## Recorded results

129 successful executions comprised 15 offline tests, two configurations of 33 server and eight viewer tests each, 12 provider checks and 20 current booking and chart checks. Repeated executions across configurations count separately. The legacy suite's 23 errors matched its earlier test names and exception messages and are excluded from that total. Parser, migration, browser and two-process race checks are additional. The local viewer and message dashboard were reconciled against synthetic revisions, message counts and ordered attempts.
