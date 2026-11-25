# Add an LLM Provider (Ext2)

Configure an additional OpenAI-compatible, Anthropic, or Google Gemini provider for Ext2 routing.

## Steps

1. Register provider credentials in the secrets manager (never commit API keys).
2. Add the provider entry to the model registry config with:
   - `provider_id`, `base_url`, `timeout_ms`
   - `cost_per_1k_input_usd` and `cost_per_1k_output_usd`
   - `max_concurrency` and circuit-breaker thresholds
3. Run the provider smoke check before enabling in cascade routing.
