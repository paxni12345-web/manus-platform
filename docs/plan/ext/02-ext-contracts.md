# 02 · Extension Contracts, Error Codes, API Surface & Base Modifications

> **Stage 1 Planning Deliverable** · ครอบคลุม 12 selected `E0` contracts, error codes, REST/WS endpoints สำหรับ packs ที่เลือก, กฎ versioning และตาราง base-file edits ทั้งหมดจาก `manus-ext-0-guide.md`

## 1. Selected `E0` Contracts (`packages/contracts/`, `B51`–`B52`)

| Module | Models & Enums (Exact Scope) | Validation / Behavioral Rules | Deferred Parts |
|---|---|---|---|
| `connector.py` | `ConnectorSpec`, `ConnectorAuthType(oauth2\|api_key\|bot_token)`, `ConnectorAccount`, `ConnectorStatus(active\|expired\|revoked\|error)`, `OAuthStartRequest`, `OAuthStartResult`, `ConnectorToolRef` | `scopes` stored as deduplicated `set`/`frozenset` sorted cleanly; valid status transition checks | Excluded 9 connectors only at registry level |
| `mcp.py` | `McpServerConfig`, `McpTransport(stdio\|http\|sse)`, `McpScope(user\|org)`, `McpToolInfo` | `http`/`sse` URLs must use `https` (private hosts blocked later by SSRF guard); `env_refs` must hold key names only, rejecting literal secret patterns (`sk-`, `ghp_`, `Bearer `) | None |
| `skill.py` | `SkillManifest`, `SkillPermissions`, `SkillSource(builtin\|user\|org\|marketplace)`, `SkillInstallResult` | `name` enforced kebab-case (`^[a-z0-9]+(-[a-z0-9]+)*$`); `description <= 500` chars; `sha256` 64-hex; empty permissions allowed | None |
| `memory.py` | `MemoryItem`, `MemoryScope(user\|org\|task)`, `MemoryKind(fact\|preference\|document)`, `MemorySensitivity`, `MemoryQuery`, `Citation`, `RetrievedChunk` | `k <= 20` clamped; `expires_at` in past marks item expired; `Citation` preserves doc ID/title/page/span | None |
| `schedule.py` | `Schedule`, `ScheduleKind(cron\|interval\|once)`, `MisfirePolicy(skip\|run_once\|catch_up)`, `Trigger`, `TriggerType(webhook\|email\|connector_event)`, `JobRun` | `timezone` validated via `zoneinfo.available_timezones()`; malformed 5-field cron rejected | None |
| `org.py` | `Organization`, `Member`, `Role(owner\|admin\|member\|viewer)`, `Permission`, `Invitation`, `OrgPolicy` | Empty `OrgPolicy` resolves to secure defaults (no unrestricted tools/egress); optimistic `version >= 1` | Enterprise SSO/SCIM config fields left minimal/optional |
| `notification.py` | `NotificationChannel(email\|webpush\|in_app\|slack\|line\|webhook)`, `Notification`, `NotificationPreference`, `DigestSpec` | `dedupe_key` required & non-empty; channel×event matrix defaults | None |
| `webhook_out.py` | `WebhookEndpoint`, `WebhookDelivery`, `DeliveryStatus` | Outbound URLs restricted to `https://` scheme | None |
| `template.py` | `TemplateVariable`, `TaskTemplate`, `TemplateInstantiateRequest` | Declared `variables` keys validated against `{{var}}` placeholders in `prompt` | None |
| `feedback.py` | `Feedback`, `FeedbackRating(up\|down)` | `comment` length bounded (`<= 2000` chars); optional `step_seq >= 0`; unique user+task upsert semantics | None |
| `takeover.py` | `TakeoverReason(captcha\|login\|2fa\|manual)`, `TakeoverState(requested\|active\|released\|expired)`, `TakeoverRequest`, `InputEvent` | Bounds checking on coordinates, key strings, text payload size (`<= 1024`), and rate metadata | None |
| `events/ext.py` | `ConnectorAuthRequired`, `SkillLoaded`, `MemoryRecalled`, `ScheduleFired`, `TakeoverRequested`, `TakeoverActive`, `TakeoverReleased`, `WideResearchProgress`, `PolicyDenied` | Registered into `events/union.py` `AnyEvent` + `parse_event`; full JSON roundtrip | `CreditLow` deferred to `E9` |
| *Deferred* | `packages/contracts/billing.py` (`Plan`, `CreditBalance`, `LedgerEntry`, `Invoice`, `MeterEvent`, `PaymentStatus`) | Reserved for future `E9` billing pack | **Entire file deferred** |

