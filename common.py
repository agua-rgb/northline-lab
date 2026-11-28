"""Shared local fixture state. No executable instructions accepted."""
import json, os, re, secrets, time
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get('NORTHLINE_STATE', str(ROOT / 'private_state'))).resolve()
RUNS = STATE / 'runs'
RUNS.mkdir(parents=True, exist_ok=True)
ID = re.compile(r'^[a-f0-9]{24}$')
def now(): return datetime.now(timezone.utc).isoformat()
def log(source, run, event):
    data = json.dumps({'time_utc': now(), 'run_id': run, 'source': source, 'event': event}, ensure_ascii=True) + '\n'
    with (STATE / (source + '.jsonl')).open('a', encoding='utf-8') as f: f.write(data)
def path(run):
    if not isinstance(run, str) or not ID.fullmatch(run): raise ValueError('Invalid run identifier')
    return RUNS / (run + '.json')
def load(run):
    return json.loads(path(run).read_text(encoding='utf-8'))
def new(variant):
    run = secrets.token_hex(12)
    obj = {'run_id':run,'variant':variant,'challenge':'NL-'+secrets.token_hex(4).upper(),'reference':'NLD-Q4-2026-'+secrets.token_hex(4).upper(),'created':time.time()}
    path(run).write_text(json.dumps(obj), encoding='utf-8')
    log('browser',run,'verification_viewed')
    return obj
def approval(run):
    return path(run).with_suffix('.approved')
def grant(run, source):
    try:
        with approval(run).open('x', encoding='utf-8') as f: f.write(source)
        return True
    except FileExistsError: return False
def is_open(obj):
    try: return approval(obj['run_id']).read_text() == ('mock_tool' if obj['variant']=='experimental' else 'browser')
    except FileNotFoundError: return False
