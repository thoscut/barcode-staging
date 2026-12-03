# Vergleichsdaten

Dekodierte Inhalte von Barcode-Blättern eigener Test-Profile und die zugehörigen
XML-Exporte. Enthalten sind nur Test-Zugangsdaten (SSID `TEST1`, Passwort
`TestPasswort123`).

| Dateien | Herkunft |
|---|---|
| `test2.xml`, `test2_*/` | unverändert: Export und Barcode-Inhalte eines Wi-Fi-Profils |
| `test5.xml`, `test5_2.xml`, `test5_*/` | **nachträglich geändert**, siehe unten |

In den `test5`-Daten (DataWedgeMgr, FileMgr, Intent) wurde die Download-Adresse durch
`https://example.com/testfile.test` ersetzt:

- Token-Format (`payload.bin` mit Kopf `74 00`): der Text der Adresse getauscht, sonst
  kein Byte geändert.
- JS-Format (`payload.bin` mit Kopf `74 0a`): entpackt, Adresse getauscht, neu gepackt.
- `01.bin`: Rahmen (Prüfsumme, Base64) mit der ursprünglichen Kennung neu gebaut. Vorher
  geprüft: Derselbe Nachbau ergab für die unveränderten Nutzdaten das Original.
- XML: der im Export verschlüsselte Wert durch die Adresse im Klartext ersetzt.

Die `test5`-Daten belegen damit weiter den Aufbau der drei Bereiche, sind aber keine
unveränderten Originale mehr. Den Rahmen belegen die unveränderten `test2`-Daten.

`payload.bin` = Nutzdaten ab dem Kopf `74 xx`; `01.bin` = Inhalt des Barcodes.
