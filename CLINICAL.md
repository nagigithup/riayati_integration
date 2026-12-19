# Clinical training documents

[العربية](CLINICAL_AR.md) · [Requirements](REQUIREMENTS.md) · [ADTs](MESSAGE_SPEC.md)

## What is implemented

On a disposable, synthetic-only site a designated Manager who is also the assigned Physician can open **Clinical results** in the Message Monitor. A new series starts with a preliminary preview. Choose **Generate and simulate** once for each result. Versions 1, 2 and 3 represent preliminary, final and corrected. The exercise keeps one order number and three control IDs. Repeating a request returns its existing ledger entry. Use the version buttons to inspect prior values and preview the corresponding HL7. Filter the monitor to R01 for the complete ledger. The six-message ADT demonstration is separate.

The site administrator pins one newly generated outpatient, practitioner, visit, identity and three linked Vital Signs examples. Permission checks cover the source documents, assignment, company, practitioner user, active license, exact visit, verified identity, trial account and current visit-specific grant. Withdrawal blocks subsequent previews and generation. The app never accepts an arbitrary Patient or encounter as a simulation parameter. A changed or unavailable source can make earlier previews unavailable. The ledger stores metadata and fingerprints. It is not a medical archive.

| Section | Training source and boundary |
| --- | --- |
| Encounter and measurements | Bound synthetic Healthcare Patient, Patient Encounter, Practitioner, Vital Signs and local mappings. Heart rate 74, 74, 72 bpm. Illustrative range 60–100. Only this observation has an ORU projection. |
| Diagnoses | Primary and secondary assessment examples remain internal. DG1-6 is always blocked. |
| Laboratory | Linked fictional order and analyte, result values 93, 93 and 92 mg/dL. The range 70–110 and all examples are arbitrary training constants, unsuitable for patient care. |
| Radiology, medications, allergy and procedures | A synthetic report without images, example prescription, reaction and examination. |
| Dental | Internal planned FDI example. It does not attest that a chart provider was installed. No conversion. |
| Notes, referral and follow-up | Synthetic structured visit entries and a follow-up date seven days after the visit. |

Only the consultation and vital contexts read the training records. Remaining structured examples are generated locally. A local code cross-reference appears when exactly one approved, licensed mapping is active on the visit day. Source keys include pulse, analyte, assessment, sensitivity, medication, pollen, exam and sealant. The reference displayed is current lookup metadata. It never changes an earlier wire or authorizes a new external mapping.

## Setup

1. Follow [the isolated simulator setup](HL7.md). Use a fresh test facility, enable the two simulation switches, set consent to **Require grant**, **Caregiver viewing**, non-empty scope and visit-specific consent. The exercise has no documentary evidence. Use a dedicated training policy without a required archive reference.
2. Give a new example.test account Physician and Riayati Manager roles and an active facility Manager grant. It must have no existing practitioner. Add the integer site-only flag `riayati_clinical_demo` with value 1. Never enable these flags on a clinical site.
3. In the isolated site's Administrator bench console run the following once. Substitute the synthetic facility document name and training account. Save the returned binding only in that site's private configuration under `riayati_training`. Protect the configuration and exclude it from Git and support bundles.

```python
from riayati_integration.clinical.training import provision
from frappe.installer import update_site_config
pin = provision(facility, operator)
frappe.db.commit()
update_site_config("riayati_training", pin)
```

4. Start a fresh Desk session. The provisioner creates an enabled R01 profile when absent. If an existing profile is disabled, a Manager must review and enable it first. Revoking the facility grant or switching off the training gate denies further previews. Preserve the private binding in the isolated backup.

## Field and evidence register

The [MOHAP public bundle](https://mohap.gov.ae/documents/20117/2371969/Riayati%20HL7-CCDA%20Specification.zip/dafab522-e15a-746d-09a3-72ab701c84d8) was downloaded again on 19 December 2026. Its digest matches [the ADT register](MESSAGE_SPEC.md).

| Evidence | Implemented or pending |
| --- | --- |
| ORU RYT-HIE-ICD-002 v4.2, 17 Nov 2025, pp 12–16 | Single ORU^R01^ORU_R01, v2.5.1, test T, MSH PID PV1 ORC OBR OBX. No continuation, external delivery, image, specimen or microbiology. |
| pp 17–28 | Synthetic PID repetitions, outpatient visit, practitioner and PV1-19. Same bounded encoder as ADT. No EVN or PD1 in ORU. |
| pp 29–38 | ORC-1 RE, ORC-2/3 placer and filler, ORC-28 N with Normal, ORC-29 OBS. OBR-1 sequence, 2/3 order linkage, 4 test, 7 observation time, 22 status time, 25 result status. No OBR-24 for the vital case. RE, confidentiality and local order namespace need receiver confirmation. |
| pp 40–42 §4.7.1 | OBX-2 NM, 3 one heart-rate identifier 8867-4, 5 numeric value, 6 bpm with description, 7 range, 11 P/F/C and 14 observation time. Full replacement of the single observation. Lifecycle and corrections are local exercises. |
| ORM and lab reporting | No dedicated ORM document found in the reviewed archive. Confirm the order profile, panel codes, result grouping, specimen rules, ranges, confidentiality and correction conventions. The archive's ORU minimum lab tests remain outstanding. |
| MDM RYT-HIE-ICD-004 pp 12–13, 29–34 | T02/T04/T08/T11 documented. File and revision history say 4.2 while the cover says 4.1. Confirm operative version, TXA identifiers, accepted document types, content and lifecycle before serializing. |
| C-CDA RYT-HIE-ICD-010 v4.2 §§3–6 and OMP RYT-HIE-ICD-005 v4.2 | Confirm selected templates, identifiers, value sets, medication dictionary, sender agreements and validation artifacts. No CDA XML, MDM or prescription messages are generated. |

Independent checks run with `tests/independent_oru.py` and the two optional parsers listed in [Contributing](CONTRIBUTING.md). Run `tests/clinical_checks.py` as for the other disposable-site checks. Generic structure validation cannot establish official acceptance.
