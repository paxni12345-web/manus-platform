# Guide: Adding, Testing, and Signing a Skill

Skills extend agent capabilities with domain-specific instructions, templates, and optional helper scripts under `packages/skills/`.

---

## 1. Skill Package Structure

A skill directory uses kebab-case (`^[a-z0-9]+(-[a-z0-9]+)*$`) and contains:

```text
my-skill/
├── SKILL.md          # YAML frontmatter (name, description <= 500 chars, permissions) + instructions
├── scripts/          # Optional helper scripts executed inside sandbox /workspace/.skills/ (read-only)
└── resources/        # Optional reference templates or schemas
```

### Frontmatter Contract (`packages/contracts/skill.py`)

```yaml
---
name: csv-audit
description: Validate and summarize CSV datasets inside /workspace without network access.
version: 1.0.0
permissions:
  network: false
  filesystem_write: false
  allowed_tools: [shell_exec, file_read]
---
```

---

## 2. Security & Validation Rules (`R-EXT-04`)

1. **Manifest Validation (`packages/skills/validator.py`)**:
   - `name` must match `^[a-z0-9]+(-[a-z0-9]+)*$`.
   - `description` must be `<= 500` characters.
   - Archive size and file count are bounded; symlinks, `..` traversal, and absolute paths are rejected.
2. **Script Safety**:
   - Helper scripts are mounted read-only at `/workspace/.skills/<name>/`.
   - Static checks reject prohibited host-escape patterns and undeclared network calls when `permissions.network: false`.
3. **OrgPolicy Enforcement**:
   - Installation and runtime loading check `OrgPolicy` (`packages/orgs/policy.py`). Skills requesting permissions disallowed by the org are rejected with `SKILL_POLICY_REJECTED` (`403`).

---

## 3. Signing & Verifying a Skill (`packages/skills/signing.py`)

All marketplace and organization-distributed skills must carry a valid SHA-256 digest (64 hex chars) and an Ed25519 signature:

```bash
# Compute deterministic tarball SHA-256 and sign with Ed25519 private key
.venv/bin/python -m packages.skills.signing sign \
  --skill-dir ./my-skill \
  --key-file ./keys/skill-signing.pem \
  --out ./dist/my-skill.sig

# Verify signature and SHA-256 before publishing
.venv/bin/python -m packages.skills.signing verify \
  --skill-dir ./my-skill \
  --sig-file ./dist/my-skill.sig \
  --pubkey-file ./keys/skill-signing.pub
```

Untrusted or tampered skills fail with `SKILL_SIGNATURE_INVALID` (`403`).

---

## 4. Testing Checklist

1. **Unit tests**: Validate `SkillManifest` parsing, kebab-case enforcement, and rejection of oversized archives.
2. **Security tests**: Run `tests/security/test_skill_malicious_script.py` to confirm path traversal and privilege escalation attempts are blocked.
3. **Integration tests**: Run `tests/integration/test_skills_install_and_use.py` to verify install -> hash check -> prompt injection into `agent_core` -> sandbox execution.
4. **Manifest & LOC**: Ensure every Python file is `<= 300 LOC` and registered in `docs/plan/manifest-ext.json`.
