"""Rundlauf-Probe: aus payload.bin die Barcode-Inhalte neu erzeugen und mit den
dekodierten Originalen (NN.bin) Byte für Byte vergleichen.

Belegt, dass Rahmen, Kennung, Stückelung und Prüfsumme vollständig verstanden sind.
Erzeugt keine Barcodes für Geräte; der Inhalt der Nutzdaten wird nicht verändert.

Aufruf:  python -I tools/roundtrip_check.py [--ziel analysis]
"""

from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reassemble import pruefsumme, strom_dekodieren, teil_lesen  # noqa: E402


def teile_bauen(nutz: bytes, kennung: bytes, stueck: int, mit_praefix: bool) -> list[bytes]:
    """Nutzdaten in Barcode-Inhalte verpacken (Umkehrung von reassemble.py)."""
    k = base64.b64decode(kennung + b"AA")          # 12 Bit Kennung
    kopf = bytes((k[0], (k[1] & 0xF0) | 0x0E))     # danach Halbbyte e
    b64 = base64.b64encode(kopf + nutz)
    assert b64[:2] == kennung
    strom = b64[2:]
    stuecke = [strom[i:i + stueck] for i in range(0, len(strom), stueck)]
    aus = []
    for nr, s in enumerate(stuecke, start=1):
        teil = bytes((nr, len(stuecke))) + kennung + s
        aus.append((b"SN" + pruefsumme(s) if mit_praefix else b"") + teil)
    return aus


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ziel", type=Path,
                    default=Path(__file__).resolve().parent.parent / "analysis")
    arg = ap.parse_args()
    fehler = 0
    for ordner in sorted(p for p in arg.ziel.iterdir() if p.is_dir()):
        gruppen: dict[tuple[int, bytes], dict[int, bytes]] = {}
        for datei in sorted(ordner.glob("[0-9][0-9].bin")):
            roh = datei.read_bytes()
            t = teil_lesen(roh)
            if t:
                gruppen.setdefault((t["gesamt"], t["kennung"]), {})[t["nr"]] = roh
        for (n, kennung), original in sorted(gruppen.items()):
            if len(original) != n:
                print(f"{ordner.name}: {n} Teile, unvollständig – übersprungen")
                continue
            felder = [teil_lesen(original[i]) for i in range(1, n + 1)]
            _, nutz = strom_dekodieren(kennung, b"".join(f["strom"] for f in felder))
            neu = teile_bauen(nutz, kennung, len(felder[0]["strom"]),
                              felder[0]["summe"] is not None)
            gleich = neu == [original[i] for i in range(1, n + 1)]
            fehler += not gleich
            print(f"{ordner.name}: {n} Teil(e), Stückelung {len(felder[0]['strom'])} Zeichen: "
                  f"{'identisch' if gleich else 'ABWEICHUNG'}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
