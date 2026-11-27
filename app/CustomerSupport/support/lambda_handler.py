import logging
import os
import boto3
from support.core import dispatch, audit
from support.stores import DynamoLedger

logging.getLogger('support').setLevel(logging.INFO)

def handler(event, context):
    custom = getattr(getattr(context, 'client_context', None), 'custom', None) or {}
    tool = custom.get('bedrockAgentCoreToolName', '').split('___')[-1]
    audit('lambda_request', request_id=context.aws_request_id, gateway_request_id=custom.get('bedrockAgentCoreAwsRequestId', 'unknown'), tool=tool)
    return dispatch(DynamoLedger(boto3.client('dynamodb'), os.environ['TABLE_NAME']), tool, event)
