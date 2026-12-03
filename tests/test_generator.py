"""Rundlauf-Test des Generators gegen die eigenen Samples.

Für jedes Paar (Export-XML, Barcode-Sample) wird geprüft:
  1. XML -> Nutzdaten stimmt mit den Nutzdaten des Samples überein.
  2. Nutzdaten -> Barcode-Inhalt (mit der Kennung des Samples) stimmt mit dem
     dekodierten Original überein.
  3. Der als PDF gedruckte Barcode lässt sich wieder dekodieren und ergibt
     denselben Inhalt.
Dazu einige Fehlerfälle (unbekannte Parameter dürfen nicht geraten werden).

Die Vergleichsdaten liegen in tests/fixtures (dekodierte Barcode-Inhalte und
Export-XML eigener Test-Profile, nur Test-Zugangsdaten); zur Herkunft siehe
tests/fixtures/README.md.
Aufruf:  python -I tests/test_generator.py
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from decode_barcodes import datei_dekodieren  # noqa: E402
from make_barcodes import ProfilFehler, blatt_schreiben, nutzdaten_bauen, teile_bauen  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
# Klartexte der Test-Samples (keine echten Zugangsdaten)
KLARTEXT = {
    ("Wi-Fi", "PassphraseWPAEncrypted"): "TestPasswort123",
}
PAARE = [
    ("test2.xml", "test2_639313767765579075"),
    ("test2.xml", "test2_639313767772115761"),
    ("test5.xml", "test5_639313810111503312"),
    ("test5_2.xml", "test5_639313814282151268"),
]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fehler = 0

    def pruefe(name: str, ok: bool) -> None:
        nonlocal fehler
        fehler += not ok
        print(f"{'ok     ' if ok else 'FEHLER '} {name}")

    for xml, sample in PAARE:
        ordner = FIX / sample
        nutz = nutzdaten_bauen((FIX / xml).read_text(encoding="utf-8"),
                               lambda b, n: KLARTEXT[(b, n)])
        pruefe(f"{xml} → Nutzdaten wie {sample}", nutz == (ordner / "payload.bin").read_bytes())
        original = (ordner / "01.bin").read_bytes()
        teile = teile_bauen(nutz, kennung=original[6:8])
        pruefe(f"{xml} → Barcode-Inhalt wie {sample}", teile == [original])
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "blatt.pdf"
            blatt_schreiben(teile, pdf, "test")
            gelesen = [c["bytes"] for c in datei_dekodieren(pdf)[0]]
        pruefe(f"{xml} → gedrucktes PDF wieder lesbar", gelesen == teile)

    # JS-Format: Text muss dem entpackten Sample entsprechen
    import gzip

    from make_barcodes import js_nutzdaten, js_text_bauen
    for xml, sample in (("test2.xml", "test2_639313865191753701"),
                        ("test2.xml", "test2_639313865206746165"),
                        ("test5_2.xml", "test5_639313873575464034")):
        ordner = FIX / sample
        soll = (ordner / "payload.bin").read_bytes()
        text = js_text_bauen((FIX / xml).read_text(encoding="utf-8"),
                             lambda b, n: KLARTEXT[(b, n)])
        pruefe(f"{xml} → JS-Text wie {sample}",
               text.encode() == gzip.decompress(soll[2:]))
        nutz = js_nutzdaten(text)
        pruefe("   Kopf und gzip-Kopffelder wie im Sample", nutz[:12] == soll[:12])
        print(f"        (komprimierte Bytes identisch: {nutz == soll}; "
              f"für das Gerät zählt der entpackte Inhalt)")
        pruefe("   eigene Nutzdaten lassen sich entpacken",
               gzip.decompress(nutz[2:]) == text.encode())

    # DataWedge-Vorlage: bricht mit TODO ab, baut mit eingesetzter Test-Adresse
    vorlage = (WURZEL / "profile" / "datawedge_vorlage.xml").read_text(encoding="utf-8")
    probe = vorlage.replace('value="TODO"', 'value="https://beispiel.invalid/dw.zip"')
    try:
        js_text_bauen(vorlage, lambda b, n: "x")
        pruefe("DataWedge-Vorlage mit TODO bricht ab", False)
    except ProfilFehler:
        pruefe("DataWedge-Vorlage mit TODO bricht ab", True)
    text = js_text_bauen(probe, lambda b, n: "x")
    pruefe("DataWedge-Vorlage (JS): zwei Lösch-Intents, dann Download",
           text.count("DELETE_PROFILE") == 2
           and 'jsi.putExtraString("com.symbol.datawedge.api.DELETE_PROFILE","pretixScan");' in text
           and text.endswith('downloadAndExtract("https://beispiel.invalid/dw.zip",'
                             '"/enterprise/device/settings/datawedge/autoimport");'))
    wlan = (WURZEL / "profile" / "wlan_vorlage.xml").read_text(encoding="utf-8")
    text = js_text_bauen(wlan, lambda b, n: "TestPasswort123")
    pruefe("WLAN-Vorlage (JS): Add und Connect, sonst nichts",
           text.count('zh("Wi-Fi"') == 2 and '"48":"Add"' in text and '"48":"Connect"' in text
           and '"89":"TestPasswort123"' in text and "jsi" not in text)

    # Mehrteiler: großes Profil wird gestückelt und bleibt lesbar
    gross = b"\x74\x00" + bytes(range(256)) * 6
    teile = teile_bauen(gross, kennung=b"AB")
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "blatt.pdf"
        blatt_schreiben(teile, pdf, "test")
        gelesen = [c["bytes"] for c in datei_dekodieren(pdf)[0]]
    pruefe(f"Mehrteiler ({len(teile)} Teile) gedruckt und wieder lesbar",
           len(teile) > 1 and gelesen == teile)

    def bricht_ab(xml: str) -> bool:
        try:
            nutzdaten_bauen(xml, lambda b, n: "x")
        except ProfilFehler:
            return True
        return False

    kopf = '<wap-provisioningdoc><characteristic version="11.5" type="Wi-Fi">'
    ende = "</characteristic></wap-provisioningdoc>"
    pruefe("unbekannter Parameter bricht ab", bricht_ab(kopf + '<parm name="HiddenSSID" value="1"/>' + ende))
    pruefe("unbekannter Auswahlwert bricht ab", bricht_ab(kopf + '<parm name="NetworkAction" value="Remove"/>' + ende))
    pruefe("unbekannter Bereich bricht ab", bricht_ab(
        '<wap-provisioningdoc><characteristic version="1.0" type="Clock"/></wap-provisioningdoc>'))
    pruefe("Umlaut in SSID bricht ab", bricht_ab(kopf + '<parm name="SSID" value="Chör"/>' + ende))

    print("Alle Prüfungen bestanden." if not fehler else f"{fehler} Prüfung(en) fehlgeschlagen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
