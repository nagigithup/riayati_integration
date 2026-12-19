# Optional local dental adapter

The core app has no dental dependency. The reference chart informed tooth, surface and status handling. No chart code or data is bundled. Enable the facility switch only for a trusted, permission-aware local provider. Register one callable in the provider app's hooks.

```python
riayati_dental_adapter = ["example_app.dental.events"]
```

The callable accepts keyword arguments `facility` and `encounter` containing local record names. Check the signed-in user's access to the original chart, patient, practitioner, facility and encounter. Return only records attributed to that visit. Avoid querying a patient's entire chart when the source cannot establish the visit. Use no network, writes or payload logs.

Return `None` if unavailable, or an iterable of mappings with these fields.

| Key | Contract |
| --- | --- |
| facility, encounter, patient, practitioner | Exact local keys matching the supplied facility and encounter and its source links |
| numbering_system | Required explicit FDI. Missing or other systems stay unassessed even when digits overlap. |
| source_numbering_system, conversion_confirmed | Native FDI needs no conversion. For any non-FDI origin the provider must declare its source and explicitly confirm its conversion with the boolean True. An unconfirmed conversion remains unassessed. |
| tooth | Two-digit FDI, quadrants 1–4 with positions 1–8 or quadrants 5–8 with positions 1–5 |
| surface | Optional Mesial, Distal, Buccal, Labial, Lingual, Palatal, Occlusal or Incisal. Emit one row per surface. |
| status | Existing Finding, Planned, In Progress, Completed or Cancelled. Cancelled entries are skipped for coding. |
| finding, procedure | At least one nonempty local key, mapped under Dental finding or Dental procedure. Exclude narrative and clinical payloads. |

A manager grant and readable source records are required. Disabled or missing providers and denied reads yield Unassessed. Multiple providers or unexpected adapter failures yield Unverified. A malformed tooth, surface or treatment state triggers the facility's dental rule. Empty evidence on a visit marked Recorded needs review. Mark explicitly inapplicable visits on the visit mapping.

Coverage concerns mapping availability. Planned care never proves completion. No FDI conversion, billing or external submission is performed. Confirm the applicable tooth numbering, surfaces, codes and licensing using [register entries 15–18](REQUIREMENTS.md).
