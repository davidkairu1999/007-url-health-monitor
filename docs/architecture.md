# Architecture — URL Health Monitor

The application checks explicit endpoints once. Its runtime is the Python 3.12 standard library. It deliberately keeps the workflow sequential so endpoint ordering, failure handling and timing are easy to inspect.

## Request flow

1. `cli.py` parses a `check` command, its URLs, timeout and output format.
2. `validation.py` validates **every** URL and the timeout before any network access. It returns an `Endpoint` with a private request URL and a query-redacted display URL.
3. `Monitor.check_many` checks endpoints in input order. Each `_check` starts a UTC wall-clock timestamp and a monotonic timer, then sends exactly one `HEAD` request.
4. `urllib` parses the response headers. Successful responses and `HTTPError` responses enter the same status-classification path. The timer stops before response closure.
5. The response is closed without calling `read`. Network failures become result records, so another endpoint can still be checked.
6. `reporting.py` turns those records into text or JSON and calculates aggregate counts. The CLI returns 0, 1 or 2 according to the documented outcome.

## Modules and boundaries

| Module | Responsibility | What it does not own |
| --- | --- | --- |
| `validation.py` | Bounded URL syntax, host normalization, query redaction, timeout limits | Network access |
| `monitor.py` | HEAD transport, TLS, clocks, closure, status/failure classification | Terminal formatting |
| `reporting.py` | Ordered text/JSON and aggregate counts | Requests or input validation |
| `cli.py` | Argument parsing, diagnostics, process exit codes | HTTP policy |

`Result` is an immutable data record. `Endpoint.request_url` is omitted from its representation, and it is never put into a result. Only the redacted display URL reaches reporting. This is not a secret-storage mechanism: original URLs still exist in process arguments, shell history and memory. Do not supply credential-bearing URLs.

## HTTP behavior

`HEAD` asks for the response headers that a GET would have returned, without transferring its representation body. The client intentionally has no GET fallback; a server that returns 405 for HEAD is reported as unhealthy for this check. Content validation would be a different feature.

A successful `urlopen` call means headers arrived, not necessarily that the status is healthy. `urllib` raises `HTTPError` for many statuses; that exception also exposes the status and response stream. We inspect its status and close it, allowing 302 and 404 to be reported accurately.

The custom redirect handler refuses every redirect. The monitor reports 3xx without inspecting or following `Location`. No retry loop exists. A check can therefore generate at most one direct endpoint request. Standard environment proxies are disabled for an explicit direct connection; there are no authentication handlers or custom TLS bypasses.

Normal HTTPS certificate verification remains enabled. Timeout, DNS, TLS, connection and protocol failures use distinct classifications with fixed diagnostic strings. Underlying exception messages and response headers are not printed because either could contain private URLs or server-provided content.

## Timing and timeouts

A monotonic clock measures elapsed time even if the system clock is corrected during a request. UTC wall-clock time describes when the check started; it is not subtracted to calculate latency. The latency endpoint is receipt of headers or the occurrence of a failure. Closing the response is outside the measured interval.

The socket timeout defaults to 10 seconds and is configurable from 0.1 to 60 seconds. It is not a total request or batch deadline. DNS and separate network operations may extend elapsed duration, and checks are sequential. The program makes no uptime or performance guarantee from a single sample.

## Validation and privacy

The accepted input is 1–20 explicit URLs, each at most 4096 characters. Schemes are HTTP or HTTPS; credentials, fragments, control characters, backslashes, invalid percent escapes, malformed hostnames and invalid ports are rejected. Hostnames are normalized using IDNA; IPv4 addresses must use conventional four-octet notation, and IPv6 literals must be bracketed. Scoped IPv6 addresses are outside this MVP.

The complete query is hidden, rather than trying to maintain a fragile list of sensitive query-key names. Hostnames and paths remain visible. Generic parser errors avoid argparse echoing a malformed argument that contains a query token. Validation errors identify the input index but do not echo its contents.

All result fields have stable names and output order. Input ordering and duplicate entries are preserved. Counts include every defined classification, including zero counts. Deterministic reporting means identical input records produce identical text/JSON; real measurements and timestamps naturally differ between runs.

## Dependency injection and verification

`Monitor` accepts an opener, monotonic clock and UTC clock. Tests substitute a transport that raises on any body read, fixed timestamps and predictable timing ticks. This isolates policy from network variability without building a complex HTTP abstraction.

A local fixture server separately exercises the real urllib behavior, including HEAD, 302 refusal, 404/503 handling and both installed entry points. CI does not depend on external endpoint availability. Dependency auditing contacts the package advisory service; that is distinct from endpoint checks.

## Limits and decisions

This is a command-line tool operated by a person with permission for the supplied endpoints. It is not suitable for exposing as an unrestricted web service. It does not establish authorization, test authentication, discover hosts, scan ports, scrape, retry, schedule checks, send notifications, cache results or upload data.

The reserved `--max-latency-ms` challenge is not implemented. A slow classification requires the learner to define how a successful status interacts with an optional latency policy while preserving existing failure reporting.
