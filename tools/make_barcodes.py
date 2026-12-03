"""Erzeugt unverschlüsselte Staging-Barcodes (PDF417) aus einer Profil-XML.

Eingabe ist eine XML im Aufbau des MDM-Exports (<wap-provisioningdoc> mit
<characteristic type="Wi-Fi" version="11.5"> usw.). Unterstützt wird nur, was in
den eigenen Samples belegt ist (siehe docs/FORMAT.md); alles andere bricht
mit einer Fehlermeldung ab, statt zu raten.

Geheime Werte (WLAN-Passphrase) und im Export verschlüsselte Werte (Server-Adresse)
werden beim Lauf abgefragt und nicht gespeichert. Achtung: Im erzeugten Barcode
stehen sie im Klartext. Das Blatt wie einen Schlüssel behandeln.

Aufruf:
    python -I tools/make_barcodes.py profil.xml --out out/profil.pdf
"""

from __future__ import annotations

import argparse
import base64
import getpass
import secrets
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reassemble import pruefsumme  # noqa: E402

VERSCHLUESSELT = "&#1272&#127"   # so beginnen im Export verschlüsselte Werte
STUECK_PDF417 = 518              # Base64-Zeichen je PDF417 (Blätter von 2026)
B64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

ZAHL, TEXT = "zahl", "text"

# Bereich -> (Kennzahl, {Parameter: (Token, Art)}); Art ist ZAHL, TEXT oder
# ein Wörterbuch Auswahlwert -> Nummer. Nur belegte Einträge.
TABELLE: dict[str, tuple[bytes, dict[str, tuple[bytes, object]]]] = {
    "Wi-Fi": (b"\x0a\x17", {
        "WiFiAction": (b"\x21", {"enable": 1}),
        "WifiVerbose": (b"\x22", ZAHL),
        "WifiWakeup": (b"\x23", ZAHL),
        "UseRegulatory": (b"\x0b", ZAHL),
        "UseDiagnosticOptions": (b"\x30", ZAHL),
        "UseAdvancedOptions": (b"\x28", ZAHL),
        "NetworkAction": (b"\x65", {"Add": 1, "Connect": 3, "Disconnect": 4}),
        "SSID": (b"\x66", TEXT),
        "SecurityMode": (b"\x6f", ZAHL),
        "WPAModePersonal": (b"\x72", ZAHL),
        "KeyType": (b"\x97", {"Passphrase": 2}),
        "ProtectKey": (b"\x98", ZAHL),
        # Im Barcode steht die Passphrase im Klartext unter Token a4. Der Export
        # nennt den (verschlüsselten) Parameter PassphraseWPAEncrypted.
        "PassphraseWPAEncrypted": (b"\xa4", TEXT),
        "UseDHCP": (b"\xb5", ZAHL),
        "UseProxy": (b"\xbf", ZAHL),
        "UseHotspotOptions": (b"\xd8", ZAHL),
    }),
    "DataWedgeMgr": (b"\x84\x9f", {
        "ConfigurationFile": (b"\x65", TEXT),
        "AutoImporting": (b"\x0a", ZAHL),
        "ApiImport": (b"\x0c", ZAHL),
    }),
    "FileMgr": (b"\x9a\x3a", {
        "FileAction": (b"\x65", ZAHL),
        "ArchiveTargetPathAndFolderName": (b"\x85", TEXT),
        "ArchiveSourceURI": (b"\x7d", TEXT),
    }),
    "Intent": (b"\xc0\x38", {
        "Action": (b"\x01", {"StartActivity": 1, "Broadcast": 3}),
        "ActionName": (b"\x02", TEXT),
        "Package": (b"\x03", TEXT),
        "Class": (b"\x04", TEXT),
        "Uri": (b"\x06", TEXT),
        "File": (b"\x07", TEXT),
        "Category": (b"\x09", TEXT),
        "ExtraName": (b"\xe9\x03", TEXT),
        "ExtraType": (b"\xea\x03", TEXT),
        "ExtraValue": (b"\xeb\x03", TEXT),
        "Extra1Name": (b"\xf3\x03", TEXT),
        "Extra1Type": (b"\xf4\x03", TEXT),
        "Extra1Value": (b"\xf5\x03", TEXT),
    }),
}
GEHEIM = {"PassphraseWPAEncrypted"}


