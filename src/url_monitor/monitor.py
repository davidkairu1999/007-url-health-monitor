"""Sequential header-only checks with injected transport and clocks."""

import http.client
import socket
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from url_monitor.validation import (
    DEFAULT_TIMEOUT,
    Endpoint,
    validate_timeout,
    validate_urls,
)

CLASSIFICATIONS = (
    "healthy",
    "redirect",
    "unhealthy",
    "timeout",
    "dns_error",
    "tls_error",
    "connection_error",
    "protocol_error",
)


@dataclass(frozen=True)
class Result:
    url: str
    status_code: int | None
    classification: str
    latency_ms: float
    checked_at: str
    detail: str | None = None


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def utc_now() -> datetime:
    return datetime.now(UTC)


def classify_status(status: object) -> tuple[str, str | None]:
    if type(status) is not int or not 100 <= status <= 599:
        return "protocol_error", "The endpoint returned an invalid HTTP status code."
    if 200 <= status < 300:
        return "healthy", None
    if 300 <= status < 400:
        return "redirect", "Redirect received; destination was not followed."
    if 400 <= status < 600:
        return "unhealthy", "The endpoint returned a client or server error status."
    return "protocol_error", "No final HTTP response status was received."


def classify_failure(error: Exception) -> tuple[str, str]:
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, TimeoutError):
        return "timeout", "A network operation exceeded the socket timeout."
    if isinstance(reason, ssl.SSLError):
        return "tls_error", "TLS negotiation or certificate verification failed."
    if isinstance(reason, socket.gaierror):
        return "dns_error", "The endpoint host could not be resolved."
    if isinstance(reason, http.client.HTTPException):
        return "protocol_error", "The endpoint returned an invalid HTTP response."
    return "connection_error", "Could not establish or maintain the connection."


class Monitor:
    def __init__(self, opener=None, monotonic=time.monotonic, clock=utc_now):
        # Disable implicit environment proxies: check only the explicit endpoint.
        self.opener = (
            opener
            if opener is not None
            else build_opener(ProxyHandler({}), NoRedirects()).open
        )
        self.monotonic = monotonic
        self.clock = clock

    def _check(self, endpoint: Endpoint, timeout: float) -> Result:
        checked_at = self.clock().astimezone(UTC).isoformat()
        request = Request(
            endpoint.request_url,
            method="HEAD",
            headers={"User-Agent": "project100-url-monitor/1.0", "Connection": "close"},
        )
        started = self.monotonic()
        status = None
        response = None
        try:
            try:
                response = self.opener(request, timeout=timeout)
            except HTTPError as error:
                response = error  # Error statuses still carry usable response headers.
            elapsed = self.monotonic() - started
            status = response.getcode()
            classification, detail = classify_status(status)
            if type(status) is not int or not 100 <= status <= 599:
                status = None
        except (URLError, OSError, http.client.HTTPException) as error:
            elapsed = self.monotonic() - started
            classification, detail = classify_failure(error)
        finally:
            if response is not None:
                try:
                    response.close()  # Never read(); latency ends before close().
                except OSError:
                    classification = "connection_error"
                    detail = "Headers received, but closing the connection failed."
        return Result(
            url=endpoint.display_url,
            status_code=status,
            classification=classification,
            latency_ms=round(max(0.0, elapsed) * 1000, 3),
            checked_at=checked_at,
            detail=detail,
        )

    def check_many(
        self, urls: list[str], timeout: float = DEFAULT_TIMEOUT
    ) -> list[Result]:
        endpoints = validate_urls(
            urls
        )  # Reject the entire input before sending requests.
        timeout = validate_timeout(timeout)
        return [self._check(endpoint, timeout) for endpoint in endpoints]
