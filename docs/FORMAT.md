# Barcode-Format

[English version](en/format.md)

Stand 27.11.2026. Grundlage sind dekodierte Inhalte selbst erzeugter Barcode-Blätter
(StageNow 5.23, MX 11.5, nur Test-Zugangsdaten) und einiger öffentlich abrufbarer Blätter
von 2019–2021 ([QUELLEN.md](QUELLEN.md)). Untersucht wurden nur Barcode-Inhalte und die
zugehörigen XML-Exporte, keine Programmdateien. Was nicht belegt ist, steht als „offen“ da.

## Aufbau eines Barcodes

Gilt gleich für PDF417 und Linear (Code 128); nur die Stückgröße unterscheidet sich.

| Feld | Größe | Inhalt |
|---|---|---|
| Präfix | 2 Zeichen | `SN`. Nur in den Blättern von 2026; in denen von 2019–2021 fehlt es samt Prüfsumme. |
| Prüfsumme | 2 Zeichen | Summe aller Zeichen des Base64-Stücks modulo 256; je Halbbyte ein Zeichen `0x30 + n` (also `0`–`9`, `:;<=>?`). |
| Laufende Nummer | 1 Byte | ab 1 |
| Gesamtzahl | 1 Byte | |
| Kennung | 2 Zeichen | In allen Teilen einer Veröffentlichung gleich, von Veröffentlichung zu Veröffentlichung verschieden. Keine Prüfsumme über den Inhalt; ein frei gewählter Wert wird am Gerät angenommen. |
| Base64-Stück | Rest | Die Stücke aller Teile hintereinander bilden einen Strom. |

Stückgrößen: PDF417 496 Zeichen (2019–2021) bzw. 518 Zeichen (2026), Linear 22 Zeichen.

Kennung + Strom zusammen sind gültiges Base64. Dekodiert:

| Offset | Inhalt |
|---|---|
| 0–1 | Kopf: 12 Bit aus der Kennung, dann Halbbyte `e` (in allen untersuchten Blättern) |
| 2 | `74` |
| 3 | `00` = unverschlüsseltes Token-Format, `0a` = JS-Format, `01` und `05` = verschlüsselt |
| 4… | Nutzdaten |

Einzelne Steuer-Barcodes sind reiner Text: `SKIP_SUW_LAUNCH_SN`, `SWITCH_TO_MIN_SUW`.

## JS-Format (Kopf `74 0a`)

Android 13 nimmt nur dieses Format an; das TC26 mit Android 11 nimmt es ebenfalls an.

Nach dem Kopf folgt ein gzip-Strom (Kopffelder `1f 8b 08 00 00 00 00 00 04 00`).
Entpackt ist es lesbarer Text, ein Aufruf je Bereich. Eine MX-Version steht nicht darin.

### Wi-Fi

```
zh("Wi-Fi",'{"zd":{"1":"0","19":"0","11":"0","48":"Add","125":"0",
  "24":{"8":"enable","9":"0","10":"1"},
  "0":{"49":"TEST1","50":"1","53":"2","97":"1","104":"0",
       "176":{"82":"Passphrase","83":"1","89":"TestPasswort123"}}}}');
```

Parameter haben Nummern als Schlüssel, Werte stehen als Text wie im Export. Verschachtelte
Gruppen sind eigene Objekte. Je Ebene stehen erst die Parameter, dann die Gruppen, jeweils
in der Reihenfolge des Exports. Die Passphrase steht im Klartext.

| Schlüssel | Parameter | Belegte Werte |
|---|---|---|
| `1` | UseRegulatory | `0` |
| `19` | UseDiagnosticOptions | `0` |
| `11` | UseAdvancedOptions | `0` |
| `48` | NetworkAction | `Add`, `Connect`, `Disconnect` |
| `125` | UseHotspotOptions | `0` |
| Gruppe `24` | System | |
| `8` | WiFiAction | `enable` |
| `9` | WifiVerbose | `0` |
| `10` | WifiWakeup | `1` |
| Gruppe `0` | network-profile | |
| `49` | SSID | Text |
| `50` | SecurityMode | `1` |
| `53` | WPAModePersonal | `2` = WPA2/WPA3, `5` = WPA3. Reines WPA2 ist nicht belegt. |
| `97` | UseDHCP | `1` |
| `104` | UseProxy | `0` |
| Gruppe `176` | key-details | |
| `82` | KeyType | `Passphrase` |
| `83` | ProtectKey | `1` |
| `89` | Passphrase | Text, im Klartext |

### DataWedgeMgr, FileMgr, Intent

Je Bereich eine andere Schreibweise, mit Parameternamen im Klartext:

```
zvahandler('{"metainfo":{"package":"com.symbol.datawedge","tlc":"DataWedgeMgr"},
            "zvadata":{"ConfigurationFile":"…","AutoImporting":"1","ApiImport":"1"}}');
downloadAndExtract("https://…/archiv.zip","/zielordner");
(function(){var jsi=createIntent();jsi.ActionName="…";jsi.Package="…";jsi.Class="…";
  jsi.Category="…";jsi.putExtraString("name","wert");jsi.putExtraBoolean("name","wert");
  sendBroadcast(jsi)})();
```

