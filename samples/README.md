# Samples

Hier eigene Barcode-Blätter ablegen (PDF oder Bild), **nur mit Test-Zugangsdaten**.
Der Ordner ist bis auf diese Datei von Git ausgenommen; `tools/decode_barcodes.py`
schreibt die Inhalte im Klartext nach `analysis/`.

Aussagekräftig sind Paare, die sich in genau einer Einstellung unterscheiden:

- dasselbe Profil zweimal veröffentlicht (zeigt Zufalls- oder Zeitanteile),
- nur die SSID oder nur das Passwort geändert,
- dasselbe Profil im alten und im JS-Format,
- dazu der XML-Export des Profils („Export for MDM“), um Parameter zuzuordnen.

Verschlüsselte Blätter lassen sich nicht auswerten.
