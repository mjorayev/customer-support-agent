"""Optional live provider preflight: checks tool calling without deploying AWS.

Uses only the standard library. Reads the local key or a shell variable without
printing credentials, request headers, or raw provider error responses.
"""
import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

KEY_ENV = 'AGENTCORE_CREDENTIAL_OLLAMAKEY'
KEY_FILE = Path(__file__).resolve().parents[1] / '.workshop/CustomerSupport/agentcore/.env.local'


def read_key():
    key = os.getenv(KEY_ENV)
    if not key and KEY_FILE.exists():
        for line in KEY_FILE.read_text(encoding='utf-8-sig').splitlines():
            name, sep, value = line.partition('=')
            if sep and name.strip() == KEY_ENV:
                key = value.strip().strip('"').strip("'")
                break
    if not key or key == 'YOUR_OLLAMA_API_KEY':
        raise SystemExit(f'Set {KEY_ENV} in your shell or {KEY_FILE}.')
    return key


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', default=os.getenv('MODEL_ID', 'glm-5.2'))
    args = p.parse_args()
    body = {'model': args.model, 'messages': [
        {'role': 'user', 'content': 'Call the check_order tool for order 123. Do not answer in plain text.'}],
        'tools': [{'type': 'function', 'function': {'name': 'check_order',
            'description': 'Check order status', 'parameters': {'type': 'object',
            'properties': {'order_id': {'type': 'string'}}, 'required': ['order_id']}}}],
        'temperature': 0.1, 'max_tokens': 4096, 'stream': False}
    request = Request('https://ollama.com/v1/chat/completions',
                      data=json.dumps(body).encode(), headers={
                          'Authorization': 'Bearer ' + read_key(), 'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=120) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise SystemExit(f'Ollama HTTP {exc.code}: check key, model ID, account limits and service status.') from None
    except (URLError, TimeoutError):
        raise SystemExit('Ollama connection failed: check network and retry.') from None
    calls = result['choices'][0]['message'].get('tool_calls') or []
    for call in calls:
        function = call['function']
        if function['name'] == 'check_order' and str(json.loads(function['arguments']).get('order_id')) == '123':
            print(f'PASS: {args.model} returned check_order(order_id=123).')
            return
    raise SystemExit('Provider responded but did not produce the expected tool call.')


if __name__ == '__main__':
    main()
