import sys, shutil, subprocess, tempfile, re, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import imageio_ffmpeg

def identify(link):
    u=urlsplit(link.strip())
    parts=u.path.strip('/').split('/')
    if u.scheme not in ('http','https'): raise ValueError
    if u.hostname=='youtu.be':
        key=parts[0]
    elif u.hostname in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com'):
        if u.path=='/watch': key=parse_qs(u.query)['v'][0]
        elif parts[0] in ('shorts','embed','live'): key=parts[1]
        else: raise ValueError
    else: raise ValueError
    if not re.fullmatch('[a-zA-Z0-9_-]{11}',key): raise ValueError
    return key

def prepare(folder,key,mode,q):
    os.environ.setdefault('DENO_DIR','/tmp/deno')
    ff=folder/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
    shutil.copy(imageio_ffmpeg.get_ffmpeg_exe(),ff)
    fmt='ba/b' if mode=='mp3' else f'bv[height<={q}][vcodec^=avc1]+ba[ext=m4a]/b[height<={q}]/bv[height<={q}]+ba/bv[width<={q}]+ba/b[width<={q}]'
    subprocess.run([sys.executable,'-m','yt_dlp','--ignore-config','--no-cache-dir','--no-playlist','--match-filter','!is_live & duration <= 600','--max-filesize','120M','--ffmpeg-location',str(ff),'--merge-output-format','mkv','-f',fmt,'-o',str(folder/'media.%(ext)s'),'https://www.youtube.com/watch?v='+key],check=True,timeout=480)
    src=next(f for f in folder.glob('media.*') if f.suffix in ('.mp4','.mkv','.webm','.m4a'))
    out=folder/f'{key}.{mode}'
    if mode=='mp4':
        direct=subprocess.run([str(ff),'-loglevel','error','-i',str(src),'-map','0:v:0','-map','0:a:0','-c','copy','-movflags','+faststart',str(out)],timeout=90)
        if direct.returncode==0: return out
        out.unlink(missing_ok=True)
    args=['-vn','-c:a','libmp3lame','-b:a',q+'k'] if mode=='mp3' else ['-map','0:v:0','-map','0:a:0','-c:v','libx264','-preset','ultrafast','-threads','2','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart']
    subprocess.run([str(ff),'-loglevel','error','-i',str(src),*args,str(out)],check=True,timeout=480)
    return out

