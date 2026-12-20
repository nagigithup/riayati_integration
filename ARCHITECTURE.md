# Riayati Integration for Frappe Healthcare

**Nagi Albashra · Technical architecture · v0.5.1**

[العربية](ARCHITECTURE_AR.md) · [Installation](INSTALLATION.md) · [Security](SECURITY.md) · [Onboarding](ONBOARDING.md)

## Evaluation scope

The application helps a facility review data quality, demonstrate local controls and identify onboarding questions before committing to an exchange design. A facility can evaluate mapping effort, completeness and staff workflows on isolated test records. The project carries no government endorsement, regulatory determination, clinical validation or authorization to exchange data.

## Data flow

```mermaid
flowchart TD
    User[Authenticated Desk user] --> Gate[Role, facility grant, visit and source permissions]
    Gate --> Review[Readiness checks and issue reports]
    Source[Synthetic Healthcare fixtures] --> Review
    Provider[Optional visit-specific dental provider] --> Review
    Gate --> Policy[Isolated site, local switches, consent and training binding]
    Policy --> Clinical[Internal clinical sections and versioned vital signs]
    Source --> Clinical
    Clinical --> Wire[In-memory test ADT or ORU]
    Examples[Closed ADT examples] --> Wire
    Wire --> Check[Validation and simulated ACK]
    Check --> Queue[Message metadata and attempt history]
    Queue --> Monitor[Monitor and Demo Center]
    Policy --> Trust[In-process SAML exercise and expiring session]
    Trust --> Viewer[Local viewer]
    Clinical --> Viewer
    Gate --> Log[Access decisions and change metadata]
```

There is no external destination. The readiness dashboard reviews records on demand. The separate simulation switches control the message exercises. Neither a booking nor an encounter save queues a message.

## Records and boundaries

| Group | DocTypes or source | Responsibility |
| --- | --- | --- |
| Administration | Settings, Facility Mapping, Facility Access, Encounter Assignment | Choose policies and grant dates. Explicitly assign ambiguous visits across facilities belonging to one Company. |
| Identity | Patient Identity, Identity Event, Practitioner Mapping, Visit Mapping | Verify links, maintain correction history and check active authorization. No automatic patient merges. |
| Consent and audit | Patient Consent, Access Log | Append decisions with dates and references. Scope access and preserve action metadata. |
| Readiness | Code System, Code Mapping, Readiness Issue | Track version, rights, effective dates, approval and missing or ambiguous mappings. |
| Simulator | Simulation Settings, Message Profile, Message, Message Attempt | Hold configuration, queue state, control IDs, fingerprints and ordered steps. |
| Native Healthcare | Patient, Healthcare Practitioner, Patient Encounter, Vital Signs | Read the pinned fixture under source permissions. Provisioning is an explicit one-time console action. |

All 18 app DocTypes use the Riayati prefix. Host permissions still apply. Managers cannot use an integration grant to read a restricted chart. A reviewer can review allowed aggregate information. A provisioning administrator manages settings and access logs. The built-in framework Administrator retains privileged functions. The viewer and demo add a named account restriction.

## Profile matrix

| Capability | Current implementation | Boundary |
| --- | --- | --- |
| ADT A04 / A08 | Synthetic registration and demographic correction | T mode, controlled fixtures, DG1-6 blocked |
| ORU R01 | Numeric heart rate and sequential P/F/C versions | One observation per order |
| Laboratory, radiology, medication, allergies, notes, dental, referrals, follow-up | Internal structured exercises with scoped mapping lookup | No broad clinical export or terminology distribution |
| ORM, MDM, C-CDA, OMP | Profile review and questions | No serializer |
| SAML and Record Indicator | Local signed response and configured source count | No identity federation or live lookup |
| Connectivity | No active transport | Design-only mock maintained separately |

## Failure handling

A draft must validate before queueing. A validation failure cannot produce wire content. Only queued messages can simulate a response. AA accepts locally. AE and AR reject permanently. Temporary failures permit bounded manual retry after backoff. Mismatched or malformed replies fail closed. Cancellation terminates pending work. Locks, request keys, sequence checks and unique indexes protect concurrent attempts. A failed transaction cannot leave a partial ledger step.

Use [the profile matrix](MESSAGE_SPEC.md), [clinical register](CLINICAL.md), [viewer design](VIEWER.md) and [dental contract](DENTAL.md) to evaluate the exact scope. The [verification guide](CONTRIBUTING.md) describes repeatable checks.

The private Demo Run ledger binds the current journey to the authenticated session. Earlier native records and message histories remain available for authorized administration. See [training setup](INTERACTIVE_SETUP.md).
