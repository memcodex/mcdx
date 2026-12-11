// PDF della documentazione, rigenerati a ogni build (npm run build):
//   dist/pdf/mcdx-guide-en.pdf, mcdx-guida-it.pdf  — tutte le pagine, nell'ordine del menu
//   dist/pdf/mcdx-cheat-sheet-en.pdf, mcdx-cheat-sheet-it.pdf
// Serve un browser Chromium già installato (Chrome, Edge, Chromium): se manca, i PDF si saltano.
// Percorso a mano: MCDX_CHROME=/percorso/del/browser npm run build
import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { parse } from 'node-html-parser';

const DIST = path.resolve('dist');
const OUT = path.join(DIST, 'pdf');

function trovaBrowser() {
  const cand = [process.env.MCDX_CHROME, process.env.CHROME_PATH];
  if (process.platform === 'win32') {
    for (const base of [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA]) {
      if (!base) continue;
      cand.push(path.join(base, 'Google/Chrome/Application/chrome.exe'), path.join(base, 'Microsoft/Edge/Application/msedge.exe'));
    }
  } else if (process.platform === 'darwin') {
    cand.push('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', '/Applications/Chromium.app/Contents/MacOS/Chromium');
  } else {
    for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge']) {
      try { cand.push(execSync(`command -v ${n}`, { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()); } catch {}
    }
  }
  return cand.find((p) => p && fs.existsSync(p));
}

// pagine nell'ordine del menu laterale, con il nome del gruppo
function ordine(paginaQualsiasi) {
  const root = parse(fs.readFileSync(paginaQualsiasi, 'utf8'));
  const side = root.querySelector('.sidebar-content');
  const voci = []; let gruppo = '';
  (function giro(n) {
    for (const c of n.childNodes) {
      if (c.nodeType !== 1) continue;
      if (c.classList?.contains('group-label')) { gruppo = c.text.trim(); continue; }
      if (c.tagName === 'A' && c.getAttribute('href')?.startsWith('/')) { voci.push({ gruppo, href: c.getAttribute('href') }); continue; }
      giro(c);
    }
  })(side);
  return voci;
}

function file(href) { return path.join(DIST, decodeURIComponent(href), 'index.html'); }

function contenuto(href) {
  const root = parse(fs.readFileSync(file(href), 'utf8'));
  const titolo = root.querySelector('main h1')?.text.trim() || href;
  const corpo = root.querySelector('main .sl-markdown-content');
  corpo?.querySelectorAll('.sl-anchor-link, .copy, button').forEach((e) => e.remove());
  // link interni → ancore nel PDF
  corpo?.querySelectorAll('a[href^="/"]').forEach((a) => {
    const h = a.getAttribute('href').split('#')[0];
    a.setAttribute('href', '#p' + h.replace(/[^a-z0-9]+/gi, '-'));
  });
  return { titolo, html: corpo ? corpo.innerHTML : '' };
}

function fogli(pagina) {
  const root = parse(fs.readFileSync(pagina, 'utf8'));
  return root.querySelectorAll('link[rel="stylesheet"]').filter((l) => l.getAttribute('media') !== 'print')
    .map((l) => `<link rel="stylesheet" href="..${l.getAttribute('href')}">`).join('\n');
}

const STILE = `
@font-face { font-family: 'Questrial'; src: url('../fonts/questrial.woff2') format('woff2'); }
@page { size: A4; margin: 18mm 16mm 20mm; }
html, body { background: #fff !important; }
body { font-family: 'Questrial', system-ui, sans-serif; color: #141414; font-size: 10.5pt; }
.copertina { height: 240mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.copertina h1 { font-size: 40pt; font-weight: 400; margin: 0; }
.copertina p { font-size: 14pt; color: #555; }
.indice { page-break-after: always; } .indice ol { columns: 2; font-size: 10pt; } .indice h3 { margin-top: 1em; }
.parte { page-break-before: always; font-size: 26pt; font-weight: 400; border-bottom: 2px solid #141414; padding-bottom: 4mm; }
.pagina { page-break-before: always; } .parte + .pagina { page-break-before: avoid; }
.pagina > h1 { font-size: 20pt; font-weight: 400; margin-bottom: 6mm; }
.sl-markdown-content table { display: table !important; width: 100% !important; font-size: 9pt; page-break-inside: auto; }
.sl-markdown-content td code { white-space: nowrap; } tr { page-break-inside: avoid; }
pre, .expressive-code { page-break-inside: avoid; white-space: pre-wrap; }
.solo .pagina { page-break-before: avoid; } .solo { font-size: 9pt; } .solo .sl-markdown-content table { font-size: 8pt; } .solo .sl-markdown-content td, .solo .sl-markdown-content th { padding: 1.2mm 2mm; }
.solo .sl-markdown-content td code { white-space: normal; font-size: 7.5pt; } .solo .sl-markdown-content h2 { font-size: 13pt; margin-top: 5mm; }
`;

function documento({ lang, titolo, sottotitolo, voci, solo, fogliCss }) {
  let indice = '', corpo = '', gruppo = null;
  for (const v of voci) {
    const { titolo: t, html } = contenuto(v.href);
    const id = 'p' + v.href.replace(/[^a-z0-9]+/gi, '-');
    if (!solo && v.gruppo !== gruppo) {
      gruppo = v.gruppo;
      indice += `${indice ? '</ol>' : ''}<h3>${gruppo}</h3><ol>`;
      corpo += `<h1 class="parte">${gruppo}</h1>`;
    }
    if (!solo) indice += `<li><a href="#${id}">${t}</a></li>`;
    corpo += `<section class="pagina" id="${id}"><h1>${t}</h1><div class="sl-markdown-content">${html}</div></section>`;
  }
  const testa = solo ? `<p style="color:#555">${sottotitolo}</p>`
    : `<div class="copertina"><h1>${titolo}</h1><p>${sottotitolo}</p></div><div class="indice"><h2>${lang === 'it' ? 'Indice' : 'Contents'}</h2>${indice}</ol></div>`;
  return `<!doctype html><html lang="${lang}" data-theme="light"><head><meta charset="utf-8"><title>${titolo}</title>
${fogliCss}<style>${STILE}</style></head><body class="${solo ? 'solo' : ''}"><main>${testa}${corpo}</main></body></html>`;
}

const browserPath = trovaBrowser();
if (!browserPath) {
  console.warn('[pdf] Nessun browser Chromium trovato (Chrome, Edge, Chromium): PDF non generati. Indica il percorso con MCDX_CHROME.');
  process.exit(0);
}
const { default: puppeteer } = await import('puppeteer-core');
fs.mkdirSync(OUT, { recursive: true });
const browser = await puppeteer.launch({ executablePath: browserPath, headless: true, args: ['--no-sandbox', '--allow-file-access-from-files'] });
const data = new Date().toISOString().slice(0, 10);
const lavori = [
  { lang: 'en', base: '', guida: 'mcdx-guide-en.pdf', foglio: 'mcdx-cheat-sheet-en.pdf', titolo: 'MCDX JAM Suite', sotto: `Documentation · ${data}` },
  { lang: 'it', base: '/it', guida: 'mcdx-guida-it.pdf', foglio: 'mcdx-cheat-sheet-it.pdf', titolo: 'MCDX JAM Suite', sotto: `Documentazione · ${data}` },
];
try {
  for (const l of lavori) {
    const intro = file(`${l.base}/start/introduction/`);
    const voci = ordine(intro).filter((v) => !v.href.includes('/pdf/'));
    const fogliCss = fogli(intro);
    for (const [nome, opz] of [
      [l.guida, { voci, solo: false, titolo: l.titolo, sottotitolo: l.sotto }],
      [l.foglio, { voci: [{ gruppo: '', href: `${l.base}/reference/cheat-sheet/` }], solo: true, titolo: 'MCDX cheat sheet', sottotitolo: `MCDX JAM Suite · ${data}` }],
    ]) {
      const tmp = path.join(OUT, `_${nome}.html`);
      fs.writeFileSync(tmp, documento({ lang: l.lang, fogliCss, ...opz }));
      const page = await browser.newPage();
      await page.goto(pathToFileURL(tmp).href, { waitUntil: 'load' });
      await page.evaluate(() => document.fonts.ready);
      await page.pdf({
        path: path.join(OUT, nome), format: 'A4', printBackground: true, displayHeaderFooter: true,
        headerTemplate: '<span></span>',
        footerTemplate: `<div style="font-size:8px;width:100%;text-align:center;color:#777">${opz.titolo} · <span class="pageNumber"></span> / <span class="totalPages"></span></div>`,
        margin: { top: '18mm', bottom: '20mm', left: '16mm', right: '16mm' },
      });
      await page.close();
      fs.rmSync(tmp);
      console.log(`[pdf] ${nome} (${Math.round(fs.statSync(path.join(OUT, nome)).size / 1024)} KB)`);
    }
  }
} finally {
  await browser.close();
}
