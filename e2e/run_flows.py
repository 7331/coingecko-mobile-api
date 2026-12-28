from pathlib import Path
import tempfile

from coin_flow import run_coin_flow
from flow_report import FlowReport
from lookup_flow import run_lookup_flow
from markets_flow import run_markets_flow
from search_flow import run_search_flow


def main() -> None:
    report = FlowReport()
    run_lookup_flow(report)
    run_markets_flow(report)
    with tempfile.TemporaryDirectory(prefix="coingecko-e2e-") as work_directory:
        run_coin_flow(report, work_directory=Path(work_directory))
    run_search_flow(report)
    print(f"\n{report.passed_check_count} passed, {report.failed_check_count} failed", flush=True)
    raise SystemExit(1 if report.failed_check_count else 0)


if __name__ == "__main__":
    main()
