# Riayati Integration

[العربية](README_AR.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](ROADMAP.md)

**0.1.0 is an unofficial offline readiness foundation under development.** It helps UAE healthcare teams review synthetic identity, practitioner and visit mappings on a local Frappe Healthcare site. It has no MOHAP certification, official affiliation or operational Riayati connection. No submission, lookup, SSO, messaging or live mode is available.

Use a disposable local development site with synthetic data. The checks are provisional and do not establish clinical, legal or interface compliance.

## Install

Use a v16 Bench with Frappe, ERPNext and Healthcare installed on the site and MariaDB as its database. The tested stack uses Frappe 16.63.2, ERPNext 16.62.0, Healthcare 16.9.0, Python 3.14.3 and MariaDB 10.11. This release targets the Python 3.14 series. Other major versions and database backends are untested.

From the bench root, substitute the name of your local site.

```sh
SITE=example.localhost
bench --site "$SITE" backup --with-files
bench get-app --branch version-16 https://github.com/nagigithup/riayati_integration.git
bench --site "$SITE" install-app riayati_integration
bench --site "$SITE" migrate
bench build --app riayati_integration
bench --site "$SITE" clear-cache
bench --site "$SITE" list-apps
```

Restart the local development server if it was running before installation.

## First review

1. Assign **Riayati Manager** to a trusted site-wide steward. Grant the necessary read permissions on Company, Patient, Healthcare Practitioner and Patient Encounter separately.
2. Open **Riayati** (`/desk/riayati`) in Desk. Create one facility mapping per Company with a unique facility license and MRN authority.
3. In **Riayati Settings** (`/desk/riayati/riayati-settings`), select the default facility and enable offline review. Review starts disabled. This switch gates the report and local preview. Managers can prepare mappings while it is off.
4. Map an active practitioner with an enabled User and a valid license interval. Add patient identities, then link an encounter to its matching identity and provider. Record manual issues under the same facility.
5. Open **Riayati Readiness** (`/desk/riayati/query-report/Riayati%20Readiness`). Review counts with a data steward. A zero count alone does not establish readiness. Set the user's language to Arabic or English in Desk to switch languages.

## Architecture and scope

The app stores independent Frappe documents. Validation runs on these documents only. There are no clinical save hooks, scheduled jobs, outbound clients or automatic edits to source records.

| DocType | Purpose |
| --- | --- |
| Riayati Settings | Single site-wide switch and default report facility |
| Riayati Facility Mapping | One Company per facility, license and issuing authority |
| Riayati Practitioner Mapping | Practitioner, specialty, license, inclusive validity dates and local authorization |
| Riayati Patient Identity | Patient, immutable site-unique MRN, nationality, identifier, issuer and verification |
| Riayati Visit Mapping | One immutable visit ID per encounter, with matching company, patient and practitioner |
| Riayati Readiness Issue | Manual clinical coding, dental coding or identity issue with optional encounter |

The report includes people mapped to the selected facility or present in a non-cancelled encounter for its Company. Encounters without a Company and unrelated master records are outside that scope. Duplicate groups count distinct patients with the same normalized identifier, type and issuer within that facility. No records are merged. Coding counts reflect manually logged issues only. The local Python helper `riayati_integration.preview.check_visit` accepts a mapping name and returns flags for an authorized manager.

Emirates IDs are checked for shape only (15 digits beginning with 784). Arabic-Indic and Persian digits are converted to ASCII. Passport and GCC formats use provisional local rules. An exception needs a reason and cannot be verified. Verification requires first name, last name and date of birth.

## Access and limitations

Managers can read sensitive identifiers across the site, even where access to source records differs. Creating or saving a mapping also checks linked document access. **Riayati Reviewer** can read settings, select facility references and see aggregate counts. Counts can include people outside a reviewer's clinical permissions. Only grant these roles to trusted site-wide staff. The facility scopes the report and cross-link checks. It is not a tenant boundary. Use separate sites for mutually isolated organizations.

Identifiers are stored in the local database. Protect backups and restrict administrator access. This app has no transport code. Other apps and bench services have independent network behavior. See [SECURITY.md](SECURITY.md) before testing.

## Development

Run `python -m unittest discover -s tests` from the repository root. See [CONTRIBUTING.md](CONTRIBUTING.md) for isolated integration tests and [ROADMAP.md](ROADMAP.md) for future work.

[MIT](LICENSE) applies to this repository. Frappe, ERPNext and Healthcare are separately installed dependencies with their own licenses.