# JS-Format (für Android 13 nötig): Bereich -> Schlüssel der Parameter und der
# verschachtelten Gruppen. Nur aus dem JS-Sample von test2 belegt.
JS_TABELLE: dict[str, dict[str, dict[str, str]]] = {
    "Wi-Fi": {
        "parm": {
            "UseRegulatory": "1", "UseDiagnosticOptions": "19", "UseAdvancedOptions": "11",
            "NetworkAction": "48", "UseHotspotOptions": "125",
            "WiFiAction": "8", "WifiVerbose": "9", "WifiWakeup": "10",
            "SSID": "49", "SecurityMode": "50", "WPAModePersonal": "53",
            "UseDHCP": "97", "UseProxy": "104",
            "KeyType": "82", "ProtectKey": "83", "PassphraseWPAEncrypted": "89",
        },
        "gruppe": {"System": "24", "network-profile": "0", "key-details": "176"},
    },
}


class ProfilFehler(Exception):
    pass


def _js_objekt(knoten: ET.Element, typ: str, klartext) -> str:
    """Ein <characteristic> als JSON-Objekt: erst die Parameter, dann die Gruppen."""
    tab = JS_TABELLE[typ]
    teile = []
    for kind in knoten:
        if kind.tag != "parm":
            continue
        name = kind.get("name")
        if name not in tab["parm"]:
            raise ProfilFehler(f"{typ}: Parameter '{name}' ist für JS nicht belegt.")
        wert = _js_wert(typ, kind, klartext)
        teile.append(f'"{tab["parm"][name]}":"{wert}"')
    for kind in knoten:
        if kind.tag != "characteristic":
            continue
        gruppe = kind.get("type")
        if gruppe not in tab["gruppe"]:
            raise ProfilFehler(f"{typ}: Gruppe '{gruppe}' ist für JS nicht belegt.")
        teile.append(f'"{tab["gruppe"][gruppe]}":{_js_objekt(kind, typ, klartext)}')
    return "{" + ",".join(teile) + "}"


def js_text_bauen(xml_text: str, klartext) -> str:
    """XML -> Text des JS-Formats (ein zh(...)-Aufruf je Bereich)."""
    wurzel = ET.fromstring(xml_text.lstrip("﻿"))
    if wurzel.tag != "wap-provisioningdoc":
        raise ProfilFehler("Wurzelelement muss <wap-provisioningdoc> sein.")
    aus = []
    for bereich in wurzel:
        typ = bereich.get("type")
        if bereich.tag != "characteristic":
            raise ProfilFehler("Unterhalb der Wurzel sind nur <characteristic> erlaubt.")
        if typ in JS_TABELLE:
            aus.append(f"zh(\"{typ}\",'{{\"zd\":{_js_objekt(bereich, typ, klartext)}}}');")
            continue
        werte = [(p.get("name"), _js_wert(typ, p, klartext)) for p in bereich.iter("parm")]
        w = dict(werte)
        if typ == "DataWedgeMgr":
            fremd = set(w) - {"ConfigurationFile", "AutoImporting", "ApiImport"}
            if fremd:
                raise ProfilFehler(f"DataWedgeMgr: {', '.join(fremd)} für JS nicht belegt.")
            daten = ",".join(f'"{n}":"{v}"' for n, v in werte)
            aus.append("zvahandler('{\"metainfo\":{\"package\":\"com.symbol.datawedge\","
                       f"\"tlc\":\"DataWedgeMgr\"}},\"zvadata\":{{{daten}}}}}');")
        elif typ == "FileMgr":
            if set(w) != {"FileAction", "ArchiveTargetPathAndFolderName", "ArchiveSourceURI"} \
                    or w["FileAction"] != "9":
                raise ProfilFehler("FileMgr: für JS ist nur FileAction 9 mit Archiv-Quelle "
                                   "und -Zielordner belegt.")
            aus.append(f'downloadAndExtract("{w["ArchiveSourceURI"]}",'
                       f'"{w["ArchiveTargetPathAndFolderName"]}");')
        elif typ == "Intent":
            if w.get("Action") != "Broadcast":
                raise ProfilFehler("Intent: für JS ist nur Action=Broadcast belegt.")
            zeilen = ["var jsi=createIntent();"]
            for n in ("ActionName", "Package", "Class", "Category"):
                if n in w:
                    zeilen.append(f'jsi.{n}="{w[n]}";')
            for vorsilbe in ("Extra", "Extra1"):
                if f"{vorsilbe}Name" not in w:
                    continue
                art = {"string": "putExtraString", "boolean": "putExtraBoolean"}.get(
                    w.get(f"{vorsilbe}Type"))
                if art is None or f"{vorsilbe}Value" not in w:
                    raise ProfilFehler(f"Intent: {vorsilbe} braucht Typ string oder boolean "
                                       "und einen Wert (anderes ist für JS nicht belegt).")
                zeilen.append(f'jsi.{art}("{w[vorsilbe + "Name"]}","{w[vorsilbe + "Value"]}");')
            bekannt = {"Action", "ActionName", "Package", "Class", "Category"} | {
                f"{v}{s}" for v in ("Extra", "Extra1") for s in ("Name", "Type", "Value")}
            if set(w) - bekannt:
                raise ProfilFehler(f"Intent: {', '.join(set(w) - bekannt)} für JS nicht belegt.")
            aus.append("(function(){" + "".join(zeilen) + "sendBroadcast(jsi)})();")
        else:
            raise ProfilFehler(f"Bereich '{typ}' ist für JS nicht belegt.")
    return "".join(aus)


