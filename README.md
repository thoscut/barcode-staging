# Barcode-Staging

[Deutsche Fassung](README.de.md)

Generates setup barcodes for Zebra TC26 and TC27 Android handheld scanners: add and
connect a Wi-Fi network, import a DataWedge profile. The barcodes are read by the staging
app preinstalled on the devices. Intended for small device fleets without an MDM.

This project is independent and not affiliated with Zebra Technologies. Notes on
trademarks and licensing (German): [docs/RECHTLICHES.md](docs/RECHTLICHES.md).

The user interface, code comments and documentation are in German.

## Contents

| Part | Purpose |
|---|---|
| `wlan_generator.html` | Create a Wi-Fi sheet in the browser. One file, offline, nothing to install. |
| `tools/make_barcodes.py` | Generate barcodes from a profile XML (Wi-Fi, intent, archive download, DataWedge import). |
| `tools/decode_barcodes.py`, `reassemble.py`, `dump_tokens.py`, `dump_js.py` | Decode and inspect your own barcode sheets. |
| `tools/dw_profil_umbenennen.py` | Create a renamed copy of a DataWedge profile export. |
| `docs/FORMAT.md` | Description of the barcode format. |
| `docs/GERAETETESTS.md` | What has been tried on real devices and what has not. |

## Status

- Tried on TC26 (Android 11) and TC27 (Android 13): Wi-Fi sheets (add and connect) from
  `wlan_generator.html` and from `make_barcodes.py --format js`.
- Not tried on a device: intent, archive download, multi-part barcodes. Details in
  [docs/GERAETETESTS.md](docs/GERAETETESTS.md).
- Only what is evidenced by our own test profiles is supported. Anything else stops with
  an error message instead of guessing.

## Security

The barcodes are **unencrypted**. Anyone who photographs a sheet knows the Wi-Fi password.
Treat sheets like keys. This project can neither read nor create encrypted barcodes.

## Wi-Fi sheet in the browser

Open `wlan_generator.html`, enter SSID and password, print. The page loads nothing,
stores nothing and blocks network connections via Content-Security-Policy. It needs a
current Firefox, Edge or Chrome.

## Setting up the tools

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # Linux/macOS: .venv/bin/python
```

## Barcodes from a profile XML

```
python -I tools/make_barcodes.py profile/wlan_vorlage.xml --format js --ssid MyNetwork --out out/wlan.pdf
python -I tools/make_barcodes.py profile/datawedge_vorlage.xml --format js --out out/datawedge.pdf
```

The input has the structure of the MDM export. The Wi-Fi password and values that are
encrypted in the export are asked for at run time and not stored. `out/` is excluded from
Git because the sheets contain credentials in plain text. Use `--format js`; Android 13
rejects the older format.

## Tests

```
python -I tests/test_generator.py          # generator against decoded reference data
python -I tests/test_html_generator.py     # computing core of the HTML page (needs Node.js)
```

The reference data in `tests/fixtures/` (origin: `tests/fixtures/README.md`) are decoded
contents of our own test profiles and contain test credentials only.

## Inspecting your own sheets

Put your own sheets into `samples/` (see [samples/README.md](samples/README.md)), then:

```
python -I tools/decode_barcodes.py
python -I tools/reassemble.py
python -I tools/dump_tokens.py analysis/<sample>/payload.bin
```

`samples/` and `analysis/` are excluded from Git.

## Third-party parts

The PDF417 pattern table in `wlan_generator.html` is part of the ISO/IEC 15438 standard
and was taken from the zxing-cpp library (Apache-2.0), see `tools/pdf417_tabelle.py`.

## License

MIT, see [LICENSE](LICENSE). The software is provided without warranty.
