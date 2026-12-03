"""Erzeugt aus einem DataWedge-Profilexport eine Kopie mit anderem Profilnamen.

Die Quelle wird nur gelesen. In der Kopie wird genau ein Feld geändert
(Tabelle profiles, Spalte name); alles andere bleibt Byte für Byte der Inhalt
des Exports. Zusätzlich entsteht eine ZIP mit der Datei im Wurzelverzeichnis,
passend für den Archiv-Download in den Autoimport-Ordner.

Aufruf:
    python -I tools/dw_profil_umbenennen.py <quelle.db> <NeuerName> <zielordner>
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
import zipfile
from pathlib import Path


def inhalt(db: sqlite3.Connection) -> dict[str, list]:
    tabellen = [r[0] for r in db.execute(
        "select name from sqlite_master where type='table' order by name")]
    return {t: db.execute(f'select * from "{t}" order by 1').fetchall() for t in tabellen}


def main() -> int:
    quelle, neu, ziel = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    if not neu.isascii() or not neu.replace("_", "").isalnum():
        print("Profilname: nur Buchstaben, Ziffern und Unterstrich.")
        return 1
    datei = ziel / f"dwprofile_{neu}.db"
    if datei.exists():
        print(f"{datei} existiert schon; nicht überschrieben.")
        return 1
    ziel.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(quelle, datei)

    alt = sqlite3.connect(f"file:{quelle.as_posix()}?mode=ro", uri=True)
    vorher = inhalt(alt)
    alt.close()
    if len(vorher["profiles"]) != 1:
        print("Erwartet genau ein Profil in der Exportdatei.")
        datei.unlink()
        return 1

    db = sqlite3.connect(datei)
    db.execute("update profiles set name = ?", (neu,))
    db.commit()
    nachher = inhalt(db)
    ok = db.execute("pragma integrity_check").fetchone()[0]
    db.close()

    abweichend = [t for t in vorher if vorher[t] != nachher[t]]
    print(f"Profilname: {vorher['profiles'][0][1]!r} → {nachher['profiles'][0][1]!r}")
    print(f"Geänderte Tabellen: {abweichend}; Integritätsprüfung: {ok}")
    if abweichend != ["profiles"] or ok != "ok":
        print("Unerwartete Abweichung, Datei verworfen.")
        datei.unlink()
        return 1
    with zipfile.ZipFile(ziel / f"dwprofile_{neu}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(datei, datei.name)
    print(f"Geschrieben: {datei} und {datei.with_suffix('.zip').name}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
