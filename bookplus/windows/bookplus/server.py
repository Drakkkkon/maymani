"""Небольшой сервер в домашней сети: через него iPad (Book Plus Classic) и телефон (Book Plus Android) видят заказы и пробивают книги.
Все запросы — JSON, нужен код подключения (параметр code или заголовок X-Code)."""
import json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from . import __version__


class BookPlusServer:
    def __init__(self, store, settings, host="0.0.0.0", port=None):
        self.store, self.settings = store, settings
        self.clients = {}            # имя -> когда последний раз обращался
        self.listeners = []          # функции без аргументов: что-то изменилось (обновить окно)
        self.httpd = ThreadingHTTPServer((host, port if port is not None else int(settings["server_port"])), self._handler())
        self.port = self.httpd.server_address[1]
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def connected(self, within=30):
        t = time.time()
        return {n: round(t - s) for n, s in self.clients.items() if t - s <= within}

    def _changed(self):
        for fn in list(self.listeners):
            try:
                fn()
            except Exception:
                pass

    def _handler(self):
        srv = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"   # старому iPad проще: одно соединение — один ответ

            def log_message(self, *a):
                pass

            def _send(self, code, obj):
                body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            def _html(self, text):
                body = text.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _auth(self, q):
                code = (q.get("code") or [self.headers.get("X-Code", "")])[0]
                if str(code) != str(srv.settings["server_code"]):
                    self._send(403, {"ok": False, "reason": "bad_code"})
                    return False
                name = (q.get("client") or [self.headers.get("X-Client", "")])[0] or self.client_address[0]
                srv.clients[name] = time.time()
                return True

            def do_GET(self):
                u = urlparse(self.path)
                q = parse_qs(u.query)
                if not self._auth(q):
                    return
                parts = [p for p in u.path.split("/") if p]
                st = srv.store
                if len(parts) == 2 and parts[0] == "list":
                    from . import mobile
                    if parts[1] == "picking":
                        return self._html(mobile.picking_html(st))
                    if parts[1] == "shelves":
                        return self._html(mobile.shelves_html(st, (q.get("q") or [""])[0]))
                if parts == ["api", "ping"]:
                    return self._send(200, {"ok": True, "app": "Book Plus Windows", "version": __version__, "counts": st.counts("market")})
                if parts == ["api", "orders"]:
                    status = (q.get("status") or ["wait"])[0]
                    group = (q.get("group") or ["market"])[0]       # market (по умолчанию), shop или all
                    group = None if group == "all" else group
                    return self._send(200, {"ok": True, "orders": st.orders(status, group), "counts": st.counts(group)})
                if len(parts) == 3 and parts[:2] == ["api", "orders"]:
                    o = st.order(int(parts[2]))
                    if o and not srv.settings["send_covers"]:
                        for it in o["items"]:
                            it["cover"] = ""
                    return self._send(200 if o else 404, {"ok": bool(o), "order": o})
                if parts == ["api", "books"]:
                    return self._send(200, {"ok": True, "books": st.find_books((q.get("q") or [""])[0], 30)})
                self._send(404, {"ok": False, "reason": "not_found"})

            def do_POST(self):
                u = urlparse(self.path)
                q = parse_qs(u.query)
                if not self._auth(q):
                    return
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
                except ValueError:
                    return self._send(400, {"ok": False, "reason": "bad_json"})
                parts = [p for p in u.path.split("/") if p]
                st = srv.store
                by = str(body.get("by") or (q.get("client") or [self.headers.get("X-Client", "") or "ipad"])[0])
                if len(parts) == 4 and parts[:2] == ["api", "orders"]:
                    oid, action = int(parts[2]), parts[3]
                    if action == "mark":
                        res = st.mark_code(oid, body.get("code", ""), by)
                    elif action == "item":
                        st.set_item(int(body.get("item", 0)), bool(body.get("packed", True)), by)
                        res = {"ok": True}
                    elif action == "finish":
                        res = st.finish_order(oid, by)
                    else:
                        return self._send(404, {"ok": False, "reason": "not_found"})
                    srv._changed()
                    return self._send(200, res)
                self._send(404, {"ok": False, "reason": "not_found"})

            def do_OPTIONS(self):
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Code, X-Client")
                self.end_headers()

        return H


def local_address():
    """Адрес компьютера в домашней сети (для показа в настройках)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
