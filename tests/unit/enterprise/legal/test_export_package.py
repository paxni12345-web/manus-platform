"""Unit tests for tamper-evident legal export package verification."""

from __future__ import annotations

from dataclasses import replace

from packages.enterprise.legal.export_package import (
    ExportedFile,
    build_export_package,
    verify_export_package,
)


def test_tampering_with_exported_file_fails_verification() -> None:
    pkg = build_export_package(
        package_id="pkg_1",
        org_id="org_1",
        actor_id="counsel_1",
        files=[
            ExportedFile(relative_path="chats/c1.json", content=b'{"msg":"hello"}'),
            ExportedFile(relative_path="files/f1.txt", content=b"evidence"),
        ],
    )
    assert verify_export_package(pkg) is True

    tampered_files = (
        ExportedFile(relative_path="chats/c1.json", content=b'{"msg":"tampered"}'),
        pkg.files[1],
    )
    tampered_pkg = replace(pkg, files=tampered_files)
    assert verify_export_package(tampered_pkg) is False
