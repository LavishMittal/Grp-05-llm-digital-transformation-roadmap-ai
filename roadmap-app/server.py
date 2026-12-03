"""Local dashboard and JSON API."""
import argparse
import json
import logging
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from pipeline import MODE, generate

WEB = Path(__file__).with_name("web")
MAX_BODY = 128_000
MAX_CASE = 20_000
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, content_type="application/json; charset=utf-8"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            self.reply(200, {"status": "ok", "mode": MODE})
        elif path in ASSETS:
            name, content_type = ASSETS[path]
            self.reply(200, (WEB / name).read_bytes(), content_type)
        else:
            self.reply(404, {"error": "Page or endpoint not found."})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/roadmaps":
            self.reply(404, {"error": "Endpoint not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {"error": "Send the case as application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                raise ValueError
            if length > MAX_BODY:
                self.reply(413, {"error": "Request is too large."})
                return
            payload = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeError):
            self.reply(400, {"error": "Send a valid JSON object."})
            return
        case = payload.get("business_case") if isinstance(payload, dict) else None
        if not isinstance(case, str) or not 1 <= len(case.strip()) <= MAX_CASE:
            self.reply(400, {"error": f"Enter a business case of 1 to {MAX_CASE:,} characters."})
            return
        try:
            result = generate(case.strip())
        except Exception:
            logging.error("Roadmap pipeline failed")
            self.reply(502, {"error": "The roadmap pipeline could not complete this request."})
            return
        self.reply(200, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument('--open-browser', action='store_true')
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        address = f"http://127.0.0.1:{server.server_port}"
        print(f"Open {address}", flush=True)
        if args.open_browser:
            webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
