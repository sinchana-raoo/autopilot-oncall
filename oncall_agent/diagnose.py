import os
import re

from ai_client import ask_ai

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "victim_app")
INCIDENT_DIR = os.path.join(ROOT, "incidents")
SKIP_DIRS = {"logs", "buggy_originals", "__pycache__", ".pytest_cache"}


def collect_code():
    """Read every .py file of the app so the AI sees the full picture."""
    parts = []
    for dirpath, dirs, files in os.walk(APP_DIR):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in sorted(files):
            if not name.endswith(".py") or name.startswith("trigger"):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT)
            with open(full, "r") as f:
                parts.append(f"--- FILE: {rel} ---\n{f.read()}")
    return "\n\n".join(parts)


def find_similar_incidents(error, limit=2):
    """Simple memory: look in incidents/ for reports with the same error type."""
    if not os.path.isdir(INCIDENT_DIR):
        return "None found."
    error_type = error.split(":")[0].strip()
    found = []
    for name in sorted(os.listdir(INCIDENT_DIR), reverse=True):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(INCIDENT_DIR, name), "r") as f:
            text = f.read()
        if error_type and error_type in text:
            found.append(f"[{name}]\n{text[:1200]}")
        if len(found) >= limit:
            break
    return "\n\n".join(found) if found else "None found."


PROMPT = """You are an expert on-call engineer. A production app just failed.
Find the ROOT CAUSE and fix it. The real cause may be in a different file than
the one in the stack trace (for example a wrong value in a config file).

ERROR:
{error}

STACK TRACE:
{stack_trace}

RECENT LOGS:
{recent_logs}

SIMILAR PAST INCIDENTS (may be empty):
{similar}

APP CODE (all files):
{code}

RULES:
- Fix the application code. NEVER edit anything under victim_app/tests/. The
  tests define correct behavior; they are read-only.
- Change as little as possible. Do not rewrite or redesign things.
- Only edit files shown above. Use the exact paths shown.
- For every file you change, give the COMPLETE new content of that file.

Reply in EXACTLY this format and nothing else:

=== ROOT CAUSE ===
(2-3 sentences, plain English)
=== FIX SUMMARY ===
(1-2 sentences describing what you changed)
=== FILE: victim_app/example.py ===
(complete new content of the file, no markdown fences)
=== END FILE ===

Repeat the FILE block for each changed file."""


def _strip_fences(text):
    """Remove ``` lines if the AI added them anyway."""
    lines = [l for l in text.strip("\n").split("\n")
             if not l.strip().startswith("```")]
    return "\n".join(lines) + "\n"


def parse_answer(answer):
    cause = re.search(r"=== ROOT CAUSE ===\s*(.*?)\s*=== FIX SUMMARY ===",
                      answer, re.DOTALL)
    summary = re.search(r"=== FIX SUMMARY ===\s*(.*?)\s*=== FILE:",
                        answer, re.DOTALL)
    files = {}
    for path, content in re.findall(
            r"=== FILE: (.+?) ===\n(.*?)\n=== END FILE ===", answer, re.DOTALL):
        files[path.strip()] = _strip_fences(content)
    return {
        "root_cause": cause.group(1) if cause else "(could not parse)",
        "fix_summary": summary.group(1) if summary else "(could not parse)",
        "files": files,   # {"victim_app/app.py": "new full content", ...}
        "raw": answer,
    }


def diagnose(incident):
    prompt = PROMPT.format(
        error=incident["error"],
        stack_trace=incident["stack_trace"],
        recent_logs=incident["recent_logs"],
        similar=find_similar_incidents(incident["error"]),
        code=collect_code(),
    )
    result = parse_answer(ask_ai(prompt))
    if not result["files"]:  # one retry if the format was wrong
        print("[diagnose] answer not in the right format, retrying once...")
        result = parse_answer(ask_ai(
            prompt + "\n\nIMPORTANT: follow the exact format. "
                     "Include at least one FILE block."))
    return result