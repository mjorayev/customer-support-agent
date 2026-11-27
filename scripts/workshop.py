"""Reproducible two-stage CLI project setup. No AWS secrets in the source tree."""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '.workshop' / 'CustomerSupport'
APP = ROOT / 'app/CustomerSupport'
STACK = 'CustomerSupportFinalBackend'
CREDENTIAL = 'OllamaKey'
KEY_ENV = 'AGENTCORE_CREDENTIAL_OLLAMAKEY'
KEY_FILE = WORK / 'agentcore/.env.local'
GATEWAY = 'support-gateway'
ENGINE = 'SupportPolicyEngine'


def cli(*args, cwd=WORK):
    executable = shutil.which('agentcore')
    if not executable:
        raise SystemExit('Install npm package @aws/agentcore@0.30.0 first.')
    subprocess.run([executable, *args], cwd=cwd, check=True)


def verify_version():
    executable = shutil.which('agentcore')
    if not executable:
        raise SystemExit('Install @aws/agentcore@0.30.0 first.')
    version = subprocess.check_output([executable, '--version'], text=True).strip()
    if '0.30.0' not in version:
        raise SystemExit(f'Expected CLI 0.30.0, got {version}')


def backend_template():
    # CloudFormation inline Python Lambda. Join original source modules, not a second implementation.
    parts = []
    for name in ['core.py', 'stores.py', 'lambda_handler.py']:
        source = (APP / 'support' / name).read_text()
        parts.append('\n'.join(line for line in source.splitlines() if not line.startswith('from support.')))
    return {'AWSTemplateFormatVersion':'2010-09-09','Resources':{
        'Ledger':{'Type':'AWS::DynamoDB::Table','Properties':{'BillingMode':'PAY_PER_REQUEST','AttributeDefinitions':[{'AttributeName':'pk','AttributeType':'S'}],'KeySchema':[{'AttributeName':'pk','KeyType':'HASH'}],'SSESpecification':{'SSEEnabled':True}}},
        'ToolRole':{'Type':'AWS::IAM::Role','Properties':{'AssumeRolePolicyDocument':{'Version':'2012-10-17','Statement':[{'Effect':'Allow','Principal':{'Service':'lambda.amazonaws.com'},'Action':'sts:AssumeRole'}]},'Policies':[{'PolicyName':'SupportToolAccess','PolicyDocument':{'Version':'2012-10-17','Statement':[
            {'Effect':'Allow','Action':['dynamodb:GetItem','dynamodb:PutItem'],'Resource':{'Fn::GetAtt':['Ledger','Arn']}},
            {'Effect':'Allow','Action':['logs:CreateLogStream','logs:PutLogEvents'],'Resource':{'Fn::Sub':'arn:${AWS::Partition}:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/lambda/${AWS::StackName}-tools:*'}},
            {'Effect':'Allow','Action':['xray:PutTraceSegments','xray:PutTelemetryRecords'],'Resource':'*'}]}}]}},
        'ToolLogs':{'Type':'AWS::Logs::LogGroup','Properties':{'LogGroupName':{'Fn::Sub':'/aws/lambda/${AWS::StackName}-tools'},'RetentionInDays':14}},
        'Tools':{'Type':'AWS::Lambda::Function','DependsOn':'ToolLogs','Properties':{'FunctionName':{'Fn::Sub':'${AWS::StackName}-tools'},'Runtime':'python3.12','Handler':'index.handler','Role':{'Fn::GetAtt':['ToolRole','Arn']},'Timeout':15,'MemorySize':256,'TracingConfig':{'Mode':'Active'},'Environment':{'Variables':{'TABLE_NAME':{'Ref':'Ledger'}}},'Code':{'ZipFile':'\n\n'.join(parts)}}}},
        'Outputs':{'LambdaArn':{'Value':{'Fn::GetAtt':['Tools','Arn']}},'LedgerName':{'Value':{'Ref':'Ledger'}}}}


def deploy_backend(session):
    cf = session.client('cloudformation')
    try:
        response = cf.describe_stacks(StackName=STACK)['Stacks'][0]
    except ClientError as exc:
        if 'does not exist' not in str(exc): raise
        cf.create_stack(StackName=STACK,TemplateBody=json.dumps(backend_template()),Capabilities=['CAPABILITY_IAM'])
        cf.get_waiter('stack_create_complete').wait(StackName=STACK)
    else:
        if response['StackStatus'] not in ('CREATE_COMPLETE','UPDATE_COMPLETE'):
            raise RuntimeError(f'Backend stack not ready: {response["StackStatus"]}')
        try:
            cf.update_stack(StackName=STACK,TemplateBody=json.dumps(backend_template()),Capabilities=['CAPABILITY_IAM'])
            cf.get_waiter('stack_update_complete').wait(StackName=STACK)
        except ClientError as exc:
            if 'No updates are to be performed' not in str(exc): raise
    return {o['OutputKey']:o['OutputValue'] for o in cf.describe_stacks(StackName=STACK)['Stacks'][0]['Outputs']}


