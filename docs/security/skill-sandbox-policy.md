# Security Policy: Skill Installation & Sandbox Execution

**Scope**: `E2` Skills (`packages/skills/`, `apps/api/routers/skills.py`) covering validation, cryptographic signing, sandbox mounting, and organization policy enforcement (`R-EXT-04`).

---

## 1. Core Security Invariants

1. **Signed Integrity (`packages/skills/signing.py`)**:
   - Organization and marketplace skills require a valid `SHA-256` digest (64 hex characters) and an Ed25519 signature verified against trusted public keys before installation (`SKILL_SIGNATURE_INVALID` `403`).
2. **Strict Manifest & Archive Validation (`packages/skills/validator.py`)**:
   - `SkillManifest.name` must be kebab-case (`^[a-z0-9]+(-[a-z0-9]+)*$`).
   - `description` is capped at `500` characters.
   - Zip/tar extraction rejects `..` traversal, absolute paths, symlinks escaping the skill root, and oversized archives (`SKILL_INVALID_MANIFEST` `400`).
3. **Read-Only Sandbox Mounting**:
   - Installed skills are mounted read-only under `/workspace/.skills/<name>/` inside the task sandbox. Tasks cannot modify skill scripts at runtime.
4. **Least-Privilege Permissions & `OrgPolicy` Gate**:
   - Skills declare `SkillPermissions` (`network`, `filesystem_write`, `allowed_tools`).
   - Before installation or runtime loading, permissions are evaluated against `OrgPolicy` (`packages/orgs/policy.py`). Disallowed permissions fail with `SKILL_POLICY_REJECTED` (`403`).
5. **Untrusted Prompt Wrapping**:
   - Loaded skill instructions are bounded and isolated from system-level security invariants.

---

## 2. Verification

- `tests/security/test_skill_malicious_script.py`: Verifies path traversal, undeclared network access, tampered signatures, and policy-violating skills are blocked.
- `tests/integration/test_skills_install_and_use.py`: Verifies end-to-end install, hash verification, and sandboxed execution.
