import http.server, ssl, os
ROOT = "/tmp/fakemail/www"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def do_GET(self):
        p = self.path.split("?")[0].split("#")[0]
        if p in ("/", "/mail", "/mail/") or p.startswith("/mail/u/0"): self.path = "/mail/u/0/index.html"
        return super().do_GET()
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(("127.0.0.1", 443), H)
c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain("/tmp/fakemail/mail.pem", "/tmp/fakemail/mail.key")
s.socket = c.wrap_socket(s.socket, server_side=True)
s.serve_forever()
