"""Local mock of an ELN + assay REST API (for demos and tests). Serves data/api/*.json with paging."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DATA = Path(__file__).resolve().parent.parent / "data" / "api"


class Handler(BaseHTTPRequestHandler):
    fail_next = 0          # simulate transient errors to exercise retries

    def log_message(self, *a):
        pass

    def do_GET(self):
        if Handler.fail_next > 0:
            Handler.fail_next -= 1
            self.send_response(503)
            self.end_headers()
            return
        u = urlparse(self.path)
        if self.headers.get("Authorization") != "Bearer demo-token":
            self.send_response(401)
            self.end_headers()
            return
        name = u.path.strip("/").replace("/", "_")
        f = DATA / f"{name}.json"
        if not f.exists():
            self.send_response(404)
            self.end_headers()
            return
        items = json.loads(f.read_text())
        q = parse_qs(u.query)
        page, size = int(q.get("page", [1])[0]), int(q.get("page_size", [50])[0])
        if "since" in q:
            items = [i for i in items if i.get("modified", "") >= q["since"][0]]
        chunk = items[(page - 1) * size: page * size]
        body = {"items": chunk, "next_page": page + 1 if page * size < len(items) else None}
        out = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)


def serve(port: int = 0) -> tuple[ThreadingHTTPServer, str]:
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


if __name__ == "__main__":
    s, url = serve(8765)
    print(f"mock ELN/assay API on {url} (token: demo-token)")
    threading.Event().wait()
