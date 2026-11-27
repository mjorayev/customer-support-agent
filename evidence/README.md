# Evidence index

Evidence from the deployed AWS sandbox (2026-11-27) is separate from deterministic local fault injection.

| File | Contents |
|---|---|
| `pytest.txt` | 34 passing unit tests |
| `local-scenarios.json` | Offline business and fault-injection results |
| `local-events.jsonl`, `local-traces.jsonl` | Offline audit events and actual OpenTelemetry IDs |
| `local-failure-index.md` | Current local failure trace index (regenerate using finalize_evidence) |
| `cloud-smoke-final.jsonl` | Live Runtime, Gateway and consistent ledger regression assertions |
| `cloud-refunds.jsonl` | Initial live refund and replay |
| `cedar-direct.jsonl`, `unauthorized-principal.json` | Actual JSON-RPC policy denials |
| `runtime-after-policy-update.json` | Runtime regression after Cedar restriction |
| `final-demo-ledger.json` | Consistent read verification of the live CLI demo |
| `cloudwatch-policy-metrics.json` | 28 ALLOW, 12 DENY in a six-hour window |
| `gateway-tracing-configuration.json` | Delivery configuration; not proof of ingested spans |
| `iam-runtime-before.json`, `iam-runtime-after.json` | Runtime inline policy snapshots |
| `iam-trust-before.json`, `iam-trust-after.json` | Runtime trust snapshots |
| `refund-allow-before.json` | Pre-hardening Cedar permit |
| `cloudwatch-runtime.log`, `cloudwatch-lambda.log` | Raw local cloud exports; review before Git staging |

See [final validation](../docs/final-validation.md). Empty policy exports do not prove an authorization or tracing result. Keep raw log files locally until reviewed; share only redacted relevant excerpts. Never commit AWS credentials, provider keys, authorization headers, workload tokens, `.env.local`, generated account configuration or real customer data.
