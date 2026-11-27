# Evidence checklist

The original archive was locally tested (34 passing tests); the Git API copy
must be tested again. No AWS deployment or real Ollama calls were performed in
the authoring environment. Run `python -m pytest -q` and
`python -m scripts.local_evidence` to generate fresh local evidence.

Before submission, collect actual AWS evidence:
- order and customer tool spans;
- memory across separate sessions with eu-west-1;
- direct Gateway ALLOW $1,000 and DENY $5,000 in ENFORCE mode;
- replay with operation-123 and one logical refund (two ledger items);
- prompt injection and corresponding policy decision;
- at least three investigated failures, with trace and span IDs;
- IAM least-privilege review and Identity provider status (never the key).

Use cloud_smoke and the observability runbook. Redact sensitive data and do not
claim offline evidence is cloud evidence. No real payment is performed.
