# Device tests

[Deutsche Fassung](../GERAETETESTS.md)

Tests on 27 Nov 2026 unless stated otherwise, with one TC27 (Android 13) and two TC26
(Android 11, DataWedge 11.3.28). The sheets were created with `tools/make_barcodes.py`.

## Tried

| Test | TC26 | TC27 |
|---|---|---|
| Wi-Fi sheet in JS format, freely chosen identifier (add and connect network, WPA2/WPA3) | accepted without error | accepted without error; network stored with `wpa2-psk` and `wpa3-sae` |
| Wi-Fi sheet from `wlan_generator.html` (own PDF417 encoder, compression by the browser); reported on 3 Dec 2026 | works | works |
| Wi-Fi sheet in token format (MX 11.5) | rejected: "The profile uses a newer MX version than is present on the device … DSD version invalid" | rejected: "You are staging older barcodes/bin. please generate JS barcodes/bin …" |
| DataWedge profile (SQLite export, renamed) via the auto-import folder, placed by ADB | imported | imported (export from DataWedge 11.3 into DataWedge 13.0) |
| Delete a DataWedge profile by broadcast `com.symbol.datawedge.api.ACTION` with extra `DELETE_PROFILE`, sent by ADB | deleted | – |

Observations:

- One format (JS) is enough for both device types.
- An import over an existing profile of the same name dropped the actions of the advanced
  data formatting. So delete the profile before importing.
- A direct `adb push` into `/enterprise/device/settings/datawedge/autoimport/` fails on
  Android 13 because of file permissions. It works via `/data/local/tmp`, `cp`,
  `chmod 666` and renaming from `.tmp` to `.db`.

## Not tried

- For `wlan_generator.html` it was not recorded which browser, which encryption choice
  and which print size were used in the test.
- Intent broadcast and archive download (`downloadAndExtract`) by barcode.
- Multi-part barcodes.
- Changing the password of an existing SSID (`Add` on a network that already exists).
- `WPAModePersonal=5` (WPA3 only) in JS format.
- Other devices, Android and MX versions.
