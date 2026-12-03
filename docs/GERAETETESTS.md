# Gerätetests

[English version](en/device-tests.md)

Tests am 27.11.2026, soweit nicht anders angegeben, mit einem TC27 (Android 13) und zwei TC26 (Android 11,
DataWedge 11.3.28). Erzeugt wurden die Blätter mit `tools/make_barcodes.py`.

## Erprobt

| Test | TC26 | TC27 |
|---|---|---|
| Wi-Fi-Blatt im JS-Format, frei gewählte Kennung (Netz anlegen und verbinden, WPA2/WPA3) | ohne Fehler angenommen | ohne Fehler angenommen; Netz mit `wpa2-psk` und `wpa3-sae` gespeichert |
| Wi-Fi-Blatt aus `wlan_generator.html` (eigener PDF417-Encoder, Komprimierung durch den Browser); gemeldet am 03.12.2026 | funktioniert | funktioniert |
| Wi-Fi-Blatt im Token-Format (MX 11.5) | abgelehnt: „The profile uses a newer MX version than is present on the device … DSD version invalid“ | abgelehnt: „You are staging older barcodes/bin. please generate JS barcodes/bin …“ |
| DataWedge-Profil (SQLite-Export, umbenannt) über den Autoimport-Ordner, per ADB abgelegt | übernommen | übernommen (Export aus DataWedge 11.3 in DataWedge 13.0) |
| DataWedge-Profil löschen per Broadcast `com.symbol.datawedge.api.ACTION` mit Extra `DELETE_PROFILE`, per ADB gesendet | gelöscht | – |

Beobachtungen:

- Ein Format (JS) reicht für beide Gerätetypen.
- Ein Import über ein vorhandenes Profil gleichen Namens ließ die Aktionen der erweiterten
  Datenformatierung weg. Deshalb das Profil vor dem Import löschen.
- Direktes `adb push` in `/enterprise/device/settings/datawedge/autoimport/` scheitert auf
  Android 13 an den Dateirechten. Es geht über `/data/local/tmp`, `cp`, `chmod 666` und
  Umbenennen von `.tmp` nach `.db`.

## Nicht erprobt

- Bei `wlan_generator.html` ist nicht festgehalten, mit welchem Browser, welcher
  Verschlüsselungsauswahl und welcher Druckgröße getestet wurde.
- Intent-Broadcast und Archiv-Download (`downloadAndExtract`) per Barcode.
- Mehrteilige Barcodes.
- Passwortwechsel bei gleicher SSID (`Add` auf ein vorhandenes Netz).
- `WPAModePersonal=5` (nur WPA3) im JS-Format.
- Andere Geräte, Android- und MX-Versionen.
