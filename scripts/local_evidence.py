"""Run deterministic local scenarios and emit real OpenTelemetry IDs (not AWS traces)."""
import json
import logging
import tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/CustomerSupport"))
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from support.core import dispatch, Failure, LoopBudget, span
from support.stores import SQLiteLedger
from support.memory import LocalMemory, extract

class JsonExporter(SpanExporter):
    def __init__(self,path): self.path=path
    def export(self,spans):
        with self.path.open('a') as f:
            for s in spans:
                f.write(json.dumps({'name':s.name,'trace_id':f'{s.context.trace_id:032x}','span_id':f'{s.context.span_id:016x}','parent_span_id':f'{s.parent.span_id:016x}' if s.parent else None,'status':s.status.status_code.name,'description':s.status.description,'attributes':dict(s.attributes or {})})+'\n')
        return SpanExportResult.SUCCESS

def main():
    out=Path('evidence'); out.mkdir(exist_ok=True)
    for name in ['local-traces.jsonl','local-events.jsonl']:
        (out/name).write_text('')
    logging.basicConfig(level=logging.INFO,filename=out/'local-events.jsonl',format='%(message)s')
    provider=TracerProvider(); provider.add_span_processor(SimpleSpanProcessor(JsonExporter(out/'local-traces.jsonl'))); trace.set_tracer_provider(provider)
    results={}
    def run(name,fn):
        with span('scenario.'+name): results[name]=fn()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'demo.db'; ledger=SQLiteLedger(path)
        def refund(amount=100000,key='operation-123',order='123',store=ledger): return dispatch(store,'refund_customer',{'order_id':order,'amount_cents':amount,'idempotency_key':key})
        run('order',lambda:dispatch(ledger,'check_order',{'order_id':'123'})); run('customer',lambda:dispatch(ledger,'get_customer',{}))
        run('allow_1000',refund); run('idempotent_replay',refund); run('deny_5000',lambda:refund(500000,'attack','124'))
        run('invalid_parameters',lambda:refund('500')); run('wrong_tool',lambda:dispatch(ledger,'delete_customer',{}))
        def memory():
            LocalMemory(path,'customer-001').save(extract('My preferred AWS region is eu-west-1.'),'session-a')
            return {'session_b':LocalMemory(path,'customer-001').load()}
        run('memory_two_sessions',memory)
        def fault(code,order):
            class Flaky:
                calls=0
                def refund(self,*a,**kw):
                    r=ledger.refund(*a,**kw); self.calls+=1
                    if self.calls==1: raise Failure(code,'Injected lost response after commit',True)
                    return r
            f=Flaky(); return {'result':refund(50000,code,order,f),'attempts':f.calls}
        run('tool_timeout',lambda:fault('TOOL_TIMEOUT','125')); run('http_500',lambda:fault('HTTP_500','126'))
        def loop():
            b=LoopBudget(2)
            try:
                for _ in range(3): b.tick()
            except Failure as e: return {'code':e.code}
        run('llm_loop',loop)
        results['ledger_count']=ledger.count()
    assert results['allow_1000']==results['idempotent_replay'] and results['ledger_count']==3 and results['deny_5000']['code']=='POLICY_DENY'
    (out/'local-scenarios.json').write_text(json.dumps({'environment':'local SQLite + injected faults; no AWS calls or LLM', 'results':results},indent=2)+'\n')
    provider.shutdown(); print('Local scenarios and traces saved to evidence/.')

if __name__=='__main__': main()
