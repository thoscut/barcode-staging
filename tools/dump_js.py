"""Zeigt den Inhalt eines JS-Barcodes (payload.bin mit Kopf 74 0a, gzip-komprimiert).

Aufruf:  python -I tools/dump_js.py analysis/<sample>/payload.bin
"""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from decode_barcodes import hexdump  # noqa: E402

if __name__ == "__main__":
    daten = Path(sys.argv[1]).read_bytes()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("Kopf:", daten[:2].hex(" "), "| gzip-Kennung:", daten[2:4].hex(" "))
    aus = gzip.decompress(daten[2:])
    print(f"{len(daten) - 2} Byte komprimiert, {len(aus)} Byte entpackt")
    try:
        print(aus.decode("utf-8"))
    except UnicodeDecodeError:
        print(hexdump(aus))
