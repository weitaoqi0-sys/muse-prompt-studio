#!/usr/bin/env python3
"""Muse 提示词装配台 · 本地 CORS 代理（只依赖 Python 标准库）。

用法：
    python proxy.py
然后保持这个窗口开着，浏览器里「接口设置」的接口地址填 http://127.0.0.1:8787
（默认已填好），Key 会由浏览器随请求带过来，代理只负责转发和补 CORS 头，
不在本机存任何东西。

想换上游（默认 https://api.deepseek.com）：
    set MUSE_UPSTREAM=https://api.deepseek.com
换端口：
    set MUSE_PROXY_PORT=8788
"""

import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("MUSE_UPSTREAM", "https://api.deepseek.com").rstrip("/")
PORT = int(os.environ.get("MUSE_PROXY_PORT", "8787"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Upstream")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Max-Age", "600")

    def _small(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self._cors()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path in ("/", "/health"):
            self._small(200, json.dumps({"ok": True, "upstream": UPSTREAM}).encode("utf-8"))
            return
        self._forward("GET")

    def do_POST(self):
        self._forward("POST")

    def _forward(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else None
        upstream = (self.headers.get("X-Upstream") or "").strip().rstrip("/") or UPSTREAM
        if not upstream.startswith("http://") and not upstream.startswith("https://"):
            self._small(400, json.dumps({"error": {"message": "bad X-Upstream"}}).encode("utf-8"))
            return
        req = urllib.request.Request(upstream + self.path, data=data, method=method)
        for h in ("Content-Type", "Authorization", "Accept"):
            v = self.headers.get(h)
            if v:
                req.add_header(h, v)
        try:
            resp = urllib.request.urlopen(req, timeout=600)
        except urllib.error.HTTPError as e:
            body = e.read()
            ctype = e.headers.get("Content-Type", "application/json")
            self._small(e.code, body, ctype)
            return
        except Exception as e:  # noqa: BLE001
            body = json.dumps({"error": {"message": str(e)}}).encode("utf-8")
            self._small(502, body)
            return

        ctype = resp.headers.get("Content-Type", "application/json")
        self.send_response(resp.status)
        self.send_header("Content-Type", ctype)
        self._cors()
        self.send_header("Cache-Control", "no-cache")
        if "text/event-stream" in ctype:
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                while True:
                    chunk = resp.read(2048)
                    if not chunk:
                        break
                    self.wfile.write(("%x\r\n" % len(chunk)).encode("ascii") + chunk + b"\r\n")
                    self.wfile.flush()
            except Exception:  # noqa: BLE001
                pass
            finally:
                try:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except Exception:  # noqa: BLE001
                    pass
        else:
            body = resp.read()
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[proxy] " + (fmt % args) + "\n")


if __name__ == "__main__":
    print("Muse prompt proxy ready: http://127.0.0.1:%d  ->  %s" % (PORT, UPSTREAM))
    print("Keep this window open while generating. Ctrl+C to stop.")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
