# Architecture and decisions

The trusted operator uses IAM to invoke a single-customer teaching Runtime. The
Strands agent discovers three MCP tools through signed Gateway calls; it cannot
select a customer identity from the request. AgentCore Memory persists preferences
and semantic facts between sessions. Extraction is asynchronous.

Ollama Cloud provides GLM-5.2 inference via the OpenAI-compatible Strands model.
This bypasses Bedrock inference quotas but introduces provider quota, cost,
external data processing and network dependency. Only synthetic data should cross
the AWS trust boundary. AgentCore Identity retrieves the provider key via a
workload token. Do not include secrets in runtime envVars.

Gateway applies Cedar in ENFORCE mode. Positive integer USD cents up to 100000
are allowed, larger amounts forbidden. Lambda repeats validation independently.
A prompt cannot change policy. Runtime, Gateway and Lambda use separate IAM roles.
Runtime should have only specific Memory, Gateway, Identity and telemetry access;
Gateway invokes one Lambda; Lambda has scoped DynamoDB read/conditional put and
log access. Generated IAM grants need audit in the deployed account.

DynamoDB conditionally creates operation and order indexes in one transaction.
A consistent read returns the existing refund for an identical replay, and a
different payload conflicts. Different keys for one order also cannot refund twice.
This is a demo ledger, not a payment processor. Backend retries are bounded at
three attempts with 200ms and 400ms backoff; nonretryable errors are not retried.
The model call budget protects against loops. Client retry after transport failure
must reuse the operation key.

For real multi-tenant production, map verified OIDC/JWT claims to customer IDs,
enforce ownership and tenant isolation, require explicit refund confirmation,
add aggregate limits, reconciliation, a payment provider and retention controls.
An LLM can still choose an incorrect allowed tool; evaluate semantic accuracy
and inspect logged tool selections.

Local SQLite tests and SDK stubs are not proof of live AWS behavior. Verify cloud
policy spans, Memory retrieval, IAM permissions and duplicate refund prevention.
See observability.md and the evidence checklist.
