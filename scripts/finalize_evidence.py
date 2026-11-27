"""Index current offline traces and review local files without printing secrets."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def make_index():
    spans = read_jsonl(EVIDENCE / 'local-traces.jsonl')
    events = read_jsonl(EVIDENCE / 'local-events.jsonl')
    cases = {
        'TOOL_TIMEOUT': ('tool_timeout', 'Injected lost response after commit; retry'),
        'HTTP_500': ('http_500', 'Injected transient error after commit; retry'),
        'INVALID_PARAMETERS': ('invalid_parameters', 'Non-integer refund amount'),
        'WRONG_TOOL': ('wrong_tool', 'Unknown tool'),
        'LLM_LOOP': ('llm_loop', 'Model-call budget exceeded'),
    }
    lines = ['# Current offline failure trace index', '', 'Generated from the current checkout’s local fault-injection evidence, not AWS traces.', '', '| Failure | Trace ID | Failure span ID | Cause |', '|---|---|---|---|']
    for code, (scenario, cause) in cases.items():
        roots = [s for s in spans if s.get('name') == 'scenario.' + scenario]
        if len(roots) != 1:
            raise RuntimeError(f'Expected one local root span for {scenario}; regenerate local evidence')
        trace_id = roots[0]['trace_id']
        matches = [e for e in events if e.get('trace_id') == trace_id and e.get('code') == code and e.get('span_id')]
        if not matches:
            raise RuntimeError(f'Missing failure audit span for {code}; inspect local evidence')
        span_id = matches[0]['span_id']
        if not any(s.get('trace_id') == trace_id and s.get('span_id') == span_id for s in spans):
            raise RuntimeError(f'Audit span absent from trace export: {code}')
        lines.append(f'| {code} | `{trace_id}` | `{span_id}` | {cause} |')
    (EVIDENCE / 'local-failure-index.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('LOCAL FAILURE INDEX: 5 verified offline trace/span pairs')


def review():
    patterns = {
        'AWS access key ID': r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b',
        'private key': r'-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----',
        'JWT-like token': r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b',
        'bearer header': r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{20,}',
        'secret assignment': r'(?i)(?:aws_secret_access_key|aws_session_token|AGENTCORE_CREDENTIAL_OLLAMAKEY|api[_-]?key|workload[_-]?identity[_-]?token)\s*["\']?\s*[:=]\s*["\']?[A-Za-z0-9_./+=-]{20,}',
    }
    raw = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT)
    paths = sorted(set(p.decode('utf-8', errors='replace') for p in raw.split(b'\0') if p))
    flagged = 0
    for name in paths:
        path = ROOT / name
        if not path.is_file():
            continue
        if path.name.startswith('.env') and path.name != '.env.example' or path.suffix.lower() in {'.pem', '.key', '.p12'}:
            print('REVIEW sensitive filename:', name)
            flagged += 1
            continue
        if path.stat().st_size > 10_000_000:
            print('REVIEW large file (not scanned):', name)
            flagged += 1
            continue
        data = path.read_bytes()
        encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        try:
            content = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        for label, pattern in patterns.items():
            if re.search(pattern, content):
                print(f'REVIEW {label}: {name}')
                flagged += 1
    print(f'REVIEW COMPLETE: {flagged} pattern/file flags; no values printed.')
    print('This is heuristic, not a secret-free guarantee. Manually review raw logs and staged changes.')
    return flagged


if __name__ == '__main__':
    make_index()
    raise SystemExit(1 if review() else 0)
