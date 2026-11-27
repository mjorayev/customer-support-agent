# AWS workshop alignment

- [Requested official workshop](https://catalog.workshops.aws/agentcore-getting-started/en-US/05-introduction)
- [CLI commands v0.30.0](https://github.com/aws/agentcore-cli/blob/v0.30.0/docs/commands.md)
- [CLI configuration](https://github.com/aws/agentcore-cli/blob/v0.30.0/docs/configuration.md)
- [Gateway](https://github.com/aws/agentcore-cli/blob/v0.30.0/docs/gateway.md)
- [Memory](https://github.com/aws/agentcore-cli/blob/v0.30.0/docs/memory.md)
- [Official AWS samples](https://github.com/awslabs/agentcore-samples/tree/main/00-getting-started)
- [MCP Proxy](https://github.com/aws/mcp-proxy-for-aws)
- [Ollama compatibility](https://docs.ollama.com/api/openai-compatibility)
- [Strands OpenAI](https://strandsagents.com/docs/user-guide/sdk/model-providers/openai/)

Lab 1 maps to main.py and model/load.py; Lab 2 to managed Memory; Lab 3 to
MCP Gateway; Lab 4 to IAM, Identity and observability; Lab 7 to Cedar.
Some workshop pages are JavaScript-only. This is an adaptation of accessible
workshop material and the pinned CLI documentation, not a verbatim lab copy.
The model is Ollama Cloud rather than Bedrock because of inference quota limits.
IAM replaces Cognito for the single-customer demo. Refund ledger, retry and
idempotency are assignment-specific additions.
