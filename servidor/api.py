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
def reserve():
    day=datetime.now(timezone(timedelta(hours=-3))).date()
    key='downloads:'+str(day)
    with db.pipeline() as pipe:
        used,_=pipe.incr(key).expire(key,172800).execute()
    return used<=10
origin='https://ravellsl.github.io'
last=0
lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin',origin)
        self.send_header('Access-Control-Allow-Headers','Authorization, Content-Type')
        self.send_header('Access-Control-Allow-Methods','POST, OPTIONS')
        self.send_header('Access-Control-Expose-Headers','X-File')
        self.send_header('Cache-Control','no-store')
        super().end_headers()
    def do_OPTIONS(self): self.reply(204,b'')
    def do_GET(self): self.reply(200,b'Video e Audio')
    def do_POST(self):
        if self.path!='/baixar' or self.headers.get('Origin')!=origin:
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
            mode,q=fields['mode'][0],fields['quality'][0]
            if q not in {'mp4':['360','480','720','1080'],'mp3':['128','192','320']}[mode]: raise ValueError
        except (TypeError,ValueError,KeyError,IndexError):
            return self.reply(400,'Confira o link do vídeo e a qualidade escolhida.'.encode())
        try:
            if not reserve():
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
            self.send_header('Content-Length',str(out.stat().st_size))
            self.end_headers()
            with out.open('rb') as stream: shutil.copyfileobj(stream,self.wfile)

    def reply(self,code,data,mime='text/plain; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
