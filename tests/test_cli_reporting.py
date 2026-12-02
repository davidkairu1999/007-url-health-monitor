import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from url_monitor.cli import main
from url_monitor.monitor import CLASSIFICATIONS, Monitor, Result
from url_monitor.reporting import exit_code, render, report_dict


def test_deterministic_text_json_and_aggregate_counts():
    results = [
        Result(
            "https://example.com/a", 200, "healthy", 1.25, "2026-12-01T16:00:00+00:00"
        ),
        Result(
            "https://example.com/b?REDACTED",
            None,
            "timeout",
            2000,
            "2026-12-01T16:00:01+00:00",
            "Socket timeout.",
        ),
    ]
    report = report_dict(results)
    assert list(report["summary"]["counts"]) == list(CLASSIFICATIONS)
    assert report["summary"]["total"] == 2
    assert report["summary"]["counts"]["healthy"] == 1
    assert report["summary"]["counts"]["timeout"] == 1
    assert json.loads(render(results, "json")) == report
    text = render(results, "text")
    assert "HEALTHY https://example.com/a" in text
    assert "HTTP unavailable | headers in 2000.000 ms" in text
    assert "Socket timeout." in text
    assert render(results, "text") == text
    assert render(results, "json") == render(results, "json")
    assert exit_code(results) == 1
    assert exit_code(results[:1]) == 0
    assert exit_code([]) == 1


@pytest.mark.parametrize(
    "path,expected", [("/ok", 0), ("/redirect", 1), ("/missing", 1), ("/failed", 1)]
)
def test_cli_json_status_exit_codes(local_server, capsys, path, expected):
    base, _ = local_server
    assert main(["check", base + path, "--format", "json"]) == expected
    out, error = capsys.readouterr()
    assert error == ""
    assert json.loads(out)["summary"]["total"] == 1


def test_cli_invalid_url_keeps_stdout_empty_and_diagnostics_safe(capsys):
    assert (
        main(["check", "ftp://example.com?token=synthetic-secret", "--format", "json"])
        == 2
    )
    out, error = capsys.readouterr()
    assert out == ""
    assert "URL 1" in error
    assert "synthetic-secret" not in error


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["check"],
        ["check", "https://example.com", "--timeout", "not-a-number"],
        [
            "check",
            "https://example.com",
            "--format",
            "https://example.com?token=synthetic-secret",
        ],
        ["check", "https://example.com", "--max-latency-ms", "100"],
    ],
)
def test_bad_usage_and_reserved_flag(arguments, capsys):
    with pytest.raises(SystemExit) as raised:
        main(arguments)
    assert raised.value.code == 2
    out, error = capsys.readouterr()
    assert out == ""
    assert "synthetic-secret" not in error
    assert "Invalid command usage" in error


def test_module_and_console_entry_points(local_server):
    base, _ = local_server
    executable = Path(sys.executable).parent / "url-monitor"
    for command in [[str(executable)], [sys.executable, "-I", "-m", "url_monitor"]]:
        result = subprocess.run(
            [*command, "check", base + "/ok", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0
        assert result.stderr == ""
        assert json.loads(result.stdout)["results"][0]["status_code"] == 204
        version = subprocess.run(
            [*command, "--version"], capture_output=True, text=True, timeout=10
        )
        assert version.returncode == 0
        assert version.stdout == "url-monitor 1.0.0\n"


def test_cli_injected_monitor_safe_failure(capsys):
    def fail(request, timeout):
        raise TimeoutError("synthetic-secret")

    ticks = iter([0, 5])
    monitor = Monitor(
        fail, lambda: next(ticks), lambda: datetime(2026, 12, 1, tzinfo=UTC)
    )
    assert (
        main(["check", "https://example.com?token=synthetic-secret"], monitor=monitor)
        == 1
    )
    out, error = capsys.readouterr()
    assert error == ""
    assert "TIMEOUT" in out
    assert "?REDACTED" in out
    assert "synthetic-secret" not in out
