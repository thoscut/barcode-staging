// Hilfsprogramm für tools/test_html_generator.py: führt den Rechenkern von
// wlan_generator.html in Node aus (ohne Oberfläche) und gibt Ergebnisse als JSON aus.
// Aufruf: node tools/html_kern.js <wlan_generator.html> <faelle.json>
"use strict";
const fs = require("fs");

const html = fs.readFileSync(process.argv[2], "utf8");
const skript = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const modul = { exports: {} };
new Function("module", skript)(modul);
const k = modul.exports;
const hex = s => Buffer.from(s, "latin1").toString("hex");

(async () => {
  const aus = [];
  for (const fall of JSON.parse(fs.readFileSync(process.argv[3], "utf8"))) {
    try {
      if (fall.roh !== undefined) {           // beliebige Bytes direkt als Barcode
        const inhalt = Buffer.from(fall.roh, "hex").toString("latin1");
        aus.push({ inhalte: [fall.roh], matrizen: [k.matrix(inhalt)] });
        continue;
      }
      const text = k.profilText(fall.ssid, fall.pass, fall.modus);
      const nutz = await k.nutzdaten(text);
      const inhalte = k.teile(nutz, fall.kennung || k.zufallsKennung());
      aus.push({ text, nutz: Buffer.from(nutz).toString("hex"), inhalte: inhalte.map(hex),
                 matrizen: inhalte.map(k.matrix), zurueck: await k.zurueck(inhalte) });
    } catch (f) {
      aus.push({ fehler: f.message, eingabefehler: f instanceof k.Eingabefehler });
    }
  }
  process.stdout.write(JSON.stringify(aus));
})();
