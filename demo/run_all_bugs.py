import glob
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCIDENTS = os.path.join(ROOT, "incidents", "incident-*.md")
TRIGGER = os.path.join(ROOT, "victim_app", "trigger_bug.py")
BUGS = ["divide", "user", "health"]
TIMEOUT = 240  # seconds to wait for each fix


def report_count():
    return len(glob.glob(INCIDENTS))


for bug in BUGS:
    before = report_count()
    print(f"\n=== Triggering bug: {bug} ===")
    subprocess.run([sys.executable, TRIGGER, bug])

    start = time.time()
    while report_count() == before:
        if time.time() - start > TIMEOUT:
            print(f"Timed out waiting for the '{bug}' fix. Is main.py running?")
            sys.exit(1)
        time.sleep(2)
    print(f"Report written for '{bug}'.")
    time.sleep(3)  # give the app a moment to restart

print("\n=== Final check: running all tests ===")
subprocess.run([sys.executable, "-m", "pytest", "-q"],
               cwd=os.path.join(ROOT, "victim_app"))