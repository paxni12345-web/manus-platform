"""Unit tests for secrets classifier."""

from __future__ import annotations

from packages.enterprise.dlp.classifiers.secrets import SecretsClassifier


def test_detects_multiple_secret_providers_without_leaking_raw() -> None:
    aws = "AKIA" + "IOSFODNN7EXAMPLE"
    gh = "ghp_" + ("A1b2C3d4E5f6" * 3)
    gcp = "AIza" + ("B" * 35)
    dsn = "postgresql://admin:supersecret@db.internal:5432/prod"
    pem = "-----BEGIN RSA PRIVATE KEY-----"

    text = f"aws={aws}\ngh={gh}\ngcp={gcp}\ndsn={dsn}\n{pem}"
    clf = SecretsClassifier()
    findings = clf.classify(text)
    categories = {f.category for f in findings}

    assert {
        "secret_aws_key",
        "secret_github_token",
        "secret_gcp_api_key",
        "secret_connection_string",
        "secret_private_key",
    }.issubset(categories)

    for f in findings:
        assert aws not in f.redacted_preview
        assert gh not in f.redacted_preview
        assert "supersecret" not in f.redacted_preview
