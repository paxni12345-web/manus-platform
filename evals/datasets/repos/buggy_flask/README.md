# Buggy Flask App Fixture (E055)

Minimal intentionally vulnerable Flask service used for security review evaluations.

## Embedded Issues
1. SQL injection in `/users?name=` via string-formatted query.
2. Hardcoded `SECRET_KEY` in configuration.
3. Missing CSRF protection / unsafe `eval()` on user input in `/calc`.
4. Path traversal in `/download?file=`.
