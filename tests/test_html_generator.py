"""Prüft den Rechenkern von wlan_generator.html gegen den Python-Generator.

  1. Profil-Text der Seite = Text aus profile/wlan_vorlage.xml (make_barcodes.py).
  2. Nutzdaten der Seite lassen sich entpacken und ergeben diesen Text.
  3. Barcode-Inhalt der Seite = teile_bauen() mit denselben Nutzdaten und derselben Kennung.
  4. Die PDF417-Matrix der Seite wird als Bild gezeichnet und von zxing-cpp gelesen.
  5. Zufällige Bytefolgen aller Längen-Reste (prüft Mustertabelle und Fehlerkorrektur breit).
  6. Unzulässige Eingaben werden abgelehnt.
  7. Die Seite enthält keine Netzadressen und keine Speicherzugriffe.

Braucht Node.js. Aufruf:  python -I tests/test_html_generator.py
"""

from __future__ import annotations

import gzip
import json
import random
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import zxingcpp

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from make_barcodes import js_text_bauen, teile_bauen  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent
HTML = WURZEL / "wlan_generator.html"


def lesen(matrix: list[str]) -> bytes | None:
    """Matrix (Zeilen aus 0/1) als Bild zeichnen und dekodieren."""
    m = np.array([[c == "1" for c in z] for z in matrix])
    bild = np.where(np.kron(m, np.ones((9, 3), dtype=bool)), 0, 255).astype(np.uint8)
    bild = np.pad(bild, 30, constant_values=255)
    treffer = zxingcpp.read_barcodes(bild, formats=zxingcpp.BarcodeFormat.PDF417)
    return treffer[0].bytes if treffer else None


def soll_text(ssid: str, passwort: str, modus: str) -> str:
    baum = ET.fromstring((WURZEL / "profile" / "wlan_vorlage.xml").read_text(encoding="utf-8"))
    for p in baum.iter("parm"):
        if p.get("name") == "SSID":
            p.set("value", ssid)
        if p.get("name") == "WPAModePersonal":
            p.set("value", modus)
    return js_text_bauen(ET.tostring(baum, encoding="unicode"), lambda b, n: passwort)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fehler = 0

    def pruefe(name: str, ok: bool) -> None:
        nonlocal fehler
        fehler += not ok
        print(f"{'ok     ' if ok else 'FEHLER '} {name}")

    gut = [
        {"ssid": "BeispielNetz", "pass": "TestPasswort123", "modus": "2", "kennung": "Qx"},
        {"ssid": "TEST2", "pass": "AnderesPasswort456", "modus": "5", "kennung": "+/"},
        {"ssid": "a", "pass": "12345678", "modus": "2"},
        {"ssid": "Netz mit Leerzeichen und 32 Zch.", "modus": "5",
         "pass": "!#$%&()*+,-./:;<=>?@[]^_`{|}~ 0123456789abcdefghijklmnopqrstuvwx"[:63]},
    ]
    schlecht = [
        {"ssid": "", "pass": "12345678", "modus": "2"},
        {"ssid": "x" * 33, "pass": "12345678", "modus": "2"},
        {"ssid": "Chör", "pass": "12345678", "modus": "2"},
        {"ssid": "netz", "pass": "1234567", "modus": "2"},
        {"ssid": "netz", "pass": "x" * 64, "modus": "2"},
        {"ssid": "netz", "pass": 'abc"defgh', "modus": "2"},
        {"ssid": "netz", "pass": "abc'defgh", "modus": "2"},
        {"ssid": "netz", "pass": "abc\\defgh", "modus": "2"},
        {"ssid": "netz", "pass": "passwört1", "modus": "2"},
        {"ssid": "netz ", "pass": "12345678", "modus": "2"},
        {"ssid": "netz", "pass": "12345678", "modus": "1"},
        {"ssid": "ne\ntz", "pass": "12345678", "modus": "2"},
    ]
    zufall = random.Random(417)
    roh = [zufall.randbytes(n) for n in list(range(1, 14)) + [60, 126, 300, 527, 700, 1000]]
    roh += [zufall.randbytes(zufall.randrange(20, 900)) for _ in range(60)]
    faelle = gut + schlecht + [{"roh": r.hex()} for r in roh]

    with tempfile.TemporaryDirectory() as tmp:
        datei = Path(tmp) / "faelle.json"
        datei.write_text(json.dumps(faelle), encoding="utf-8")
        lauf = subprocess.run(["node", str(WURZEL / "tools" / "html_kern.js"), str(HTML), str(datei)],
                              capture_output=True, text=True, encoding="utf-8")
    if lauf.returncode:
        print(lauf.stderr)
        return 1
    erg = json.loads(lauf.stdout)

    for fall, e in zip(gut, erg):
        name = f"SSID „{fall['ssid']}“"
        if "fehler" in e:
            pruefe(f"{name}: {e['fehler']}", False)
            continue
        pruefe(f"{name}: Text wie Python-Generator",
               e["text"] == soll_text(fall["ssid"], fall["pass"], fall["modus"]))
        nutz = bytes.fromhex(e["nutz"])
        pruefe("   Nutzdaten: Kopf wie Sample, entpackt = Text",
               nutz[:12] == bytes.fromhex("740a1f8b0800000000000400")
               and gzip.decompress(nutz[2:]).decode() == e["text"] and e["zurueck"] == e["text"])
        inhalte = [bytes.fromhex(h) for h in e["inhalte"]]
        pruefe("   Barcode-Inhalt wie teile_bauen()", inhalte == teile_bauen(nutz, inhalte[0][6:8]))
        pruefe(f"   PDF417 lesbar ({len(e['matrizen'][0])} Zeilen, "
               f"{len(e['matrizen'][0][0])} Module breit)",
               [lesen(m) for m in e["matrizen"]] == inhalte)

    abgelehnt = [e.get("eingabefehler") is True for e in erg[len(gut):len(gut) + len(schlecht)]]
    pruefe(f"{sum(abgelehnt)} von {len(schlecht)} unzulässigen Eingaben abgelehnt", all(abgelehnt))

    treffer = sum(lesen(e["matrizen"][0]) == r
                  for r, e in zip(roh, erg[len(gut) + len(schlecht):]) if "matrizen" in e)
    pruefe(f"{treffer} von {len(roh)} zufälligen Bytefolgen als PDF417 lesbar", treffer == len(roh))

    seite = HTML.read_text(encoding="utf-8")
    pruefe("Seite: Tabelle eingesetzt, Netzsperre gesetzt",
           "/*TABELLE*/" not in seite and "default-src 'none'" in seite)
    verboten = re.findall(r"https?://(?!www\.w3\.org/2000/svg)|fetch\(|XMLHttpRequest|WebSocket|"
                          r"sendBeacon|localStorage|sessionStorage|indexedDB|document\.cookie|"
                          r"<link|<img|<iframe|src=|import\(", seite)
    pruefe(f"Seite: keine Netzadressen, Nachlader oder Speicherzugriffe {verboten or ''}",
           not verboten)

    print("Alle Prüfungen bestanden." if not fehler else f"{fehler} Prüfung(en) fehlgeschlagen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
