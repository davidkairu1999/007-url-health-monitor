"""Capture actual installed CLI output against an owned synthetic HTTP server."""

import argparse
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class FixtureHandler(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def do_HEAD(self):
        type(self).seen.append(self.path)
        status = {"/healthy": 200, "/redirect": 302, "/unavailable": 503}.get(
            self.path, 404
        )
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/must-not-be-followed")
        self.send_header("Content-Length", "1000000")
        self.end_headers()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    executable = Path(sys.executable).parent / (
        "url-monitor.exe" if os.name == "nt" else "url-monitor"
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_port
    base = f"http://127.0.0.1:{port}"
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    transcript = [
        "PROJECT 007 — ACTUAL SYNTHETIC TERMINAL DEMONSTRATION",
        "Owned loopback HTTP fixture; no external endpoints contacted.",
        "Latencies and timestamps below are actual observations of this fixture.",
        "",
    ]
    try:
        examples = [
            (
                [
                    str(executable),
                    "check",
                    base + "/healthy",
                    base + "/redirect",
                    base + "/unavailable",
                ],
                1,
            ),
            (
                [
                    str(sys.executable),
                    "-I",
                    "-m",
                    "url_monitor",
                    "check",
                    base + "/healthy",
                    "--format",
                    "json",
                ],
                0,
            ),
            ([str(sys.executable), "-I", "-m", "url_monitor", "--version"], 0),
        ]
        for command, expected in examples:
            display = (
                "url-monitor"
                if command[0] == str(executable)
                else "python -I -m url_monitor"
            )
            tail = command[1:] if command[0] == str(executable) else command[4:]
            transcript.append("$ " + " ".join([display, *tail]))
            result = subprocess.run(
                command, capture_output=True, text=True, env=environment, timeout=15
            )
            assert result.returncode == expected, result.stderr
            assert result.stderr == "", result.stderr
            if "json" in command:
                data = json.loads(result.stdout)
                assert data["summary"]["counts"]["healthy"] == 1
                assert data["results"][0]["status_code"] == 200
            transcript.extend(
                [result.stdout.rstrip(), f"Exit: {result.returncode}", ""]
            )
        assert FixtureHandler.seen == [
            "/healthy",
            "/redirect",
            "/unavailable",
            "/healthy",
        ]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    arguments.output.write_text("\n".join(transcript), encoding="utf-8")
    print(
        "PASS: actual console/module commands, ordered mixed statuses, "
        "JSON and no redirect follow"
    )


if __name__ == "__main__":
    main()