## 2. Extension Error Codes (`packages/contracts/errors.py`)
| Prefix / Code | HTTP | Retryable | Semantics |
|---|---:|---|---|
| `CONNECTOR_AUTH_REQUIRED`, `CONNECTOR_TOKEN_EXPIRED` | `401` | No (needs user OAuth) | No valid account or refresh failed |
| `CONNECTOR_SCOPE_INSUFFICIENT` | `403` | No (needs re-consent) | Token lacks write/send scope for requested tool |
| `CONNECTOR_RATE_LIMITED`, `CONNECTOR_PROVIDER_DOWN` | `429` / `503` | Yes (`Retry-After`) | Provider throttled or temporary outage |
| `MCP_INVALID_CONFIG`, `MCP_SERVER_UNREACHABLE`, `MCP_TOOL_RUG_PULL` | `400` / `502` / `409` | Conditional | Malformed config, transport fail, or schema hash changed post-approval |
| `SKILL_INVALID_MANIFEST`, `SKILL_SIGNATURE_INVALID`, `SKILL_POLICY_REJECTED` | `400` / `403` | No | Bad frontmatter/zip, untrusted `ed25519`/hash, or disallowed script/perms |
| `MEMORY_POLICY_FORBIDDEN`, `MEMORY_NOT_FOUND`, `MEMORY_LIMIT_EXCEEDED` | `400` / `404` / `413` | No | Blocked sensitive category (card/SSN/secrets), missing item, or quota exceeded |
| `SCHEDULE_INVALID_EXPR`, `SCHEDULE_QUOTA_EXCEEDED`, `TRIGGER_SIGNATURE_INVALID` | `400` / `429` / `401` | No | Invalid cron/TZ, frequency below plan minimum, or bad HMAC webhook |
| `ORG_PERMISSION_DENIED`, `ORG_POLICY_CONFLICT`, `ORG_INVITATION_INVALID` | `403` / `409` / `400` | Conditional | RBAC failure, stale policy `version`, expired/used invite token |
| `TAKEOVER_CONFLICT`, `TAKEOVER_EXPIRED`, `TAKEOVER_RATE_LIMITED` | `409` / `410` / `429` | No | Wrong state transition, expired request, or input flood |
| *Deferred `BILLING_*`* | - | - | Reserved for future `E9` |

## 3. Contract Versioning Rules
1. `CONTRACT_VERSION` in `packages/contracts/version.py` follows SemVer (`MAJOR.MINOR.PATCH`). Adding optional fields or new Phase 2 event variants increments `MINOR` (`1.1.0`), never breaking existing Phase 1 serialized checkpoints (`B01`–`B50` schemas remain backward-compatible via defaults).
2. Python pydantic contracts stay authoritative; whenever contracts change in `E0` (`B51`–`B52`), corresponding TypeScript types in `packages/contracts-ts` (Base workspace) are kept in sync and checked in CI before `E12-web-ui` builds against them (`ADR-001` parity).
3. All new `EventType` variants must deserialize cleanly through `packages/contracts/events/union.py` `parse_event`, including unknown/replay tolerances if a pack flag is disabled.

## 4. Selected Extension REST & WebSocket API Surface (`B85`–`B93`)
*(Excludes `sso.py`, `scim.py`, `audit.py`, `billing.py`, `credits.py`, and all 8 `admin_*` routers)*

