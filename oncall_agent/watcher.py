import json
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FILE = os.path.join(ROOT, "victim_app", "logs", "app.log")

# A new log entry starts with a date like 2026-11-28
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2} ")

# Errors we don't care about (e.g. browser asking for a missing favicon)
IGNORE = ["NotFound"]


def read_lines():
    if not os.path.exists(LOG_FILE):
        return []
    with open(LOG_FILE, "r") as f:
        return f.read().splitlines()


def find_error_blocks(lines):
    """Find every ERROR entry plus the traceback lines under it.
    Returns a list of (start, end) line numbers."""
    blocks = []
    i = 0
    while i < len(lines):
        if TIMESTAMP.match(lines[i]) and " ERROR " in lines[i]:
            start = i
            i += 1
            while i < len(lines) and not TIMESTAMP.match(lines[i]):
                i += 1
            blocks.append((start, i))
        else:
            i += 1
    return blocks


def build_incident(lines, start, end):
    block = "\n".join(lines[start:end])
    last_line = lines[end - 1].strip()

    # Find which file/line/function in OUR code crashed
    frames = re.findall(r'File "(.+?)", line (\d+), in (\S+)', block)
    ours = [f for f in frames if "site-packages" not in f[0]]
    source_file, line, function = ours[-1] if ours else (None, None, None)

    source_code = ""
    if source_file and os.path.exists(source_file):
        with open(source_file, "r") as f:
            source_code = f.read()

    return {
        "error": last_line,                       # e.g. ZeroDivisionError: ...
        "stack_trace": block,
        "recent_logs": "\n".join(lines[max(0, start - 20):end]),
        "source_file": source_file,
        "line": line,
        "function": function,
        "source_code": source_code,
    }


def check_for_incident(already_seen=0):
    """Look at log lines after 'already_seen'.
    Returns (incident_or_None, total_lines_now)."""
    lines = read_lines()
    new_part = lines[already_seen:]

    for start, end in find_error_blocks(new_part):
        start += already_seen
        end += already_seen
        if any(word in lines[end - 1] for word in IGNORE):
            continue
        return build_incident(lines, start, end), len(lines)

    return None, len(lines)


def watch(poll_seconds=2):
    """Keep checking forever. Yields each new incident."""
    seen = len(read_lines())   # ignore old errors, only watch new ones
    print(f"[watcher] watching {LOG_FILE}")
    while True:
        incident, seen = check_for_incident(seen)
        if incident:
            yield incident
        time.sleep(poll_seconds)


if __name__ == "__main__":
    for incident in watch():
        print("\n[watcher] INCIDENT DETECTED")
        print(json.dumps({k: v for k, v in incident.items()
                          if k != "source_code"}, indent=2))