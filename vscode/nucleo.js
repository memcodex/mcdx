// Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
// Logica dell'estensione senza VS Code: dalle proposte di mcdx_mark.py (riga e colonna nel file) alle modifiche del testo.
'use strict';

const VALORI = [
  ['articolo', 'Scheda modello di un elenco (la prima scheda)'],
  ['elenco', 'Contenitore delle schede (tutte le voci)'],
  ['ultimi', 'Contenitore con le ultime voci (home)'],
  ['correlati', 'Contenitore con le voci correlate (pagina di dettaglio)'],
  ['esempio', 'Scheda d\'esempio: sparisce, la sostituiscono le voci vere'],
  ['titolo', 'Titolo'],
  ['sottotitolo', 'Sottotitolo'],
  ['data', 'Data'],
  ['autore', 'Autore (nome)'],
  ['autore-immagine', 'Foto dell\'autore'],
  ['immagine', 'Immagine'],
  ['immagine-sfondo', 'Immagine di sfondo (style="background-image")'],
  ['riassunto', 'Riassunto'],
  ['testo', 'Testo completo (pagina di dettaglio)'],
  ['categoria', 'Categoria'],
  ['categorie', 'Elenco delle categorie (barra laterale)'],
  ['lettura', 'Tempo di lettura'],
  ['link', 'Link alla pagina della voce'],
  ['paginazione', 'Paginazione (sparisce: tutte le voci in una pagina)'],
  ['ricerca', 'Casella di ricerca'],
  ['newsletter', 'Iscrizione alla newsletter'],
  ['modulo:contatti', 'Modulo di contatto'],
  ['commenti', 'Commenti'],
];

// offset (indice nel testo) di riga (da 1) e colonna (da 0), come le dà html.parser di Python
function offsetDi(testo, riga, colonna) {
  let off = 0;
  for (let r = 1; r < riga; r++) {
    const i = testo.indexOf('\n', off);
    if (i < 0) return -1;
    off = i + 1;
  }
  return off + colonna;
}

// inizio del tag "<tag" alla posizione indicata; se il file è cambiato, il più vicino sulla stessa riga
function trovaTag(testo, riga, colonna, tag) {
  const off = offsetDi(testo, riga, colonna);
  if (off < 0) return -1;
  const apre = '<' + tag.toLowerCase();
  const ok = (i) => i >= 0 && testo.substr(i, apre.length).toLowerCase() === apre && /[\s/>]/.test(testo.charAt(i + apre.length));
  if (ok(off)) return off;
  const inizioRiga = offsetDi(testo, riga, 0);
  const fineRiga = testo.indexOf('\n', inizioRiga) < 0 ? testo.length : testo.indexOf('\n', inizioRiga);
  const lr = testo.slice(inizioRiga, fineRiga).toLowerCase();
  let best = -1;
  for (let i = lr.indexOf(apre); i >= 0; i = lr.indexOf(apre, i + 1)) {
    if (ok(inizioRiga + i) && (best < 0 || Math.abs(inizioRiga + i - off) < Math.abs(best - off))) best = inizioRiga + i;
  }
  return best;
}

const esc = (v) => String(v).replace(/&/g, '&amp;').replace(/"/g, '&quot;');

// una proposta → { inizio, fine, testo } da sostituire (fine === inizio: inserimento); null se non si trova più
function modifica(testo, p, valore) {
  const v = valore || p.valore;
  const i = trovaTag(testo, p.riga, p.colonna, p.tag);
  if (i < 0) return null;
  if (p.tipo === 'avvolgi') {   // la data dentro "Posted by … on September 24, 2023": <span data-mcdx="data">
    const chiude = testo.indexOf('>', i);
    const j = testo.indexOf(p.testo, chiude);
    if (chiude < 0 || j < 0) return null;
    return { inizio: j, fine: j + p.testo.length, testo: `<span data-mcdx="${esc(v)}">${p.testo}</span>` };
  }
  const attr = Object.assign({}, p.attributi || { 'data-mcdx': v });
  if (valore) attr['data-mcdx'] = valore;
  const dopo = i + 1 + p.tag.length;
  const fineTag = testo.indexOf('>', dopo);
  const gia = fineTag > 0 ? testo.slice(dopo, fineTag) : '';
  const parti = Object.entries(attr).filter(([k]) => !new RegExp('\\s' + k + '\\s*=').test(gia)).map(([k, x]) => ` ${k}="${esc(x)}"`);
  if (!parti.length) return null;
  return { inizio: dopo, fine: dopo, testo: parti.join('') };
}

// più proposte insieme: modifiche che non si sovrappongono, dall'ultima alla prima
function modifiche(testo, proposte) {
  const out = [];
  for (const p of proposte) {
    const m = modifica(testo, p);
    if (m && !out.some((x) => x.inizio === m.inizio && x.fine === m.fine && x.fine !== x.inizio)) out.push(m);
  }
  return out.sort((a, b) => b.inizio - a.inizio);
}

function applica(testo, mods) {
  let t = testo;
  for (const m of [...mods].sort((a, b) => b.inizio - a.inizio)) t = t.slice(0, m.inizio) + m.testo + t.slice(m.fine);
  return t;
}

// chiave stabile di una proposta (per "ignora"): non dipende dalla riga
const chiave = (file, p) => [file, p.valore, p.tag, (p.anteprima || '').slice(0, 40)].join('|');

module.exports = { VALORI, offsetDi, trovaTag, modifica, modifiche, applica, chiave };
