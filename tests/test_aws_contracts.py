from unittest.mock import Mock
import boto3
from botocore.stub import Stubber, ANY
from support.stores import DynamoLedger, record
from support.core import CUSTOMER

def test_dynamo_atomic_transaction():
    c=boto3.client('dynamodb',region_name='us-east-1',aws_access_key_id='testing',aws_secret_access_key='testing')
    stub=Stubber(c)
    stub.add_response('get_item',{}, {'TableName':'refunds','Key':{'pk':{'S':'OP#customer-001#operation-123'}},'ConsistentRead':True})
    stub.add_response('transact_write_items',{}, {'TransactItems':ANY})
    with stub:
        assert DynamoLedger(c,'refunds').refund(CUSTOMER,'123',100000,'operation-123')==record(CUSTOMER,'123',100000,'operation-123')
        stub.assert_no_pending_responses()
