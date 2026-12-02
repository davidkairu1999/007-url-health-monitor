"""Validate explicit endpoints before any network request is attempted."""

import ipaddress
import math
import re
from dataclasses import dataclass, field
from urllib.parse import quote, unquote, urlsplit, urlunsplit

MAX_URLS = 20
MAX_URL_LENGTH = 4096
DEFAULT_TIMEOUT = 10.0


class MonitorError(ValueError):
    """Safe input error whose message never contains the supplied URL."""


@dataclass(frozen=True)
class Endpoint:
    request_url: str = field(repr=False)
    display_url: str


def validate_timeout(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not 0.1 <= value <= 60
        or not math.isfinite(value)
    ):
        raise MonitorError("Timeout must be a finite number from 0.1 to 60 seconds.")
    return float(value)


def _hostname(host: str) -> str:
    if ":" in host:
        try:
            if "%" in host:
                raise ValueError("Scoped IPv6 addresses are unsupported.")
            return f"[{ipaddress.IPv6Address(host).compressed}]"
        except ValueError:
            raise MonitorError("Invalid IPv6 host.") from None
    try:
        encoded = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise MonitorError("Invalid host name.") from None
    if re.fullmatch(r"[0-9.]+", encoded):
        try:
            return str(ipaddress.IPv4Address(encoded))
        except ValueError:
            raise MonitorError("IPv4 addresses must use four decimal octets.") from None
    labels = encoded.removesuffix(".").split(".")
    if len(encoded) > 253 or any(
        not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in labels
    ):
        raise MonitorError("Invalid host name.")
    return encoded


def validate_url(value: object) -> Endpoint:
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_URL_LENGTH:
        raise MonitorError("Each URL must contain 1–4096 characters.")
    if any(not char.isprintable() or char.isspace() for char in value):
        raise MonitorError(
            "URLs must not contain control characters or raw whitespace."
        )
    if "\\" in value or "#" in value:
        raise MonitorError("URL fragments and backslashes are not allowed.")
    if re.search(r"%(?![0-9A-Fa-f]{2})", value):
        raise MonitorError("URL contains invalid percent encoding.")
    if any(not char.isprintable() for char in unquote(value)):
        raise MonitorError("URL contains encoded control characters.")
    try:
        parsed = urlsplit(value)
        host, port = parsed.hostname, parsed.port
        credentials = parsed.username is not None or parsed.password is not None
    except ValueError:
        raise MonitorError("Malformed URL host or port.") from None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not host:
        raise MonitorError(
            "An explicit http:// or https:// URL with a host is required."
        )
    if credentials or "@" in parsed.netloc:
        raise MonitorError("Credentials embedded in URLs are not allowed.")
    if parsed.netloc.endswith(":") or port == 0:
        raise MonitorError("Explicit ports must be integers from 1 to 65535.")
    authority = _hostname(host)
    if port is not None:
        authority += f":{port}"
    # Preserve legal URL delimiters and existing escapes; encode Unicode paths/query.
    path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = quote(parsed.query, safe="%/?@!$&'()*+,;=:-._~")
    request_url = urlunsplit((parsed.scheme, authority, path, query, ""))
    display_url = urlunsplit(
        (parsed.scheme, authority, path, "REDACTED" if parsed.query else "", "")
    )
    return Endpoint(request_url, display_url)


def validate_urls(values: list[str]) -> list[Endpoint]:
    if not 1 <= len(values) <= MAX_URLS:
        raise MonitorError("Supply between 1 and 20 explicitly authorized URLs.")
    endpoints = []
    for index, value in enumerate(values, 1):
        try:
            endpoints.append(validate_url(value))
        except MonitorError as error:
            raise MonitorError(f"URL {index}: {error}") from None
    return endpoints
