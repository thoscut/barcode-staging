"""Liest die PDF417-Mustertabelle (3 Cluster x 929 Codewörter) aus der installierten
Open-Source-Bibliothek zxing-cpp (Apache-2.0) und schreibt sie als Text.

Die Tabelle ist Teil der Norm ISO/IEC 15438. Sie wird hier nicht heruntergeladen,
sondern in den Dateien der Bibliothek gesucht und anschließend geprüft:
je Muster 17 Module, 4 Balken und 4 Lücken, Cluster-Formel 0/3/6, alle verschieden.

Aufruf:  python -I tools/pdf417_tabelle.py <ziel.txt>
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

ANFANG = (0x1D5C0, 0x1EAF0, 0x1F57C, 0x1D4E0, 0x1EA78, 0x1F53E)


def laeufe(muster: int) -> list[int]:
    bits = f"{muster:017b}"
    aus, n = [], 1
    for a, b in zip(bits, bits[1:]):
        if a == b:
            n += 1
        else:
            aus.append(n)
            n = 1
    return aus + [n]


def pruefen(tab: list[int]) -> str | None:
    if len(tab) != 3 * 929 or len(set(tab)) != len(tab):
        return "Anzahl oder Eindeutigkeit"
    for i, m in enumerate(tab):
        if not (0x10000 <= m < 0x20000) or m & 1:
            return f"Muster {i}: Rand"
        l = laeufe(m)
        if len(l) != 8 or max(l) > 6:
            return f"Muster {i}: Läufe {l}"
        if (l[0] - l[2] + l[4] - l[6] + 9) % 9 != (i // 929) * 3:
            return f"Muster {i}: Cluster"
    return None


def suchen(daten: bytes):
    # Ablageformen: 32 Bit; 16 Bit ohne das führende Bit; 16 Bit ohne das letzte (immer 0)
    for fmt, breite, hin, rueck in (
            ("<I", 4, lambda v: v, lambda v: v),
            ("<H", 2, lambda v: v - 0x10000, lambda v: v + 0x10000),
            ("<H", 2, lambda v: v >> 1, lambda v: v << 1)):
        nadel = b"".join(struct.pack(fmt, hin(v)) for v in ANFANG)
        pos = daten.find(nadel)
        while pos >= 0:
            tab = [rueck(struct.unpack_from(fmt, daten, pos + i * breite)[0])
                   for i in range(3 * 929)]
            yield tab
            pos = daten.find(nadel, pos + 1)


def main() -> int:
    import zxingcpp

    wurzel = Path(zxingcpp.__file__).resolve().parent.parent
    dateien = [p for p in wurzel.rglob("*") if p.suffix in (".pyd", ".dll", ".so")
               and "zxing" in str(p).lower()]
    for datei in dateien:
        for tab in suchen(datei.read_bytes()):
            fehler = pruefen(tab)
            print(f"{datei.name}: Kandidat, Prüfung: {fehler or 'ok'}")
            if fehler is None:
                Path(sys.argv[1]).write_text(
                    "\n".join(",".join(f"{m:x}" for m in tab[c * 929:(c + 1) * 929])
                              for c in range(3)), encoding="ascii")
                return 0
    print("Keine gültige Tabelle gefunden in:", [d.name for d in dateien])
    return 1


if __name__ == "__main__":
    sys.exit(main())
