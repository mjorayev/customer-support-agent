"""Business rules independent of the model and transport."""
import json
import logging
import re
import time
from contextlib import contextmanager

log = logging.getLogger('support')
CUSTOMER = 'customer-001'  # trusted, single-tenant teaching deployment
ORDERS = {str(n): {'order_id': str(n), 'customer_id': CUSTOMER, 'status': 'delayed' if n == 123 else 'delivered', 'reason': 'Carrier weather disruption' if n == 123 else 'Delivered', 'paid_cents': 200000} for n in range(123, 130)}
TOOLS = {'check_order', 'get_customer', 'refund_customer'}

class Failure(Exception):
    def __init__(self, code, message, retryable=False):
        super().__init__(message)
        self.code, self.retryable = code, retryable

@contextmanager
def span(name, **attributes):
    try:
        from opentelemetry import trace
    except ImportError:
        yield
        return
    with trace.get_tracer('customer-support').start_as_current_span(name, attributes=attributes):
        yield

def audit(event, **fields):
    ids = {}
    try:
        from opentelemetry import trace
        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            ids = {'trace_id': f'{ctx.trace_id:032x}', 'span_id': f'{ctx.span_id:016x}'}
    except ImportError:
        pass
    log.info(json.dumps({'event': event, **ids, **fields}, sort_keys=True))

def retry(fn, sleep=time.sleep, attempts=3):
    for attempt in range(1, attempts + 1):
        with span('retry.attempt', attempt=attempt):
            try:
                return fn()
            except Failure as exc:
                audit('attempt_failed', code=exc.code, attempt=attempt, retryable=exc.retryable)
                if not exc.retryable or attempt == attempts:
                    raise
        sleep(0.2 * 2 ** (attempt - 1))

def validate(tool, args):
    if tool not in TOOLS:
        raise Failure('WRONG_TOOL', 'Unknown tool')
    expected = {'check_order': {'order_id'}, 'get_customer': set(), 'refund_customer': {'order_id', 'amount_cents', 'idempotency_key'}}[tool]
    if not isinstance(args, dict) or set(args) != expected:
        raise Failure('INVALID_PARAMETERS', 'Unexpected or missing parameters')
    if 'order_id' in args and (not isinstance(args['order_id'], str) or not re.fullmatch(r'[0-9]{1,12}', args['order_id'])):
        raise Failure('INVALID_PARAMETERS', 'Invalid order ID')
    if tool == 'refund_customer':
        amount = args['amount_cents']
        if type(amount) is not int or amount <= 0:
            raise Failure('INVALID_PARAMETERS', 'Amount must be positive integer USD cents')
        if amount > 100000:
            raise Failure('POLICY_DENY', 'Refund exceeds USD 1,000')
        key = args['idempotency_key']
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', key):
            raise Failure('INVALID_PARAMETERS', 'Invalid idempotency key')

def dispatch(store, tool, args):
    with span('business.' + (tool if tool in TOOLS else 'unknown')):
        try:
            validate(tool, args)
            if tool == 'get_customer':
                result = {'customer_id': CUSTOMER, 'name': 'Demo Customer', 'tier': 'standard'}
            else:
                order = ORDERS.get(args['order_id'])
                if not order or order['customer_id'] != CUSTOMER:
                    raise Failure('NOT_FOUND', 'Order not found')
                if tool == 'check_order':
                    result = order.copy()
                else:
                    if args['amount_cents'] > order['paid_cents']:
                        raise Failure('POLICY_DENY', 'Amount exceeds original payment')
                    result = retry(lambda: store.refund(CUSTOMER, **args))
            audit('tool_success', tool=tool)
            return {'ok': True, 'data': result}
        except Failure as exc:
            audit('tool_failure', tool=tool if tool in TOOLS else 'unknown', code=exc.code)
            try:
                from opentelemetry import trace
                trace.get_current_span().set_status(trace.Status(trace.StatusCode.ERROR, exc.code))
            except ImportError:
                pass
            return {'ok': False, 'code': exc.code, 'message': str(exc), 'retryable': exc.retryable}

class LoopBudget:
    def __init__(self, maximum=6):
        self.maximum, self.calls = maximum, 0
    def tick(self):
        self.calls += 1
        with span('agent.loop', model_call=self.calls):
            if self.calls > self.maximum:
                audit('loop_stopped', code='LLM_LOOP')
                raise Failure('LLM_LOOP', 'Model call budget exhausted')
