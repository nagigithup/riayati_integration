# Changelog

## 0.5.1 · 2026-12-20

- Added a 17-step interactive synthetic journey, optional native encounter submission and a four-account team exercise.
- Scoped guided and interactive runs to authenticated sessions. Reset preserves native records and audit history.
- Migrate the private Riayati Demo Run DocType and interactive page. All simulation remains offline. DG1-6 stays blocked.

## 0.5.0 · 2026-12-20

- Added a disabled-by-default training viewer with an optional in-process SAML exchange, expiring synthetic certificates, replay checks and simulated Record Indicator.
- Restricted every viewer read to the pinned practitioner, training visit, active Desk session, facility grant and consent. Migrate settings and Desk metadata.
- Added a restricted bilingual Demo Center with guided registration, result versions, retry recovery and authorized history. Added installation, architecture and onboarding materials.

## 0.4.0 · 2026-12-19

- Added a separate synthetic-only clinical training gate, scoped Healthcare fixture, twelve internal sections and three result revisions.
- Added ORU R01 for a single vital sign to the existing simulator, history, preview and bilingual monitor. No clinical transport. Migrate the message and profile metadata and clear Desk cache.

## 0.3.0 · 2026-12-19

- Added a synthetic-only ADT A04 and A08 builder, field findings, manual queue, simulated responses and bounded retries.
- Added four DocTypes and the bilingual Riayati Message Monitor. Simulation and demo switches are off by default.
- Recorded published field definitions and open profile conflicts. No live transport or Healthcare event hooks.
- Added a dedicated demo reset that preserves history and requires the named operator, facility and isolated site. See the [English](DEMO.md) and [Arabic](DEMO_AR.md) walkthroughs.
- Verified migration from 0.2.1. Run a site migration and clear the Desk cache to load the new records and monitor. This release carries no official certification.

## 0.2.1 · 2026-12-19

- Added optional encounter review and dental reason filters to the bilingual dashboard and findings report. A readable empty visit, a restricted source and an unavailable adapter have distinct results.
- Added UNS as a system option and a separate approval check for dental numbering. Missing or overlapping references stay unassessed. No tooth numbers are converted and no terminology is bundled.
- Scoped review to the current visit and the provider’s source permissions. Denied provider reads are audited without chart content.
- Existing 0.2.0 sites should migrate the app metadata and clear the Desk cache. The dental provider remains optional.

## 0.2.0 · 2026-12-19

- Added seven DocTypes for facility access, encounter assignment, patient consent, access logging, identity history, code systems and versioned mappings.
- Added a bilingual dashboard, permission-controlled findings, twelve configurable offline checks and an optional local dental adapter.
- Extended the six existing DocTypes and the original aggregate report. Existing managers and reviewers require explicit facility grants. Settings and provisioning move to Riayati Administrator.
- Added a public-source requirements register and expanded the offline and MariaDB regression suites.
- Fixed readiness results for missing identifiers, incomplete credentials and visit keys. The dashboard now handles a disabled empty installation. Dental data with unknown numbering or unconfirmed conversions stays unassessed.
- Verified installation, repeated upgrades, scoped access and bilingual Desk navigation on synthetic data. No live integration or clinical certification is included.

## 0.1.0 · 2026-12-19

Initial unofficial offline development release for Frappe Healthcare v16.

- Six independent DocTypes, two Desk roles and an English and Arabic workspace.
- Identity normalization, duplicate grouping, immutable mapping keys, practitioner validity and encounter consistency checks.
- Facility-scoped readiness counts, manual coding issues and a local manager preview.
- Offline unit tests and isolated MariaDB integration tests.

No Riayati service connection or MOHAP certification.
