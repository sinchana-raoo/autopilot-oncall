import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "victim_app", "buggy_originals")
DST = os.path.join(ROOT, "victim_app")

for name in ["app.py", "config.py"]:
    shutil.copy(os.path.join(SRC, name), os.path.join(DST, name))
    print("restored", name)
print("Bugs are back. Restart the app.")