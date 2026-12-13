#!/usr/bin/env python3
"""Low-interaction HTTP/HTTPS login honeypot (IPv6).

Serves a minimal login form on every path. Any POST is answered with an
"invalid credentials" page. Every request is logged as one JSON line with:
timestamp, src/dst address and port, method, path, User-Agent, headers,
and submitted credentials (if any). No real authentication backend exists.

    web_honeypot.py --log web.jsonl --http-port 28080 --https-port 28443 \
                    --cert cert.pem --key key.pem [--bind ::]
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import http.server
import json
import socket
import ssl
import threading
import urllib.parse

FORM = b"""<!doctype html><html><head><title>Sign in</title></head><body>
<h2>Administration</h2><form method="post" action="/login">
<label>Username <input name="username"></label><br>
<label>Password <input name="password" type="password"></label><br>
<button type="submit">Sign in</button></form></body></html>"""
DENIED = b"<!doctype html><html><body><p>Invalid username or password.</p></body></html>"
MAX_BODY = 64 * 1024


class Server(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6
    daemon_threads = True

    def server_bind(self):
        # IPv6-only socket: the honeypot must never answer over IPv4 (paper, Sec. III)
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


def make_handler(log_path: str, scheme: str, lock: threading.Lock):
    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = "Apache/2.4.57 (Debian)"
        sys_version = ""

        def log_message(self, *_):  # silence default stderr logging
            pass

        def _log(self, method: str, user: str = "", pw: str = "", status: int = 200) -> None:
            local = self.connection.getsockname()
            rec = {
                "ts": dt.datetime.now(dt.timezone.utc).isoformat(),
                "scheme": scheme, "method": method, "path": self.path, "status": status,
                "src_ip": self.client_address[0], "src_port": self.client_address[1],
                "dst_ip": local[0], "dst_port": local[1],
                "user_agent": self.headers.get("User-Agent", ""),
                "headers": dict(self.headers.items()),
                "username": user, "password": pw,
            }
            with lock, open(log_path, "a") as f:
                f.write(json.dumps(rec) + "\n")

        def _send(self, body: bytes, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            self._send(FORM)
            self._log("GET")

        def do_HEAD(self):
            self._send(FORM)
            self._log("HEAD")

        def do_POST(self):
            n = min(int(self.headers.get("Content-Length") or 0), MAX_BODY)
            data = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
            user = html.escape(data.get("username", [""])[0])
            pw = html.escape(data.get("password", [""])[0])
            self._send(DENIED, 401)
            self._log("POST", user, pw, 401)

    return Handler


def serve(port: int, handler, bind: str, tls: ssl.SSLContext | None = None) -> Server:
    srv = Server((bind, port), handler)
    if tls:
        srv.socket = tls.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", required=True)
    ap.add_argument("--bind", default="::")
    ap.add_argument("--http-port", type=int, default=28080)
    ap.add_argument("--https-port", type=int, default=0, help="0 disables HTTPS")
    ap.add_argument("--cert")
    ap.add_argument("--key")
    a = ap.parse_args(argv)
    lock = threading.Lock()
    servers = [serve(a.http_port, make_handler(a.log, "http", lock), a.bind)]
    if a.https_port:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(a.cert, a.key)
        servers.append(serve(a.https_port, make_handler(a.log, "https", lock), a.bind, ctx))
    threading.Event().wait()


if __name__ == "__main__":
    main()
