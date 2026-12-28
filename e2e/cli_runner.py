from pathlib import Path
import subprocess

BACKEND_DIRECTORY = Path(__file__).resolve().parent.parent / "backend"
TIMEOUT_SECONDS = 120


def run_cg(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "--directory", str(BACKEND_DIRECTORY), "cg", *arguments],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
