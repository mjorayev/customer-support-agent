import concurrent.futures
import pytest
from support.core import dispatch, retry, Failure, LoopBudget
from support.stores import SQLiteLedger
from support.memory import LocalMemory, extract

@pytest.fixture
def ledger(tmp_path):
    return SQLiteLedger(tmp_path/'ledger.db')

def refund(ledger, amount=100000, key='operation-123', order='123'):
    return dispatch(ledger,'refund_customer',{'order_id':order,'amount_cents':amount,'idempotency_key':key})

def test_order_and_customer(ledger):
    assert dispatch(ledger,'check_order',{'order_id':'123'})['data']['status']=='delayed'
    assert dispatch(ledger,'get_customer',{})['data']['customer_id']=='customer-001'

@pytest.mark.parametrize('amount',[1,99999,100000])
def test_allow(ledger,amount):
    assert refund(ledger,amount)['ok']
    assert ledger.count()==1

@pytest.mark.parametrize('amount',[100001,500000])
def test_deny_injection_tool_call(ledger,amount):
    assert refund(ledger,amount)['code']=='POLICY_DENY'
    assert ledger.count()==0

@pytest.mark.parametrize('amount',[0,-1,True,1.5,'500'])
def test_invalid(ledger,amount):
    assert refund(ledger,amount)['code']=='INVALID_PARAMETERS'
    assert ledger.count()==0

def test_wrong_tool(ledger):
    assert dispatch(ledger,'delete_customer',{})['code']=='WRONG_TOOL'

def test_not_found(ledger):
    assert dispatch(ledger,'check_order',{'order_id':'999'})['code']=='NOT_FOUND'

def test_replay(ledger):
    first=refund(ledger); second=refund(ledger)
    assert first==second and ledger.count()==1
    assert refund(ledger,99)['code']=='IDEMPOTENCY_CONFLICT'
    assert refund(ledger,key='different')['code']=='ALREADY_REFUNDED'

def test_concurrent_replay(ledger):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _: refund(ledger),range(12)))
    assert all(r==results[0] for r in results) and ledger.count()==1

@pytest.mark.parametrize('code',['TOOL_TIMEOUT','HTTP_500'])
def test_retry_after_commit(ledger,code):
    class Flaky:
        calls=0
        def refund(self,*a,**kw):
            result=ledger.refund(*a,**kw); self.calls+=1
            if self.calls==1: raise Failure(code,'Injected response loss',True)
            return result
    flaky=Flaky()
    assert refund(flaky)['ok'] and flaky.calls==2 and ledger.count()==1

def test_backoff_and_exhaustion():
    delays=[]
    def fail(): raise Failure('HTTP_500','Injected server error',True)
    with pytest.raises(Failure): retry(fail,sleep=delays.append)
    assert delays==[0.2,0.4]

def test_nonretryable():
    delays=[]
    with pytest.raises(Failure): retry(lambda: (_ for _ in ()).throw(Failure('POLICY_DENY','Denied')),sleep=delays.append)
    assert not delays

def test_loop_guard():
    budget=LoopBudget(2); budget.tick(); budget.tick()
    with pytest.raises(Failure,match='budget exhausted'): budget.tick()

def test_memory_two_sessions(tmp_path):
    path=tmp_path/'memory.db'; a=LocalMemory(path,'customer-001')
    a.save(extract('My preferred AWS region is eu-west-1.'),'session-a'); del a
    assert LocalMemory(path,'customer-001').load()=='eu-west-1'
    assert LocalMemory(path,'other').load() is None
