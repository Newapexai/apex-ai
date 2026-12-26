"""Pack the project into one zip file for another PC: python scripts/package.py [target.zip]

Leaves out your data, certificates, keys and everything that setup or scripts/phone_data.py creates again. Includes the built interface.
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_ANYWHERE = {"__pycache__", "node_modules", ".venv", ".pytest_cache", ".ruff_cache", ".git", ".data",
                 ".results", ".results-phone", "test-results", "playwright-report", "dist-phone"}
SKIP_AT_ROOT = {"data", "certs", ".env"}

target = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "APEX-AI.zip").resolve()
if not (ROOT / "frontend" / "dist" / "index.html").exists():
    sys.exit("Build the interface first: npm run build in the folder frontend")
count = 0
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for path in sorted(ROOT.rglob("*")):
        parts = path.relative_to(ROOT).parts
        if path.is_dir() or parts[0] in SKIP_AT_ROOT or SKIP_ANYWHERE & set(parts):
            continue
        if path.suffix in {".pyc", ".db", ".zip"} or parts[:3] == ("frontend", "phone", "data"):
            continue
        z.write(path, Path("APEX-AI", *parts))
        count += 1
print(f"{target}: {count} files, {target.stat().st_size / 1e6:.1f} MB")
