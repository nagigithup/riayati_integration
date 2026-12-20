# A new outpatient visit in ten minutes

**Riayati Integration for Frappe Healthcare · Nagi Albashra**

[العربية](INTERACTIVE_DEMO_AR.md) · [Guided demonstration](DEMO.md) · [Isolated setup](INTERACTIVE_SETUP.md)

## Before the meeting

Open Demo Center and choose **Interactive Demo**. Sign into the separate local site with its own presenter account. The two sites have separate sessions. Keep the password manager, terminal, developer tools and login screen off the projector. Confirm the synthetic-data banner and select English. Avoid displaying any other website or clinical system.

Rehearse once. If a previous journey is visible, choose **New patient** and confirm only when ready for the first step. This registers a fresh example using the interface language. The first-ever run offers a name preset. A new journey retains prior records and ends interactive access to the previous run. A reload resumes the current step. No free-text patient details are required.

## Presenter script

| Time | Action and speaking cue |
| --- | --- |
| 00:00–00:40 | **Set the scope.** “We are running Frappe Healthcare on an isolated local site with generated patients. All acknowledgements and the viewer session are simulated here. This exercise has no government connection or certification.” |
| 00:40–01:30 | **Register.** Select a training name and register, or use New patient. Point out the new MRN. Record the synthetic Emirates ID. “We check the local format. No government identity service was consulted.” |
| 01:30–02:20 | **Consent and appointment.** Grant local caregiver viewing consent. Book the next available training slot. Show the appointment link and explain that the demonstration models early arrival. |
| 02:20–03:10 | **GP encounter.** Confirm visit-specific consent and create the consultation. Read the GP visit ID aloud. Choose a pulse such as 78 and submit it. Ask the audience to remember this value for the ORU. |
| 03:10–04:15 | **Clinical work.** Select the training assessment. Record the diagnosis and add the fictional prescription. Complete the simulated examination using the native procedure lifecycle. “The prescription is a row on this encounter. No medicine is dispensed.” |
| 04:15–04:55 | **Laboratory.** Choose a score and submit the laboratory result. Point to the Lab Test link. “This value stays in the local record. The only ORU we demonstrate carries the pulse.” |
| 04:55–05:50 | **Dental.** Select FDI 16 for a permanent tooth or 55 for a primary tooth. Confirm the dental visit grant. Show the separate dental visit ID, planned treatment and occlusal surface returned by the chart adapter. Open Dental encounter, select the Dental Chart tab and click the same tooth to show SIM-SEAL. Use Back. No numbering conversion takes place. If the adapter is unavailable, explain that the information is unassessed and skip it. |
| 05:50–07:00 | **Registration and rejection.** For optional finalization choose **Submit encounters** and confirm before drafting. Check the submission markers. Choose Create draft, Validate, Preview HL7. Compare PID-3 and PV1-19 with the record panel. MSH-11 is T. Close the preview, queue and simulate once. “AR is a scripted rejection. It stays in the history. The simulator gives no official reason.” |
| 07:00–08:00 | **Correction and A08.** Apply the preset given-name correction to the new patient. Draft, validate and preview a fresh A04. Confirm the same MRN and visit, a revised PID-5 and a new control ID. Queue and simulate AA. Change the patient's print language. Repeat for A08 and compare PID-15. The print-language mapping is a local exercise. |
| 08:00–09:00 | **Result and retry.** Draft, validate and preview ORU R01. Check OBX-5 against the recorded pulse. Queue and simulate the timeout. Wait at least one second, choose Requeue retry, then Simulate once. Show the single retry and AA. |
| 09:00–10:00 | **Viewer and evidence.** Open Clinical Viewer and launch the short-lived local session. Compare the MRN, GP visit, pulse, laboratory score and dental visit. Go Back and expand the four activity histories. “The coded diagnosis, medication, procedure, lab and dental projections await confirmation. Which facility profile, approved test cases and onboarding route should we use?” |

## Expected end state

Four messages with separate control IDs share one training MRN and GP visit. The original A04 is rejected. The corrected A04, demographic A08 and heart-rate R01 are accepted locally. There are 18 message steps, including one timeout and one retry. The dental visit has its own identity and consent. The administrative access log is separate from the presenter's message history.

If a check fails, show the finding and stop that part of the presentation. Never replace a failed message with a prebuilt example. Return to the guided exercise only after explicitly announcing a different demonstration. Close the viewer, sign out and close the private browser window after use.
