"""A private SAML 2.0 exchange. Neither messages nor keys cross the process boundary."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

ISSUER = "urn:local:synthetic:training"
AUDIENCE = "urn:local:synthetic:viewer"
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True, repr=False)
class Principal:
    clinician: str
    facility: str
    mrn: str
    binding: str

    def attributes(self):
        return {
            "clinicianId": self.clinician,
            "role": "LocalPhysician",
            "facility": self.facility,
            "mrn": self.mrn,
            "binding": self.binding,
        }


def supported():
    try:
        import saml2
        import signxml

        return bool(saml2.VERSION == "2.0" and signxml.XMLVerifier)
    except ImportError:
        return False


def ensure(condition):
    if not condition:
        raise ValueError("Invalid local assertion")


def issue(principal, now, seconds, minutes):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from saml2 import saml, samlp
    from signxml import XMLSigner
    from lxml import etree

    ensure(30 <= seconds <= 300 and 5 <= minutes <= 30)
    now = now.astimezone(UTC).replace(microsecond=0)
    start = now.strftime(FORMAT)
    end = (now + timedelta(seconds=seconds)).strftime(FORMAT)
    request = samlp.AuthnRequest(
        id="_" + uuid4().hex,
        version="2.0",
        issue_instant=start,
        issuer=saml.Issuer(text=AUDIENCE),
        destination=ISSUER,
    )
    request = samlp.authn_request_from_string(request.to_string())
    ensure(request.issuer.text == AUDIENCE and request.destination == ISSUER)
    confirmation = saml.SubjectConfirmationData(
        in_response_to=request.id, recipient=AUDIENCE, not_on_or_after=end
    )
    subject = saml.Subject(
        name_id=saml.NameID(text=principal.clinician),
        subject_confirmation=[
            saml.SubjectConfirmation(method=saml.SCM_BEARER, subject_confirmation_data=confirmation)
        ],
    )
    conditions = saml.Conditions(
        not_before=start,
        not_on_or_after=end,
        audience_restriction=[saml.AudienceRestriction(audience=[saml.Audience(text=AUDIENCE)])],
    )
    attrs = [
        saml.Attribute(name=k, attribute_value=[saml.AttributeValue(text=v)])
        for k, v in principal.attributes().items()
    ]
    assertion = saml.Assertion(
        id="_" + uuid4().hex,
        version="2.0",
        issue_instant=start,
        issuer=saml.Issuer(text=ISSUER),
        conditions=conditions,
        subject=subject,
        authn_statement=[
            saml.AuthnStatement(
                authn_instant=start,
                session_not_on_or_after=end,
                authn_context=saml.AuthnContext(
                    authn_context_class_ref=saml.AuthnContextClassRef(
                        text="urn:oasis:names:tc:SAML:2.0:ac:classes:unspecified"
                    )
                ),
            )
        ],
        attribute_statement=[saml.AttributeStatement(attribute=attrs)],
    )
    response = samlp.Response(
        id="_" + uuid4().hex,
        version="2.0",
        issue_instant=start,
        in_response_to=request.id,
        destination=AUDIENCE,
        issuer=saml.Issuer(text=ISSUER),
        status=samlp.Status(status_code=samlp.StatusCode(value=samlp.STATUS_SUCCESS)),
        assertion=[assertion],
    )
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Local synthetic exercise")])
    cert = (
        x509.CertificateBuilder()
        .issuer_name(name)
        .subject_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + timedelta(minutes=minutes))
        .sign(key, hashes.SHA256())
    )
    root = etree.fromstring(response.to_string())
    # Keep the enveloped signature immediately after Issuer per the response schema.
    root.insert(1, etree.Element("{http://www.w3.org/2000/09/xmldsig#}Signature", Id="placeholder"))
    signed = XMLSigner().sign(root, key=key, cert=[cert], reference_uri="#" + response.id, id_attribute="ID")
    return request.id, cert, etree.tostring(signed)


def verify(exchange, principal, now, consume):
    from saml2 import saml, samlp
    from signxml import XMLVerifier, SignatureConfiguration
    from lxml import etree

    request_id, cert, wire = exchange
    ensure(cert.not_valid_before_utc <= now < cert.not_valid_after_utc)
    verified = XMLVerifier().verify(
        wire,
        x509_cert=cert,
        id_attribute="ID",
        expect_config=SignatureConfiguration(location="./", expect_references=1),
    )
    message = samlp.response_from_string(etree.tostring(verified.signed_xml))
    ensure(
        message.version == "2.0"
        and message.issuer.text == ISSUER
        and message.destination == AUDIENCE
        and message.in_response_to == request_id
        and message.status.status_code.value == samlp.STATUS_SUCCESS
    )
    (assertion,) = message.assertion
    (restriction,) = assertion.conditions.audience_restriction
    (audience,) = restriction.audience
    ensure(
        assertion.version == "2.0"
        and assertion.id
        and assertion.issuer.text == ISSUER
        and audience.text == AUDIENCE
    )
    start = datetime.strptime(assertion.conditions.not_before, FORMAT).replace(tzinfo=UTC)
    until = datetime.strptime(assertion.conditions.not_on_or_after, FORMAT).replace(tzinfo=UTC)
    ensure(start <= now < until <= cert.not_valid_after_utc and until - start <= timedelta(seconds=300))
    ensure(assertion.issue_instant == message.issue_instant == assertion.conditions.not_before)
    (auth,) = assertion.authn_statement
    (confirm,) = assertion.subject.subject_confirmation
    proof = confirm.subject_confirmation_data
    ensure(
        assertion.subject.name_id.text == principal.clinician
        and confirm.method == saml.SCM_BEARER
        and proof.recipient == AUDIENCE
        and proof.in_response_to == request_id
        and proof.not_on_or_after == auth.session_not_on_or_after == assertion.conditions.not_on_or_after
    )
    (statement,) = assertion.attribute_statement
    attributes = {}
    for attr in statement.attribute:
        (value,) = attr.attribute_value
        ensure(attr.name not in attributes)
        attributes[attr.name] = value.text
    ensure(attributes == principal.attributes())
    ensure(consume(assertion.id))
    return until
