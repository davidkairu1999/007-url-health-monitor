import http.client
import socket
import ssl
from datetime import UTC, datetime
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from url_monitor.monitor import Monitor, NoRedirects
from url_monitor.validation import MonitorError

NOW = datetime(2026, 12, 1, 16, tzinfo=UTC)


class Response:
    def __init__(self, code):
        self.code = code
        self.closed = False

    def getcode(self):
        return self.code

    def read(self, *args):
        pytest.fail("Header checks must never read response bodies")

    def close(self):
        self.closed = True


class Transport:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append((request, timeout))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def monitor(transport, count=1):
    ticks = iter(n for _ in range(count) for n in (20.0, 20.125))
    return Monitor(opener=transport, monotonic=lambda: next(ticks), clock=lambda: NOW)


@pytest.mark.parametrize(
    "status,classification",
    [
        (200, "healthy"),
        (204, "healthy"),
        (299, "healthy"),
        (301, "redirect"),
        (302, "redirect"),
        (307, "redirect"),
        (399, "redirect"),
        (400, "unhealthy"),
        (404, "unhealthy"),
        (429, "unhealthy"),
        (500, "unhealthy"),
        (599, "unhealthy"),
        (101, "protocol_error"),
        (600, "protocol_error"),
        (None, "protocol_error"),
        (True, "protocol_error"),
    ],
)
def test_status_classification_header_only_and_closure(status, classification):
    response = Response(status)
    transport = Transport(response)
    result = monitor(transport).check_many(
        ["https://example.com?token=synthetic-secret"], 3
    )[0]
    assert result.classification == classification
    assert result.latency_ms == 125.0
    assert result.checked_at == "2026-12-01T16:00:00+00:00"
    assert result.url == "https://example.com/?REDACTED"
    assert response.closed
    assert len(transport.calls) == 1
    request, timeout = transport.calls[0]
    assert request.method == "HEAD"
    assert request.full_url.endswith("?token=synthetic-secret")
    assert timeout == 3.0


@pytest.mark.parametrize(
    "failure,classification",
    [
        (TimeoutError("synthetic-secret"), "timeout"),
        (URLError(TimeoutError("synthetic-secret")), "timeout"),
        (socket.gaierror(socket.EAI_NONAME, "synthetic-secret"), "dns_error"),
        (URLError(socket.gaierror(socket.EAI_AGAIN, "synthetic-secret")), "dns_error"),
        (ssl.SSLCertVerificationError("synthetic-secret"), "tls_error"),
        (URLError(ssl.SSLError("synthetic-secret")), "tls_error"),
        (ConnectionRefusedError("synthetic-secret"), "connection_error"),
        (URLError("synthetic-secret"), "connection_error"),
        (http.client.BadStatusLine("synthetic-secret"), "protocol_error"),
        (http.client.LineTooLong("synthetic-secret"), "protocol_error"),
    ],
)
def test_safe_network_failures_without_retries(failure, classification):
    transport = Transport(failure)
    result = monitor(transport).check_many(["https://example.com"])[0]
    assert result.classification == classification
    assert result.status_code is None
    assert "synthetic-secret" not in result.detail
    assert result.latency_ms == 125
    assert len(transport.calls) == 1


def test_http_error_is_status_not_connection_failure_and_is_closed():
    body = BytesIO(b"body must not be read")
    error = HTTPError(
        "https://example.com?token=synthetic-secret", 404, "private", Message(), body
    )
    result = monitor(Transport(error)).check_many(["https://example.com"])[0]
    assert result.status_code == 404
    assert result.classification == "unhealthy"
    assert body.closed
    assert "private" not in result.detail


def test_all_inputs_validated_before_network():
    transport = Transport()
    with pytest.raises(MonitorError):
        monitor(transport).check_many(["https://example.com", "ftp://invalid.example"])
    assert transport.calls == []
    with pytest.raises(MonitorError):
        monitor(transport).check_many(["https://example.com"], float("nan"))
    assert transport.calls == []


def test_order_duplicates_and_independent_failures():
    transport = Transport(Response(200), TimeoutError(), Response(503))
    results = monitor(transport, 3).check_many(
        ["https://example.com/a", "https://example.com/a", "https://example.com/b"]
    )
    assert [r.classification for r in results] == ["healthy", "timeout", "unhealthy"]
    assert [r.url for r in results] == [
        "https://example.com/a",
        "https://example.com/a",
        "https://example.com/b",
    ]
    assert len(transport.calls) == 3


def test_latency_measured_before_response_close():
    events = []
    ticks = iter([10, 10.25])

    class TrackedResponse(Response):
        def close(self):
            events.append("close")
            super().close()

    response = TrackedResponse(200)

    def opener(request, timeout):
        events.append("headers")
        return response

    def monotonic():
        events.append("monotonic")
        return next(ticks)

    def clock():
        events.append("utc")
        return NOW

    result = Monitor(opener, monotonic, clock).check_many(["https://example.com"])[0]
    assert result.latency_ms == 250
    assert events == ["utc", "monotonic", "headers", "monotonic", "close"]


def test_actual_local_server_refuses_redirect_and_never_gets_body(local_server):
    base, requests = local_server
    results = Monitor().check_many(
        [base + "/ok", base + "/redirect", base + "/failed"], timeout=2
    )
    assert [r.status_code for r in results] == [204, 302, 503]
    assert requests == [("HEAD", "/ok"), ("HEAD", "/redirect"), ("HEAD", "/failed")]
    assert all(r.latency_ms >= 0 for r in results)
    assert all(
        datetime.fromisoformat(r.checked_at).utcoffset().total_seconds() == 0
        for r in results
    )


def test_redirect_handler_explicitly_blocks_other_host():
    assert (
        NoRedirects().redirect_request(
            None, None, 302, "redirect", {}, "https://other.example"
        )
        is None
    )


def test_close_failure_is_safe_and_does_not_cancel_other_endpoints():
    class BrokenClose(Response):
        def close(self):
            raise OSError("synthetic-secret")

    transport = Transport(BrokenClose(200), Response(204))
    results = monitor(transport, 2).check_many(
        ["https://example.com/first", "https://example.com/second"]
    )
    assert results[0].classification == "connection_error"
    assert results[0].status_code == 200
    assert "synthetic-secret" not in results[0].detail
    assert results[1].classification == "healthy"
