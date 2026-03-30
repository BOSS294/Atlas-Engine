from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from .config import BRIDGE_HOST, BRIDGE_PORT


class AtlasBridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path not in ("/ingest", "/page-signal"):
            self._send(404, {"ok": False, "error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")

            if self.path == "/ingest":
                result = self.server.app_ref.ingest_external_lead(payload)
                self._send(200, {"ok": True, "result": result})
            else:
                result = self.server.app_ref.ingest_page_signal(payload)
                self._send(200, {"ok": True, "result": result})
        except Exception as e:
            self._send(400, {"ok": False, "error": str(e)})


class AtlasBridgeServer(threading.Thread):
    daemon = True

    def __init__(self, app_ref):
        super().__init__()
        self.app_ref = app_ref
        self.httpd = None

    def run(self):
        try:
            self.httpd = HTTPServer((BRIDGE_HOST, BRIDGE_PORT), AtlasBridgeHandler)
            self.httpd.app_ref = self.app_ref
            self.httpd.serve_forever()
        except OSError:
            pass

    def stop(self):
        try:
            if self.httpd:
                self.httpd.shutdown()
        except Exception:
            pass