def sync():
    target = WORK/'app/CustomerSupport'
    if not (WORK/'agentcore/agentcore.json').exists():
        raise SystemExit('Run prepare first.')
    shutil.copytree(APP,target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.venv','*.pyc','.env*','*.pem','*.key'))
    shutil.copytree(ROOT/'infra',WORK/'infra',dirs_exist_ok=True)


def configure_ollama(cfg):
    """Register a non-secret credential declaration using the v0.30.0 schema."""
    credentials = cfg.setdefault('credentials', [])
    matches = [c for c in credentials if c['name'] == CREDENTIAL]
    if not matches:
        credentials.append({'name': CREDENTIAL, 'authorizerType': 'ApiKeyCredentialProvider'})
    elif len(matches) != 1 or matches[0]['authorizerType'] != 'ApiKeyCredentialProvider':
        raise RuntimeError('OllamaKey already exists with an incompatible credential type.')
    runtime, = [r for r in cfg['runtimes'] if r['name'] == 'CustomerSupport']
    runtime['networkMode'] = 'PUBLIC'
    runtime['runtimeVersion'] = 'PYTHON_3_12'
    runtime.setdefault('instrumentation', {})['enableOtel'] = True
    env = runtime.setdefault('envVars', [])
    # Model configuration is safe to commit. Identity injects the provider name.
    for name, value in [('MODEL_ID', 'glm-5.2'), ('OLLAMA_BASE_URL', 'https://ollama.com/v1')]:
        entry = next((item for item in env if item['name'] == name), None)
        if entry is None:
            env.append({'name': name, 'value': value})
        elif name == 'MODEL_ID' and entry.get('value', '').startswith(('global.anthropic.', 'us.anthropic.', 'anthropic.', 'amazon.')):
            # Migrate the old Bedrock model configuration, if present.
            entry['value'] = value
    if any(item['name'] == KEY_ENV for item in env):
        raise RuntimeError('Never set the Ollama secret in runtime envVars.')


def ensure_key_file():
    """Create the ignored local file without overwriting a user's credentials."""
    if not KEY_FILE.exists():
        fd = os.open(KEY_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write((ROOT / 'agentcore/.env.example').read_text())


def require_key_file():
    if not KEY_FILE.is_file():
        raise SystemExit(f'Create {KEY_FILE} and set {KEY_ENV} before deploying.')
    # The CLI handles secret loading/validation. Do not echo any file contents.
    contents = KEY_FILE.read_text(encoding='utf-8-sig')
    values = [line.partition('=')[2].strip().strip(chr(34)).strip(chr(39))
              for line in contents.splitlines() if line.partition('=')[0].strip() == KEY_ENV]
    if len(values) != 1 or not values[0] or values[0] == 'YOUR_OLLAMA_API_KEY':
        raise SystemExit(f'Set exactly one nonempty {KEY_ENV} in {KEY_FILE} before deploying.')


def prepare(session):
    if WORK.exists():
        raise SystemExit(f'{WORK} exists; use sync or finish its setup manually. Do not delete deployed state.')
    WORK.parent.mkdir(exist_ok=True)
    # BYO avoids generating a Bedrock model template or requiring a dummy API key.
    cli('create','--name','CustomerSupport','--no-agent','--skip-git',cwd=WORK.parent)
    sync()
    cli('add','agent','--name','CustomerSupport','--type','byo',
    '--code-location','app/CustomerSupport',
    '--entrypoint','main.py',
    '--language','Python',
    '--framework','Strands',
    '--model-provider','Bedrock',
    '--network-mode','PUBLIC',
    '--authorizer-type','AWS_IAM')
    cli('add','memory','--name','CustomerSupportMemory','--strategies','USER_PREFERENCE,SEMANTIC','--expiry','30')
    # Fix namespace templates explicitly rather than rely on implicit defaults.
    spec = WORK/'agentcore/agentcore.json'
    cfg = json.loads(spec.read_text())
    for memory in cfg['memories']:
        if memory['name']=='CustomerSupportMemory':
            for strategy in memory['strategies']:
                strategy['namespaceTemplates']=['/users/{actorId}/preferences' if strategy['type']=='USER_PREFERENCE' else '/users/{actorId}/facts']
    configure_ollama(cfg)
    spec.write_text(json.dumps(cfg,indent=2)+'\n')
    ensure_key_file()
    sync()
    outputs = deploy_backend(session)
    cli('add','gateway','--name',GATEWAY,'--authorizer-type','AWS_IAM','--no-semantic-search')
    cli('add','gateway-target','--type','lambda-function-arn','--name','Support','--gateway',GATEWAY,
        '--lambda-arn',outputs['LambdaArn'],'--tool-schema-file','infra/tools.json')
    cli('add','policy-engine','--name',ENGINE,'--attach-to-gateways',GATEWAY,'--attach-mode','ENFORCE')
    cli('validate')
    print('Prepared CLI project. Fill agentcore/.env.local in the generated project, then deploy and apply policies. No tools are allowed until policies deploy.')


def find_named(control, operation, collection, name):
    method = getattr(control, operation)
    params = {}
    exact = []
    candidates = []

    def normalize(value):
        return ''.join(c.lower() for c in value if c.isalnum())

    while True:
        result = method(**params)

        for item in result[collection]:
            actual = item.get('name') or item.get('agentRuntimeName') or ''

            if actual == name:
                exact.append(item)
            elif normalize(actual).endswith(normalize(name)):
                candidates.append(item)

        if not result.get('nextToken'):
            break

        params['nextToken'] = result['nextToken']

    found = exact or candidates

    if len(found) != 1:
        raise RuntimeError(
            f'Expected one {name}; found {len(found)}'
        )

    return found[0]


def policies(session):
    control = session.client('bedrock-agentcore-control')

    summary = find_named(
        control, 'list_gateways', 'items', GATEWAY
    )

    gateway = control.get_gateway(
        gatewayIdentifier=summary['gatewayId']
    )

    arn = gateway['gatewayArn']

    runtime_summary = find_named(
        control,
        'list_agent_runtimes',
        'agentRuntimes',
        'CustomerSupport'
    )

    runtime = control.get_agent_runtime(
        agentRuntimeId=runtime_summary['agentRuntimeId']
    )

    role_arn = runtime['roleArn']
    partition = role_arn.split(':')[1]
    account = role_arn.split(':')[4]
    role_name = role_arn.rsplit('/', 1)[-1]

    principal = (
        f'arn:{partition}:sts::{account}:'
        f'assumed-role/{role_name}'
    )

    directory = WORK / 'policies'
    directory.mkdir(exist_ok=True)

    definitions = [
        ('ReadOrder', 'read-order.cedar'),
        ('ReadCustomer', 'read-customer.cedar'),
        ('RefundAllow', 'refund.cedar'),
        ('RefundDeny', 'deny.cedar')
    ]

    for name, path in definitions:
        text = (
            (ROOT / 'policies' / path).read_text()
            .replace('__GATEWAY_ARN__', arn)
            .replace('__RUNTIME_PRINCIPAL__', principal)
        )

        (directory / path).write_text(
            text, encoding='utf-8'
        )

        cli(
            'add', 'policy',
            '--name', name,
            '--engine', ENGINE,
            '--source', f'policies/{path}'
        )

    cli('validate')

    print('Policies registered with Runtime principal.')

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['prepare','sync','deploy','policies','status','cleanup','migrate-ollama']); p.add_argument('--region',default='us-east-1'); args=p.parse_args()
    os.environ['AWS_REGION']=args.region; os.environ['AWS_DEFAULT_REGION']=args.region
    verify_version(); session=boto3.Session(region_name=args.region)
    if args.action=='prepare': prepare(session)
    elif args.action=='sync': sync()
    elif args.action=='migrate-ollama':
        spec = WORK/'agentcore/agentcore.json'
        cfg = json.loads(spec.read_text())
        configure_ollama(cfg)
        spec.write_text(json.dumps(cfg,indent=2)+'\n')
        ensure_key_file(); sync(); cli('validate')
        print('Fill the Ollama key in the ignored .env.local before redeploying.')
    elif args.action=='deploy':
        require_key_file()
        cli('deploy','-y')

        from scripts.harden_runtime import harden_runtime

        control = session.client('bedrock-agentcore-control')

        summary = find_named(
            control,
            'list_agent_runtimes',
            'agentRuntimes',
            'CustomerSupport'
        )

        runtime = control.get_agent_runtime(
            agentRuntimeId=summary['agentRuntimeId']
        )

        harden_runtime(session, runtime)
    elif args.action=='policies': policies(session)
    elif args.action=='status': cli('status','--json')
    elif args.action=='cleanup':
        cli('remove','all','-y'); cli('deploy','-y')
        cf=session.client('cloudformation'); cf.delete_stack(StackName=STACK); cf.get_waiter('stack_delete_complete').wait(StackName=STACK)

if __name__=='__main__': main()