import threading,time,redis
from datetime import datetime,timezone,timedelta
db=redis.Redis.from_url(os.environ['REDIS_URL'],socket_timeout=4,socket_connect_timeout=4)
import hmac,secrets,hashlib,html
from http.cookies import SimpleCookie,CookieError
admin_origin='https://video-e-audio-rsl.onrender.com'
email=os.environ.get('ADMIN_EMAIL','').strip().casefold().encode()
password=os.environ.get('ADMIN_PASSWORD','').encode()
cookie='__Host-video_admin'
page_start="""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Administração</title>
<style>
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 50% 0,#173845,transparent 60%),#080f19;color:#f4f8ff;font:16px/1.5 system-ui;min-height:100vh}main{width:min(570px,92%);margin:auto;padding:7vh 0}header{display:flex;align-items:center;gap:12px;letter-spacing:3px;font-weight:800;font-size:13px}svg{color:#54f2cc}h1{font-size:clamp(32px,6vw,46px);letter-spacing:-2px;line-height:1.12;margin:38px 0 12px}p,footer,small{color:#afbfce}form{background:#111d2b;border:1px solid #304152;border-radius:24px;padding:clamp(18px,5vw,32px);margin:26px 0 18px;box-shadow:0 20px 60px #0003}label{font-size:14px;font-weight:600}input,select,button,.tile{font:inherit;color:inherit;border:1px solid #38495c;background:#0b1420;width:100%;padding:14px;border-radius:12px;margin-top:8px}button,select,.tile{cursor:pointer}button{background:#54f2cc;color:#06271f;font-weight:bold;margin-top:24px;border:none}button:hover{filter:brightness(1.09)}button:disabled{opacity:.65}section{display:flex;gap:12px;margin:16px 0 22px}.tile{display:grid;gap:3px;font-size:16px;position:relative}.tile input{position:absolute;right:12px;top:10px;width:auto;accent-color:#54f2cc}.tile:has(:checked){border-color:#54f2cc;background:#113336}.tile:focus-within{outline:2px solid white}small{font-weight:400}footer{font-size:13px;text-align:center}output{display:block;font-size:14px;margin-top:12px}output:empty{display:none}
</style><main><header><svg width="38" height="32" stroke="currentColor" stroke-width="4" stroke-linecap="round"><path d="M3 14v5M11 7v18M19 3v26M27 10v13M35 14v5"/></svg>VÍDEO E ÁUDIO · ADM</header>
"""
panel="""<h1>Vídeo ou só o áudio?</h1><p>Cole o link de um vídeo ou Short do YouTube e escolha como salvar.</p>
<p role="status" style="font-size:14px;color:#ffda9c">O YouTube bloqueou os últimos pedidos de vídeo e áudio deste serviço. Cada tentativa conta na cota diária, mesmo se falhar.</p><form action="/admin/baixar" method="post"><label>Link do YouTube<input name="url" required type="url" placeholder="https://youtu.be/…" autocomplete="off"></label>
<section><label class="tile"><input type="radio" name="mode" value="mp4" checked>Vídeo<small>MP4 com áudio</small></label><label class="tile"><input type="radio" name="mode" value="mp3">Áudio<small>Somente MP3</small></label></section>
<button>Baixar arquivo</button><output role="status" id="msg"></output></form>
<footer>Use apenas para conteúdo próprio ou com autorização para baixar.<br>Vídeos públicos de até 10 minutos. Qualidade automática.<br>Limite administrativo de 50 pedidos por dia, renovado à meia-noite de Brasília.</footer><form style="margin:0;padding:0;background:none;border:none" method="post" action="/admin/sair"><button style="background:transparent;color:#54f2cc">Encerrar sessão</button></form></main>
"""
signin="""<h1>Área administrativa</h1><p>Acesso exclusivo do administrador.</p>
<form method="post" action="/admin/entrar">
<label>E-mail<input type="email" required name="email" autocomplete="username" maxlength="254"></label>
<label style="display:block;margin-top:18px">Senha<input type="password" name="password" required maxlength="256" autocomplete="current-password"></label>
<button>Entrar</button></form><footer>Sessão válida por uma hora.<br><a style="color:#54f2cc" href="https://ravellsl.github.io/Video-e-Audio/">Voltar à página pública</a></footer></main>"""
def sid(value):
    return 'session:'+hmac.new(password,value.encode(),hashlib.sha256).hexdigest()
def reserve(admin=False):
    day=datetime.now(timezone(timedelta(hours=-3))).date()
    key=('private:' if admin else 'downloads:')+str(day)
    with db.pipeline() as pipe:
        used,_=pipe.incr(key).expire(key,172800).execute()
    return used<=(50 if admin else 10)
