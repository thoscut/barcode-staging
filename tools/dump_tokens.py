"""Zeigt unverschlüsselte Nutzdaten (payload.bin) als Folge von Bytes und Zeichenketten.

Zeichenketten ab 4 druckbaren Zeichen mit abschließendem NUL werden als Text
gezeigt (lange gekürzt), alles andere als Hex. Hilft, Token und Satzgrenzen zu sehen.

Aufruf:  python -I tools/dump_tokens.py analysis/<sample>/payload.bin
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def zerlegen(daten: bytes) -> list[str]:
    aus, pos = [], 0
    for m in re.finditer(rb"[\x20-\x7e]{4,}\x00?", daten):
        if m.start() > pos:
            aus.append(daten[pos:m.start()].hex(" "))
        s = m.group()
        ende = " NUL" if s.endswith(b"\x00") else ""
        t = s.rstrip(b"\x00").decode("ascii")
        if len(t) > 48:
            t = f"{t[:20]}…{t[-12:]} ({len(t)} Zeichen)"
        aus.append(f'"{t}"{ende}')
        pos = m.end()
    if pos < len(daten):
        aus.append(daten[pos:].hex(" "))
    return aus


if __name__ == "__main__":
    daten = Path(sys.argv[1]).read_bytes()
    if daten[:2] == b"\x74\x01":
        print("Kopf 74 01: verschlüsselt, keine Zerlegung.")
    else:
        print("\n".join(zerlegen(daten)))