| Router / Module | Selected Endpoints | Pack | Batch |
|---|---|---|---|
| `apps/api/routers/connectors.py` | `GET /v1/connectors`, `GET /v1/connectors/accounts`, `POST /v1/connectors/{id}/connect`, `GET /v1/connectors/oauth/callback`, `DELETE /v1/connectors/accounts/{id}` | `E1` | `B85` |
| `apps/api/routers/mcp.py` | `GET/POST/PATCH/DELETE /v1/mcp/servers`, `POST /v1/mcp/servers/{id}/test` | `E1` | `B85` |
| `apps/api/routers/skills.py` | `GET /v1/skills`, `POST /v1/skills/install`, `DELETE /v1/skills/{name}`, `PATCH /v1/skills/{name}` | `E2` | `B85` |
| `apps/api/routers/memory.py` | `GET/POST/DELETE /v1/memory/items`, `GET /v1/memory/export`, `DELETE /v1/memory`, `PATCH /v1/memory/settings` | `E3` | `B85` |
| `apps/api/routers/knowledge.py` | `POST /v1/knowledge/documents`, `GET /v1/knowledge/documents`, `DELETE /v1/knowledge/documents/{id}`, `POST /v1/knowledge/search` | `E3` | `B85` |
| `apps/api/routers/schedules.py` | `GET/POST/PATCH/DELETE /v1/schedules`, `POST /v1/schedules/{id}/run-now`, `GET /v1/schedules/{id}/runs` | `E6` | `B86` |
| `apps/api/routers/triggers.py` | `GET/POST/PATCH/DELETE /v1/triggers`, `POST /v1/hooks/{token}` (public signed trigger webhook) | `E6` | `B86` |
| `apps/api/routers/templates.py` | `GET/POST/PATCH/DELETE /v1/templates`, `POST /v1/templates/{id}/instantiate` | `E7` | `B86` |
| `apps/api/routers/feedback.py` | `POST /v1/tasks/{id}/feedback` | `E7` | `B86` |
| `apps/api/routers/takeover.py` | `GET /v1/tasks/{id}/takeover`, `POST /v1/tasks/{id}/takeover/activate\|release`, `WS /v1/tasks/{id}/takeover/ws` | `E5` | `B86` |
| `apps/api/routers/notifications.py` | `GET /v1/notifications`, `POST /v1/notifications/read`, `GET/PUT /v1/notifications/preferences`, `POST /v1/push/subscribe` | `E10` | `B89` |
| `apps/api/routers/webhook_endpoints.py` | `GET/POST/DELETE /v1/webhooks/endpoints`, `POST /v1/webhooks/endpoints/{id}/test`, `GET /v1/webhooks/endpoints/{id}/deliveries` | `E10` | `B90` |
| `apps/api/routers/status.py` | `GET /v1/status`, `GET /v1/flags` | `E10` | `B90` |
| `apps/api/routers/privacy.py` | `POST /v1/privacy/export`, `POST /v1/privacy/delete`, `GET /v1/privacy/requests` | `E10` | `B91` |
| `apps/api/routers/orgs.py`, `members.py`, `invitations.py`, `policies.py`, `workspaces.py` | `CRUD /v1/orgs`, `POST /{id}/transfer`, `GET /{id}/usage`, `GET/PATCH/DELETE /v1/orgs/{id}/members`, invitations CRUD+accept, `GET/PUT /v1/orgs/{id}/policy`, `CRUD /v1/orgs/{id}/workspaces` + `/share` | `E8-basic` | `B93` |
| `apps/api/auth/{session_cookies,device_flow}.py` | Web httpOnly/SameSite cookie + double-submit CSRF & CLI OAuth Device Flow | `E10` | `B87` |

## 5. Base-File Modification Ledger (68 Scoped Active + 6 Pure-Deferred = 74 Guide Items)
> กฎเหล็กข้อ 13: แก้ไขไฟล์ฐานได้เฉพาะรายการที่ลงทะเบียนไว้ในตารางนี้พร้อมระบุ pack เจ้าของ

