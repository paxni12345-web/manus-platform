# cURL API Quick Reference

```bash
export IRIS_API_BASE="https://api.iris.example.com"
export IRIS_API_KEY="your-api-key"

curl -sS -X POST "$IRIS_API_BASE/v1/tasks" \
  -H "Authorization: Bearer $IRIS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Summarize weekly report", "mode": "chat"}'
```
