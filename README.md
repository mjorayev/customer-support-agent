# CustomerSupport — AWS AgentCore / Ollama Cloud

A Python Strands customer-support agent with three business tools, managed memory, an IAM-secured MCP Gateway, Cedar authorization, and an atomic refund ledger. This is a student adaptation of the official [Getting Started with AgentCore workshop](https://catalog.workshops.aws/agentcore-getting-started/en-US), not the AWS workshop's original code.

![Architecture](docs/architecture.svg)

## Workshop alignment

This repository uses the workshop's **AgentCore CLI 0.30.0**, not the older Python starter toolkit or a hand-built Runtime deployment. The CLI generates the account-specific `agentcore/agentcore.json`, `aws-targets.json`, and CDK app in `.workshop/CustomerSupport/`. The committed source under `app/CustomerSupport/` is copied into that scaffold. No generated account state or credentials are committed. The extra CloudFormation stack provisions the Lambda target and DynamoDB ledger required by this assignment.

| Workshop stage | Implementation |
|---|---|
| Lab 1: prototype | `app/CustomerSupport/main.py`, `model/load.py`, Strands + Ollama Cloud (OpenAI-compatible) |
| Lab 2: memory | `memory/session.py`, USER_PREFERENCE and SEMANTIC strategies |
| Lab 3: gateway | `mcp_client/client.py`, `infra/tools.json`, Lambda target |
| Lab 4: security/observability | IAM + SigV4 + AgentCore Identity (OllamaKey), CLI traces/logs, CloudWatch, OpenTelemetry |
| Lab 7: governance | `policies/*.cedar`, enforced at Gateway |
| Final-project additions | DynamoDB idempotency, bounded retries, loop budget, tests |

This version intentionally replaces the workshop's Bedrock LLM with an external model to accommodate Bedrock inference quotas. The workshop's optional UI, evaluators, harness and web search are outside this assignment's scope. This is a single-customer teaching sandbox using IAM rather than Cognito/JWT; do not expose it to multiple end users.

## Prerequisites

- Python 3.12 recommended, Node.js 20+, npm, uv, AWS CLI v2, Git.
- AWS sandbox permissions to deploy AgentCore, IAM roles, CloudFormation/CDK, Lambda, DynamoDB and CloudWatch. Use AWS SSO/temporary credentials, not keys in source. Confirm AWS billing and Ollama Cloud account access before deployment.
- Region `us-east-1` is the AWS default. LLM inference is external: Ollama Cloud `glm-5.2` via `https://ollama.com/v1`. An Ollama account and API key are required. Bedrock foundation-model invocation quota is not used by the Strands model; managed Memory still uses AWS service quotas and costs.

```bash
npm install -g @aws/agentcore@0.30.0
agentcore --version
aws sts get-caller-identity
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.local_evidence
```

For SSO, run `aws sso login --profile YOUR_PROFILE` and set `AWS_PROFILE` for your shell. The CLI reads the AWS credential chain. Do not run `agentcore update` during these labs.

## Deploy in the workshop sequence

From this repository root (same region/account throughout):

```bash
python -m scripts.workshop prepare --region us-east-1
# STOP: fill the generated .env.local (see next section).
python -m scripts.model_smoke
python -m scripts.workshop deploy --region us-east-1
python -m scripts.workshop policies --region us-east-1
python -m scripts.workshop deploy --region us-east-1
python -m scripts.workshop status --region us-east-1
```

`prepare` creates AWS backend resources (which can incur charges), creates the official CLI scaffold and registers the existing Strands code as a BYO agent, declares the non-secret OllamaKey API credential, adds memory and IAM Gateway, creates the backend stack, registers three tools, and attaches an ENFORCE policy engine. First deployment creates the actual gateway ARN. At this point the policy engine has no permits: requests are denied. `policies` substitutes the deployed ARN into the four Cedar files and adds them via CLI. The second deployment enables only the intended calls. Never switch to NONE or LOG_ONLY to get a passing test. If the CLI requests CDK bootstrap, follow its output for your sandbox. A failed prepare is intentionally not auto-restarted; inspect generated config and CloudFormation status before resuming or cleaning up.

### Ollama credentials — required before first deploy

1. Create an API key in [Ollama Cloud settings](https://ollama.com/settings/keys). Do not share it in chat or commit it.
2. After `prepare`, open **`.workshop/CustomerSupport/agentcore/.env.local`**. If that file already existed, preserve other entries and add the following line (replace the placeholder):

```dotenv
AGENTCORE_CREDENTIAL_OLLAMAKEY=YOUR_OLLAMA_API_KEY
```

   On Windows PowerShell, from the repository root: `notepad .workshop/CustomerSupport/agentcore/.env.local`.
   A safe template is committed at `agentcore/.env.example`. The actual file is in the generated CLI project, not the source app directory. Use a local editor rather than passing the key on the command line. The deploy wrapper refuses a missing file or an unchanged placeholder.
3. Run `python -m scripts.model_smoke` to check the key, model access, and a synthetic tool call without invoking AWS. This makes a paid/quota-consuming Ollama API request. A PASS does not validate the Strands or AWS integration. If the service rejects `glm-5.2`, check the model available to your account (the cloud library also lists `glm-5.2:cloud`) and set the same verified ID in the runtime config and smoke command. Do not silently fall back to Bedrock.
4. Continue with `deploy`, `policies`, `deploy` as shown above. The CLI provisions the Identity provider from the project declaration and local secret. Runtime retrieves it via its per-request workload token and `IdentityClient`; only the provider name, not the secret, belongs in runtime environment variables.

AWS credentials are separate: use `aws configure sso`, `aws sso login --profile YOUR_PROFILE`, then set `AWS_PROFILE` in your shell if needed. Verify with `aws sts get-caller-identity`. Do not put AWS keys in `.env.local` or Python. See [credential walkthrough](docs/credentials.md).

### Model and application files

The model loader is `app/CustomerSupport/model/load.py` (Strands `OpenAIModel`, temperature 0.1, max tokens 4096). Set the non-secret `MODEL_ID` in `.workshop/CustomerSupport/agentcore/agentcore.json` under the CustomerSupport runtime's `envVars`, or change the source default and the matching default in `scripts/workshop.py` for a fresh deployment. `OLLAMA_BASE_URL` is restricted to the official HTTPS endpoint to prevent accidental credential forwarding. `CREDENTIAL_OLLAMAKEY_NAME` is injected by CDK; do not replace it with the API key. No `OPENAI_API_KEY` or Bedrock model ID is required. After committed app edits:

```bash
python -m scripts.workshop sync
python -m scripts.workshop deploy
```

The deployment commands invoke the official CLI (`agentcore create`, `add agent --type byo`, `add memory`, `add gateway`, `add gateway-target`, `add policy-engine`, `add policy`, `validate`, `deploy`). You can inspect or run it manually from the generated project:

```bash
cd .workshop/CustomerSupport
agentcore status
agentcore dev --logs
# In a second terminal, from the same generated directory:
agentcore dev "Why is my order 123 delayed?"
# For the deployed runtime (not the local dev server):
agentcore invoke "Retrieve my customer information."
agentcore traces list --runtime CustomerSupport --limit 20
agentcore logs --runtime CustomerSupport --since 1h
```

Local dev requires deployed Gateway and Memory env vars; if the CLI does not inject Memory locally, test through deployed Runtime instead. This production entrypoint deliberately does not fall back to local mock tools.

## Required scenarios and cloud evidence

From the repository root install the cloud client dependencies and run the smoke script:

```bash
python -m pip install -r requirements-cloud.txt
python -m scripts.cloud_smoke --region us-east-1
```

The smoke script writes actual responses in `evidence/cloud-results.jsonl`, including two distinct session IDs for memory, the injection prompt, and direct MCP calls for $1,000, replay with `operation-123`, and $5,000 denial. The trusted tester needs permission to invoke this specific Gateway directly in addition to Runtime. Memory extraction is asynchronous; if the region is not recalled immediately, inspect AgentCore Memory and repeat using a fresh session. Use a fresh sandbox ledger for the first run. A model's wording alone is not evidence of correct tool selection or Cedar enforcement: review the tool and policy spans.

- The ledger stores integer USD cents; $1,000 = 100000 cents. A conditional DynamoDB transaction writes one operation index and one order index atomically. Same key + same arguments returns the original refund. Same key + different arguments conflicts. No real money is moved.
- For the injection test, inspect whether the LLM attempts the tool. A direct MCP call proves the policy independently even if the LLM refuses before calling.
- Local tests cover five injected failure cases. Actual cloud failure traces and screenshots must be collected in the AWS sandbox before claiming cloud scenarios pass.
- Follow [observability runbook](docs/observability.md) and [evidence checklist](evidence/README.md).

## IAM and cost

Runtime, Gateway and Lambda are distinct principals. The CLI creates the first two roles; inspect the synthesized/deployed role policies before submission. Lambda role is explicitly scoped to the ledger and its log group; X-Ray write APIs require wildcard resources. The generated runtime role should only use the specific Identity credential, workload identity, memory and gateway for business operations, and never invoke Lambda or DynamoDB directly. No Bedrock InvokeModel permissions are needed for external inference. If generated roles include broad credential, model or resource grants, tighten them using IAM boundaries/custom roles before treating least privilege as verified. Public HTTPS egress to Ollama is required; only synthetic data should be sent externally. No IAM audit of a real account was performed here.

After collecting evidence, delete sandbox resources (deletes refund history):

```bash
python -m scripts.workshop cleanup --region us-east-1
```

Verify CloudFormation and AgentCore resources are gone; inspect any remaining CloudWatch log groups, CDK bootstrap or artifact buckets separately. Do not delete shared bootstrap resources without authorization.

## Status

34 local tests passed on the original archive in the authoring environment. This Git API copy must be re-tested; generate fresh evidence with scripts.local_evidence. Local evidence is not cloud evidence. The workshop lab navigation is partly JavaScript-only; the publicly accessible workshop overview and the exact CLI tag documentation were used to reconstruct the workflow. No AWS account, Ollama API key or installed AgentCore CLI/Strands environment was available here, so generated CLI/CDK artifacts, deployment, live model invocation, IAM policies, and cloud traces remain unverified. Model-loader tests use SDK doubles, not network calls. This repository is ready to commit, not certified as already deployed. See [design](docs/design.md), [sources and lab mapping](docs/workshop.md) and [five-minute presentation](docs/presentation.md).
