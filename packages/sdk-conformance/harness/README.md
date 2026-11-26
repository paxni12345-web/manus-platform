# SDK Conformance Harness Specification

Every language SDK under `packages/sdk-*` must provide a runnable conformance harness
executable that reads a single YAML/JSON case payload from `stdin` and writes a JSON
result object to `stdout`.

## Environment Variables

- `AGENT_API_URL`: Base URL of the conformance mock server (e.g. `http://127.0.0.1:8787`).
- `AGENT_API_KEY`: Test API key. Harnesses must **never** print or log this key.

## Input (`stdin` JSON)

```json
{
  "id": "C001",
  "name": "C001_create_task",
  "request": {
    "method": "POST",
    "path": "/v1/tasks",
    "headers": {},
    "body": {"prompt": "hello"}
  },
  "expect": {
    "status": 200,
    "retry": false,
    "timeout": false,
    "never_log_key": true
  }
}
```

## Output (`stdout` JSON)

```json
{
  "status": 200,
  "retried": false,
  "timed_out": false,
  "logs": [],
  "error": null
}
```

- Exit code `0` indicates the harness executed and emitted valid JSON.
- Non-zero exit codes are treated as a harness crash / case failure.
