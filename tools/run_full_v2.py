"""Resume v2 training if needed, then freeze validation and evaluate unseen sigma 75."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "runs/campaign-256-v2"


def completed() -> bool:
    status = CAMPAIGN / "status.json"
    if not status.exists():
        return False
    value = json.loads(status.read_text(encoding="utf-8"))
    return value == {"stage": 200, "complete": True, "testEvaluated": False}


def wait_for_existing():
    pid_file = CAMPAIGN / "process-id.txt"
    original_pid = int(pid_file.read_text(encoding="utf-8"))
    while not completed():
        if int(pid_file.read_text(encoding="utf-8")) != original_pid:
            raise RuntimeError("Watcher superseded by a new campaign launch")
        logs = list(CAMPAIGN.glob("training*.log"))
        checkpoints = list(CAMPAIGN.glob("seed*/**/last.pt"))
        recent = max((path.stat().st_mtime for path in (*logs, *checkpoints)), default=time.time())
        if time.time() - recent > 6 * 3600:
            raise RuntimeError("Campaign has made no progress for six hours; inspect logs and resume it")
        time.sleep(60)
    pid_file.write_text(str(os.getpid()) + "\n", encoding="utf-8")
    print("TRAINING COMPLETE: proceeding to validation freeze", flush=True)


def run_step(*args):
    command = [sys.executable, "-u", "-m", *args]
    print("RUN " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-for-existing", action="store_true")
    args = parser.parse_args()
    if args.wait_for_existing:
        wait_for_existing()
    else:
        run_step("ai.training.campaign_v2", "--batch-size", "24")
    run_step("tools.freeze_v2")
    run_step("tools.evaluate_test_v2", "--batch-size", "24")
    print("V2 FULL PROTOCOL COMPLETE", flush=True)


if __name__ == "__main__":
    main()
