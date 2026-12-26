"""Create or renew the certificate for the home network. `python -m apex --lan` does this by itself.

    backend/.venv/bin/python scripts/make_cert.py            (Windows: backend\\.venv\\Scripts\\python.exe)
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from apex.config import get_settings  # noqa: E402
from apex.security import lan_addresses  # noqa: E402
from apex.tls import ensure  # noqa: E402

settings = get_settings()
bundle = ensure(settings.cert_dir, addresses=lan_addresses(settings.lan_address))
print("Created" if bundle.renewed else "Still valid", bundle.cert)
print("Covers:", ", ".join(bundle.covers))
print("Fingerprint of the authority (SHA-256), to compare on the iPhone:\n ", bundle.fingerprint)
