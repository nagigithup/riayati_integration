# ADT message register · revision outpatient-sim-1

[English guide](HL7.md) · [العربية](HL7_AR.md) · [Requirements](REQUIREMENTS.md)

## Evidence and scope

Reviewed 19 December 2026. The [MOHAP resources page](https://mohap.gov.ae/en/riayati/resources?page=2) links the [original HL7 and C-CDA bundle](https://mohap.gov.ae/documents/20117/2371969/Riayati%20HL7-CCDA%20Specification.zip/dafab522-e15a-746d-09a3-72ab701c84d8). The public archive downloaded for this review matched the earlier local copy. SHA-256 `7e687375f2e912bcf9614a516e9718112c523628bc489f6b538e957b477bac19`.

| Source | Scope |
| --- | --- |
| A · HL7_ADT_IB_ICD_v4.2.pdf | RYT-HIE-ICD-001, 17 Nov 2025. Revision table pp 4–5, conventions pp 9–12, triggers and segment matrix pp 13–15, snapshot and ACK p 16, fields pp 17–53. Page references below are to A. |
| C · HL7_V3_CCDA_IB_ICD_v4.2.pdf | RYT-HIE-ICD-010, 17 Nov 2025. Separate C-CDA R2.1 document interface, introduction and §6. Its clinical sections do not define ADT fields. No C-CDA generation. |
| T · [MOHAP terminology standards](https://mohap.gov.ae/documents/20117/674129/Riayati_Integration_Terminology_and_Coding_Standards_v2.1.pdf/14228d81-1e58-8ffc-91d1-a675bf240e6f) | v2.1, §2.1.1 and table 103. Broader event inventory and terminologies. A is the more specific source for this ADT subset. |
| H · [HL7 v2.5.1 ch 3](https://hl7.eu/HL7v2x/v251/std251/ch03.html) and [HL7 table 0008](https://terminology.hl7.org/3.1.0/ValueSet-v2-0008.html) | §§3.3.4, 3.3.8 for ADT_A01 structure and order, acknowledgement codes for interpretation. HL7 semantics alone cannot establish a facility agreement. |

**Verified** below refers to published documentary evidence. **Provisional** indicates a limited encoding choice or unresolved conflict. **Simulation** indicates local-only behavior. The public bundle cannot confirm the current contracted profile for any facility. The engine cannot exchange messages.

## Events and segments

| Event | Published context, pp 13–16 | Implementation |
| --- | --- | --- |
| ADT A04 | Outpatient arrival or check-in without bed assignment | Supported synthetic outpatient registration. MSH-9.3 ADT_A01 also illustrated on p 18. |
| ADT A08 | Change to the current episode without a more specific trigger | Supported synthetic demographic correction with a full current snapshot. ADT_A01 follows H. |
| A01, A03, A11, A13 | Admission, end of visit and cancellations | Deferred. Outpatient check-in does not imply discharge. |
| A28, A31 | Creation without a visit or person-level updates and backload | Deferred. Confirm interaction with the visit requirement on p 16. |
| A40, A45, A50, A60 | Merge, move, visit-number change, IAM allergy update | Deferred. No identity mutation or allergy updates. |
| A02, A12, A05, A38 | A02 and A12 removed in 4.2. Page 15 repeats A05 and includes A38 while p 13 lists neither. | Excluded. Confirm the operative event list before expansion. |

The p 15 matrix wraps several RA entries over two lines. R means required, RA required when available, C conditional, O optional. The matrix describes presence. The subset uses H for order. Confirm order and repetitions against the site profile.

| Segment | A04 | A08 | Local treatment |
| --- | --- | --- | --- |
| MSH, EVN, PID, PV1 | R | R | Exactly one of each. Outpatient class only. |
| PD1 | RA | RA | Local gate always requires the visit decision under pp 28–29. |
| NK1 | RA | RA | Optional synthetic contact. Mother required for a newborn under p 51. Newborn flows excluded. |
| PV2 | RA | R | Include when a reason exists for A04. Require the reason on A08. |
| AL1, DG1, PR1 | RA | RA | Include available supported snapshot rows only. DG1 is blocked by the field conflict below. |
| DRG, ROL, IN1 | RA | RA | Outside the synthetic cases. |
| OBX, IN2 | O, excluded | RA, RA | Outside the synthetic cases. |
| ZSH, ZFH | Excluded | O | Outside the synthetic cases. |
| IAM, MRG | Excluded | Excluded | No generation. |

No DSC, ADD or continuation, partial update, explicit deletion or null-overwrite operation. Only the closed synthetic cases can enter this service. It never truncates a richer patient record into this subset.

## Field mapping matrix

Positions are one-based. Numbers in parentheses are published maximum lengths. Components are shown after a dot. Optional fields outside the implemented subset are omitted. The engine checks the size of escaped strings in characters. Confirm byte counting with the receiving profile.

| Reference and pages | Published type and maximum | Source and local decision |
| --- | --- | --- |
| MSH-1,2,3,4 · 17 | R ST(1), R ST(4), O HD(227), R HD(227) | Fixed separators, local OFFLINE marker and synthetic sending license. Assigned application and receiving namespaces are unresolved. |
| MSH-7,9 · 17 | R TS(26), R MSG(15) with ID(3), ID(3), ID(7) | Time in Dubai to minute precision. ADT, event and ADT_A01. Confirm any explicit UTC offset before transport. |
| MSH-10,11,12,18 · 18 | R ST(20), O PT(3), R VID(60), O ID(16) | Unique 20-character ID, forced T, 2.5.1 per field table and UNICODE UTF-8 from example. Example version differs. No production mode. |
| EVN-1,2 · 19 | R ID(3), R TS(26) | Same event and recorded timestamp as header for generated cases. |
| PID-1,3 · 20–22 | RA SI(4), R CX(250) repeated. .1 ST(15), .4 HD(227), .4.1 IS(20), .5 ID(5) | One MRN under MSH-4. Secondary pairs ICA/EID, INTNL/PPN or GCC/GCCID. Normalize Emirates digits. No placeholder or inferred exception policy. OMRN deferred. |
| PID-5,6,7,8 · 22–23 | R XPN(100) .1 FN(194) .2 ST(30), RA XPN(250), R TS(26), R IS(1) | Family and given names in the supplied script, maternal family name for GCC-only fixture, birth YYYYMMDD and sex from a subset of 0001. Enforce parent and component limits. |
| PID-11 · 23–24 | R XAD(250), .1 SAD(184), .3 ST(50), .4 ST(50), .6 ID(3) | Synthetic street, city, state description and country. Tables 0347 and RYT1145. Dubai and ARE are provisional fixture values. |
| PID-13 · 24–25 | R XTN(250), .2 ID(3), .3 ST(8), .4 ST(199) | Email-only case uses NET, Internet and a reserved invalid domain. The table permits repeats. |
| PID-15,28 · 25–27 | R CE(250) .1 ST(20) .2 ST(199), RA CE(250) | Language pair, table 0296. Nationality pair for GCC-only, 0212 or RYT1145. Language aliases and country table editions need confirmation. |
| PD1-11,12 · 28–29 | R CE(250), .1 ST(1), .2 ST(20). Protection column R, length 1 | Explicit viewing choice per visit. 0 with Global OptIn or 1 with Global OptOut per p 28. Page 29 has a spelling discrepancy. Narrative limits VIP changes to A08/A31. Leave blank for unchanged status. No VIP changes. |
| NK1-1,2,3,5 · 51–52 | R SI(4), R XPN(250) .1 FN(194) .2 ST(30), R CE(250) .1 ST(20) .2 ST(199), R XTN(250) .2 ID(3) .3 ST(8) .4 ST(199) | Optional contact case with explicit mother relationship MTH, table 0063 and email. |
| PV1-2,3 · 30 | R IS(1), O PL(80) .1 IS(20) .4 HD(227) | O outpatient. Narrative requires location for this class. Use specialty and facility license. |
| PV1-7 · 31 | R XCN(250) .1 ST(15) .2 FN(194) .9 HD(227) | Synthetic attending license, family name and authority from MOHAP, DHA or DOH. No registry attestation. |
| PV1-19,44 · 33–34 | R CX(250) .1 ST(15) .4 HD(227), R TS(26) | Facility-specific visit ID, same facility as MSH-4, explicit visit start. Never substitute transmission time. |
| PV2-3 · 35 | R CE(250) .1 ST(20) .2 C ST(199) | Short reason in .1. No invented description. Confirm conditional .2 handling. |
| AL1-1,2,3 · 46–47 | R SI(4), R CE(250) .1 ST(20) .2 ST(199), R CE(250) .1 ST(100) .2 ST(20) .3 ID(199) | Sequence, environmental type pair from 0127, synthetic key and description with SCT marker. Confirm drug allergy examples separately. |
| DG1-1,3,6 · 39–40 | R SI(4), R CE(250) .1 ST(20) .2 ST(199) .3 ID(20), R IS(2) | I10C for ICD-10. Type examples Primary and Secondary exceed IS(2). Return DG1-6 findings and withhold wire until resolved. |
| PR1-1,3,5,11,20 · 42–43 | R SI(4), R CE(250) .1 ST(20) .2 ST(199) .3 ID(20), R TS(26), C XCN(250), R ID(20) | Sequence, explicit procedure time and add action. C4 per table despite CPT4 example, CDT for dental. No surgeon case. Unconfirmed numbering blocks dental simulation. No invented tooth field. |

Codes beginning SIM- are synthetic markers only. Checks validate their local pairing, never their existence in a licensed dictionary. No real EID, licensing service, external validation, crosswalk or terminology import is involved.

## ACK decisions

A pp 11 and 16 describe receipt acknowledgement, control-ID correlation and ERR for validation errors. MSA-1 is required ID(2) using 0008, MSA-2 required ST(20) references MSH-10. ERR-2 is optional ERL(18), ERR-3 required CWE(705) within ERR. No delivery, persistence or downstream processing is proven.

| Local response | Simulation decision |
| --- | --- |
| AA | Matching MSA-2 and valid simulator header permit simulated acceptance. |
| AE or AR | H distinguishes application error and rejection. Both terminate as simulated rejection with a fixed local ERR and no blind retry. |
| Missing name, invalid identity, duplicate | Forced negative ACK exercises after a valid local build. Local choices are AE, AE and AR. Page 18 discusses consecutive duplicate IDs without assigning these exact responses. |
| Timeout or temporary fault | Eligible for bounded manual retry. The recovery scenario accepts on the next attempt. |
| Malformed or mismatched ACK | Fail closed without accepting the message or persisting arbitrary response data. |

The local ACK header uses ACK, the matching trigger and the ACK structure. A simulated error sets ERR-4 to E. These choices passed structural parsing. They do not establish a receiver agreement.

ACK event shape, local error vocabulary, retry limits, repeated identifiers after timeouts, duplicate handling and correlation policy require facility-specific confirmation. A p 11 discusses resending to a timeout. These manual simulations implement no external resend policy.
