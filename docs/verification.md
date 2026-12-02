# Verification — Project 007

Verified on 2026-12-01 using Python 3.12.2 in a project-local virtual environment. These are observed local results; GitHub publication and the matching CI run are recorded separately by the release coordinator.

| Check | Observed result |
| --- | --- |
| Ruff lint | PASS — `ruff check .` |
| Ruff formatting | PASS — `ruff format --check .` |
| Automated tests | PASS — 90 tests |
| Statement coverage | 211 / 213 statements, **99.06%** |
| Branch coverage | 60 / 60 branches, **100.00%** |
| Combined coverage | 271 / 273 statement/branch opportunities, **99.27%** |
| Dependency consistency | PASS — no broken requirements |
| Vulnerability audit | PASS — 0 known vulnerabilities across 39 pinned development dependencies |
| Source distribution | PASS — `project100_url_health_monitor-1.0.0.tar.gz` |
| Wheel | PASS — `project100_url_health_monitor-1.0.0-py3-none-any.whl` |
| Clean installed wheel | PASS — no runtime dependencies; import from clean environment; both entry points and local fixture reports |
| Synthetic end-to-end demonstration | PASS — actual console and module output captured in `docs/demo.txt` |
| External live endpoint checks | Not performed; all endpoint verification was synthetic/local |

Coverage percentages come from `coverage.json`. The two statements not measured in the in-process coverage run are the `__main__.py` launcher. Module execution is separately verified through subprocesses and clean-wheel checks, and is not falsely counted in the coverage denominator.

## Reproduction

From the repository root, create and activate `.venv`, install `requirements-dev.txt`, then install the project with `python -m pip install --no-build-isolation -e .`.

```sh
ruff check .
ruff format --check .
pytest -q --cov=url_monitor --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
pip-audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
```

The requirements file pins the complete development dependency set. `pip-audit --no-deps` audits those explicitly pinned packages; it does not infer or resolve an unlisted transitive graph. The tool reports known advisories at audit time, not an assurance of future vulnerability absence. The build uses the pinned local backend with `--no-isolation`.

## What was tested

* URL normalization, IDNA, IPv4/IPv6, query redaction, invalid schemes/credentials/fragments/controls/ports, input-count and timeout bounds.
* Whole-batch validation before network access, ordered multiple endpoints and duplicate inputs.
* HTTP 2xx, 3xx, 4xx, 5xx, unexpected statuses and safe timeout/DNS/TLS/connection/protocol failures.
* Exactly one request per endpoint, HEAD method, explicit timeout and refusal of cross-host and same-host redirects.
* Monotonic timing ending before response closure, no body reads and closure of successful and HTTPError response objects.
* A close failure becoming a safe result while later endpoints continue.
* Stable text and JSON, aggregate counts, diagnostics on stderr, appropriate exit codes and query-safe parser errors.
* The absent reserved `--max-latency-ms` option.
* Actual console/module execution against an owned loopback server.

Unit tests inject synthetic transports and clocks. The local server uses an ephemeral loopback port and suppresses request logging. No automated test contacts an external website.

## Clean installation boundary

`scripts/verify_wheel.py` creates `.qa/wheel-env`, installs only the wheel with `--no-deps` and verifies the imported module is inside that environment. Python calls use `-I` and `PYTHONPATH` is removed from subprocess environments. The working directory is outside the checkout: the Project100 parent directory locally and `RUNNER_TEMP` in CI. All generated local files remain under this project's `.qa` directory.

The verifier executes both installed entry points with actual local HTTP fixtures, checking healthy/redirect/unhealthy results, JSON parsing, exit statuses and absence of redirect follow-up requests. `docs/demo.txt` is copied from that actual installed-wheel transcript, with no invented output.

## Evidence and limits

The ignored `.qa/evidence.json` records local metrics for batch integration; `.qa/audit.json` stores the actual audit output. CI uploads coverage reports, built distributions and the installed-wheel transcript. This project does not claim external service health, uptime, total wall-clock deadline enforcement, content validation or personal learning completion.
