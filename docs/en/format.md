# Barcode format

[Deutsche Fassung](../FORMAT.md)

As of 27 Nov 2026. Based on decoded contents of self-made barcode sheets (StageNow 5.23,
MX 11.5, test credentials only) and a few publicly available sheets from 2019–2021
([sources.md](sources.md)). Only barcode contents and the matching XML exports were
examined, no program files. Whatever is not evidenced is marked as "open".

## Structure of a barcode

The same for PDF417 and linear (Code 128); only the chunk size differs.

| Field | Size | Content |
|---|---|---|
| Prefix | 2 characters | `SN`. Only in the 2026 sheets; in those from 2019–2021 it is missing together with the checksum. |
| Checksum | 2 characters | Sum of all characters of the Base64 chunk modulo 256; one character `0x30 + n` per nibble (i.e. `0`–`9`, `:;<=>?`). |
| Sequence number | 1 byte | starting at 1 |
| Total count | 1 byte | |
| Identifier | 2 characters | The same in all parts of one publication, different from publication to publication. Not a checksum over the content; a freely chosen value is accepted by the device. |
| Base64 chunk | rest | The chunks of all parts in sequence form one stream. |

Chunk sizes: PDF417 496 characters (2019–2021) or 518 characters (2026), linear 22 characters.

Identifier + stream together are valid Base64. Decoded:

| Offset | Content |
|---|---|
| 0–1 | Header: 12 bits from the identifier, then nibble `e` (in all sheets examined) |
| 2 | `74` |
| 3 | `00` = unencrypted token format, `0a` = JS format, `01` and `05` = encrypted |
| 4… | Payload |

Some control barcodes are plain text: `SKIP_SUW_LAUNCH_SN`, `SWITCH_TO_MIN_SUW`.

## JS format (header `74 0a`)

Android 13 accepts only this format; the TC26 with Android 11 accepts it as well.

The header is followed by a gzip stream (header fields `1f 8b 08 00 00 00 00 00 04 00`).
Unpacked it is readable text, one call per section. It contains no MX version.

### Wi-Fi

```
zh("Wi-Fi",'{"zd":{"1":"0","19":"0","11":"0","48":"Add","125":"0",
  "24":{"8":"enable","9":"0","10":"1"},
  "0":{"49":"TEST1","50":"1","53":"2","97":"1","104":"0",
       "176":{"82":"Passphrase","83":"1","89":"TestPasswort123"}}}}');
```

Parameters have numbers as keys, values are text as in the export. Nested groups are
objects of their own. On each level the parameters come first, then the groups, each in
the order of the export. The passphrase is in plain text.

| Key | Parameter | Evidenced values |
|---|---|---|
| `1` | UseRegulatory | `0` |
| `19` | UseDiagnosticOptions | `0` |
| `11` | UseAdvancedOptions | `0` |
| `48` | NetworkAction | `Add`, `Connect`, `Disconnect` |
| `125` | UseHotspotOptions | `0` |
| Group `24` | System | |
| `8` | WiFiAction | `enable` |
| `9` | WifiVerbose | `0` |
| `10` | WifiWakeup | `1` |
| Group `0` | network-profile | |
| `49` | SSID | text |
| `50` | SecurityMode | `1` |
| `53` | WPAModePersonal | `2` = WPA2/WPA3, `5` = WPA3. Pure WPA2 is not evidenced. |
| `97` | UseDHCP | `1` |
| `104` | UseProxy | `0` |
| Group `176` | key-details | |
| `82` | KeyType | `Passphrase` |
| `83` | ProtectKey | `1` |
| `89` | Passphrase | text, in plain text |

### DataWedgeMgr, FileMgr, Intent

A different notation per section, with parameter names in plain text:

```
zvahandler('{"metainfo":{"package":"com.symbol.datawedge","tlc":"DataWedgeMgr"},
            "zvadata":{"ConfigurationFile":"…","AutoImporting":"1","ApiImport":"1"}}');
downloadAndExtract("https://…/archive.zip","/targetfolder");
(function(){var jsi=createIntent();jsi.ActionName="…";jsi.Package="…";jsi.Class="…";
  jsi.Category="…";jsi.putExtraString("name","value");jsi.putExtraBoolean("name","value");
  sendBroadcast(jsi)})();
```

- `downloadAndExtract(source, target folder)` corresponds to FileMgr with `FileAction=9`
  in the export. The address is in plain text in the barcode, encrypted in the export.
