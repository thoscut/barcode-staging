"""Setzt die Teile eines mehrteiligen Staging-Barcodes wieder zusammen.

Liest analysis/<sample>/NN.bin (von decode_barcodes.py) und schreibt daneben
    chunks.tsv     je Teil: Nummer, Gesamtzahl, Kennung, Prüfsumme, Länge
    payload.bin    Nutzdaten aller Teile in Reihenfolge der laufenden Nummer
    payload.hex    Hexdump davon
    strings.txt    druckbare Zeichenketten ab 4 Zeichen

Aufbau eines Teils (PDF417 oder Code 128), Herleitung in docs/FORMAT.md:
    [ "SN" + 2 Zeichen Prüfsumme ]   nur neuere Blätter (beobachtet ab 2026)
    1 Byte   laufende Nummer (ab 1)
    1 Byte   Gesamtzahl der Teile
    2 Zeichen Kennung, in allen Teilen einer Veröffentlichung gleich
    Rest     Base64; über alle Teile hinweg ein durchgehender Strom
Prüfsumme: Summe der Base64-Zeichen modulo 256, je Halbbyte als Zeichen 0x30+n.
Kennung + Strom ergeben gültiges Base64. Dekodiert: 2 Byte Kopf (12 Bit Kennung,
dann Halbbyte e), danach die Nutzdaten: 74 00 = offen, 74 01 = verschlüsselt.

Aufruf:  python -I tools/reassemble.py [--ziel analysis]
"""

from __future__ import annotations

import argparse
import base64
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from decode_barcodes import entropie, hexdump  # noqa: E402

B64 = re.compile(rb"[A-Za-z0-9+/]+=*")


def pruefsumme(strom: bytes) -> bytes:
    s = sum(strom) & 0xFF
    return bytes((0x30 + (s >> 4), 0x30 + (s & 0x0F)))


def teil_lesen(roh: bytes) -> dict | None:
    """Felder eines Teils oder None, wenn es kein Staging-Teil ist."""
    summe = None
    if roh[:2] == b"SN" and len(roh) > 4:
        summe, roh = roh[2:4], roh[4:]
    if len(roh) < 5 or not (1 <= roh[0] <= roh[1]) or not B64.fullmatch(roh[2:]):
        return None
    strom = roh[4:]
    return {"nr": roh[0], "gesamt": roh[1], "kennung": roh[2:4], "strom": strom,
            "summe": summe, "summe_ok": None if summe is None else summe == pruefsumme(strom)}


def strom_dekodieren(kennung: bytes, b64: bytes) -> tuple[int, bytes]:
    """Kennung + Strom sind zusammen gültiges Base64.

    Die ersten 2 Byte sind der Kopf: 12 Bit aus der Kennung, dann ein Halbbyte
    (beobachtet: immer e). Danach folgen die Nutzdaten.
    """
    t = (kennung + b64).rstrip(b"=")
    t = t[:len(t) - (1 if len(t) % 4 == 1 else 0)]
    d = base64.b64decode(t + b"=" * (-len(t) % 4))
    return d[1] & 0x0F, d[2:]


def zusammensetzen(ordner: Path) -> dict | None:
    gruppen: dict[tuple[int, bytes], dict[int, dict]] = {}
    sonstige = []
    for datei in sorted(ordner.glob("[0-9][0-9].bin")):
        roh = datei.read_bytes()
        t = teil_lesen(roh)
        if t is None:
            sonstige.append(roh)
            continue
        gruppen.setdefault((t["gesamt"], t["kennung"]), {})[t["nr"]] = t
    if not gruppen:
        return None
    zeilen = ["nr\tgesamt\tkennung\tpruefsumme\tpruefsumme_ok\tbase64_zeichen"]
    erg = []
    for (n, kennung), teile in sorted(gruppen.items()):
        fehlend = [i for i in range(1, n + 1) if i not in teile]
        erstes, nutz = strom_dekodieren(kennung, b"".join(teile[i]["strom"] for i in sorted(teile)))
        for i in sorted(teile):
            t = teile[i]
            zeilen.append(f"{i}\t{n}\t{kennung.decode()}\t"
                          f"{t['summe'].decode() if t['summe'] else '-'}\t"
                          f"{t['summe_ok'] if t['summe'] else '-'}\t{len(t['strom'])}")
        erg.append({"gesamt": n, "kennung": kennung.decode(), "fehlend": fehlend,
                    "erstes": erstes, "nutz": nutz,
                    "summen": [t["summe_ok"] for t in teile.values()]})
    # Dasselbe Profil kann als PDF417 und als Linear-Folge auf einem Blatt stehen
    haupt = min((e for e in erg if not e["fehlend"]), key=lambda e: e["gesamt"], default=erg[0])
    nutz = haupt["nutz"]
    (ordner / "chunks.tsv").write_text("\n".join(zeilen) + "\n", encoding="ascii")
    (ordner / "payload.bin").write_bytes(nutz)
    (ordner / "payload.hex").write_text(hexdump(nutz), encoding="ascii")
    ketten = [m.group().decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{4,}", nutz)]
    (ordner / "strings.txt").write_text("\n".join(ketten) + "\n", encoding="ascii")
    return {"name": ordner.name, "gruppen": erg, "nutz": nutz,
            "gleich": all(e["nutz"] == nutz for e in erg if not e["fehlend"]),
            "sonstige": sorted({s for s in sonstige if len(s) < 40})}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ziel", type=Path,
                    default=Path(__file__).resolve().parent.parent / "analysis")
    arg = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for ordner in sorted(p for p in arg.ziel.iterdir() if p.is_dir()):
        e = zusammensetzen(ordner)
        if e is None:
            print(f"{ordner.name}: keine Staging-Teile erkannt")
            continue
        n = e["nutz"]
        print(f"{e['name']}: {len(n)} Byte Nutzdaten, Entropie {entropie(n):.2f}, "
              f"Anfang {n[:8].hex(' ')}")
        for g in e["gruppen"]:
            summen = g["summen"]
            ps = ("ohne Prüfsumme" if summen[0] is None
                  else f"Prüfsumme {sum(bool(s) for s in summen)}/{len(summen)} richtig")
            print(f"   {g['gesamt']} Teil(e), Kennung {g['kennung']}, erstes Halbbyte "
                  f"{g['erstes']:x}, {ps}"
                  f"{', FEHLEND ' + str(g['fehlend']) if g['fehlend'] else ''}")
        if len(e["gruppen"]) > 1:
            print(f"   Gruppen tragen dieselben Nutzdaten: {e['gleich']}")
        for s in e["sonstige"]:
            print(f"   Einzelcode: {s!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
