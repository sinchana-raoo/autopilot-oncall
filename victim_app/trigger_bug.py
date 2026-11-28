import sys

import requests

BASE = "http://localhost:5001"

BUGS = {
    "divide": "/divide?a=1&b=0",   # BUG 1: divide by zero
    "user": "/user/2",             # BUG 2: user with no email
    "health": "/health",           # BUG 3: wrong database port
}


def trigger(name):
    r = requests.get(BASE + BUGS[name], timeout=5)
    print(f"{name:8} -> status {r.status_code}")


if __name__ == "__main__":
    # Usage: python victim_app/trigger_bugs.py divide
    #        python victim_app/trigger_bugs.py all
    choice = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name in (BUGS if choice == "all" else [choice]):
        trigger(name)