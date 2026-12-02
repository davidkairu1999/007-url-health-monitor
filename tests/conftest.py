"""All real HTTP traffic in this suite stays on an owned loopback fixture."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


@pytest.fixture
def local_server():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            requests.append((self.command, self.path))
            status = {
                "/ok": 204,
                "/redirect": 302,
                "/missing": 404,
                "/failed": 503,
            }.get(self.path, 200)
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/must-not-follow?secret=synthetic")
            self.send_header("Content-Length", "100000000")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