### 5.1 Included / Scoped Base File Modifications (68 Files)
| Pack | Base Files & Scoped Modification Summary | Count |
|---|---|---:|
| `E0` | `contracts/{events/base.py,events/union.py,errors.py,tool.py,task.py,api.py}` (excl. `CreditLow`/billing schemas); `config/{settings.py,model_catalog.yaml,feature_flags.py,limits.py}`; `db/models/{__init__.py,task.py,user.py}`; `.importlinter`, `.env.example`, `pyproject.toml`, `scripts/check_manifest.py` (done in Stage 1), `docs/plan/{BATCHES,PROGRESS}.md` (done in Stage 1) | 19 |
| `E1` | `security/{risk_classifier.py,approval_policy.py,untrusted_wrapper.py}`, `tools/{catalog.py,permissions.py,registry.py}` | 6 |
| `E3` | `security/injection_detector.py`, `apps/api/routers/uploads.py` | 2 |
| `E5` | `sandbox/toolserver/app.py`, `sandbox/toolserver/services/browser_controller.py` | 2 |
| `E6` | `apps/worker/main.py` (mount selected loops: scheduler, ingestion, webhook, notification, retention, wake, trigger, profile sync — excl. `billing_settler`/`sandbox_cost_meter`) | 1 |
| `E7` | `agent_core/{runtime.py,loop.py,context_builder.py,prompt_builder.py,tool_dispatcher.py,modes.py,finish_validator.py,subagent_manager.py}`, `worker/{runtime_factory.py,recovery.py}` (all excl. `billing_flow`) | 10 |
| `E8-basic` | `tools/executor.py` (OrgPolicy + connector audit hook, skip credit hold), `llm/{router.py,proxy_auth.py}`, `api/{app_factory.py,deps.py,middleware/auth.py,middleware/rate_limit.py,services/task_service.py,services/quota_service.py}` (scoped to selected packs + `OrgPolicy` + plan limits, no SSO/SCIM/Stripe credits) | 9 |
| `E10` | `apps/api/routers/share.py` (wire `share_links` model + `share_service`) | 1 |
| `E12-web-ui` | `apps/web/src/components/ui/Button.tsx` (plus sibling `Dialog/Tabs/Toast/Tooltip/Skeleton/Dropdown` re-exports from `@agent/ui`), `Sidebar.tsx`, `TopBar.tsx` (excl. `CreditBalance`), `ComputerPanel.tsx`, `ChatPanel.tsx` (excl. `CreditLow`), `lib/event-reducer.ts`, `app/settings/page.tsx` (excl. `billing`), `next.config.ts`, `apps/web/package.json`, `pnpm-workspace.yaml` (`packages/ui` only) | 10 |
| `E15` (dev subset) | `infra/docker-compose.yml` (`pgvector`, `mailhog`, fake servers, no `stripe-mock`/`egress-proxy`), `infra/render/render.yaml` (selected worker types), `.github/workflows/ci.yml` (`@agent/ui`, i18n parity, ext Python checks — no `admin`/`mobile`/`sdk`), `Makefile` (`storybook`, `eval-suite`) | 4 |
| `E16` | `evals/runner.py`, `evals/config.yaml`, `tests/conftest.py`, `tests/fixtures/factories.py` | 4 |
| **Subtotal Active** | **68 Base Files Scoped to Selected Packs** | **68** |

### 5.2 Pure Deferred Base Files (6 Files — Touched Only When `E9` / `E11` / `E14` Adopted)
1. `packages/db/models/usage_ledger.py` (`E9` — link `credit_ledger`)
2. `packages/llm/usage_recorder.py` (`E9` — emit `MeterEvent` to billing)
3. `packages/sandbox/manager.py` (`E11` — k8s/Firecracker runtime selection & egress cost accounting)
4. `packages/sandbox/network_policy.py` (`E11` — egress proxy + DNS filter enforcement)
5. `packages/sandbox/providers/base.py` (`E11` — incremental snapshot/stats provider hooks)
6. `scripts/gen_ts_types.py` (`E14` — dual output into `packages/sdk-ts`)