- Only Intent with `Action=Broadcast` is evidenced.

**Open:** notation of double quote, apostrophe, backslash and non-ASCII in values;
chunking of multi-part JS barcodes; Intent without Package and Class; other kinds of
Intent and FileMgr actions.

## Token format (header `74 00`)

Older format. Android 13 rejects it; the TC26 requires an MX version in the profile that
is not newer than that of the device.

A sequence of records. Each record starts with `00 00`, two bytes of section code and two
bytes of MX version (`0b 05` = 11.5). Then pairs of token and value: numbers and choice
values as one byte, text with a terminating NUL. Nested groups of the export are written
flat. The end of a record follows only from the next `00 00`.

Example Wi-Fi, three records with header `00 00 0a 17 0b 05`:

```
21 01 22 00 23 01 0b 00 30 00 28 00 65 04 66 "test1" 00 d8 00
21 01 22 00 23 01 0b 00 30 00 28 00 65 01 66 "TEST1" 00 6f 01 72 02 97 02 98 01
      a4 "TestPasswort123" 00 b5 01 bf 00 d8 00
21 01 0b 00 30 00 28 00 65 03 66 "TEST1" 00 d8 00
```

| Token | Parameter (Wi-Fi, code `0a 17`) | Values |
|---|---|---|
| `21` | WiFiAction | `01` = enable |
| `22` | WifiVerbose | `00` |
| `23` | WifiWakeup | `01` |
| `0b` | UseRegulatory | `00` |
| `30` | UseDiagnosticOptions | `00` |
| `28` | UseAdvancedOptions | `00` |
| `65` | NetworkAction | `01` = Add, `03` = Connect, `04` = Disconnect |
| `66` | SSID | text |
| `6f` | SecurityMode | `01` |
| `72` | WPAModePersonal | `02` = WPA2/WPA3, `05` = WPA3 |
| `97` | KeyType | `02` = Passphrase |
| `98` | ProtectKey | `01` |
| `a4` | Passphrase | text, in plain text |
| `b5` | UseDHCP | `01` |
| `bf` | UseProxy | `00` |
| `d8` | UseHotspotOptions | `00` |

Token numbers are valid per section:

| Header | Section, version | Token → parameter |
|---|---|---|
| `84 9f 0a 01` | DataWedgeMgr 10.1 | `65` ConfigurationFile (text), `0a` AutoImporting, `0c` ApiImport |
| `9a 3a 0b 03` | FileMgr 11.3 | `65` FileAction (`09`), `85` ArchiveTargetPathAndFolderName (text), `7d` ArchiveSourceURI (text) |
| `c0 38 0a 05` | Intent 10.5 | `01` Action (`01` = StartActivity, `03` = Broadcast), `02` ActionName, `03` Package, `04` Class, `06` Uri, `07` File, `09` Category (all text) |
| | Intent, Extra | `e9 03` ExtraName, `ea 03` ExtraType, `eb 03` ExtraValue |
| | Intent, Extra1 | `f3 03` Extra1Name, `f4 03` Extra1Type, `f5 03` Extra1Value |

The Extra tokens are two bytes long (as a 16-bit number 1001–1003 and 1011–1013). How a
reader recognises that a token has two bytes is open. The Extra type is stored as text
(`char`, `boolean`, `string`).

The public sheets from 2019–2021 contain further sections (header `00 00 05 d0 08 03` or
`… 0a 00`) that are not mapped here.

## Encrypted payload (header `74 01`, `74 05`)

Not examined and not attacked. Only observed: no plain text, high entropy, 384 bytes for
112 bytes of plain text (2026). This project neither reads nor creates encrypted barcodes.

## Comparisons the description is based on

| Comparison | Result |
|---|---|
| Same profile published twice | only the identifier differs, payload identical |
| Unencrypted ↔ encrypted | same frame, byte 3 `00` → `05`, payload 112 → 384 bytes |
| PDF417 ↔ linear (same sheet) | identical payload, only different chunking |
| Different SSID and WPA3 instead of WPA2/WPA3 | only the SSID text and the value of WPAModePersonal change |
| Reconstruction | From the export XML the generator produces barcode contents that match the originals byte for byte (token format) or in the unpacked text (JS format): `tests/test_generator.py`. For the reference data see `tests/fixtures/README.md`. |
