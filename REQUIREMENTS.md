# Riayati requirements register

Public material reviewed 19 December 2026 for the offline 0.2.1 design. Start with the MOHAP [resource index](https://mohap.gov.ae/en/riayati/resources) and [specifications](https://mohap.gov.ae/en/riayati/resources?page=2). The publication list alone cannot establish the contractual versions or implementation profile for a particular facility. Reconfirm with the onboarding team before any exchange design.

**Confirmed** means the named document expressly describes the rule within its scope. **Conditional** requires a specific profile, organization, patient circumstance or event. **Unverified** marks a gap or interpretation requiring an answer. Each implementation choice is a local check. No severity is a MOHAP classification.

## Source key

| Key | Public document and version | Sections used |
| --- | --- | --- |
| P | [Healthcare data confidentiality and privacy policy](https://mohap.gov.ae/documents/20117/590019/Riayati_Confidentiality_and_data_privacy_policy_V1.2.pdf/114cf9a6-69d8-32a1-53e7-6ef447d1a7f8), RYT-PGM-POL-003 v1.2, cover 11 Jun 2020, revision table Sep 2023 | §§4.1–4.2.2 pp 7–8, sensitive and VIP access, emergency access, user authorization and audit pp 8–12 |
| S | [Information and Cyber Security Standard](https://mohap.gov.ae/documents/20117/1608981/Riayati_PGM_POL_Information-and-Cyber-Security-Standard_v1.0.pdf/8fbb8144-96bd-2a23-b18a-dcb9283850aa), RYT-PGM-POL-002 v1.0, 25 Oct 2020 | §4.8 applicability, §5.4 ACM4.1, OPM5.6.2–3 pp 74–75 |
| T | [Integration, Terminology and Coding Standards](https://mohap.gov.ae/documents/20117/674129/Riayati_Integration_Terminology_and_Coding_Standards_v2.1.pdf/14228d81-1e58-8ffc-91d1-a675bf240e6f), RYT-PGM-TECH001 v2.1, 29 Jun 2022 | §2.1.1 pp 5–8, terminology table 103 p 13 |
| A | [HL7 and C-CDA bundle](https://mohap.gov.ae/documents/20117/2371969/Riayati%20HL7-CCDA%20Specification.zip/dafab522-e15a-746d-09a3-72ab701c84d8), ADT Inbound RYT-HIE-ICD-001 v4.2, 17 Nov 2025 | MSH-4, PID pp 20–27, PD1 pp 28–29, NK1, PV1, PR1 |
| C | Same bundle, C-CDA Inbound RYT-HIE-ICD-010 v4.2, 17 Nov 2025 | §6, allergies p 17, diagnoses p 23, procedures p 34, medications p 37, vital signs p 52 |
| O | Same bundle, ORU Inbound RYT-HIE-ICD-002 v4.2, 17 Nov 2025 and OMP Inbound RYT-HIE-ICD-005 v4.2, 17 Nov 2025 | ORU §4.7.1 pp 41–42, OMP RXO-1.1 |
| N | [Newborn screening results](https://mohap.gov.ae/documents/20117/1653922/Riayati_PGM_PMO_Newborn%20Screening%20Results_V0.3-%20updated.pdf/ccbf289a-d07a-2db4-e849-25ccb1dfa282), 1 Mar 2024, filename v0.3 | Introduction and objective p 4 |

## Decisions and gaps

| ID | Status | Source and finding | Offline treatment and open action |
| --- | --- | --- | --- |
| 01 | Confirmed | P p 12 and S ACM4.1 cover individual identity, role-based access and appropriate scope. | Require named users, roles and facility grants. Confirm provider onboarding and staff verification separately. |
| 02 | Conditional | S §4.8 ties control applicability to facility classification and onboarding. | Obtain the facility classification, applicable controls and assessment procedure. |
| 03 | Confirmed | P p 12 and S OPM5.6.2–3 address accountable access, audit monitoring and log protection. | Minimize access data, restrict deletion and editing. Operational oversight and independent tamper protection remain open. |
| 04 | Unverified | S OPM5.6.2–3 does not establish one retention interval for this app across facilities. | Obtain an approved retention, export, review, disposal and incident process. No automatic purge. |
| 05 | Confirmed | P §4.1 distinguishes data contribution from caregiver viewing and describes contribution without separate explicit patient consent. | No upload capability. Local review never authorizes contribution or disclosure. |
| 06 | Confirmed | P §§4.2–4.2.2 describes an opt-out default and recording the choice on each visit, with paper or digital evidence. A PD1-11 requires an explicit opt-in/out value for each visit in that profile. | Retain dated decisions and local evidence references. Never infer a grant from silence. |
| 07 | Unverified | P §4.2 and A PD1-11 leave implementation questions about a missing decision, global versus facility scope and later portal changes. | Obtain approved form, language, identity proof, decision precedence, revocation timing, expiry, reconciliation and downtime rules. Local mode starts unconfirmed. |
| 08 | Conditional | P §§4.2.1–2 and pp 8–12, A PD1-12 cover representation, sensitive records, VIP and emergency circumstances. | Record representative references. Confirm authority and exceptions. No emergency override or VIP access is implemented. |
| 09 | Confirmed | A MSH-4, PID-3 and PV1-19 identify sending facility, facility-specific primary MRN and unique visit. PID-3 describes secondary Emirates ID, GCC ID or passport. | Track a facility license and authority, one primary identity on new entries, one current credential and one visit mapping. Keep existing stricter site-wide MRN and visit ID uniqueness. Confirm allocation rules and multiple credentials. |
| 10 | Conditional | A PID-3 pp 20–21, PID-6 and PID-28 describe missing ID categories and additional demographics when identifiers are absent. | Keep visitor, pending, emergency and unidentified cases explicit. Never store placeholder numbers as verified IDs. Confirm GCC treatment, issuer rules, exceptions and follow-up deadlines. |
| 11 | Conditional | A PID-21/24/25, NK1 and PV1-4 describe maternal and birth details. N p 4 concerns screening providers. | Record maternal identity and birth order when known. Reconcile PID-21 optional column and narrative with MOHAP. Screening rules cannot be generalized to all births. |
| 12 | Confirmed | T §2.1.1 identifies demographic updates and merge events. | Record local correction and merge decisions only. Obtain approved matching, survivor, reversal and reconciliation procedures. |
| 13 | Conditional | A PV1-7 describes practitioner licensing authorities including MOHAP, DHA and DOH. | Track authority, license, specialty, active account and dates. Verify applicable authority, delegated access and accepted license formats. No registry lookup. |
| 14 | Conditional | T §2.1.1, A PV1 and C §6 cover encounter information and clinical sections by profile. | Check visible structured evidence and note presence. Obtain applicable event matrix, mandatory sections, null reasons, note templates, amendments and cancellation rules. |
| 15 | Confirmed | T table 103 lists ICD-10-CM, SNOMED CT, CPT, CDT, LOINC and UAE Drug List. A PR1-3 distinguishes dental CDT and other CPT4 procedures. | Support versioned local mappings without shipping terminology. Confirm commercial rights and which profiles apply. |
| 16 | Unverified | T table 103 refers to historical ICD-10-CM 2018, CPT4 Jan 2018 and CDT 2011–12. O OMP RXO-1.1 references DOH Drug Code. | Obtain current editions, permitted crosswalks and applicable drug identifiers for each workflow. Never infer currency from a publication date. |
| 17 | Conditional | O ORU §4.7.1 describes LOINC observations and measurement units. C §6 describes vital signs. | Check observation presence locally. Confirm accepted units, precision, code bindings and whether UCUM applies. |
| 18 | Confirmed | T table 103 p 13 lists UNS for dental numbering. A PR1-3.3 and C §6 procedure entries specify CDT in their dental contexts. | Preserve native FDI and check for a separately approved UNS reference when requested. Validate the applicable procedure mapping. No conversion or exchange runs. |
| 18a | Unverified | T table 103 does not supply a verified FDI crosswalk, accepted surface vocabulary, primary dentition conversion or treatment-state rules for this facility. | Require independent confirmation before counting a numbering reference. This local control does not establish official acceptance. Reconfirm the applicable profile and terminology edition. |
| 19 | Unverified | The public resource list does not determine this installation’s onboarding package. | Obtain written profile versions, security assessment, test environment approval and acceptance criteria before planning any transport. |

No external specification, clinical payload, terminology workbook or proprietary code list is distributed here. Review the register whenever an official revision, facility profile or local policy changes.
