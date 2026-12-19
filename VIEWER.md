# Local Clinical Viewer

**LOCAL DEMONSTRATION — SYNTHETIC DATA**

[العربية](VIEWER_AR.md) · [Training prerequisites](CLINICAL.md)

## Setup and use

1. Use an isolated training site with the pinned visit described in the clinical guide. Install the optional `viewer` extra in its dedicated environment. Tested with PySAML2 7.5.5 and SignXML 4.5.1, both Apache-2.0. They remain optional for other features. Never replace shared bench dependencies to run a demo.
2. After migration set integer `riayati_local_viewer` to 1 on that site only. As a Riayati Administrator open **Riayati Simulation Settings**. Both underlying simulation switches must be on. The viewer defaults off. Select **Ephemeral training**, set a 5–30 minute certificate lifetime, a 30–300 second viewer lifetime and 0–4 fictional other sources. Enable the local viewer. Only transient, locally generated credentials are supported. There is no key upload or persistent signing key.
3. As the pinned Physician with an active Manager grant, sign into Desk. Open **Clinical Viewer** and **Launch local viewer**. Inspect the encounter, assessment, allergies, medication, test results, dental example and document revisions. Series 1 is selected by default. Open the clinical exercise first to generate revisions. Without generated versions the page labels its preliminary preview. History is confined to one visit. **Close viewer** revokes the temporary view.
4. Disable the viewer and remove the site switch after the exercise. Expiration, invalid certificate settings, missing optional libraries, disabled users, loss of grant, revoked consent or an unauthorized source deny subsequent launches or reads.

## Security boundary

The local service builds and parses a private SAML 2.0 AuthnRequest and a signed Response in memory. PySAML2 handles SAML models. SignXML signs and validates with a per-launch synthetic X.509 certificate. There is no inbound assertion endpoint. Only the verified signed element is used. Checks cover issuer, audience, assertion period, identity, recipient, request correlation and scoped session binding. Atomic replay markers expire in the site's Redis cache. The response never leaves the process. The browser receives only an expiration time from launch. A live Desk session, facility grant and clinical authorization are rechecked on each read. The page clears on close, navigation or timeout. Access logs contain action names and opaque references. No external authentication takes place.

Record Indicator is a deterministic simulation. A configured count above zero produces a true flag. Zero means no additional contribution in the exercise. No other organization's records are retrieved.

## Official dependencies

The [MOHAP SSO guide](https://mohap.gov.ae/documents/20117/674747/Riayati_HIE_Single_Sign_On_SSO_v2_638350344098309070.pdf/105ab709-0026-73de-348e-fa132a4f8dd8), RYT-HIE-ICD-SSO-012, 26 May 2021 v2 on the cover, was checked on 20 December 2026. SHA-256 29ca439dfd43e4a3034e2c45724a44be808cff36a8569ac4a810cd0b99e22634.

| Section | Public evidence and decision |
| --- | --- |
| §§3–4 pp 6–9 | The guide discusses SAML 2.0 and labels a flow SAML 1.1. Confirm protocol, initiation, bindings, trust, metadata, algorithms, certificate chain, clock tolerance, user provisioning and consent handling. The app's local 2.0 exchange is a training choice. |
| §§5–6 pp 9–12 | Clinical license and role, embedded MRN and initiating facility. The URL parameters are proposals. Confirm approved roles, assigning authorities, patient context and exact names. This app uses local identities and a fixed private audience. No patient appears in a URL. |
| §7 pp 13–14 | The public indicator describes MRN and facility, optional organization authority, flag and num_sources excluding the requester. Confirm authentication, authorization, errors, confidentiality and current semantics. No API call is implemented. |

The [Narbase reference](https://github.com/Narbase/RiayatiSSO/tree/d8873e6ea6859f76e646a52364c2f205a951cf5a) is a Kotlin response generator using Java SAML tooling. The reviewed tree had no declared license. No code, keys, certificates or other assets were incorporated. The implementation is independent.
