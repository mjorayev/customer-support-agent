"""External LLM inference via Ollama Cloud and AgentCore Identity."""
import logging
import os

from bedrock_agentcore.runtime.context import BedrockAgentCoreContext
from bedrock_agentcore.services.identity import IdentityClient
from strands.models.openai import OpenAIModel

logger = logging.getLogger(__name__)

# Injected by the AgentCore L3 CDK construct for the OllamaKey credential.
_CREDENTIAL_NAME_ENV = "CREDENTIAL_OLLAMAKEY_NAME"
_REGION = os.getenv("AWS_REGION", "us-east-1")


def _get_api_key() -> str:
    """Resolve the key using the per-request workload token, or local dev env.

    A failed Identity lookup must never fall back to a local key. Never log the
    token or the returned secret.
    """
    workload_token = BedrockAgentCoreContext.get_workload_access_token()
    if workload_token:
        provider_name = os.getenv(_CREDENTIAL_NAME_ENV, "OllamaKey")
        logger.debug("Fetching API key from Identity service (provider=%s)", provider_name)
        identity = IdentityClient(region=_REGION)
        key = identity.dp_client.get_resource_api_key(
            resourceCredentialProviderName=provider_name,
            workloadIdentityToken=workload_token,
        )["apiKey"]
        if not key:
            raise RuntimeError("Identity returned an empty Ollama API key.")
        return key

    # Local fallback — the AgentCore CLI loads agentcore/.env.local.
    key = os.getenv("AGENTCORE_CREDENTIAL_OLLAMAKEY", "")
    if not key or key == "YOUR_OLLAMA_API_KEY":
        raise RuntimeError(
            "No workload access token found and AGENTCORE_CREDENTIAL_OLLAMAKEY is not set. "
            "For local runs add AGENTCORE_CREDENTIAL_OLLAMAKEY=<your-key> to agentcore/.env.local."
        )
    return key


def load_model() -> OpenAIModel:
    """Construct a model per invocation; no credential is packaged in Runtime."""
    base_url = os.getenv("OLLAMA_BASE_URL", "https://ollama.com/v1").rstrip("/")
    # Prevent accidentally forwarding the Identity secret to another host.
    if base_url != "https://ollama.com/v1":
        raise RuntimeError("OLLAMA_BASE_URL must point to the official Ollama Cloud API.")
    api_key = _get_api_key()
    return OpenAIModel(
        client_args={
            "base_url": base_url,
            "api_key": api_key,
        },
        model_id=os.getenv("MODEL_ID", "glm-5.2"),
        params={
            "temperature": 0.1,
            "max_tokens": 4096,
        },
    )
