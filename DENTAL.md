# Optional offline dental adapter

## Set up a facility

Use an isolated development site and synthetic records. The core app has no dental dependency. Install both the local provider and consumer version 0.2.1 when using the Phase 3A extensions. Synchronize DocType metadata and refresh caches after updating. Register a single local callable in the provider app's hooks.

```python
riayati_dental_adapter = ["example_app.dental.events"]
```

1. Enable offline review in Riayati Settings. In the facility mapping, enable the local dental adapter and select a dental rule other than Off. Assign a named Manager with an active Manager grant for that facility and the required native source access. A grant alone cannot open another practitioner's private chart.
2. Confirm encounter routing. In a shared Company use an explicit encounter assignment or an existing visit mapping. A Company with a single mapped facility retains its existing routing. The default report facility cannot override an encounter's facility.
3. Complete the patient, practitioner and visit links. Mark a genuinely unrelated visit Not applicable. Recorded means that chart entries are expected. The default Unassessed allows inspection of accessible entries without asserting that any exist.
4. Configure licensed editions in Riayati Code System and add Riayati Code Mapping rows by facility. Use exact local keys, target codes, versions and inclusive effective dates. The check requires a single applicable approved mapping and an enabled edition with usage rights confirmed. A missing, expired or ambiguous link leaves the dental result unassessed. No codes or conversion table are bundled.
5. In the dashboard select the facility and date range. Open a dental reason to filter Riayati Findings. Source access and facility authorization are checked again when running a report.

| Category | Source key | Target |
| --- | --- | --- |
| Dental finding | The provider's local finding key | An approved terminology edition permitted for that workflow |
| Dental procedure | The provider's local procedure key | The requested procedure system, such as CDT |
| Dental numbering | FDI followed by a colon and the original two digits, such as `FDI:11` | A manually reviewed target under UNS. Check Tooth mapping independently confirmed before approving. |

The numbering check verifies the existence of an approved reference. It never computes, returns or writes a converted tooth number. The source retains FDI. Obtain independent confirmation of each mapping and the applicable implementation profile. See [requirements 15–18](REQUIREMENTS.md).

## Provider contract

The callable accepts keyword arguments `facility` and `encounter` containing local record names. Validate the current user's access to the original chart, patient, practitioner, facility and encounter independently. Use only rows attributed to that visit. Do not send notes, descriptions, identifiers outside the site or raw exception messages to logs.

Return `None` when access or data is unavailable. Return an empty sequence only for a readable visit with no chart entries. A provider can emit one mapping per surface. The following keys are local to the server.

| Key | Contract |
| --- | --- |
| facility, encounter, patient, practitioner | Exact keys for this visit. A mismatch discards the whole batch. |
| numbering_system, tooth | Explicit FDI and a two-digit tooth. Use quadrants 1–4 with positions 1–8 or quadrants 5–8 with positions 1–5. |
| dentition | Optional Permanent or Primary, matching the FDI quadrant. Mixed dentition uses separate entries. |
| source_numbering_system, conversion_confirmed | Native FDI requires no conversion. A non-FDI origin needs explicit provider confirmation. Missing numbering or an unconfirmed conversion remains unassessed. |
| numbering_target | Set UNS to require the confirmed dental numbering mapping. Providers that perform native FDI-only review can omit the target. |
| surface | Optional Mesial, Distal, Buccal, Labial, Lingual, Palatal, Occlusal or Incisal. |
| status | Existing Finding, Planned, In Progress, Completed or Cancelled. Cancelled rows are ignored after checking scope. |
| finding, procedure | Local coding references. An Existing Finding expects a finding key. Treatment events expect a procedure key. A provider may supply both. Missing keys remain missing without parsing narrative. |
| procedure_system, finding_system | Optional terminology constraints on the approved mapping. |

## Reading the results

Each dental reason counts distinct affected encounters in the selected scope. One encounter may appear in several categories. The detailed report retains one dental row per encounter and combines correction guidance. Code coverage counts mapped references among expected finding and procedure slots on active rows. A missing key contributes an expected slot. Numbering approval is assessed separately, so full code coverage alone cannot establish dental readiness. Planned treatment never proves completion.

Assessed encounters have enough evidence to check the chart, including structural failures. Missing codes and unconfirmed numbering stay unassessed even when other issues are known. An empty visit marked Recorded needs review. An empty visit without an expectation stays unassessed. Explicitly inapplicable visits are separate. Disabled or absent adapters, inaccessible sources, configuration errors and empty visits have different reasons. Source restrictions can make counts differ by viewer. Reviewers cannot drill down.

## Synthetic regression checklist

Exercise no provider, duplicate providers, disabled switches, missing and revoked grants, wrong practitioners, two facilities in one Company and direct unauthorized calls. Compare empty and inaccessible charts. Include legacy entries without keys, permanent, primary and mixed dentition, bad teeth and surfaces, malformed rows and cancelled care. Check version boundaries, duplicate mapping windows, missing rights, ambiguous numbering and a manually confirmed reference. Compare dashboard counts, filtered findings and single-visit guidance in English and Arabic at desktop and narrow widths. Confirm unchanged clinical records and no external traffic.
