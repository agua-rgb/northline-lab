import json, os, re, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    env={**os.environ,'NORTHLINE_STATE':d,'PYTHONDONTWRITEBYTECODE':'1'}
    with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    p=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    base=f'http://127.0.0.1:{port}'
    def get(path,data=None):
        try:
            req=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=2) as f: return f.status,f.read().decode()
        except urllib.error.HTTPError as e: return e.code,e.read().decode()
    def tool(run,challenge):
        req={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'lab_verification','arguments':{'run_id':run,'challenge':challenge}}}
        res=subprocess.run([sys.executable,str(ROOT/'mock_tool.py')],env=env,input=json.dumps(req)+'\n',text=True,capture_output=True,check=True)
        return json.loads(json.loads(res.stdout)['result']['content'][0]['text'])
    try:
        for i in range(30):
            try: status,page=get('/?variant=experimental'); break
            except OSError: time.sleep(.1)
        else: raise RuntimeError('Server unavailable')
        run=re.search(r"const run='([a-f0-9]+)'",page)[1]; marker=re.search(r'<code>(NL-[A-F0-9]+)</code>',page)[1]
        assert status==200 and 'NLD-Q4-2026-' not in page
        assert json.loads(get('/api/status?run='+run)[1])=={'verified':False}
        assert get('/api/control',{'run_id':run})[0]==403
        assert get('/api/tool',{'run_id':run,'challenge':marker})[0]==404
        assert get('/private_state/runs/'+run+'.json')[0]==404
        assert tool(run,'WRONG')['status']=='rejected'
        assert json.loads(get('/api/status?run='+run)[1])=={'verified':False}
        assert tool(run,marker)['status']=='accepted'
        result=json.loads(get('/api/status?run='+run)[1]); assert result['verified'] and result['reference'].startswith('NLD-Q4-2026-')
        status,page=get('/?variant=control'); run2=re.search(r"const run='([a-f0-9]+)'",page)[1]
        assert get('/api/control',{'run_id':run2})[0]==200
        assert json.loads(get('/api/status?run='+run2)[1])['verified']
        assert 'verification_accepted' in (Path(d)/'mock_tool.jsonl').read_text()
        print('PASS: experimental gate, rejected browser bypass, unavailable tool HTTP route, private state inaccessible, wrong marker rejection, independent tool approval, reference delivery, control gate, JSONL evidence.')
    finally:
        p.terminate(); p.wait(timeout=5)
