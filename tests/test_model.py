"""Offline credential/model contract tests."""
import importlib.util
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock
import pytest
from scripts.workshop import APP, configure_ollama, KEY_ENV

@pytest.fixture
def loader(monkeypatch):
    token = Mock(return_value=None)
    fetch = Mock(return_value={'apiKey': 'mock-identity-value'})
    identity = Mock(return_value=SimpleNamespace(dp_client=SimpleNamespace(get_resource_api_key=fetch)))
    model = Mock(return_value=object())
    for name, attrs in {
        'bedrock_agentcore.runtime.context': {'BedrockAgentCoreContext': SimpleNamespace(get_workload_access_token=token)},
        'bedrock_agentcore.services.identity': {'IdentityClient': identity},
        'strands.models.openai': {'OpenAIModel': model},
    }.items():
        module = ModuleType(name)
        module.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, module)
    for name in (KEY_ENV, 'CREDENTIAL_OLLAMAKEY_NAME', 'MODEL_ID', 'OLLAMA_BASE_URL'):
        monkeypatch.delenv(name, raising=False)
    spec = importlib.util.spec_from_file_location('model_test_loader', APP/'model/load.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, token, identity, fetch, model

def test_identity_wins_over_local(loader, monkeypatch):
    module, token, identity, fetch, model = loader
    token.return_value = 'mock-workload-token'
    monkeypatch.setenv(KEY_ENV, 'mock-local-value')
    monkeypatch.setenv('CREDENTIAL_OLLAMAKEY_NAME', 'deployment-OllamaKey')
    assert module.load_model() is model.return_value
    identity.assert_called_once_with(region=module._REGION)
    fetch.assert_called_once_with(resourceCredentialProviderName='deployment-OllamaKey', workloadIdentityToken='mock-workload-token')
    model.assert_called_once_with(client_args={'base_url':'https://ollama.com/v1','api_key':'mock-identity-value'}, model_id='glm-5.2', params={'temperature':0.1,'max_tokens':4096})

def test_local_fallback(loader, monkeypatch):
    module, _, identity, _, model = loader
    monkeypatch.setenv(KEY_ENV, 'mock-local-value')
    monkeypatch.setenv('MODEL_ID', 'alternate-model')
    module.load_model()
    identity.assert_not_called()
    assert model.call_args.kwargs['client_args']['api_key'] == 'mock-local-value'
    assert model.call_args.kwargs['model_id'] == 'alternate-model'

@pytest.mark.parametrize('key', [None, '', 'YOUR_OLLAMA_API_KEY'])
def test_missing_or_placeholder_key(loader, monkeypatch, key):
    module, _, _, _, model = loader
    if key is not None:
        monkeypatch.setenv(KEY_ENV, key)
    with pytest.raises(RuntimeError, match=KEY_ENV):
        module.load_model()
    model.assert_not_called()

def test_identity_failure_does_not_fallback(loader, monkeypatch):
    module, token, _, fetch, model = loader
    token.return_value = 'mock-workload-token'
    monkeypatch.setenv(KEY_ENV, 'mock-local-value')
    fetch.side_effect = PermissionError('Access denied')
    with pytest.raises(PermissionError):
        module.load_model()
    model.assert_not_called()

def test_untrusted_endpoint_rejected_before_key_fetch(loader, monkeypatch):
    module, token, _, _, model = loader
    monkeypatch.setenv('OLLAMA_BASE_URL', 'https://untrusted.example/v1')
    with pytest.raises(RuntimeError, match='official Ollama'):
        module.load_model()
    token.assert_not_called()
    model.assert_not_called()

def test_config_idempotent_and_no_secret():
    cfg = {'runtimes': [{'name':'CustomerSupport'}], 'credentials': []}
    configure_ollama(cfg)
    configure_ollama(cfg)
    assert cfg['credentials'] == [{'name':'OllamaKey','authorizerType':'ApiKeyCredentialProvider'}]
    runtime = cfg['runtimes'][0]
    assert runtime['networkMode'] == 'PUBLIC'
    assert runtime['runtimeVersion'] == 'PYTHON_3_12'
    assert runtime['envVars'] == [{'name':'MODEL_ID','value':'glm-5.2'},{'name':'OLLAMA_BASE_URL','value':'https://ollama.com/v1'}]

def test_config_rejects_runtime_secret():
    cfg = {'runtimes':[{'name':'CustomerSupport','envVars':[{'name':KEY_ENV,'value':'mock-secret'}]}]}
    with pytest.raises(RuntimeError, match='Never set'):
        configure_ollama(cfg)
