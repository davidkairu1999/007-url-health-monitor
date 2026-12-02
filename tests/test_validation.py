import math

import pytest

from url_monitor.validation import (
    MonitorError,
    validate_timeout,
    validate_url,
    validate_urls,
)


@pytest.mark.parametrize(
    "url",
    [
        "",
        None,
        "https://",
        "example.com",
        "ftp://example.com/a",
        "file:///tmp/a",
        "https://user:secret@example.com",
        "https://user@example.com",
        "https://example.com/#",
        "https://example.com/#section",
        "https://example.com/\nheader",
        "https://example.com/ white",
        "https://example.com/%0d%0aheader",
        "https://example.com/%7f",
        "https://example.com/\\path",
        "https://example.com/%x0",
        "https://example.com:65536/",
        "https://example.com:0/",
        "https://example.com:/",
        "https://-bad.example",
        "https://bad..example",
        "http://127.1/",
        "http://[::1",
        "http://[fe80::1%25en0]/",
        "https://example.com/" + "a" * 4096,
    ],
)
def test_invalid_urls(url):
    with pytest.raises(MonitorError):
        validate_url(url)


@pytest.mark.parametrize(
    "url,expected",
    [
        ("HTTPS://Example.COM", "https://example.com/"),
        ("http://127.0.0.1:8000/health", "http://127.0.0.1:8000/health"),
        ("http://[::1]:8000/health", "http://[::1]:8000/health"),
        ("https://example.com/a%23b", "https://example.com/a%23b"),
        ("https://bücher.example/naïve", "https://xn--bcher-kva.example/na%C3%AFve"),
    ],
)
def test_normalized_urls(url, expected):
    assert validate_url(url).request_url == expected
    assert validate_url(url).display_url == expected


def test_query_sent_but_redacted_from_reports_and_repr():
    endpoint = validate_url("https://example.com/path?api_key=synthetic-secret&q=a%20b")
    assert endpoint.request_url.endswith("api_key=synthetic-secret&q=a%20b")
    assert endpoint.display_url == "https://example.com/path?REDACTED"
    assert "synthetic-secret" not in repr(endpoint)
    assert "api_key" not in repr(endpoint)


@pytest.mark.parametrize("count", [0, 21])
def test_endpoint_count_bounds(count):
    with pytest.raises(MonitorError, match="1 and 20"):
        validate_urls(["https://example.com"] * count)


def test_twenty_explicit_endpoints_and_safe_indexed_error():
    assert len(validate_urls(["https://example.com"] * 20)) == 20
    with pytest.raises(MonitorError, match="URL 2") as raised:
        validate_urls(
            ["https://example.com", "ftp://example.com?token=synthetic-secret"]
        )
    assert "synthetic-secret" not in str(raised.value)


@pytest.mark.parametrize(
    "timeout", [0, 0.09, 61, math.inf, math.nan, True, None, "5", 10**1000]
)
def test_bad_timeout(timeout):
    with pytest.raises(MonitorError):
        validate_timeout(timeout)


def test_timeout_boundaries():
    assert validate_timeout(0.1) == 0.1
    assert validate_timeout(60) == 60.0
