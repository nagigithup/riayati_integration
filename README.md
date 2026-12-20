# Riayati Integration

[Interactive journey](INTERACTIVE_DEMO.md) · [Training setup and role handoffs](INTERACTIVE_SETUP.md)

[العربية](README_AR.md) · [Requirements register](REQUIREMENTS.md) · [Security](SECURITY.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md)

**0.5.1 · offline clinical results and HL7 simulation for Frappe Healthcare v16.** Read the [simulation guide](HL7.md) and [versioned field register](MESSAGE_SPEC.md). Use the [six-message demonstration guide](DEMO.md) for a walkthrough.

[Local Clinical Viewer](VIEWER.md) uses an optional in-memory SAML exercise and a simulated record indicator. No external authentication.

[Clinical results](CLINICAL.md) includes a synthetic ORU R01 heart-rate exercise with version history. Other clinical sections use internal training models. Use the isolated site setup only.

The application includes the earlier readiness checks. It builds on [0.1.0](https://github.com/nagigithup/riayati_integration/tree/1d4407d4dfd2b36f8acdadf61959b33163e94a45). Use only synthetic records in isolated development. This unofficial app has no MOHAP affiliation, certification, submissions, live lookup, SSO or external messaging. Its internal checks cannot establish legal or clinical compliance.

## Riayati Integration for Frappe Healthcare · Nagi Albashra

[Architecture and profile matrix](ARCHITECTURE.md) · [Installation](INSTALLATION.md) · [15-step Demo Center](DEMO.md) · [Onboarding checklist](ONBOARDING.md) · [Verification](VERIFICATION.md) · [Changes](CHANGELOG.md)

## Install or upgrade locally

Use a MariaDB Bench with Python 3.14, Frappe, ERPNext and Healthcare v16. The development environment uses Frappe 16.63.2, ERPNext 16.62.0 and Healthcare 16.9.0. The following command selects the 0.5.1 release.

```sh
bench get-app --branch v0.5.1 https://github.com/nagigithup/riayati_integration.git
```

If the app already exists, back up the site and preserve local changes before updating the checkout to the release tag.

Back up the site and review any existing Riayati shares before upgrading. The upgrade stops on existing document shares so the administrator can resolve them explicitly. For a fresh local installation with the app present on the bench, use the following commands. Omit the install step for an existing installation. A standard site migration runs all installed apps' migrations.

```sh
SITE=example.localhost
bench --site "$SITE" backup --with-files
bench --site "$SITE" install-app riayati_integration
bench --site "$SITE" migrate
bench build --app riayati_integration
bench --site "$SITE" clear-cache
```

Restart any local development processes that cached old Python modules. Choose English or Arabic in the user's Desk settings. English source messages and the Arabic catalog cover the app. The dashboard uses logical spacing for RTL and collapses to one column on small screens.

## Set up an offline review

1. Open **Riayati** at `/desk/riayati`. A trusted **Riayati Administrator** creates **Riayati Facility Mapping** records with a Company, display name, unique facility license and unique MRN authority. Several facilities can use the same Company.
2. Give each system user a role and an enabled **Riayati Facility Access** entry for each facility. Set optional inclusive dates. Disable the entry to revoke access. Upgrades create no grants for existing managers or reviewers.
3. For a shared Company, assign each unmapped encounter through **Riayati Encounter Assignment** before preparing mappings. An existing visit mapping retains its facility. Ambiguous encounters stay outside both cohorts. A Company with one mapping retains automatic routing. Assignment checks Company, cancellation and conflicting links. Treat assignments as permanent and review them carefully.
4. Give stewards the necessary native read permissions separately. Create a **Riayati Practitioner Mapping** for an active practitioner with an enabled account, specialty and current license. Add a **Riayati Patient Identity**, then a **Riayati Visit Mapping** matching the encounter's patient, practitioner and facility. Record visit-specific review evidence.
5. Configure the facility's consent purpose, scope, mode, visit binding, evidence requirement and severity for each check. Record consent decisions and configure licensed terminology as described below. **Riayati Readiness Issue** retains the manual clinical coding, dental coding and identity queues with severity and resolution.
6. In **Riayati Settings**, choose the default facility and enable offline review only when ready. A fresh installation starts disabled. The switch gates the dashboard, reports and preview. Authorized users can prepare records with it off.
7. Use **Riayati Dashboard** at `/desk/riayati-dashboard` with a facility and inclusive encounter dates. **Riayati Readiness** retains the original eight measures. **Riayati Findings** opens by check or severity for authorized managers. Routes use `/desk/query-report/Riayati%20Readiness` and `/desk/query-report/Riayati%20Findings`.

## Permission model

| Role | Access |
| --- | --- |
| Riayati Administrator | Trusted site-wide configuration, facilities, user grants, encounter assignments and audit review. Can provision access. Clinical review needs its own role and grant. |
| Riayati Manager | A Manager grant authorizes local policy edits, mappings, consent entries, identity history, manual issues, coding, aggregates and eligible drill-downs for that facility. A Reviewer grant gives aggregate access only. |
| Riayati Reviewer | Facility selection and aggregate review for granted facilities. No clinical mapping documents or drill-down. |
| Frappe Administrator | Privileged across the site. Use named accounts for routine work. |

Facility grants govern integration documents. Managers are trusted with identifiers at that facility. Counts may include authorized facility members outside a reviewer's ordinary clinical record visibility. Detailed clinical observations also require native source access. Source link searches use Frappe permissions. With multiple facilities, ordinary users need a routed encounter or existing local mapping to select a patient or practitioner. The site Administrator can initialize master links. Native Healthcare access remains separately administered. See [security boundaries](SECURITY.md).

## Identity and consent

MRNs and visit identifiers retain 0.1.0 site-wide uniqueness. New identities allow one primary record per patient and facility. Review any legacy duplicates separately. Existing patients and identifiers are never automatically rewritten or merged. Record one current secondary identifier. Emirates ID normalization accepts local digits and checks 15 digits starting with 784. Passport and GCC checks are provisional format and issuer checks. No authenticity lookup occurs.

Use the relevant patient context for visitors, newborns, emergencies or unidentified people. For missing credentials choose **Exception**, enter a reason code and leave verification off. Nationality can remain unknown in this case. Link a newborn to a different maternal identity at the same facility when available and record birth order. Duplicate grouping uses identifier type, issuer and normalized value within a facility. Clear verification before a correction, record a reason code and verify separately. A proposed or externally confirmed merge references another local identity and prevents verification. **Riayati Identity Event** records actor, time, identity types, reason and merge references without copying identifiers.

**Riayati Patient Consent** is a sequence of signed-in user entries. Choose patient, matching identity, facility, purpose, scope, optional encounter, decision, effective date and optional inclusive expiry. Record a local guardian or representative reference if applicable. Store the document type and an opaque reference to a separately protected local archive. Direct attachments are blocked. Reference and reason codes use 1–80 ASCII letters, digits, periods, underscores or hyphens.

Use **Record new decision** for a grant, decline, withdrawal or expiry. **Consent history** and the previous-decision link preserve earlier events. The latest recorded, currently effective entry matching patient, facility, purpose, scope and either this visit or no visit controls the check. A later general withdrawal can supersede an older visit decision. A grant past its expiry reads as expired without rewriting history. The check uses today's date even for historical encounters.

- **Unconfirmed** keeps the rule unresolved.
- **Record decision** checks documentation, including a refusal or withdrawal. It gives no viewing rights.
- **Require grant** requires a current grant. The optional visit and evidence requirements also apply. A missing choice never generates consent.

## Coding, findings and architecture

Create a **Riayati Code System** per facility, publisher, terminology and edition. Confirm usage rights before enabling it or entering mappings. Add **Riayati Code Mapping** records with category, local key, edition link, target code, mapping version, approval and optional date interval. End or unapprove superseded versions. Each key must have exactly one approved mapping with an enabled, rights-confirmed edition valid on the encounter date. Overlap yields an unverified result. No terminology data is included. ICD, ICD-10-CM, CPT, CDT, LOINC, SNOMED CT, UCUM and medication identifiers are selectable. Code validity, accepted editions and licensing need independent review.

| Check | Local evidence |
| --- | --- |
| Demographics, credentials, facility, encounter | Names, sex, date of birth, verification, duplicates, current practitioner authorization, license, facility identifiers, matching links, encounter date and submission |
| Diagnosis, medications, procedures | Encounter diagnosis keys, medication or drug code, procedure prescription keys and approved mappings. Explicit absence can mark medication and procedure checks inapplicable. |
| Vital signs and notes | A visible linked observation with a populated measurement, encounter comment or visible linked clinical note. No clinical interpretation or unit conversion. |
| Allergies | Visit attestation of none known or local allergy keys, one per line, mapped under Allergy. No patient-wide allergy lookup. |
| Consent and dental | Current policy result and optional adapter output, including dental finding and procedure keys |

Choose **Blocking**, **Warning**, **Informational**, **Unverified** or **Off** per facility and area. Blocking affects review only. Unverified includes unresolved policy or ambiguous evidence. Unassessed includes disabled checks, unavailable sources and insufficient evidence. Missing visible evidence can trigger a review. Unknown consent is shown separately. Counts combine generated findings with open manual issues, so one encounter can contribute several findings. A standalone issue uses its creation date. Undated cohorts include mapped people without visits. Clinical coverage counts passed checks among passed and missing checks for diagnosis, medication and procedure. Dental coverage counts mapped finding and procedure references in accessible charts. The separate numbering check requires explicit confirmation when the provider requests UNS. See the [dental setup and counting rules](DENTAL.md). Unassessed, unverified and inapplicable checks remain visible outside that denominator.

`access.py` and `hooks.py` implement document, list, link and service authorization. `base.py`, `rules.py` and `records.py` validate the app's records. `readiness.py` computes results on demand for reports and `api.py`. The local `preview.check_visit` helper retains its default-facility restriction. `audit.py` writes decisions and changes to **Riayati Access Log**. No scheduled jobs or Healthcare save hooks run. See [the adapter contract](DENTAL.md) and [requirements register](REQUIREMENTS.md).

## Optional dental review in 0.2.1

Existing 0.2.0 sites can migrate in place. Update the local provider separately if you need per-encounter review. A site without a provider can use the rest of the app. Keep review disabled until you have checked facility routing, chart permissions and mapping rights. See [setup, mapping examples and the provider contract](DENTAL.md).

For an authorized clinician, a compatible chart can show **Riayati Readiness** on a saved encounter. The dialog checks that visit only. Save draft chart edits first. The dashboard counts visits separately from coding references. A visit can have complete procedure coding and still lack a confirmed tooth mapping. Click a reason to review the permitted encounters.

## Verification and limits

Version 0.3.0 adds four DocTypes. Run the migration on an isolated site to install them. Simulation and demonstration fixtures default to off. Tests covered a fresh install, two migrations from the published 0.2.1 baseline, all 17 permission models, concurrent requests, rollback, the nine-state lifecycle and all eleven response scenarios. Two independent parsers checked synthetic A04, A08 and ACK messages. English and Arabic browser checks covered desktop and mobile. See [verification details](PHASE_3B_PLAN.md).

For 0.2.1 we tested the consumer alone, with a local provider and with its switches disabled. Two migrations from a synthetic 0.2.0 site preserved the original fields of 88 records across 11 tables. Tests included assigned practitioners, revoked grants, submitted visits, mapping dates and overlapping versions. We reconciled the dashboard with the source entries and checked English and Arabic on desktop and mobile.

Version 0.2.0 was exercised on isolated MariaDB sites with synthetic records. Checks covered fresh installation, repeated migration from 0.1.0, original record preservation, all 13 DocType permission models, role and facility boundaries, twelve clinical checks, English and Arabic Desk routes and narrow screens. See [reproducible checks](CONTRIBUTING.md). Use only native FDI input or a provider-confirmed conversion with explicit provenance. Undeclared numbering and unconfirmed conversions stay unassessed. No automatic conversion runs.

These checks do not establish production security, clinical correctness, performance at scale or MOHAP acceptance. Verify the applicable profile and licensing independently.

[MIT](LICENSE) covers this repository. Dependencies and terminology have separate licenses.
