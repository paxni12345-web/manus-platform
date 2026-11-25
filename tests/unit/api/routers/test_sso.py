"""Unit tests for apps/api/routers/sso.py."""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.sso import router
from packages.orgs.sso.saml import canonical_assertion_payload


def _make_cert() -> tuple[rsa.RSAPrivateKey, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "idp.acme.test")])
    now = datetime.now(tz=UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    return key, cert.public_bytes(serialization.Encoding.PEM).decode("utf-8")


def _signed_saml(key: rsa.RSAPrivateKey, assertion_id: str) -> str:
    now = datetime.now(tz=UTC)
    nb = (now - timedelta(minutes=1)).isoformat()
    noa = (now + timedelta(minutes=5)).isoformat()
    payload = canonical_assertion_payload(
        assertion_id=assertion_id,
        issuer="https://idp.acme.test",
        subject_name_id="alice@acme.com",
        audience="https://sp.manus.local",
        not_before=nb,
        not_on_or_after=noa,
    )
    sig = base64.b64encode(
        key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
    ).decode("ascii")
    xml = f"""<samlp:Response xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
        xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
        xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
      <saml:Assertion ID="{assertion_id}">
        <saml:Issuer>https://idp.acme.test</saml:Issuer>
        <ds:Signature><ds:SignatureValue>{sig}</ds:SignatureValue></ds:Signature>
        <saml:Subject><saml:NameID>alice@acme.com</saml:NameID></saml:Subject>
        <saml:Conditions NotBefore="{nb}" NotOnOrAfter="{noa}">
          <saml:AudienceRestriction><saml:Audience>https://sp.manus.local</saml:Audience></saml:AudienceRestriction>
        </saml:Conditions>
      </saml:Assertion>
    </samlp:Response>"""
    return base64.b64encode(xml.encode("utf-8")).decode("ascii")


def test_sso_router_rejects_forged_saml_assertion_and_enforces_idor() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    idp_key, cert_pem = _make_cert()
    attacker_key, _ = _make_cert()

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.orgs_store = {
        "acme": {"id": org_id, "slug": "acme", "owner_id": "u-owner"}
    }
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-owner", email="owner@acme.com", name="Owner"
    )
    client = TestClient(app)

    put_resp = client.put(
        f"/v1/orgs/{org_id}/sso",
        json={
            "type": "saml",
            "domain": "acme.com",
            "sso_enforced": True,
            "config": {
                "entity_id": "https://sp.manus.local",
                "idp_entity_id": "https://idp.acme.test",
                "acs_url": f"https://sp.manus.local/v1/sso/{org_id}/callback",
                "idp_sso_url": "https://idp.acme.test/sso",
                "idp_cert_pem": cert_pem,
            },
        },
    )
    assert put_resp.status_code == 200
    txt_val = put_resp.json()["txt_value"]

    # Unverified domain cannot login
    assert client.get(f"/v1/sso/{org_id}/login").status_code == 403

    # Verify domain
    ver_resp = client.post(
        f"/v1/orgs/{org_id}/sso/domain/verify",
        json={"domain": "acme.com", "txt_records": [txt_val]},
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["verified"] is True

    # Forged assertion is rejected with 401
    forged_b64 = _signed_saml(attacker_key, "assert-bad")
    bad_cb = client.post(
        f"/v1/sso/{org_id}/callback", data={"SAMLResponse": forged_b64}
    )
    assert bad_cb.status_code == 401

    # Valid assertion succeeds
    valid_b64 = _signed_saml(idp_key, "assert-ok")
    ok_cb = client.post(f"/v1/sso/{org_id}/callback", data={"SAMLResponse": valid_b64})
    assert ok_cb.status_code == 200
    assert ok_cb.json()["email"] == "alice@acme.com"

    # IDOR check: another user cannot read org SSO config
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-intruder", email="eve@other.com", name="Eve"
    )
    assert client.get(f"/v1/orgs/{org_id}/sso").status_code == 403
