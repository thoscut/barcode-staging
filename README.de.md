# Barcode-Staging

[English version](README.md)

Erzeugt Einrichtungs-Barcodes für Android-Handscanner Zebra TC26 und TC27: WLAN anlegen
und verbinden, DataWedge-Profil einspielen. Die Barcodes werden von der auf den Geräten
vorinstallierten Staging-App gelesen. Gedacht für kleine Gerätebestände ohne MDM.

Dieses Projekt ist unabhängig und steht in keiner Verbindung zu Zebra Technologies.
Hinweise zu Marken und zur Lizenzlage: [docs/RECHTLICHES.md](docs/RECHTLICHES.md).

## Was es gibt

| Teil | Zweck |
|---|---|
| `wlan_generator.html` | WLAN-Blatt im Browser erzeugen. Eine Datei, offline, ohne Installation. |
| `tools/make_barcodes.py` | Barcodes aus einer Profil-XML erzeugen (Wi-Fi, Intent, Archiv-Download, DataWedge-Import). |
| `tools/decode_barcodes.py`, `reassemble.py`, `dump_tokens.py`, `dump_js.py` | Eigene Barcode-Blätter dekodieren und ansehen. |
| `tools/dw_profil_umbenennen.py` | Umbenannte Kopie eines DataWedge-Profil-Exports erzeugen. |
| `docs/FORMAT.md` | Beschreibung des Barcode-Formats. |
| `docs/GERAETETESTS.md` | Was auf echten Geräten erprobt ist und was nicht. |

## Stand

- Erprobt auf TC26 (Android 11) und TC27 (Android 13): Wi-Fi-Blätter (anlegen und
  verbinden) aus `wlan_generator.html` und aus `make_barcodes.py --format js`.
- Nicht am Gerät erprobt: Intent, Archiv-Download,
  mehrteilige Barcodes. Einzelheiten in [docs/GERAETETESTS.md](docs/GERAETETESTS.md).
- Unterstützt wird nur, was aus eigenen Test-Profilen belegt ist. Alles andere bricht mit
  einer Fehlermeldung ab, statt zu raten.

## Sicherheit

Die Barcodes sind **unverschlüsselt**. Wer ein Blatt fotografiert, kennt das WLAN-Passwort.
Blätter wie Schlüssel behandeln. Verschlüsselte Barcodes kann dieses Projekt weder lesen
noch erzeugen.

## WLAN-Blatt im Browser

`wlan_generator.html` öffnen, SSID und Passwort eingeben, drucken. Die Seite lädt nichts
nach, speichert nichts und sperrt Netzverbindungen per Content-Security-Policy. Sie braucht
einen aktuellen Firefox, Edge oder Chrome.

## Werkzeuge einrichten

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # Linux/macOS: .venv/bin/python
```

## Barcodes aus einer Profil-XML

```
python -I tools/make_barcodes.py profile/wlan_vorlage.xml --format js --ssid MeinNetz --out out/wlan.pdf
python -I tools/make_barcodes.py profile/datawedge_vorlage.xml --format js --out out/datawedge.pdf
```

Die Eingabe hat den Aufbau des MDM-Exports. Das WLAN-Passwort und im Export verschlüsselte
Werte werden beim Lauf abgefragt und nicht gespeichert. `out/` ist von Git ausgenommen,
weil die Blätter Zugangsdaten im Klartext enthalten. `--format js` verwenden; das ältere
Format lehnt Android 13 ab.

## Tests

```
python -I tests/test_generator.py          # Generator gegen dekodierte Vergleichsdaten
python -I tests/test_html_generator.py     # Rechenkern der HTML-Seite (braucht Node.js)
```

Die Vergleichsdaten in `tests/fixtures/` (Herkunft: `tests/fixtures/README.md`) sind
dekodierte Inhalte eigener Test-Profile und
enthalten nur Test-Zugangsdaten.

## Eigene Blätter untersuchen

Eigene Blätter nach `samples/` legen (siehe [samples/README.md](samples/README.md)), dann:

```
python -I tools/decode_barcodes.py
python -I tools/reassemble.py
python -I tools/dump_tokens.py analysis/<sample>/payload.bin
```

`samples/` und `analysis/` sind von Git ausgenommen.

## Fremdanteile

Die PDF417-Mustertabelle in `wlan_generator.html` ist Teil der Norm ISO/IEC 15438 und
wurde der Bibliothek zxing-cpp (Apache-2.0) entnommen, siehe `tools/pdf417_tabelle.py`.

## Lizenz

MIT, siehe [LICENSE](LICENSE). Die Software wird ohne Gewähr bereitgestellt.
