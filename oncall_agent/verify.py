import os
import subprocess
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "victim_app")
APP_URL = "http://localhost:5000"   # change to 5001 if Person A changed the port


def run_tests():
    """Run pytest inside victim_app and report pass/fail."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=APP_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return {"passed": result.returncode == 0,
            "output": result.stdout + result.stderr}


def check_health(path="/health"):
    """Ask the running app if it is healthy."""
    try:
        r = requests.get(APP_URL + path, timeout=5)
        return {"ok": r.status_code == 200, "status": r.status_code}
    except requests.RequestException as e:
        return {"ok": False, "status": "unreachable: " + e.__class__.__name__}


def verify():
    tests = run_tests()
    health = check_health()
    # Tests are the main proof. The live app may need a restart to pick up the fix.
    return {"tests": tests, "health": health, "resolved": tests["passed"]}


if __name__ == "__main__":
    result = verify()
    print("RESOLVED" if result["resolved"] else "NOT RESOLVED")
    print(result["tests"]["output"])
    print("Health:", result["health"])