# Observability runbook

Use the deployed Runtime and Gateway observability settings and CloudWatch
GenAI Observability / Transaction Search. Enable required account-level tracing
and verify actual runtime/model/tool/policy spans. Lambda uses active X-Ray and
structured logs. Correlate service request IDs when trace propagation differs.

From the generated CLI project:
```bash
agentcore traces list --runtime CustomerSupport --limit 20
agentcore traces get TRACE_ID --runtime CustomerSupport --json
agentcore logs --runtime CustomerSupport --since 1h
```

CloudWatch Logs Insights:
```sql
fields @timestamp, @message, @logStream
| filter @message like /tool_failure|attempt_failed|loop_stopped|invocation_failed|tool_selected|tool_finished/
| sort @timestamp desc
| limit 50
```

| Failure | Diagnostic | Root cause |
|---|---|---|
| Timeout | retry.attempt | Lost response after commit; replay stable key |
| HTTP 500 | retry.attempt | Transient backend failure |
| Invalid parameters | business.refund_customer | Non-integer amount |
| Wrong tool | business.unknown | Unsupported tool |
| LLM loop | agent.loop | Model-call budget exceeded |

Run `python -m scripts.local_evidence` to generate fresh offline traces and events.
Collect actual cloud trace/span IDs and policy denial evidence after deployment.
Use a separate sandbox for deliberate fault injection, never real customer traffic.
For Ollama failures run model_smoke independently; 401/403 suggests key/access,
429 quota, 404 model/route mismatch, 5xx upstream failure. Redact credentials and
real customer data before committing logs. Local traces are not AWS traces.