def _js_wert(typ: str, parm: ET.Element, klartext) -> str:
    """Wert eines Parameters, geprüft auf im JS-Format belegte Zeichen."""
    name, wert = parm.get("name"), parm.get("value", "")
    if "TODO" in wert:
        raise ProfilFehler(f"{typ}.{name}: Wert enthält noch 'TODO'.")
    if name in GEHEIM or wert.startswith(VERSCHLUESSELT):
        wert = klartext(typ, name)
    if not wert or not wert.isascii() or any(z in wert for z in "\"'\\") \
            or any(ord(z) < 0x20 for z in wert):
        raise ProfilFehler(f"{typ}.{name}: leer oder mit Zeichen, deren Schreibweise im "
                           "JS-Format nicht belegt ist (Anführungszeichen, Apostroph, "
                           "Rückstrich, Nicht-ASCII).")
    return wert


def js_nutzdaten(text: str) -> bytes:
    """Text -> Nutzdaten: Kopf 74 0a, dann gzip (Kopffelder wie im Sample)."""
    import zlib

    roh = text.encode("ascii")
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    deflate = c.compress(roh) + c.flush()
    return (b"\x74\x0a" + b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x04\x00" + deflate
            + zlib.crc32(roh).to_bytes(4, "little") + len(roh).to_bytes(4, "little"))


def nutzdaten_bauen(xml_text: str, klartext) -> bytes:
    """XML -> Token-Folge. klartext(bereich, name) liefert geheime/verschlüsselte Werte."""
    wurzel = ET.fromstring(xml_text.lstrip("﻿"))
    if wurzel.tag != "wap-provisioningdoc":
        raise ProfilFehler("Wurzelelement muss <wap-provisioningdoc> sein.")
    aus = bytearray(b"\x74\x00")
    for bereich in wurzel:
        typ = bereich.get("type")
        if bereich.tag != "characteristic" or typ not in TABELLE:
            raise ProfilFehler(f"Bereich '{typ}' ist nicht belegt (bekannt: {', '.join(TABELLE)}).")
        kennzahl, parameter = TABELLE[typ]
        try:
            haupt, neben = (int(x) for x in bereich.get("version", "").split("."))
        except ValueError:
            raise ProfilFehler(f"Bereich '{typ}': version=\"Haupt.Neben\" fehlt.") from None
        aus += b"\x00\x00" + kennzahl + bytes((haupt, neben))
        for parm in bereich.iter("parm"):   # verschachtelte Bereiche werden flach geschrieben
            name, wert = parm.get("name"), parm.get("value", "")
            if name not in parameter:
                raise ProfilFehler(f"{typ}: Parameter '{name}' ist nicht belegt.")
            token, art = parameter[name]
            if "TODO" in wert:
                raise ProfilFehler(f"{typ}.{name}: Wert enthält noch 'TODO'.")
            if name in GEHEIM or wert.startswith(VERSCHLUESSELT):
                wert = klartext(typ, name)
            if art == TEXT:
                daten = wert.encode("utf-8")
                if b"\x00" in daten or not wert:
                    raise ProfilFehler(f"{typ}.{name}: leerer Text oder NUL-Zeichen.")
                if not wert.isascii():
                    raise ProfilFehler(f"{typ}.{name}: Nicht-ASCII-Zeichen sind nicht belegt.")
                aus += token + daten + b"\x00"
            elif art == ZAHL:
                if not wert.isdigit() or int(wert) > 255:
                    raise ProfilFehler(f"{typ}.{name}: erwartet Zahl 0–255, erhalten '{wert}'.")
                aus += token + bytes((int(wert),))
            else:
                if wert not in art:
                    raise ProfilFehler(f"{typ}.{name}: Wert '{wert}' ist nicht belegt "
                                       f"(bekannt: {', '.join(art)}).")
                aus += token + bytes((art[wert],))
    return bytes(aus)


