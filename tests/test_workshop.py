import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.workshop import backend_template, ROOT, APP

def test_lambda_artifact_compiles_and_scoped_table():
    template=backend_template()
    r=template['Resources']
    compile(r['Tools']['Properties']['Code']['ZipFile'],'index.py','exec')
    statements=r['ToolRole']['Properties']['Policies'][0]['PolicyDocument']['Statement']
    assert statements[0]['Resource']=={'Fn::GetAtt':['Ledger','Arn']}
    assert statements[0]['Action']==['dynamodb:GetItem','dynamodb:PutItem']

def test_policy_matches_integer_cents_schema():
    tools=json.loads((ROOT/'infra/tools.json').read_text())
    assert len(tools)==3
    refund=next(t for t in tools if t['name']=='refund_customer')
    assert refund['inputSchema']['properties']['amount_cents']['type']=='integer'
    assert 'context.input.amount_cents <= 100000' in (ROOT/'policies/refund.cedar').read_text()
    assert 'context.input.amount_cents > 100000' in (ROOT/'policies/deny.cedar').read_text()

def test_model_and_memory_wiring():
    assert 'glm-5.2' in (APP/'model/load.py').read_text()
    assert 'AgentCoreMemorySessionManager' in (APP/'memory/session.py').read_text()
    assert 'aws_iam_streamablehttp_client' in (APP/'mcp_client/client.py').read_text()
    assert 'session_manager=get_memory_session_manager' in (APP/'main.py').read_text()
