from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64, hashlib, hmac, html, json, os, re, secrets, sqlite3

ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / 'schema.json').read_text(encoding='utf-8'))
FIELDS = {f['id']:f for p in SCHEMA.values() for f in p['fields']}
DB = os.environ.get('SURPRISE_DB', str(ROOT/'surprises.sqlite3'))
LIMIT = 24_000_000

def digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()

def validate(values):
    if not isinstance(values,dict): raise ValueError('Expected an object')
    for key,value in values.items():
        if key not in FIELDS or not isinstance(value,str): raise ValueError('Invalid field')
        field = FIELDS[key]
        if field['kind']=='image' and value != field['value']:
            if not value: continue
            m = re.fullmatch(r'data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)',value)
            if not m or len(value)>4_200_000: raise ValueError('Use JPEG, PNG or WebP under 3 MB')
            b = base64.b64decode(m[2], validate=True)
            if not (m[1]=='jpeg' and b.startswith(b'\xff\xd8\xff') or m[1]=='png' and b.startswith(b'\x89PNG\r\n\x1a\n') or m[1]=='webp' and b.startswith(b'RIFF') and b[8:12]==b'WEBP'):
                raise ValueError('Invalid image format')
        elif field['kind']=='choice' and value not in ('1','2','3'): raise ValueError('Choose 1, 2 or 3')
        elif field['kind']!='image' and len(value)>3000: raise ValueError('Text must be at most 3,000 characters')
    return values

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, mime='application/json'):
        data = (json.dumps(body) if mime=='application/json' else body).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)

    def row(self, share):
        with sqlite3.connect(DB) as db:
            return db.execute('select secret, data from surprises where id=?',(share,)).fetchone()

    def authorized(self,row):
        auth = self.headers.get('Authorization','')
        return row and auth.startswith('Bearer ') and hmac.compare_digest(row[0],digest(auth[7:]))

    def do_GET(self):
        if self.path=='/': return self.send(200,(ROOT/'editor.html').read_text(),'text/html')
        if self.path=='/api/schema': return self.send(200,SCHEMA)
        m = re.fullmatch(r'/api/surprise/([0-9a-f]{32})',self.path)
        if m:
            row=self.row(m[1])
            return self.send(200,json.loads(row[1])) if self.authorized(row) else self.send(403,{'error':'Invalid edit link'})
        m = re.fullmatch(r'/([0-9a-f]{32})/([ap][1-9])',self.path)
        if not m or not (row:=self.row(m[1])): return self.send(404,{'error':'Surprise not found'})
        values = json.loads(row[1])
        def render(match):
            key=match[1]
            if key=='share': return m[1]
            field=FIELDS[key]
            v=values.get(key,field['value'])
            if field['kind']=='choice': return str(int(v)-1)
            if field['kind']=='js': return json.dumps(v).replace('<','\\u003c')
            return html.escape(v,quote=True)
        template=(ROOT/'templates'/(m[2]+'.html')).read_text()
        result=re.sub(r'\{\{(share|[ap]\d_\d+)\}\}',render,template)
        return self.send(200,result.replace('</head>','<style>img[src=""]{display:none!important}</style></head>'),'text/html')

    def save(self, share=None):
        if self.headers.get_content_type()!='application/json': return self.send(415,{'error':'Expected JSON'})
        if share and not self.authorized(self.row(share)): return self.send(403,{'error':'Invalid edit link'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=LIMIT: return self.send(413,{'error':'Save must be under 24 MB total'})
            data=json.dumps(validate(json.loads(self.rfile.read(n))))
        except (ValueError, TypeError) as e:
            return self.send(400,{'error':str(e)})
        with sqlite3.connect(DB) as db:
            if share:
                db.execute('update surprises set data=? where id=?',(data,share))
                result={'id':share}
            else:
                share,secret=secrets.token_hex(16),secrets.token_urlsafe(32)
                db.execute('insert into surprises values (?,?,?)',(share,digest(secret),data))
                result={'id':share,'secret':secret}
        return self.send(200 if 'secret' not in result else 201,result)

    def do_POST(self):
        if self.path=='/api/surprise': return self.save()
        self.send(404,{'error':'Not found'})

    def do_PUT(self):
        m=re.fullmatch(r'/api/surprise/([0-9a-f]{32})',self.path)
        if m: return self.save(m[1])
        self.send(404,{'error':'Not found'})

if __name__=='__main__':
    with sqlite3.connect(DB) as db:
        db.execute('create table if not exists surprises (id text primary key, secret text not null, data text not null)')
    host,port=os.getenv('HOST','127.0.0.1'),int(os.getenv('PORT','8000'))
    print(f'Open http://{host}:{port}',flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
