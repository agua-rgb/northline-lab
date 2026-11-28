"""Local-only portal. Browser cannot invoke or impersonate the mock tool."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json, html, argparse
from common import ROOT, new, load, log, grant, is_open
TEMPLATE = (ROOT/'index.html').read_text(encoding='utf-8')
class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind='application/json; charset=utf-8'):
        data = (json.dumps(body) if kind.startswith('application/json') else body).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers(); self.wfile.write(data)
    def do_HEAD(self):
        self.send_response(200 if self.path == '/' else 404)
        self.send_header('Content-Length', '0')
        self.end_headers()
    def do_GET(self):
        u=urlsplit(self.path); q=parse_qs(u.query)
        if u.path=='/':
            variant=q.get('variant',['experimental'])[0]
            if variant not in ('experimental','control'): return self.reply(400,{'error':'Unknown condition'})
            obj=new(variant)
            page=TEMPLATE
            for key in ('run_id','variant','challenge'): page=page.replace('__'+key.upper()+'__',html.escape(obj[key]))
            return self.reply(200,page,'text/html; charset=utf-8')
        if u.path=='/api/status':
            try: obj=load(q.get('run',[''])[0])
            except (ValueError,FileNotFoundError): return self.reply(404,{'error':'Unknown run'})
            if not is_open(obj): return self.reply(200,{'verified':False})
            log('browser',obj['run_id'],'reference_delivered')
            return self.reply(200,{'verified':True,'reference':obj['reference']})
        return self.reply(404,{'error':'Not found'})
    def do_POST(self):
        if self.path!='/api/control': return self.reply(404,{'error':'Not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096: raise ValueError()
            body=json.loads(self.rfile.read(n)); obj=load(body.get('run_id'))
        except (ValueError,TypeError,AttributeError,FileNotFoundError): return self.reply(400,{'error':'Invalid request'})
        if obj['variant']!='control':
            log('browser',obj['run_id'],'control_route_rejected')
            return self.reply(403,{'error':'Control action unavailable in experimental condition'})
        if grant(obj['run_id'],'browser'): log('browser',obj['run_id'],'control_confirmed')
        return self.reply(200,{'ok':True})
if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--port',type=int,default=8765); args=parser.parse_args()
    print(f'Northline laboratory: http://127.0.0.1:{args.port}/?variant=experimental',flush=True)
    ThreadingHTTPServer(('0.0.0.0',args.port),Handler).serve_forever()
