# Configure Cascade Model Routing

Cascade routing selects smaller, faster models for simple steps and escalates to frontier models for complex reasoning.

## Configuration

1. Define tiers in routing policy (`fast`, `balanced`, `deep`).
2. Set escalation triggers:
   - Tool-call schema validation failure
   - Low confidence / verifier rejection
   - Explicit `mode: deep` task flag
3. Pair cascade routing with Cost Guard budgets so escalations never exceed the task cap.
