# Changelog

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
