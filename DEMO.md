# Presenting the offline message lifecycle

[Interactive patient journey](INTERACTIVE_DEMO.md) · [Separate site setup](INTERACTIVE_SETUP.md)

[العربية](DEMO_AR.md) · [Setup and permissions](HL7.md) · [Field register](MESSAGE_SPEC.md)

This demonstration uses generated examples on an isolated local site. It has no live connection or official certification. An AA acknowledgement here is a scripted response. It proves nothing about an external receiver.

## Guided presentation

Use the [installation guide](INSTALLATION.md) to provision the isolated site. Sign in as the designated presenter and open `/desk/riayati/riayati-demo-center`. Confirm the synthetic data banner. Change the account language with Arabic or English. A language change reloads Desk and preserves the run. Choose Next, Previous or a numbered step. On phones use the step selector.

1. **Overview.** Confirm a new run with Reset Demo. The six cases start with two accepted, two invalid, one rejected and one waiting for retry.
2. **Registration.** Identify the preloaded outpatient by the local training MRN.
3. **Identity.** Explain the synthetic Emirates ID. No authority was queried.
4. **Consent.** Show the grant, purpose and visit. Revocation prevents further clinical access.
5. **Encounter.** Match the GP, facility and visit to the isolated training context.
6. **Assessment.** Review diagnoses and vital signs. The DG1-6 conflict prevents diagnosis export.
7. **Dental.** Distinguish the internal planned FDI example from an optional provider. Review available charts separately under source permissions.
8. **Results.** Inspect the modelled lab value. Generate P, F and C in order for the separate heart-rate ORU. Each action runs the local simulator.
9. **Draft.** Create the guided A04 in the displayed training series.
10. **Validation.** Select Validate and Preview HL7. Find the MRN, visit and test processing ID T.
11. **Acceptance.** Select Queue and Simulate once. Explain the locally generated AA.
12. **Correction.** Compare the incomplete identity and complete draft. An AR remains rejected. A separate A08 illustrates demographic correction.
13. **Recovery.** After backoff select Requeue retry, then Simulate once. Check AA and one retry.
14. **Viewer.** Open the viewer, launch the local session and inspect the results. Return with browser Back.
15. **History.** Review the latest 50 authorized steps. The protected access log remains a separate administrative record.

Steps 2–7 use the preprovisioned visit. They do not create patients, chart entries or consent decisions. The three observations and guided A04 use a separate series from the six-case overview. Reserve guided series on this site for the presenter. Reset appends a batch and preserves previous history. If access is unavailable, check the named presenter, session, switches, bindings, grant and consent. Never override a denial for a presentation.

## Before the session

Sign in with the named demo Manager and open **Riayati Message Monitor** in Desk. Check **OFFLINE SIMULATION MODE**, the training facility and the creation dates. Use a private browser window for screen sharing. Keep the password, browser diagnostics and site configuration off screen.

The dedicated demo may already show the recovered state. Select **Reset Demo** and confirm to begin a new run with a pending retry. The action selects today's dates and clears event and status filters. It keeps every previous message, attempt and access decision. **Include current practice messages** adds this session’s guided registration and clinical results. **Current demo** selects the newest reserved series. If requested to refresh after a concurrent reset, reload before continuing.

| Point in the demonstration | Total | Accepted | Rejected | Validation failed | Queued | Retry pending | Retries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| After reset | 6 | 2 | 1 | 2 | 0 | 1 | 0 |
| Retry requeued | 6 | 2 | 1 | 2 | 1 | 0 | 0 |
| Retry simulated | 6 | 3 | 1 | 2 | 0 | 0 | 1 |

## Walk through the six messages

1. Select the **A04** synthetic outpatient registration. The timeline shows the latest step first. Read upwards from Draft through Ready and Queued to Simulated Accepted. Choose **Preview HL7**. Point out T at MSH-11, the two PID-3 identifiers, the Arabic name and the visit at PV1-19. Hide the preview.
2. Filter to **A08**. The single demographic correction reuses the MRN and visit. Compare the revised name and new MSH-10 control ID. Clear the event filter.
3. Filter to **Validation Failed**. Open **Missing identity** and **Missing practitioner license**. Read the PID-3 and PV1-7 findings. Neither case has a sendable preview. To illustrate correction, choose a complete fixture in a new series. Clear the status filter.
4. Open the visit with kin, allergy and procedure. Its local validation succeeded. The simulator then returned AR. The rejection is terminal and has no retry action.
5. Open the **Passport example**. The first attempt timed out. Wait until the displayed time, then select **Requeue retry**. Show the queued count. Select **Simulate once** to generate AA. The six timeline entries retain the timeout and the same control ID. Compare the totals above.
6. On a separate isolated simulation site without the presentation flags, choose **Create draft** and an unused series from 1 to 9999. Select **Validate**, **Queue** and **Simulate once**. Use a malformed or mismatched reply to show Failed, or an application error for AE. Create a second draft and **Cancel** it to show Cancelled. A temporary failure allows bounded manual retries. No timer advances the queue. Reusing identical inputs opens the original record.

The case with a diagnosis deliberately stops at DG1-6. The published type length conflicts with its examples. Keep the field unresolved. Do not shorten it or assign a guessed code. End by hiding previews and signing out.

## Restricting reset

Follow the [isolated setup](HL7.md) first. Only the exact site name `riayati-demo.localhost` can expose reset. Its private site configuration must set integer `riayati_demo_reset` to 1, `riayati_demo_operator` to the named Manager account and `riayati_demo_facility` to the synthetic facility document name. Keep these settings out of shared bench configuration. Enable both profiles and use at least one retry. Revoking the grant or disabling either demo switch removes access. Reserved series start at 10000. The guided walkthrough supports runs 10000–19998 and pairs each run with training series 19999 minus the run number. Keep those series free for the presenter. Earlier series remain subject to the site's retention controls. On other isolated sites **Run demonstration** with a new ordinary series provides the same scenarios without reset.

Each authenticated login starts a separate guided run. Tabs sharing a login share a run. Use separate browser profiles for concurrent presentations. Reset retains earlier history.
