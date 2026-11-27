# Credentials

Use AWS CLI SSO or temporary credentials. Verify with `aws sts get-caller-identity`.
Run `python -m scripts.workshop prepare --region us-east-1`, then open
`.workshop/CustomerSupport/agentcore/.env.local` and set:

```dotenv
AGENTCORE_CREDENTIAL_OLLAMAKEY=YOUR_OLLAMA_API_KEY
```

Create the key at https://ollama.com/settings/keys. Never commit or screenshot it.
The CLI creates an API-key credential provider named OllamaKey and injects
CREDENTIAL_OLLAMAKEY_NAME. Runtime uses a per-request workload token to retrieve
the key from Identity. Local development reads the environment variable.
Failed Identity lookup must not fall back to a local credential.
Run `python -m scripts.model_smoke` to verify live tool calling. If glm-5.2 is
not available, set the verified model ID in the generated runtime envVars
and use the matching --model argument for the smoke test.
Inspect the runtime IAM role for scoped Identity, Memory and Gateway permissions
and remove unnecessary Bedrock InvokeModel grants. Do not give the runtime direct
Lambda or DynamoDB access. Check the generated stack if provider injection fails.

For an existing deployment preserve the .workshop directory and use
`python -m scripts.workshop migrate-ollama`, fill the local key, and redeploy.
Rotate keys if exposed. The local secret file is ignored by Git.
