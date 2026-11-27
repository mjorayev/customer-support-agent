"""Atomic refund ledger. A second refund for an order is not supported."""
import hashlib
import json
import sqlite3
from contextlib import closing
from support.core import Failure


def record(customer, order_id, amount_cents, idempotency_key):
    return {'refund_id': 'rf_' + hashlib.sha256(f'{customer}:{idempotency_key}'.encode()).hexdigest()[:20], 'customer_id': customer, 'order_id': order_id, 'amount_cents': amount_cents, 'idempotency_key': idempotency_key, 'status': 'recorded_demo_refund'}

def replay(previous, expected):
    if previous != expected:
        raise Failure('IDEMPOTENCY_CONFLICT', 'Operation key already used for another request')
    return previous

class SQLiteLedger:
    def __init__(self, path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS refunds (customer TEXT, operation TEXT, order_id TEXT, body TEXT, PRIMARY KEY(customer, operation), UNIQUE(customer, order_id))')
    def refund(self, customer, order_id, amount_cents, idempotency_key):
        expected = record(customer, order_id, amount_cents, idempotency_key)
        
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM refunds WHERE customer=? AND operation=?', (customer, idempotency_key)).fetchone()
            if row:
                return replay(json.loads(row[0]), expected)
            try:
                db.execute('INSERT INTO refunds VALUES (?,?,?,?)', (customer, idempotency_key, order_id, json.dumps(expected)))
            except sqlite3.IntegrityError as exc:
                raise Failure('ALREADY_REFUNDED', 'Order already refunded') from exc
        return expected
    def count(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute('SELECT COUNT(*) FROM refunds').fetchone()[0]

class DynamoLedger:
    def __init__(self, client, table):
        self.client, self.table = client, table
    def refund(self, customer, order_id, amount_cents, idempotency_key):
        from botocore.exceptions import ClientError, ConnectionError, ReadTimeoutError
        expected = record(customer, order_id, amount_cents, idempotency_key)
        op = f'OP#{customer}#{idempotency_key}'
        order = f'ORDER#{customer}#{order_id}'
        def get(pk):
            return self.client.get_item(TableName=self.table, Key={'pk': {'S': pk}}, ConsistentRead=True).get('Item')
        def put(pk):
            return {'Put': {'TableName': self.table, 'Item': {'pk': {'S': pk}, 'body': {'S': json.dumps(expected, sort_keys=True)}}, 'ConditionExpression': 'attribute_not_exists(pk)'}}
        try:
            previous = get(op)
            if previous:
                return replay(json.loads(previous['body']['S']), expected)
            try:
                self.client.transact_write_items(TransactItems=[put(op), put(order)])
            except ClientError as exc:
                if exc.response['Error']['Code'] != 'TransactionCanceledException':
                    raise
                previous = get(op)
                if previous:
                    return replay(json.loads(previous['body']['S']), expected)
                if get(order):
                    raise Failure('ALREADY_REFUNDED', 'Order already refunded') from exc
                raise Failure('HTTP_500', 'Transaction temporarily unavailable', True) from exc
            return expected
        except (ConnectionError, ReadTimeoutError) as exc:
            raise Failure('TOOL_TIMEOUT', 'Ledger transport timeout', True) from exc
        except ClientError as exc:
            code = exc.response['Error']['Code']
            retryable = code in {'InternalServerError', 'ThrottlingException', 'ProvisionedThroughputExceededException', 'RequestLimitExceeded', 'TransactionInProgressException'} or exc.response.get('ResponseMetadata', {}).get('HTTPStatusCode', 0) >= 500
            raise Failure('HTTP_500' if retryable else 'BACKEND_ERROR', 'Ledger unavailable', retryable) from exc