def teile_bauen(nutz: bytes, kennung: bytes | None = None,
                stueck: int = STUECK_PDF417) -> list[bytes]:
    """Nutzdaten -> Inhalte der einzelnen Barcodes (Format der Blätter von 2026)."""
    if kennung is None:
        kennung = "".join(secrets.choice(B64_ALPHABET) for _ in range(2)).encode()
    k = base64.b64decode(kennung + b"AA")
    b64 = base64.b64encode(bytes((k[0], (k[1] & 0xF0) | 0x0E)) + nutz)
    strom = b64[2:]
    stuecke = [strom[i:i + stueck] for i in range(0, len(strom), stueck)]
    if len(stuecke) > 255:
        raise ProfilFehler("Profil zu groß (mehr als 255 Barcodes).")
    return [b"SN" + pruefsumme(s) + bytes((nr, len(stuecke))) + kennung + s
            for nr, s in enumerate(stuecke, start=1)]


def blatt_schreiben(teile: list[bytes], ziel: Path, titel: str) -> None:
    """PDF mit einem PDF417 je Teil, A4, nummeriert."""
    import io

    import numpy as np
    import pymupdf
    import zxingcpp
    from PIL import Image

    doc = pymupdf.open()
    seite, y = None, 0.0
    for nr, inhalt in enumerate(teile, start=1):
        code = zxingcpp.create_barcode(inhalt, zxingcpp.BarcodeFormat.PDF417)
        bild = Image.fromarray(np.asarray(zxingcpp.write_barcode_to_image(code, scale=4)))
        breite = 400.0
        hoehe = breite * bild.height / bild.width
        if seite is None or y + hoehe + 40 > 800:
            seite, y = doc.new_page(), 50.0   # A4
            seite.insert_text((50, y), f"{titel} – unverschlüsselt, vertraulich behandeln",
                              fontsize=11)
            y += 30
        seite.insert_text((30, y + 12), str(nr), fontsize=11)
        puffer = io.BytesIO()
        bild.save(puffer, format="PNG")
        seite.insert_image(pymupdf.Rect(60, y, 60 + breite, y + hoehe), stream=puffer.getvalue())
        y += hoehe + 40
    ziel.parent.mkdir(parents=True, exist_ok=True)
    doc.save(ziel)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("profil", type=Path, help="Profil-XML (Aufbau wie MDM-Export)")
    ap.add_argument("--out", type=Path, required=True, help="Ziel-PDF")
    ap.add_argument("--kennung", help="2 Base64-Zeichen; ohne Angabe zufällig")
    ap.add_argument("--format", choices=("xml", "js"), default="xml",
                    help="xml = bisheriges Format (Android 11), js = für Android 13")
    ap.add_argument("--ssid", help="ersetzt die SSID im Profil (für das WLAN-Blatt)")
    arg = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    def fragen(bereich: str, name: str) -> str:
        return getpass.getpass(f"Klartext für {bereich}.{name} (wird nicht angezeigt): ")

    try:
        xml = arg.profil.read_text(encoding="utf-8")
        if arg.ssid:
            baum = ET.fromstring(xml.lstrip("﻿"))
            felder = [p for p in baum.iter("parm") if p.get("name") == "SSID"]
            if not felder:
                raise ProfilFehler("--ssid angegeben, aber das Profil enthält keine SSID.")
            for p in felder:
                p.set("value", arg.ssid)
            xml = ET.tostring(baum, encoding="unicode")
        nutz = (js_nutzdaten(js_text_bauen(xml, fragen)) if arg.format == "js"
                else nutzdaten_bauen(xml, fragen))
        teile = teile_bauen(nutz, arg.kennung.encode() if arg.kennung else None)
    except ProfilFehler as e:
        print(f"Fehler: {e}")
        return 1
    blatt_schreiben(teile, arg.out, arg.profil.stem)
    print(f"{len(teile)} Barcode(s), {len(nutz)} Byte Nutzdaten → {arg.out}")
    print("Hinweis: Das Blatt enthält alle Werte im Klartext.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
