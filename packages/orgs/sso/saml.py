"""SAML 2.0 Service Provider (SP) assertion parser and cryptographic verifier.

Callers: apps/api/routers/sso.py, tests/unit/orgs/sso/test_saml.py.
Constraints: <= 300 LOC; stdlib xml.etree.ElementTree + cryptography/hmac;
rejects forged signatures, wrong audience, replays, and expired assertions.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from typing import Final

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import BaseModel, Field

from packages.contracts.errors import AppError, ErrorCode

SAML_NS: Final[str] = "urn:oasis:names:tc:SAML:2.0:assertion"
SAMLP_NS: Final[str] = "urn:oasis:names:tc:SAML:2.0:protocol"
DS_NS: Final[str] = "http://www.w3.org/2000/09/xmldsig#"


class SamlConfig(BaseModel):
    """Per-organization SAML 2.0 SP and IdP trust configuration."""

    entity_id: str = Field(min_length=1)
    idp_entity_id: str = Field(min_length=1)
    acs_url: str = Field(min_length=1)
    idp_sso_url: str = Field(min_length=1)
    idp_cert_pem: str | None = None
    hmac_secret: str | None = None
    max_clock_skew_seconds: int = Field(default=120, ge=0, le=600)


class SamlAssertion(BaseModel):
    """Verified SAML 2.0 assertion claims."""

    assertion_id: str
    issuer: str
    subject_name_id: str
    email: str
    audience: str
    not_before: datetime
    not_on_or_after: datetime
    attributes: dict[str, list[str]] = Field(default_factory=dict)


def _parse_iso_utc(raw: str) -> datetime:
    normalized = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, f"Invalid SAML timestamp '{raw}'."
        ) from exc
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def canonical_assertion_payload(
    *,
    assertion_id: str,
    issuer: str,
    subject_name_id: str,
    audience: str,
    not_before: str,
    not_on_or_after: str,
) -> bytes:
    """Build deterministic canonical bytes signed by the IdP for SAML verification."""
    joined = "|".join(
        [assertion_id, issuer, subject_name_id, audience, not_before, not_on_or_after]
    )
    return joined.encode("utf-8")


def _find_text(root: ET.Element, *paths: str) -> str | None:
    for path in paths:
        elem = root.find(path)
        if elem is not None and elem.text and elem.text.strip():
            return elem.text.strip()
    return None


def _extract_attributes(assertion_el: ET.Element) -> dict[str, list[str]]:
    attrs: dict[str, list[str]] = {}
    for attr_el in assertion_el.findall(f".//{{{SAML_NS}}}Attribute"):
        name = attr_el.attrib.get("Name")
        if not name:
            continue
        vals = [
            v.text.strip()
            for v in attr_el.findall(f"{{{SAML_NS}}}AttributeValue")
            if v.text and v.text.strip()
        ]
        attrs[name] = vals
    return attrs


class SamlService:
    """Verifies SAML 2.0 responses for signature, audience, clock-skew, and replay."""

    def __init__(self) -> None:
        self._seen_assertions: dict[str, datetime] = {}

    def _evict_expired_replay_entries(self, current: datetime) -> None:
        expired = [k for k, exp in self._seen_assertions.items() if exp <= current]
        for key in expired:
            del self._seen_assertions[key]

    def _verify_signature(
        self,
        *,
        sig_b64: str,
        payload: bytes,
        config: SamlConfig,
    ) -> None:
        try:
            sig_bytes = base64.b64decode(sig_b64.strip(), validate=True)
        except ValueError as exc:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Malformed SAML signature encoding."
            ) from exc

        if config.idp_cert_pem:
            cert = x509.load_pem_x509_certificate(config.idp_cert_pem.encode("utf-8"))
            pub = cert.public_key()
            if not isinstance(pub, rsa.RSAPublicKey):
                raise AppError(
                    ErrorCode.AUTH_UNAUTHORIZED,
                    "Only RSA IdP certificates are supported.",
                )
            try:
                pub.verify(sig_bytes, payload, padding.PKCS1v15(), hashes.SHA256())
                return
            except InvalidSignature as exc:
                raise AppError(
                    ErrorCode.AUTH_UNAUTHORIZED, "Invalid SAML XML signature."
                ) from exc

        if config.hmac_secret:
            expected = hmac.new(
                config.hmac_secret.encode("utf-8"), payload, hashlib.sha256
            ).digest()
            if hmac.compare_digest(sig_bytes, expected):
                return
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid SAML HMAC signature.")

        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "SAML verification requires idp_cert_pem or hmac_secret.",
        )

    def parse_and_verify_response(
        self,
        saml_response_b64: str,
        *,
        config: SamlConfig,
        now: datetime | None = None,
    ) -> SamlAssertion:
        """Decode, parse, and cryptographically verify a base64 SAMLResponse."""
        try:
            xml_bytes = base64.b64decode(saml_response_b64.strip(), validate=True)
        except ValueError as exc:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Invalid base64 SAMLResponse."
            ) from exc

        xml_text = xml_bytes.decode("utf-8", errors="strict")
        if "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "DTD/ENTITY declarations are forbidden in SAML XML.",
            )

        try:
            root = ET.fromstring(xml_text)  # noqa: S314  # DTD/ENTITY rejected above
        except ET.ParseError as exc:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Malformed SAMLResponse XML."
            ) from exc

        assertion = root.find(f"{{{SAML_NS}}}Assertion")
        if assertion is None:
            if root.tag == f"{{{SAML_NS}}}Assertion":
                assertion = root
            else:
                raise AppError(
                    ErrorCode.AUTH_UNAUTHORIZED, "SAMLResponse missing Assertion."
                )

        assertion_id = assertion.attrib.get("ID", "").strip()
        if not assertion_id:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion missing ID attribute."
            )

        issuer = _find_text(assertion, f"{{{SAML_NS}}}Issuer") or _find_text(
            root, f"{{{SAML_NS}}}Issuer"
        )
        if issuer != config.idp_entity_id:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "SAML Issuer mismatch.")

        subject_name_id = _find_text(
            assertion, f"{{{SAML_NS}}}Subject/{{{SAML_NS}}}NameID"
        )
        if not subject_name_id:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion missing Subject NameID."
            )

        conditions = assertion.find(f"{{{SAML_NS}}}Conditions")
        if conditions is None:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion missing Conditions."
            )
        nb_raw = conditions.attrib.get("NotBefore", "")
        noa_raw = conditions.attrib.get("NotOnOrAfter", "")
        if not nb_raw or not noa_raw:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED,
                "SAML Conditions missing NotBefore/NotOnOrAfter.",
            )
        not_before = _parse_iso_utc(nb_raw)
        not_on_or_after = _parse_iso_utc(noa_raw)

        audience = _find_text(
            conditions,
            f"{{{SAML_NS}}}AudienceRestriction/{{{SAML_NS}}}Audience",
        )
        if audience != config.entity_id:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "SAML Audience mismatch.")

        sig_b64 = _find_text(
            assertion,
            f"{{{DS_NS}}}Signature/{{{DS_NS}}}SignatureValue",
        ) or _find_text(root, f"{{{DS_NS}}}Signature/{{{DS_NS}}}SignatureValue")
        if not sig_b64:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion missing SignatureValue."
            )

        payload = canonical_assertion_payload(
            assertion_id=assertion_id,
            issuer=issuer,
            subject_name_id=subject_name_id,
            audience=audience,
            not_before=nb_raw,
            not_on_or_after=noa_raw,
        )
        self._verify_signature(sig_b64=sig_b64, payload=payload, config=config)

        current = now or datetime.now(tz=UTC)
        skew = timedelta(seconds=config.max_clock_skew_seconds)
        if current + skew < not_before:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion is not yet valid."
            )
        if current - skew >= not_on_or_after:
            raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "SAML Assertion has expired.")

        self._evict_expired_replay_entries(current)
        if assertion_id in self._seen_assertions:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "SAML Assertion replay detected."
            )
        self._seen_assertions[assertion_id] = not_on_or_after + skew

        attrs = _extract_attributes(assertion)
        email_vals = attrs.get("email") or attrs.get("mail")
        email = email_vals[0] if email_vals else subject_name_id
        return SamlAssertion(
            assertion_id=assertion_id,
            issuer=issuer,
            subject_name_id=subject_name_id,
            email=email,
            audience=audience,
            not_before=not_before,
            not_on_or_after=not_on_or_after,
            attributes=attrs,
        )


__all__ = [
    "SamlAssertion",
    "SamlConfig",
    "SamlService",
    "canonical_assertion_payload",
]
