"""AI On-Call Engineer: watch -> diagnose -> fix -> verify -> report."""
import argparse
import os
import re
import subprocess
import sys
import time

import requests

import verify
import watcher
from diagnose import diagnose
from fixer import apply_fix
from report import write_report

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "victim_app")
APP_URL = verify.APP_URL


class VictimApp:
    """Starts, stops and restarts the buggy app, so we never run it by hand."""

    def __init__(self):
        self.proc = None

    def start(self):
        self.proc = subprocess.Popen(
            [sys.executable, "app.py"], cwd=APP_DIR,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(20):               # wait up to 10 seconds
            try:
                requests.get(APP_URL + "/", timeout=1)
                return True
            except requests.RequestException:
                time.sleep(0.5)
        return False

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None

    def restart(self):
        self.stop()
        return self.start()


def failing_tests():
    """Names of the tests that currently fail."""
    out = verify.run_tests()["output"]
    return set(re.findall(r"^(?:FAILED|ERROR)\s+(\S+)", out, re.MULTILINE))


def verify_improved(before):
    """The fix counts as successful if it fixes at least one failing test
    and breaks nothing that used to pass."""
    tests = verify.run_tests()
    after = set(re.findall(r"^(?:FAILED|ERROR)\s+(\S+)", tests["output"],
                           re.MULTILINE))
    fixed = before - after
    broken = after - before
    resolved = (not broken) and (bool(fixed) or not before)
    return {
        "resolved": resolved,
        "tests": tests,
        "health": {"ok": None, "status": "checked after restart"},
        "fixed_tests": sorted(fixed),
        "still_failing": sorted(after),
    }


def health_path(incident):
    return "/health" if "on /health" in incident["recent_logs"] else "/"


def handle_incident(incident, app, auto, push):
    print("\n" + "=" * 60)
    print("INCIDENT:", incident["error"])
    print("Where:", incident["source_file"], "line", incident["line"],
          "in", incident["function"])
    print("=" * 60)

    print("[1/4] Asking the AI for the root cause...")
    before = failing_tests()
    diagnosis = diagnose(incident)
    print("Root cause:", diagnosis["root_cause"])

    print("[2/4] Applying the fix on a new branch and verifying...")
    result = apply_fix(diagnosis, lambda: verify_improved(before),
                       require_approval=not auto, push=push)

    verification = result.get("verification") or {
        "resolved": False,
        "tests": {"passed": False, "output": result["reason"]},
        "health": {"ok": None, "status": "not checked"},
        "fixed_tests": [],
        "still_failing": sorted(before),
    }

    if result["applied"]:
        print("[3/4] Restarting the app and checking it is alive...")
        app.restart()
        verification["health"] = verify.check_health(health_path(incident))

    print("[4/4] Writing the incident report...")
    summary = diagnosis["fix_summary"] + "\n\nOutcome: " + result["reason"]
    path = write_report(incident, diagnosis["root_cause"], summary,
                        verification, branch=result.get("branch"))

    status = "RESOLVED" if result["applied"] else "NOT RESOLVED"
    print(f"\n>>> {status}: {result['reason']}")
    print(">>> Report:", os.path.relpath(path, ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--auto", action="store_true",
                        help="apply fixes without asking a human")
    parser.add_argument("--push", action="store_true",
                        help="push fix branches to GitHub")
    args = parser.parse_args()

    app = VictimApp()
    if not app.start():
        print("Could not start the victim app. Is another copy already "
              "running on port 5001? Close it and try again.")
        app.stop()
        return
    print(f"[main] Victim app running at {APP_URL}")

    seen = len(watcher.read_lines())      # ignore old errors
    print("[main] On-call engineer is watching. Press Ctrl+C to stop.")
    try:
        while True:
            incident, seen = watcher.check_for_incident(seen)
            if incident:
                try:
                    handle_incident(incident, app, args.auto, args.push)
                except Exception as e:
                    print("[main] Error while handling the incident:", e)
                # Our own test runs write into the same log file,
                # so skip whatever was added while we were busy.
                seen = len(watcher.read_lines())
                print("\n[main] Back to watching...")
            time.sleep(2)
    except KeyboardInterrupt:
        print("\n[main] Stopping...")
    finally:
        app.stop()


if __name__ == "__main__":
    main()