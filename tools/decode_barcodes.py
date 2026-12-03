"""Dekodiert Staging-Barcodes aus ./samples und untersucht die Nutzdaten.

Aufruf (aus dem Projektordner):
    python -I tools/decode_barcodes.py
    python -I tools/decode_barcodes.py --needle MeinTestPasswort
    python -I tools/decode_barcodes.py --selbsttest

Je Sample entsteht ein Ordner analysis/<name>/ mit
    NN.bin / NN.txt / NN.hex   Rohdaten je Barcode (Lesereihenfolge)
    all.bin                    alle Barcodes aneinandergehängt
    meta.json                  Format, Position, Länge, Entropie, Zusatzfelder
    pdf_text.txt               Klartext der PDF-Seite (Beschriftung der Barcodes)
und zusammenfassend analysis/REPORT.md (wird bei jedem Lauf neu erzeugt).

Es werden nur selbst erzeugte Barcodes gelesen. Keine echten Zugangsdaten
in ./samples ablegen: die Rohdaten landen im Klartext in ./analysis.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import bz2
import difflib
import hashlib
import itertools
import json
import lzma
import math
import re
import sys
import tempfile
import zlib
from collections import Counter
from pathlib import Path

import pymupdf
import zxingcpp
from PIL import Image

BILD_ENDUNGEN = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".gif", ".webp"}
STANDARD_NADELN = [
    "<wap-provisioningdoc", "<characteristic", "<parm", "<?xml",
    "Wi-Fi", "WiFi", "SSID", "ESSID", "Passphrase", "DataWedge", "{", "function",
]
DPI_STUFEN = (300, 450, 200, 600)


# ---------------------------------------------------------------- Dekodieren

def seiten_laden(pfad: Path, dpi: int) -> list[Image.Image]:
    """PDF-Seiten rendern bzw. Bilddatei laden, jeweils als Graustufenbild."""
    if pfad.suffix.lower() == ".pdf":
        bilder = []
        with pymupdf.open(pfad) as doc:
            for seite in doc:
                pix = seite.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                bilder.append(Image.frombytes("L", (pix.width, pix.height), pix.samples))
        return bilder
    return [Image.open(pfad).convert("L")]


def pdf_text(pfad: Path) -> str:
    if pfad.suffix.lower() != ".pdf":
        return ""
    with pymupdf.open(pfad) as doc:
        return "\n\f\n".join(seite.get_text() for seite in doc)


def lesereihenfolge(codes: list) -> list:
    """Zeilenweise von oben nach unten, in der Zeile von links nach rechts."""
    def kasten(c):
        p = c.position
        xs = [p.top_left.x, p.top_right.x, p.bottom_left.x, p.bottom_right.x]
        ys = [p.top_left.y, p.top_right.y, p.bottom_left.y, p.bottom_right.y]
        return min(xs), min(ys), max(xs), max(ys)

    rest = sorted(codes, key=lambda c: kasten(c)[1])
    zeilen: list[list] = []
    for c in rest:
        x0, y0, x1, y1 = kasten(c)
        if zeilen:
            _, zy0, _, zy1 = kasten(zeilen[-1][0])
            if y0 < zy0 + 0.5 * max(zy1 - zy0, 1):
                zeilen[-1].append(c)
                continue
        zeilen.append([c])
    return [c for z in zeilen for c in sorted(z, key=lambda c: kasten(c)[0])]


def datei_dekodieren(pfad: Path) -> tuple[list[dict], int]:
    """Probiert mehrere Auflösungen und nimmt die mit den meisten Barcodes."""
    bestes: list[dict] = []
    beste_dpi = 0
    for dpi in DPI_STUFEN:
        funde: list[dict] = []
        for nr, bild in enumerate(seiten_laden(pfad, dpi), start=1):
            codes = zxingcpp.read_barcodes(bild, try_denoise=True)
            for c in lesereihenfolge([c for c in codes if c.valid]):
                p = c.position
                funde.append({
                    "seite": nr,
                    "format": str(c.format),
                    "bytes": bytes(c.bytes),
                    "symbology_identifier": c.symbology_identifier,
                    "content_type": str(c.content_type),
                    "ec_level": c.ec_level,
                    "extra": str(getattr(c, "extra", "")),
                    "position": [[q.x, q.y] for q in (p.top_left, p.top_right,
                                                      p.bottom_right, p.bottom_left)],
                })
        if len(funde) > len(bestes):
            bestes, beste_dpi = funde, dpi
        if pfad.suffix.lower() != ".pdf":
            break  # Bilddateien haben eine feste Auflösung
    return bestes, beste_dpi


# ------------------------------------------------------------------- Analyse

def entropie(daten: bytes) -> float:
    if not daten:
        return 0.0
    n = len(daten)
    return -sum(k / n * math.log2(k / n) for k in Counter(daten).values())


def als_text(daten: bytes) -> str:
    try:
        return daten.decode("utf-8")
    except UnicodeDecodeError:
        return daten.decode("latin-1")


def hexdump(daten: bytes) -> str:
    zeilen = []
    for i in range(0, len(daten), 16):
        st = daten[i:i + 16]
        hx = " ".join(f"{b:02x}" for b in st)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in st)
        zeilen.append(f"{i:08x}  {hx:<47}  {asc}")
    return "\n".join(zeilen) + "\n"


def vorschau(daten: bytes, n: int = 60) -> str:
    s = "".join(chr(b) if 32 <= b < 127 else "." for b in daten[:n])
    return s + ("…" if len(daten) > n else "")


def zeichenklasse(daten: bytes) -> str:
    if not daten:
        return "leer"
    druckbar = sum(1 for b in daten if 32 <= b < 127 or b in (9, 10, 13)) / len(daten)
    t = daten.strip()
    if re.fullmatch(rb"[0-9a-fA-F\s]+", t) and len(t) % 2 == 0:
        return "nur Hex-Ziffern"
    if re.fullmatch(rb"[A-Za-z0-9+/\s]+=*", t):
        return "Base64-Alphabet"
    if re.fullmatch(rb"[A-Za-z0-9_\-\s]+=*", t):
        return "Base64url-Alphabet"
    if druckbar == 1:
        return "druckbares ASCII"
    return f"binär/gemischt ({druckbar:.0%} druckbar)"


def base64_versuche(daten: bytes) -> list[tuple[str, bytes]]:
    """Base64-Dekodierung des Ganzen und nach Abschneiden von 1 bis 16 Kopfbytes."""
    erg = []
    for start in range(0, min(17, len(daten))):
        t = re.sub(rb"[\r\n]+", b"", daten[start:])  # Leerzeichen gelten als Trenner
        if len(t) < 16 or not re.fullmatch(rb"[A-Za-z0-9+/_\-]+=*", t):
            continue
        t = t.rstrip(b"=").replace(b"-", b"+").replace(b"_", b"/")
        t = t[:len(t) - (1 if len(t) % 4 == 1 else 0)]
        try:
            erg.append((f"base64 ab Byte {start}", base64.b64decode(t + b"=" * (-len(t) % 4))))
        except (binascii.Error, ValueError):
            pass
        if erg:
            break
    return erg


def entpack_versuche(daten: bytes) -> list[tuple[str, bytes]]:
    """zlib, gzip, rohes Deflate, bz2, lzma an den ersten 64 Positionen."""
    treffer = []
    for off in range(0, min(64, len(daten))):
        st = daten[off:]
        for name, wbits in (("zlib", 15), ("gzip", 31), ("deflate-roh", -15)):
            try:
                d = zlib.decompressobj(wbits)
                aus = d.decompress(st)
                if d.eof and len(aus) >= 16 and len(d.unused_data) <= 8:
                    treffer.append((f"{name} ab Byte {off}", aus))
            except zlib.error:
                pass
        for name, fn in (("bz2", bz2.decompress), ("lzma", lzma.decompress)):
            try:
                aus = fn(st)
                if len(aus) >= 16:
                    treffer.append((f"{name} ab Byte {off}", aus))
            except Exception:
                pass
    return treffer


def nadel_suche(daten: bytes, nadeln: list[str]) -> list[str]:
    funde = []
    for n in nadeln:
        nb = n.encode("utf-8")
        varianten = {
            "Klartext": nb,
            "UTF-16LE": n.encode("utf-16-le"),
            "Hex": nb.hex().encode(),
            "HEX": nb.hex().upper().encode(),
        }
        # Base64 der Nadel in allen drei Ausrichtungen (nur die stabilen Zeichen)
        for versatz in range(3):
            b = base64.b64encode(b"\0" * versatz + nb)
            kern = b[(versatz * 8 + 5) // 6: len(b) - (2 if b.endswith(b"==") else 1 if b.endswith(b"=") else 0) - 1]
            if len(kern) >= 4:
                varianten[f"Base64(+{versatz})"] = kern
        for art, muster in varianten.items():
            pos = daten.find(muster)
            if pos >= 0:
                funde.append(f"`{n}` als {art} bei Byte {pos} ({daten.count(muster)}×)")
    return funde


def gemeinsam_vorn(a: bytes, b: bytes) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def gemeinsam_hinten(a: bytes, b: bytes) -> int:
    return gemeinsam_vorn(a[::-1], b[::-1])


def blob_bericht(name: str, daten: bytes, nadeln: list[str], tiefe: int = 0) -> list[str]:
    """Kennzahlen eines Datenblocks; folgt Base64 und Kompression rekursiv."""
    ein = "  " * tiefe
    z = [f"{ein}- **{name}**: {len(daten)} Byte, Entropie {entropie(daten):.2f} Bit/Byte, "
         f"{zeichenklasse(daten)}, sha256 `{hashlib.sha256(daten).hexdigest()[:12]}`",
         f"{ein}  - Anfang: `{vorschau(daten)}` / hex `{daten[:24].hex(' ')}`"]
    for f in nadel_suche(daten, nadeln):
        z.append(f"{ein}  - Fund: {f}")
    if tiefe < 3:
        for art, aus in base64_versuche(daten) + entpack_versuche(daten)[:3]:
            z += blob_bericht(f"→ {art}", aus, nadeln, tiefe + 1)
    return z


def paar_bericht(na: str, a: bytes, nb: str, b: bytes) -> list[str]:
    z = [f"### {na} ↔ {nb}", ""]
    if a == b:
        return z + ["Identisch.", ""]
    v, h = gemeinsam_vorn(a, b), gemeinsam_hinten(a, b)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    z += [f"- Längen {len(a)} / {len(b)} Byte (Differenz {len(b) - len(a):+d})",
          f"- gemeinsamer Anfang {v} Byte, gemeinsames Ende {h} Byte, Ähnlichkeit {sm.ratio():.1%}",
          "", "| Art | Bereich A | Bereich B | A | B |", "|---|---|---|---|---|"]
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    for art, i1, i2, j1, j2 in ops[:40]:
        z.append(f"| {art} | {i1}–{i2} | {j1}–{j2} | `{vorschau(a[i1:i2], 40)}` | `{vorschau(b[j1:j2], 40)}` |")
    if len(ops) > 40:
        z.append(f"| … | | | {len(ops) - 40} weitere Abweichungen | |")
    return z + [""]


# -------------------------------------------------------------------- Ablauf

def verarbeiten(samples: Path, ziel: Path, nadeln: list[str]) -> int:
    dateien = sorted(p for p in samples.rglob("*")
                     if p.is_file() and p.suffix.lower() in BILD_ENDUNGEN | {".pdf"})
    if not dateien:
        print(f"Keine PDF- oder Bilddateien in {samples}.")
        return 1
    ziel.mkdir(parents=True, exist_ok=True)
    bericht = ["# Automatischer Dekodierbericht", "",
               "Erzeugt von `tools/decode_barcodes.py`. Nicht von Hand bearbeiten; "
               "die Bewertung steht in `docs/FORMAT.md`.", ""]
    gesamt: dict[str, bytes] = {}
    teile: dict[str, list[bytes]] = {}

    for pfad in dateien:
        name = pfad.stem
        codes, dpi = datei_dekodieren(pfad)
        ordner = ziel / name
        ordner.mkdir(parents=True, exist_ok=True)
        alles = b"".join(c["bytes"] for c in codes)
        gesamt[name], teile[name] = alles, [c["bytes"] for c in codes]
        text = pdf_text(pfad)
        if text.strip():
            (ordner / "pdf_text.txt").write_text(text, encoding="utf-8")
        meta = []
        for i, c in enumerate(codes, start=1):
            d = c["bytes"]
            (ordner / f"{i:02d}.bin").write_bytes(d)
            (ordner / f"{i:02d}.txt").write_text(als_text(d), encoding="utf-8", newline="")
            (ordner / f"{i:02d}.hex").write_text(hexdump(d), encoding="ascii")
            meta.append({k: v for k, v in c.items() if k != "bytes"}
                        | {"nr": i, "laenge": len(d), "entropie": round(entropie(d), 3),
                           "sha256": hashlib.sha256(d).hexdigest()})
        (ordner / "all.bin").write_bytes(alles)
        (ordner / "meta.json").write_text(
            json.dumps({"datei": pfad.name, "dpi": dpi, "barcodes": meta},
                       indent=2, ensure_ascii=False), encoding="utf-8")

        print(f"{pfad.name}: {len(codes)} Barcode(s), {len(alles)} Byte")
        bericht += [f"## {pfad.name}", "",
                    f"{len(codes)} Barcode(s) bei {dpi} dpi, Formate: "
                    f"{', '.join(sorted({c['format'] for c in codes})) or '–'}", ""]
        if not codes:
            bericht += ["**Nichts dekodiert.** Bild prüfen (Auflösung, Zuschnitt).", ""]
            continue
        for i, c in enumerate(codes, start=1):
            bericht += blob_bericht(f"Barcode {i} (Seite {c['seite']}, {c['format']}, "
                                    f"Kennung {c['symbology_identifier']})", c["bytes"], nadeln)
        if len(codes) > 1:
            t = teile[name]
            v = min(gemeinsam_vorn(t[0], x) for x in t[1:])
            h = min(gemeinsam_hinten(t[0], x) for x in t[1:])
            bericht += ["", f"Mehrteiler: gemeinsamer Anfang aller Teile {v} Byte "
                        f"(`{vorschau(t[0][:v])}`), gemeinsames Ende {h} Byte.",
                        "Die ersten 16 Byte je Teil (Sequenzfelder?):", ""]
            bericht += [f"    {i:02d}: {x[:16].hex(' ')}  {vorschau(x[:16])}"
                        for i, x in enumerate(t, start=1)]
            bericht += blob_bericht("alle Teile aneinandergehängt", alles, nadeln)
        bericht.append("")

    bericht += ["## Paarvergleiche (aneinandergehängte Nutzdaten)", ""]
    for (na, a), (nb, b) in itertools.combinations(gesamt.items(), 2):
        if a and b:
            bericht += paar_bericht(na, a, nb, b)
    (ziel / "REPORT.md").write_text("\n".join(bericht) + "\n", encoding="utf-8")
    print(f"Bericht: {ziel / 'REPORT.md'}")
    return 0


def selbsttest() -> int:
    """Erzeugt zwei künstliche PDF417-Blätter und prüft den Rundlauf."""
    import numpy as np

    def blatt(pfad: Path, texte: list[bytes]) -> None:
        doc = pymupdf.open()
        seite = doc.new_page()
        for i, t in enumerate(texte):
            code = zxingcpp.create_barcode(t, zxingcpp.BarcodeFormat.PDF417)
            bild = Image.fromarray(np.asarray(zxingcpp.write_barcode_to_image(code, scale=3)))
            tmp = pfad.with_name(f"{pfad.stem}_{i}.png")
            bild.save(tmp)
            hoehe = 500 * bild.height / bild.width
            y = 40 + i * 260
            seite.insert_image(pymupdf.Rect(40, y, 540, y + hoehe), filename=str(tmp))
            tmp.unlink()
        doc.save(pfad)

    with tempfile.TemporaryDirectory() as tmp:
        s, a = Path(tmp) / "samples", Path(tmp) / "analysis"
        s.mkdir()
        soll = {}
        for ssid in ("TEST1", "TEST2"):
            xml = (f'<wap-provisioningdoc><characteristic type="Wi-Fi"><parm name="SSID" '
                   f'value="{ssid}"/></characteristic></wap-provisioningdoc>').encode()
            soll[ssid] = [b"01/02 " + xml[:70], b"02/02 " + base64.b64encode(zlib.compress(xml * 3))]
            blatt(s / f"{ssid}.pdf", soll[ssid])
        verarbeiten(s, a, STANDARD_NADELN + ["TEST1", "TEST2"])
        for ssid, texte in soll.items():
            ist = [(a / ssid / f"{i:02d}.bin").read_bytes() for i in (1, 2)]
            if ist != texte:
                print(f"SELBSTTEST FEHLGESCHLAGEN bei {ssid}")
                return 1
        rep = (a / "REPORT.md").read_text(encoding="utf-8")
        for muss in ("`TEST1` als Klartext", "zlib ab Byte 0", "TEST1 ↔ TEST2"):
            if muss not in rep:
                print(f"SELBSTTEST FEHLGESCHLAGEN: '{muss}' fehlt im Bericht")
                return 1
    print("Selbsttest bestanden.")
    return 0


def main() -> int:
    wurzel = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--samples", type=Path, default=wurzel / "samples")
    ap.add_argument("--ziel", type=Path, default=wurzel / "analysis")
    ap.add_argument("--needle", action="append", default=[],
                    help="zusätzliche Suchbegriffe (SSID, Test-Passwort), mehrfach möglich")
    ap.add_argument("--selbsttest", action="store_true")
    arg = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if arg.selbsttest:
        return selbsttest()
    return verarbeiten(arg.samples, arg.ziel, STANDARD_NADELN + ["TEST1", "TEST2"] + arg.needle)


if __name__ == "__main__":
    sys.exit(main())