- `downloadAndExtract(Quelle, Zielordner)` entspricht im Export FileMgr mit `FileAction=9`.
  Die Adresse steht im Barcode im Klartext, im Export verschlüsselt.
- Belegt ist nur Intent mit `Action=Broadcast`.

**Offen:** Schreibweise von Anführungszeichen, Apostroph, Rückstrich und Nicht-ASCII in
Werten; Stückelung bei mehrteiligen JS-Barcodes; Intent ohne Package und Class; andere
Intent- und FileMgr-Arten.

## Token-Format (Kopf `74 00`)

Älteres Format. Android 13 lehnt es ab; das TC26 verlangt eine MX-Version im Profil, die
nicht neuer ist als die des Geräts.

Folge von Sätzen. Jeder Satz beginnt mit `00 00`, zwei Byte Bereichs-Kennzahl und zwei
Byte MX-Version (`0b 05` = 11.5). Danach Paare aus Token und Wert: Zahlen und Auswahlwerte
als ein Byte, Text mit abschließendem NUL. Verschachtelte Gruppen des Exports werden flach
geschrieben. Das Ende eines Satzes ergibt sich nur aus dem folgenden `00 00`.

Beispiel Wi-Fi, drei Sätze mit Kopf `00 00 0a 17 0b 05`:

```
21 01 22 00 23 01 0b 00 30 00 28 00 65 04 66 "test1" 00 d8 00
21 01 22 00 23 01 0b 00 30 00 28 00 65 01 66 "TEST1" 00 6f 01 72 02 97 02 98 01
      a4 "TestPasswort123" 00 b5 01 bf 00 d8 00
21 01 0b 00 30 00 28 00 65 03 66 "TEST1" 00 d8 00
```

| Token | Parameter (Wi-Fi, Kennzahl `0a 17`) | Werte |
|---|---|---|
| `21` | WiFiAction | `01` = enable |
| `22` | WifiVerbose | `00` |
| `23` | WifiWakeup | `01` |
| `0b` | UseRegulatory | `00` |
| `30` | UseDiagnosticOptions | `00` |
| `28` | UseAdvancedOptions | `00` |
| `65` | NetworkAction | `01` = Add, `03` = Connect, `04` = Disconnect |
| `66` | SSID | Text |
| `6f` | SecurityMode | `01` |
| `72` | WPAModePersonal | `02` = WPA2/WPA3, `05` = WPA3 |
| `97` | KeyType | `02` = Passphrase |
| `98` | ProtectKey | `01` |
| `a4` | Passphrase | Text, im Klartext |
| `b5` | UseDHCP | `01` |
| `bf` | UseProxy | `00` |
| `d8` | UseHotspotOptions | `00` |

Token-Nummern gelten je Bereich:

| Kopf | Bereich, Version | Token → Parameter |
|---|---|---|
| `84 9f 0a 01` | DataWedgeMgr 10.1 | `65` ConfigurationFile (Text), `0a` AutoImporting, `0c` ApiImport |
| `9a 3a 0b 03` | FileMgr 11.3 | `65` FileAction (`09`), `85` ArchiveTargetPathAndFolderName (Text), `7d` ArchiveSourceURI (Text) |
| `c0 38 0a 05` | Intent 10.5 | `01` Action (`01` = StartActivity, `03` = Broadcast), `02` ActionName, `03` Package, `04` Class, `06` Uri, `07` File, `09` Category (alle Text) |
| | Intent, Extra | `e9 03` ExtraName, `ea 03` ExtraType, `eb 03` ExtraValue |
| | Intent, Extra1 | `f3 03` Extra1Name, `f4 03` Extra1Type, `f5 03` Extra1Value |

Die Extra-Token sind zwei Byte lang (als 16-Bit-Zahl 1001–1003 und 1011–1013). Woran ein
Leser erkennt, dass ein Token zwei Byte hat, ist offen. Der Extra-Typ steht als Text
(`char`, `boolean`, `string`).

In den öffentlichen Blättern von 2019–2021 kommen weitere Bereiche vor (Kopf
`00 00 05 d0 08 03` bzw. `… 0a 00`), die hier nicht zugeordnet sind.

## Verschlüsselte Nutzdaten (Kopf `74 01`, `74 05`)

Nicht untersucht und nicht angegriffen. Beobachtet wurde nur: kein Klartext, hohe
Entropie, 384 Byte für 112 Byte Klartext (2026). Dieses Projekt liest und erzeugt keine
verschlüsselten Barcodes.

## Vergleiche, auf denen die Beschreibung beruht

| Vergleich | Ergebnis |
|---|---|
| Dasselbe Profil zweimal veröffentlicht | nur die Kennung verschieden, Nutzdaten identisch |
| Unverschlüsselt ↔ verschlüsselt | Rahmen gleich, Byte 3 `00` → `05`, Nutzdaten 112 → 384 Byte |
| PDF417 ↔ Linear (selbes Blatt) | identische Nutzdaten, nur andere Stückelung |
| Andere SSID und WPA3 statt WPA2/WPA3 | nur SSID-Text und Wert von WPAModePersonal ändern sich |
| Nachbau | Der Generator erzeugt aus den Export-XML Barcode-Inhalte, die mit den Vorlagen Byte für Byte (Token-Format) bzw. im entpackten Text (JS-Format) übereinstimmen: `tests/test_generator.py`. |
