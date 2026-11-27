# Five-minute technical explanation (English)

**0:00–0:45 — Goal.** This project implements a production-like customer support agent on Amazon Bedrock AgentCore Runtime. It can check an order, retrieve a synthetic customer profile and record a refund. The objective is not just a working chatbot, but an architecture that limits the model's authority and makes failures diagnosable.

**0:45–1:35 — Architecture.** The trusted caller uses IAM to invoke Runtime. Strands uses GLM-5.2 via Ollama Cloud to select MCP tools from AgentCore Gateway. This avoids my Bedrock model inference quota. Gateway authenticates signed requests and applies Cedar policy before invoking a Lambda target. Lambda validates the request and writes a refund transaction to DynamoDB. Strands uses AgentCore Memory Session Manager to extract and retrieve the AWS-region preference across sessions. The official CLI provisions Runtime, Memory, Gateway and Policy.

**1:35–2:30 — Security.** The design exposes only the MCP tools to the model. Cedar rules allow one thousand dollars and deny five thousand dollars; live enforcement needs verification. Lambda independently enforces the amount limit and checks the order. The runtime, gateway and backend have separate IAM roles. AgentCore Identity retrieves the Ollama key with a workload token. The prompt is not the authorization boundary.

**2:30–3:20 — Reliability.** The refund operation uses a stable idempotency key. DynamoDB writes two conditional items atomically, one for the key and one for the order. If the response is lost after commit, a retry returns the original record instead of creating a new one. Retryable failures have bounded exponential backoff. A model-call budget protects against loops.

**3:20–4:15 — Observability and tests.** OpenTelemetry spans and structured logs identify failures and their causes. The local tests cover timeout, invalid parameters, wrong tool, HTTP 500 and a loop. They also cover the refund boundary, concurrent retries and memory across sessions. Show actual local trace IDs and test results. Show CloudWatch and Cedar denial if deployed; do not present offline results as cloud results.

**4:15–5:00 — Trade-offs.** Managed services simplify deployment but add cost and AWS dependency. External inference adds a separate provider quota and data trust boundary; only synthetic data is used. The ledger is a safe demo rather than a real payment processor. A real system would need verified customer identity, explicit consent, provider idempotency, reconciliation and monitoring.
