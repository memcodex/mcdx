// Prova: le proposte applicate al file originale danno le stesse marcature della copia di mcdx sg mark.
//   node test/nucleo.test.js <cartella-template>   (serve python3 con bs4)
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), { execFileSync } = require('child_process');
const n = require('../nucleo');
const sg = path.join(__dirname, '..', 'sg');
const src = process.argv[2];
if (!src) { console.error('Uso: node test/nucleo.test.js <cartella-template>'); process.exit(2); }
let errori = 0;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mcdx-vscode-'));
for (const f of fs.readdirSync(src).filter((x) => x.endsWith('.html'))) {
  fs.copyFileSync(path.join(src, f), path.join(tmp, f));
}
const marcate = path.join(tmp, 'marcato');
execFileSync('python3', [path.join(sg, 'mcdx_mark.py'), tmp, marcate], { stdio: 'ignore' });
const conta = `
import sys, json
from bs4 import BeautifulSoup
s = BeautifulSoup(open(sys.argv[1], encoding="utf-8").read(), "html.parser")
print(json.dumps(sorted("%s=%s" % (k, v) for e in s.find_all(True) for k, v in e.attrs.items() if k.startswith("data-mcdx"))))`;
for (const f of fs.readdirSync(tmp).filter((x) => x.endsWith('.html'))) {
  const file = path.join(tmp, f);
  const d = JSON.parse(execFileSync('python3', [path.join(sg, 'mcdx_mark.py'), '--json', file]).toString());
  const testo = fs.readFileSync(file, 'utf8');
  const mods = n.modifiche(testo, d.proposte);
  const perse = d.proposte.length - mods.length;
  const nuovo = n.applica(testo, mods);
  const prova = path.join(tmp, 'prova-' + f);
  fs.writeFileSync(prova, nuovo);
  const a = execFileSync('python3', ['-c', conta, prova]).toString();
  const b = fs.existsSync(path.join(marcate, f)) ? execFileSync('python3', ['-c', conta, path.join(marcate, f)]).toString() : a;   // nomi con spazi: mark non li copia
  const ok = a === b && perse === 0;
  if (!ok) errori++;
  console.log(`${ok ? 'ok ' : 'NO '} ${f}: ${d.proposte.length} proposte, ${mods.length} modifiche${a === b ? '' : ' — marcature diverse dalla copia di mcdx sg mark'}`);
  // dopo l'applicazione non restano proposte (le marcature ci sono già)
  fs.copyFileSync(prova, file);
  const d2 = JSON.parse(execFileSync('python3', [path.join(sg, 'mcdx_mark.py'), '--json', file]).toString());
  const rest = d2.proposte.filter((p) => p.valore !== 'esempio' || !p.attributi);
  if (rest.length) { errori++; console.log(`NO  ${f}: dopo l'applicazione restano ${rest.length} proposte`); }
}
// modifica con un valore scelto a mano, e file cambiato (riga spostata)
const t = '<div>\n  <h2 class="x">Ciao</h2>\n</div>\n';
const m = n.modifica(t, { tipo: 'attributi', valore: 'titolo', riga: 2, colonna: 2, tag: 'h2' }, 'sottotitolo');
if (n.applica(t, [m]) !== '<div>\n  <h2 data-mcdx="sottotitolo" class="x">Ciao</h2>\n</div>\n') { errori++; console.log('NO  valore scelto a mano'); }
const t2 = '<div>\n    <h2 class="x">Ciao</h2>\n</div>\n';
if (!n.modifica(t2, { tipo: 'attributi', valore: 'titolo', riga: 2, colonna: 2, tag: 'h2' })) { errori++; console.log('NO  tag spostato sulla riga'); }
console.log(errori ? `${errori} errori` : 'tutto ok');
process.exit(errori ? 1 : 0);
