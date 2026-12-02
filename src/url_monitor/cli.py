"""Small CLI; operational failures are results, invalid input exits with code 2."""

import argparse
import sys

from url_monitor import __version__
from url_monitor.monitor import Monitor
from url_monitor.reporting import exit_code, render
from url_monitor.validation import DEFAULT_TIMEOUT, MonitorError


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse may interpolate a supplied URL into its error message.
        self.print_usage(sys.stderr)
        self.exit(2, "url-monitor: Invalid command usage; use --help for syntax.\n")


def parser() -> argparse.ArgumentParser:
    command = SafeParser(
        prog="url-monitor",
        description="Check 1–20 explicitly authorized HTTP(S) endpoints using HEAD.",
    )
    command.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subcommands = command.add_subparsers(dest="command", required=True)
    check = subcommands.add_parser(
        "check", help="Check endpoints once without following redirects"
    )
    check.add_argument("urls", nargs="+", metavar="URL")
    check.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="Socket timeout, 0.1–60 seconds (default: 10)",
    )
    check.add_argument("--format", choices=("text", "json"), default="text")
    return command


def main(argv=None, *, monitor=None) -> int:
    arguments = parser().parse_args(argv)
    monitor = monitor if monitor is not None else Monitor()
    try:
        results = monitor.check_many(arguments.urls, arguments.timeout)
    except MonitorError as error:
        print(f"url-monitor: {error}", file=sys.stderr)
        return 2
    print(render(results, arguments.format))
    return exit_code(results)
