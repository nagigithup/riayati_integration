# Roadmap

## Published 0.1.0

The offline foundation provides six mapping and configuration documents, manual issues, readiness counts and local preview. Existing keys and source records remain in place.

## 0.2.0 · Offline clinical readiness

Phase 2 adds facility grants and shared-company routing, consent history, access logging, identity events, versioned coding, twelve local checks, a dental extension point and a bilingual dashboard. Review the [requirements register](REQUIREMENTS.md), permission changes and [acceptance checklist](CONTRIBUTING.md) when upgrading. Synthetic verification covers fresh installation, upgrade, repeated migrations, permission boundaries and English and Arabic Desk screens.

## 0.2.1 · Phase 3A · Offline dental review

The optional provider contract supports a single saved visit, practitioner and facility authorization, local coding keys and independently confirmed numbering references. Dashboard reasons distinguish empty visits, unavailable providers and restricted sources. The original FDI number stays in the chart. The [setup guide](DENTAL.md) describes the checks and their limits.

## 0.3.0 · Phase 3B · Offline simulation

The [offline message engine](HL7.md) exercises two documented outpatient events using generated examples. Its isolated queue records validation, simulation, failure and manual retry decisions. The [profile register](MESSAGE_SPEC.md) tracks field limits and contradictions. The [demonstration](DEMO.md) covers six cases. Verification included fresh installation, upgrades, role and facility checks, ledger reconciliation and two independent HL7 parsers.

## 0.4.0 · Clinical training

The [clinical exercise](CLINICAL.md) generates a bounded vital ORU. Laboratory, imaging and other document models remain local while ordering, reporting and template profiles are confirmed.

## 0.5.0 · Local viewer

[Local viewer](VIEWER.md) tests short-lived, signed training assertions and an explicitly simulated record indicator. External authentication and record retrieval remain out of scope.

## 0.5.1 · Interactive clinical journey

Synthetic native encounters, optional submission, four-account handoffs and per-session run isolation. See [the presentation](INTERACTIVE_DEMO.md).

## Decisions before any connectivity

Confirm the facility profile, applicable security controls, consent and exception procedures, identity correction and reversal rules, accepted editions and terminology rights. Resolve dental numbering and clinical requirements. Establish audit review, retention and independent protection. Assess loading on high-volume cohorts and obtain operational sign-off.

If separately authorized, plan an isolated synthetic sandbox with agreed interface versions, acknowledgements, failure handling and replay safeguards. External SSO and message transport remain out of scope. The [Demo Center](DEMO.md) runs locally.
