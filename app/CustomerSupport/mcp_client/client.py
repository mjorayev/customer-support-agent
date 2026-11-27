"""AWS-maintained SigV4 MCP transport; credentials come from IAM."""
import os
from strands.tools.mcp import MCPClient
from mcp_proxy_for_aws.client import aws_iam_streamablehttp_client


def client(url=None, region=None):
    url = url or os.environ['AGENTCORE_GATEWAY_SUPPORT_GATEWAY_URL']
    region = region or os.getenv('AWS_REGION', 'us-east-1')
    if os.getenv('AGENTCORE_GATEWAY_SUPPORT_GATEWAY_AUTH_TYPE', 'AWS_IAM') != 'AWS_IAM':
        raise RuntimeError('Refusing non-IAM Gateway')
    return MCPClient(lambda: aws_iam_streamablehttp_client(
        endpoint=url, aws_region=region, aws_service='bedrock-agentcore', timeout=15))
