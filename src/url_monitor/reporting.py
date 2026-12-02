"""Stable ordered text and JSON views of the same results."""

import json
from dataclasses import asdict

from url_monitor.monitor import CLASSIFICATIONS, Result


def report_dict(results: list[Result]) -> dict:
    counts = {name: 0 for name in CLASSIFICATIONS}
    for result in results:
        counts[result.classification] += 1
    return {
        "results": [asdict(result) for result in results],
        "summary": {"total": len(results), "counts": counts},
    }


def render(results: list[Result], output_format: str) -> str:
    report = report_dict(results)
    if output_format == "json":
        return json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
    lines = []
    for result in results:
        status = (
            str(result.status_code) if result.status_code is not None else "unavailable"
        )
        lines.extend(
            [
                f"{result.classification.upper()} {result.url}",
                f"  HTTP {status} | headers in {result.latency_ms:.3f} ms | "
                f"{result.checked_at}",
            ]
        )
        if result.detail:
            lines.append(f"  {result.detail}")
    counts = report["summary"]["counts"]
    lines.append(
        f"Summary: total={len(results)}; "
        + "; ".join(f"{k}={v}" for k, v in counts.items())
    )
    return "\n".join(lines)


def exit_code(results: list[Result]) -> int:
    return (
        0
        if results and all(result.classification == "healthy" for result in results)
        else 1
    )
