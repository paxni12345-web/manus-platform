"""Unit tests for packages/orgs/sso/saml.py."""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from packages.contracts.errors import AppError, ErrorCode
from packages.orgs.sso.saml import (
    SamlConfig,
    SamlService,
    canonical_assertion_payload,
)


def _generate_idp_key_and_cert() -> tuple[rsa.RSAPrivateKey, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "idp.acme.test")]
    )
    now = datetime.now(tz=UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    pem = cert.public_bytes(serialization.Encoding.PEM).decode("utf-8")
    return key, pem


def _build_signed_saml_b64(
    *,
    key: rsa.RSAPrivateKey,
    assertion_id: str,
    issuer: str,
    subject_name_id: str,
    audience: str,
    not_before: str,
    not_on_or_after: str,
) -> str:
    payload = canonical_assertion_payload(
        assertion_id=assertion_id,
        issuer=issuer,
        subject_name_id=subject_name_id,
        audience=audience,
        not_before=not_before,
        not_on_or_after=not_on_or_after,
    )
    sig = base64.b64encode(
        key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
    ).decode("ascii")
    xml = f"""<samlp:Response xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
        xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
        xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
      <saml:Issuer>{issuer}</saml:Issuer>
      <saml:Assertion ID="{assertion_id}">
        <saml:Issuer>{issuer}</saml:Issuer>
        <ds:Signature><ds:SignatureValue>{sig}</ds:SignatureValue></ds:Signature>
        <saml:Subject><saml:NameID>{subject_name_id}</saml:NameID></saml:Subject>
        <saml:Conditions NotBefore="{not_before}" NotOnOrAfter="{not_on_or_after}">
          <saml:AudienceRestriction><saml:Audience>{audience}</saml:Audience></saml:AudienceRestriction>
        </saml:Conditions>
      </saml:Assertion>
    </samlp:Response>"""
    return base64.b64encode(xml.encode("utf-8")).decode("ascii")


def test_saml_rejects_forged_replayed_and_expired_assertions() -> None:
    key, cert_pem = _generate_idp_key_and_cert()
    other_key, _ = _generate_idp_key_and_cert()
    cfg = SamlConfig(
        entity_id="https://app.manus.local/sp",
        idp_entity_id="https://idp.acme.test/metadata",
        acs_url="https://app.manus.local/v1/sso/acme/callback",
        idp_sso_url="https://idp.acme.test/sso",
        idp_cert_pem=cert_pem,
        max_clock_skew_seconds=60,
    )
    svc = SamlService()
    now = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
    nb = (now - timedelta(minutes=1)).isoformat()
    noa = (now + timedelta(minutes=5)).isoformat()

    valid_b64 = _build_signed_saml_b64(
        key=key,
        assertion_id="assert-001",
        issuer=cfg.idp_entity_id,
        subject_name_id="alice@acme.com",
        audience=cfg.entity_id,
        not_before=nb,
        not_on_or_after=noa,
    )
    parsed = svc.parse_and_verify_response(valid_b64, config=cfg, now=now)
    assert parsed.email == "alice@acme.com"

    # Replay rejected
    with pytest.raises(AppError) as exc_replay:
        svc.parse_and_verify_response(valid_b64, config=cfg, now=now)
    assert exc_replay.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Forged signature rejected
    forged_b64 = _build_signed_saml_b64(
        key=other_key,
        assertion_id="assert-002",
        issuer=cfg.idp_entity_id,
        subject_name_id="alice@acme.com",
        audience=cfg.entity_id,
        not_before=nb,
        not_on_or_after=noa,
    )
    with pytest.raises(AppError) as exc_forged:
        svc.parse_and_verify_response(forged_b64, config=cfg, now=now)
    assert exc_forged.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Expired assertion rejected (beyond clock skew)
    expired_b64 = _build_signed_saml_b64(
        key=key,
        assertion_id="assert-003",
        issuer=cfg.idp_entity_id,
        subject_name_id="alice@acme.com",
        audience=cfg.entity_id,
        not_before=(now - timedelta(minutes=20)).isoformat(),
        not_on_or_after=(now - timedelta(minutes=5)).isoformat(),
    )
    with pytest.raises(AppError) as exc_exp:
        svc.parse_and_verify_response(expired_b64, config=cfg, now=now)
    assert exc_exp.value.code == ErrorCode.AUTH_TOKEN_EXPIRED
