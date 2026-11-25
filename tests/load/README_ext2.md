# Ext2 Load Testing Guide (`locustfile_ext2.py`)

## Scenarios Covered
1. **ChannelWebhookUser** — Target **500 rps** signed inbound webhook ingestion (`/v1/channels/line_oa/webhook`).
2. **VoiceSessionUser** — Target **100 concurrent voice sessions** (`/v1/voice/sessions/ping`).
3. **GuiSessionUser** — Target **20 concurrent GUI sessions** (`/v1/gui/sessions/step`).

## How to Run

Install `locust` in an isolated load-testing environment and run headless against staging:

```bash
pip install locust
locust -f tests/load/locustfile_ext2.py \
  --headless \
  --users 620 \
  --spawn-rate 50 \
  --run-time 5m \
  --host http://127.0.0.1:8000
```

To run only the 500 rps channel webhook profile:

```bash
locust -f tests/load/locustfile_ext2.py ChannelWebhookUser \
  --headless --users 500 --spawn-rate 100 --run-time 3m --host http://127.0.0.1:8000
```

## Target SLAs & Reference Baseline

| Scenario | Concurrency / RPS | p95 Latency | Error Rate |
| --- | --- | --- | --- |
| Channel Webhooks | 500 rps | <= 80 ms | < 0.1% |
| Voice Sessions | 100 concurrent | <= 150 ms | < 0.5% |
| GUI Sessions | 20 concurrent | <= 400 ms | < 1.0% |
