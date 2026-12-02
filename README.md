# Project 007 — URL Health Monitor

A Python 3.12 command-line tool that checks **1–20 explicitly authorized HTTP or HTTPS endpoints** once, receives their response headers, and reports health, status, latency and a UTC timestamp. It uses the Python standard library at runtime.

This educational tool sends `HEAD` requests sequentially. It does not follow redirects, retry failures, download response bodies, discover endpoints or monitor in the background. Supply only endpoints you own or have permission to check.

## Install

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
url-monitor --help
python -m url_monitor --version
```

Development dependencies, including transitive dependencies and the build backend, are pinned. No global package changes are needed. To install a release wheel in a separate environment, use `python -m pip install path/to/project100_url_health_monitor-1.0.0-py3-none-any.whl`.

## Commands

```sh
url-monitor check https://example.com
url-monitor check https://example.com https://example.org --timeout 5
url-monitor check https://example.com --format json
python -m url_monitor check http://127.0.0.1:8000/health
```

Examples are syntax examples, not claims of observed external health. Automated verification and the recorded demonstration use synthetic local fixture servers only.

All URLs are validated before the first request. URL schemes must be HTTP or HTTPS. Embedded credentials, fragments, backslashes, raw whitespace, control characters (including percent-encoded controls), malformed hosts and invalid ports are rejected. URLs are limited to 4096 characters. Unicode hostnames are encoded with IDNA; Unicode paths and queries are percent-encoded. Explicit ports must be 1–65535. Timeout must be finite and between 0.1 and 60 seconds.

## Results and exit codes

| Classification | Meaning |
| --- | --- |
| `healthy` | HTTP 200–299 |
| `redirect` | HTTP 300–399; target not followed |
| `unhealthy` | HTTP 400–599 |
| `timeout` | A socket operation timed out |
| `dns_error` | Hostname resolution failed |
| `tls_error` | TLS negotiation or certificate verification failed |
| `connection_error` | Connection establishment or communication failed |
| `protocol_error` | Malformed HTTP or no usable final status |

Each result has `url`, nullable `status_code`, `classification`, `latency_ms`, `checked_at` and nullable `detail`. Results preserve input order, including duplicates; aggregate counts include every classification in a fixed order. Text and JSON use the same result records. JSON stdout contains only the report; input diagnostics go to stderr.

Exit **0** means every endpoint was healthy, **1** means at least one endpoint was not healthy (including redirects), and **2** means invalid input or command usage. `--help` and `--version` exit 0. HTTP statuses such as 404 are normal result records rather than crashes.

Latency uses a monotonic clock, from immediately before opening the request through receipt of the response headers, and excludes closing the response. For an unavailable endpoint it measures time through the failure. UTC timestamps record check start time. Measurements are observations, not performance benchmarks.

## Safety, privacy and limitations

* Supply authorized endpoints explicitly. There is no discovery, port scanning, authentication testing, scraping, background loop, notification system or upload.
* Complete URL queries are replaced with `?REDACTED` in text and JSON. The original query is still sent to the endpoint. Hostnames and paths remain visible; do not put secrets in URL paths or publish sensitive reports. Credentials in URL userinfo are refused.
* Exception messages and response headers are never included in diagnostics. This prevents server-provided headers or low-level errors from exposing query secrets. The tool does not print redirect destinations.
* HTTPS uses normal certificate verification. Environment proxy settings are disabled so checks address the supplied endpoint directly. No authentication is provided.
* `HEAD` measures endpoint response behavior, not page content or application correctness. Servers that reject `HEAD` report their actual error status; there is no automatic GET fallback. A redirect does not establish destination health.
* A socket timeout is **not a total wall-clock deadline**. DNS resolution, separate network operations and operating-system behavior can exceed that interval. Checks are sequential and have no per-invocation deadline.
* Closing without reading avoids intentional response-body downloads; operating systems may still buffer bytes sent by a nonconforming server. No data is cached.
* The tool is intended for occasional explicit checks, not high-volume probing or production availability monitoring.

## Architecture and learning

`validation.py` validates and normalizes URLs; `monitor.py` owns HTTP and clocks; `reporting.py` produces both output formats; `cli.py` handles arguments and exit codes. Transport, UTC clock and monotonic clock can be injected for deterministic tests.

See [architecture](docs/architecture.md), [learning guide](docs/learning-guide.md), [verification](docs/verification.md), [synthetic demonstration](docs/demo.txt) and [project report](docs/project-report.md).

The independent learner challenge, **`--max-latency-ms` with a separate slow classification**, is reserved and deliberately absent. Implementation does not establish personal learning completion.

## Verify

```sh
ruff check .
ruff format --check .
pytest --cov=url_monitor --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
pip-audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
python scripts/demo.py --output docs/demo.txt
```

The wheel verifier builds an isolated environment, checks wheel-only imports and both entry points with a local fixture server. GitHub Actions runs these checks without external endpoint requests. Dependency installation and auditing require access to package infrastructure.

MIT licensed. This project has no affiliation with endpoints used in examples.