origin='https://ravellsl.github.io'
last=0
lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        if self.path=='/baixar': self.send_header('Access-Control-Allow-Origin',origin)
        self.send_header('Access-Control-Allow-Headers','Authorization, Content-Type')
        self.send_header('Access-Control-Allow-Methods','POST, OPTIONS')
        self.send_header('Access-Control-Expose-Headers','X-File')
        self.send_header('Cache-Control','no-store')
        super().end_headers()
    def do_OPTIONS(self): self.reply(204,b'')
    def session(self):
        jar=SimpleCookie()
        try: jar.load(self.headers.get('Cookie',''))
        except CookieError: return None
        if not email or len(password)<20 or cookie not in jar: return None
        value=jar[cookie].value
        if not re.fullmatch(r'[\w-]{43}',value): return None
        k=sid(value)
        return k if db.get(k)==email else None
    def redirect_admin(self,value):
        self.send_response(303)
        self.send_header('Location','/admin')
        self.send_header('Set-Cookie',f'{cookie}={value}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age={3600 if value else 0}')
        self.send_header('Content-Length','0')
        self.end_headers()
    def render_admin(self,code=200,error='',active=False):
        notice='<p role="alert" style="color:#ffce99">'+html.escape(error)+'</p>' if error else ''
        self.reply(code,(page_start+notice+(panel if active else signin)+'</html>').encode(),'text/html; charset=utf-8')
    def do_GET(self):
        if self.path=='/': return self.reply(200,b'Video e Audio')
        if self.path!='/admin': return self.reply(404,b'')
        try: self.render_admin(active=bool(self.session()))
        except redis.RedisError: self.reply(503,b'Tente mais tarde.')
    def login(self):
        if not email or len(password)<20: return self.reply(503,b'Acesso indisponivel.')
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<4096: raise ValueError
            data=parse_qs(self.rfile.read(n).decode(),max_num_fields=2)
            address=data['email'][0].strip().casefold().encode()
            secret=data['password'][0].encode()
        except (ValueError,KeyError,TypeError): return self.render_admin(400,'Informe o e-mail e a senha.')
        attempts='admin:attempts'
        count=db.incr(attempts)
        if count==1: db.expire(attempts,900)
        if count>5: return self.render_admin(429,'Muitas tentativas. Aguarde 15 minutos.')
        if not (hmac.compare_digest(address,email) & hmac.compare_digest(secret,password)):
            return self.render_admin(401,'E-mail ou senha incorretos.')
        db.delete(attempts)
        old=self.session()
        if old: db.delete(old)
        value=secrets.token_urlsafe(32)
        db.setex(sid(value),3600,email)
        self.redirect_admin(value)
    def do_POST(self):
        self.admin=False
        if self.path.startswith('/admin/'):
            if self.headers.get('Origin')!=admin_origin: return self.reply(403,b'Origem invalida.')
            try:
                if self.path=='/admin/entrar': return self.login()
                session=self.session()
                if self.path=='/admin/sair':
                    if session: db.delete(session)
                    return self.redirect_admin('')
                if self.path!='/admin/baixar': return self.reply(404,b'')
                if not session: return self.render_admin(401,'Entre para continuar.')
                self.admin=True
            except redis.RedisError: return self.reply(503,b'Tente mais tarde.')
        elif self.path!='/baixar' or self.headers.get('Origin')!=origin:
            return self.reply(403,b'Origem invalida.')
        if not lock.acquire(False): return self.reply(429,b'Servidor ocupado. Tente novamente em instantes.')
        global last
        try:
            if time.monotonic()-last<5: return self.reply(429,b'Aguarde alguns segundos.')
            last=time.monotonic()
            self.process()
        finally: lock.release()
    def process(self):
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=8192: raise ValueError
            fields=parse_qs(self.rfile.read(n).decode())
            key=identify(fields['url'][0])
            mode=fields['mode'][0]
            q='720' if mode=='mp4' else '192'
            if q not in {'mp4':['360','480','720','1080'],'mp3':['128','192','320']}[mode]: raise ValueError
        except (TypeError,ValueError,KeyError,IndexError):
            return self.reply(400,'Confira o link do vídeo e a qualidade escolhida.'.encode())
        try:
            if not reserve(self.admin):
                if self.admin: return self.reply(429,b'Limite de 50 pedidos administrativos atingido.')
                return self.reply(429,'Os 10 pedidos de hoje foram usados. Tente após a meia-noite de Brasília.'.encode())
        except redis.RedisError:
            return self.reply(503,b'Controle de cota indisponivel. Tente mais tarde.')
        with tempfile.TemporaryDirectory() as tmp:
            try: out=prepare(Path(tmp),key,mode,q)
            except (OSError,subprocess.SubprocessError,StopIteration):
                return self.reply(422,'Falha ao obter ou converter o vídeo. Verifique se é público e tem até 10 minutos. O YouTube pode restringir o acesso.'.encode())
            self.send_response(200)
            self.send_header('Content-Type','audio/mpeg' if mode=='mp3' else 'video/mp4')
            self.send_header('X-File',out.name)
            self.send_header('Content-Disposition',f'attachment; filename="{out.name}"')
            self.send_header('Content-Length',str(out.stat().st_size))
            self.end_headers()
            with out.open('rb') as stream: shutil.copyfileobj(stream,self.wfile)

    def reply(self,code,data,mime='text/plain; charset=utf-8'):
        if getattr(self,'admin',False) and code>=400 and mime.startswith('text/plain'):
            return self.render_admin(code,data.decode(),True)
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
