"""One command that runs the whole data pipeline in order and stops at the first failure."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

STEPS = [
    ("Generate synthetic data", "generate_data.py"),
    ("Clean and validate", "clean_validate.py"),
    ("Detect anomalies", "detect_anomalies.py"),
    ("Evaluate detectors", "evaluate_detection.py"),
    ("Build dashboard tables", "build_dashboard_data.py"),
]

EXPECTED_OUTPUTS = [
    "data/clean/approval_requests.csv",
    "data/clean/approval_steps.csv",
    "data/flagged/flagged_requests.csv",
    "data/flagged/approver_performance.csv",
    "data/dashboard/requests.csv",
    "data/dashboard/steps.csv",
    "data/dashboard/approvers.csv",
]


def run_step(number, total, title, script):
    print(f"\n=== Step {number}/{total}: {title} ({script}) ===", flush=True)
    start = time.perf_counter()
    result = subprocess.run([sys.executable, str(SRC / script)], cwd=ROOT)
    seconds = time.perf_counter() - start
    if result.returncode != 0:
        print(f"\nFAILED at step {number} ({script}), exit code {result.returncode}. Stopping.")
        return None
    print(f"--- done in {seconds:.1f}s")
    return seconds


def main():
    total_start = time.perf_counter()
    timings = []
    for number, (title, script) in enumerate(STEPS, start=1):
        seconds = run_step(number, len(STEPS), title, script)
        if seconds is None:
            return 1
        timings.append((title, seconds))

    missing = [p for p in EXPECTED_OUTPUTS if not (ROOT / p).exists()]
    if missing:
        print("\nPipeline ran but these expected outputs are missing:", ", ".join(missing))
        return 1

    print("\nPipeline finished.")
    for title, seconds in timings:
        print(f"  {title:<28}{seconds:5.1f}s")
    print(f"  {'Total':<28}{time.perf_counter() - total_start:5.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())