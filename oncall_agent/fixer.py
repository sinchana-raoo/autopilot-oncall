import os
import subprocess
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "victim_app")
TESTS_DIR = os.path.join(APP_DIR, "tests")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT,
                          capture_output=True, text=True)


def check_path(rel):
    """Return an error message if the AI may not edit this file, else None."""
    full = os.path.abspath(os.path.join(ROOT, rel))
    if not full.startswith(APP_DIR + os.sep):
        return f"{rel}: outside victim_app/ (not allowed)"
    if full.startswith(TESTS_DIR + os.sep) or os.path.basename(full) == "conftest.py":
        return f"{rel}: tests are read-only (AI must fix code, not tests)"
    if not full.endswith(".py"):
        return f"{rel}: only .py files may be edited"
    if not os.path.isfile(full):
        return f"{rel}: file does not exist (new files are not allowed)"
    return None


def apply_fix(diagnosis, verify_fn, require_approval=True, push=False):
    """Apply the AI's fix on a new branch, verify it, keep or undo it.

    Returns a dict: applied (bool), branch, verification, reason.
    """
    files = diagnosis["files"]
    if not files:
        return {"applied": False, "reason": "AI proposed no file changes"}

    # 1. Safety check
    problems = [p for p in (check_path(f) for f in files) if p]
    if problems:
        return {"applied": False, "reason": "Blocked: " + "; ".join(problems)}
    if any(not content.strip() for content in files.values()):
        return {"applied": False, "reason": "Blocked: AI returned an empty file"}

    # 2. Human approval
    print("\n=== PROPOSED FIX ===")
    print("Root cause:", diagnosis["root_cause"])
    print("Fix:", diagnosis["fix_summary"])
    print("Files:", ", ".join(files))
    if require_approval:
        if input("Apply this fix on a new branch? (y/n): ").strip().lower() != "y":
            return {"applied": False, "reason": "Rejected by human"}

    # 3. New branch + remember originals so we can undo
    original_branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    branch = datetime.now().strftime("fix/incident-%Y%m%d-%H%M%S")
    made = git("checkout", "-b", branch)
    if made.returncode != 0:
        return {"applied": False, "reason": "git branch failed: " + made.stderr}

    originals = {}
    for rel in files:
        with open(os.path.join(ROOT, rel), "r") as f:
            originals[rel] = f.read()

    # 4. Write the fix
    for rel, content in files.items():
        with open(os.path.join(ROOT, rel), "w") as f:
            f.write(content)

    # 5. Verify
    verification = verify_fn()

    if verification["resolved"]:
        git("add", *files.keys())
        git("commit", "-m", "AI fix: " + diagnosis["fix_summary"][:60])
        if push:
            git("push", "origin", branch)
        return {"applied": True, "branch": branch, "verification": verification,
                "reason": "Fix verified and committed"}

    # 6. Fix did not work: undo everything
    for rel, text in originals.items():
        with open(os.path.join(ROOT, rel), "w") as f:
            f.write(text)
    git("checkout", original_branch)
    git("branch", "-D", branch)
    return {"applied": False, "branch": None, "verification": verification,
            "reason": "Fix failed verification and was rolled back"}


if __name__ == "__main__":
    # Quick test: fix the divide-by-zero bug end to end.
    from diagnose import diagnose
    try:
        from verify import verify          # Person B's file
    except ImportError:                    # fallback if B isn't merged yet
        import sys
        def verify():
            r = subprocess.run([sys.executable, "-m", "pytest", "-q"],
                               cwd=APP_DIR, capture_output=True, text=True)
            return {"resolved": r.returncode == 0,
                    "tests": {"passed": r.returncode == 0,
                              "output": r.stdout},
                    "health": {"ok": None, "status": "not checked"}}

    incident = {
        "error": "ZeroDivisionError: float division by zero",
        "stack_trace": ('Traceback (most recent call last):\n'
                        '  File "victim_app/app.py", line 47, in divide\n'
                        '    return jsonify(result=a / b)\n'
                        'ZeroDivisionError: float division by zero'),
        "recent_logs": "ERROR Unhandled error on /divide",
    }
    result = apply_fix(diagnose(incident), verify)
    print("\nRESULT:", result["reason"], "| branch:", result.get("branch"))