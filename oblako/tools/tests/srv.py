import http.server, os, re, sys
ROOT='/home/claude/tgapp/www'; TD='/home/claude/tgapp/testdata'
LOG=[]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        p=self.path.split('?')[0]
        if p=='/log': 
            b=('\n'.join(LOG)).encode(); self.send_response(200); self.end_headers(); self.wfile.write(b); return
        f=os.path.join(TD,p[4:]) if p.startswith('/td/') else os.path.join(ROOT,p.lstrip('/') or 'index.html')
        if not os.path.isfile(f): self.send_response(404); self.end_headers(); return
        data=open(f,'rb').read(); n=len(data)
        ct={'.js':'application/javascript','.mjs':'application/javascript','.html':'text/html','.css':'text/css','.pdf':'application/pdf'}.get(os.path.splitext(f)[1],'application/octet-stream')
        rg=self.headers.get('Range'); LOG.append('%s %s'%(p,rg))
        if rg:
            m=re.match(r'bytes=(\d*)-(\d*)',rg); a=int(m.group(1) or 0); b=int(m.group(2)) if m.group(2) else n-1; b=min(b,n-1)
            self.send_response(206); self.send_header('Content-Range','bytes %d-%d/%d'%(a,b,n)); data=data[a:b+1]
        else: self.send_response(200)
        self.send_header('Content-Type',ct); self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
http.server.ThreadingHTTPServer(('127.0.0.1',8765),H).serve_forever()
