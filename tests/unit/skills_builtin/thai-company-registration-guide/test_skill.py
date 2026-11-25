"""Validation and runtime tests for builtin skill `thai-company-registration-guide`."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from packages.contracts.org import OrgPolicy
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files

_ROOT = Path(__file__).resolve().parents[4]
_SKILL_DIR = (
    _ROOT / "packages" / "skills" / "builtin" / "thai-company-registration-guide"
)


def test_thai_company_registration_guide_manifest_validator_and_script() -> None:
    """SKILL.md parses cleanly, passes validator, and scripts/run.py runs."""
    skill_md_path = _SKILL_DIR / "SKILL.md"
    run_py_path = _SKILL_DIR / "scripts" / "run.py"
    assert skill_md_path.is_file()
    assert run_py_path.is_file()

    content = skill_md_path.read_text(encoding="utf-8")
    manifest, body = parse_skill_md(content, files=["SKILL.md", "scripts/run.py"])
    assert manifest.name == "thai-company-registration-guide"
    assert len(manifest.description) <= 500
    assert body

    files = {
        "SKILL.md": skill_md_path.read_bytes(),
        "scripts/run.py": run_py_path.read_bytes(),
    }
    policy = OrgPolicy(allowed_tools=["file_read"], allowed_domains=[])
    validate_skill_files(files, manifest, policy=policy)

    spec = importlib.util.spec_from_file_location(
        "skill_thai_company_registration_guide_run", run_py_path
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.run({"input": "sample task payload", "items": ["a", "b"]})
    assert res["ok"] is True
    assert res["skill"] == "thai-company-registration-guide"
    assert res["item_count"] == 2
