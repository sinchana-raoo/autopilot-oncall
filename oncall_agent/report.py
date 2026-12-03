import os
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCIDENT_DIR = os.path.join(ROOT, "incidents")


def write_report(incident, diagnosis, fix_summary, verification, branch=None):
    os.makedirs(INCIDENT_DIR, exist_ok=True)
    now = datetime.now()
    path = os.path.join(INCIDENT_DIR, now.strftime("incident-%Y%m%d-%H%M%S.md"))
    status = "RESOLVED" if verification["resolved"] else "NOT RESOLVED"

    text = f"""# Incident Report: {incident['error']}

**Time:** {now.strftime('%Y-%m-%d %H:%M:%S')}
**Status:** {status}
**Location:** {incident['source_file']} (line {incident['line']}, function `{incident['function']}`)
**Fix branch:** {branch or 'n/a'}

## What happened
~~~
{incident['stack_trace']}
~~~

## Root cause (AI diagnosis)
{diagnosis}

## Fix applied
{fix_summary}

## Verification
- Tests passed: {verification['tests']['passed']}
- Tests fixed by this change: {verification.get('fixed_tests', 'n/a')}
- Tests still failing (other known bugs): {verification.get('still_failing', 'n/a')}
- Live health check: {verification['health']}

~~~
{verification['tests']['output']}
~~~
"""
    with open(path, "w") as f:
        f.write(text)
    return path


if __name__ == "__main__":
    fake_incident = {
        "error": "ZeroDivisionError: float division by zero",
        "stack_trace": "Traceback ... (fake example)",
        "source_file": "victim_app/app.py", "line": "35", "function": "divide",
    }
    fake_verify = {"resolved": True,
                   "tests": {"passed": True, "output": "5 passed"},
                   "health": {"ok": True, "status": 200}}
    print("Wrote:", write_report(fake_incident, "Missing check for b == 0.",
                                 "Return a 400 error when b is 0.",
                                 fake_verify, "fix/divide-by-zero"))
    