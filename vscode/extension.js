// Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
// Estensione di VS Code: propone le marcature data-mcdx nel template HTML e lancia gli strumenti di MCDX Sites.
'use strict';
const vscode = require('vscode');
const path = require('path');
const fs = require('fs');
const { execFile } = require('child_process');
const n = require('./nucleo');

const SG = path.join(__dirname, 'sg');
const stato = new Map();          // file → { proposte, avvisi, pagina }
let diag, decoProposta, decoBassa, ctx, pythonCmd = null;
const lenti = new vscode.EventEmitter();

// ---------------------------------------------------------------- Python
function candidati() {
  const conf = vscode.workspace.getConfiguration('mcdx').get('python');
  if (conf) return [conf.split(' ')];
  return process.platform === 'win32' ? [['py', '-3'], ['python'], ['python3']] : [['python3'], ['python']];
}

function esegui(cmd, args, opz = {}) {
  return new Promise((ok) => {
    execFile(cmd[0], [...cmd.slice(1), ...args], { maxBuffer: 32 * 1024 * 1024, timeout: 120000, ...opz },
      (err, stdout, stderr) => ok({ err, stdout: String(stdout), stderr: String(stderr) }));
  });
}

async function python() {
  if (pythonCmd) return pythonCmd;
  for (const c of candidati()) {
    const r = await esegui(c, ['-c', 'import sys; assert sys.version_info >= (3, 8)']);
    if (r.err) continue;
    const m = await esegui(c, ['-c', 'import bs4, yaml']);
    if (!m.err) return (pythonCmd = c);
    const scelta = await vscode.window.showWarningMessage(
      'MCDX Sites usa Python con BeautifulSoup e PyYAML, che non sono installati.', 'Installa', 'Annulla');
    if (scelta === 'Installa') {
      const t = vscode.window.createTerminal('MCDX Sites: installazione');
      t.show();
      t.sendText(`${c.join(' ')} -m pip install --user beautifulsoup4 pyyaml`);
      vscode.window.showInformationMessage('Finita l\'installazione nel terminale, riprova il comando.');
    }
    return null;
  }
  const s = await vscode.window.showErrorMessage('Serve Python 3 (python.org). Se è installato altrove, indica il comando nelle impostazioni (mcdx.python).',
    'Impostazioni');
  if (s) vscode.commands.executeCommand('workbench.action.openSettings', 'mcdx.python');
  return null;
}

// ---------------------------------------------------------------- proposte
const nomeValore = (v) => (n.VALORI.find(([k]) => k === v) || [v, v])[1];
const ignorate = () => new Set(ctx.workspaceState.get('mcdx.ignorate', []));

async function analizza(doc, silenzioso) {
  if (doc.languageId !== 'html' || doc.uri.scheme !== 'file') return;
  const py = await python();
  if (!py) return;
  const r = await esegui(py, [path.join(SG, 'mcdx_mark.py'), '--json', doc.uri.fsPath], { cwd: path.dirname(doc.uri.fsPath) });
  if (r.err) {
    if (!silenzioso) vscode.window.showErrorMessage('MCDX Sites: analisi non riuscita. ' + (r.stderr.trim().split('\n').pop() || r.err.message));
    return;
  }
  const d = JSON.parse(r.stdout);
  const ign = ignorate();
  d.proposte = d.proposte.filter((p) => !ign.has(n.chiave(doc.uri.fsPath, p)));
  stato.set(doc.uri.toString(), d);
  mostra(doc);
  if (!silenzioso) {
    const msg = d.proposte.length
      ? `${d.proposte.length} marcature proposte (${d.pagina || 'pagina semplice'}): usa i pulsanti sopra le righe o «Accetta tutte».`
      : `Nessuna marcatura nuova da proporre (${d.pagina || 'pagina semplice'}).`;
    vscode.window.setStatusBarMessage('MCDX Sites: ' + msg, 8000);
  }
}

function intervallo(doc, p) {
  const i = n.trovaTag(doc.getText(), p.riga, p.colonna, p.tag);
  if (i < 0) return null;
  const a = doc.positionAt(i);
  const testo = doc.getText();
  const fine = testo.indexOf('>', i);
  return new vscode.Range(a, doc.positionAt(fine > 0 ? fine + 1 : i + p.tag.length + 1));
}

function mostra(doc) {
  const d = stato.get(doc.uri.toString());
  const lista = [];
  const alte = [], basse = [];
  for (const p of d ? d.proposte : []) {
    const r = intervallo(doc, p);
    if (!r) continue;
    const etichetta = p.tipo === 'avvolgi' ? `${p.valore}: «${p.testo}»` : p.valore;
    const dg = new vscode.Diagnostic(r, `Proposta: data-mcdx="${p.valore}" — ${nomeValore(p.valore)} («${p.anteprima}»)`,
      vscode.DiagnosticSeverity.Information);
    dg.source = 'MCDX Sites';
    dg.code = 'proposta';
    dg.proposta = p;
    lista.push(dg);
    (p.affidabilita === 'alta' ? alte : basse).push({ range: r, renderOptions: { after: { contentText: ` ◆ ${etichetta}` } } });
  }
  for (const a of d ? d.avvisi : []) {
    const pos = doc.positionAt(Math.max(0, n.offsetDi(doc.getText(), a.riga, a.colonna)));
    const dg = new vscode.Diagnostic(new vscode.Range(pos, doc.lineAt(pos.line).range.end), a.msg,
      a.livello === 'info' ? vscode.DiagnosticSeverity.Information : vscode.DiagnosticSeverity.Warning);
    dg.source = 'MCDX Sites';
    lista.push(dg);
  }
  diag.set(doc.uri, lista);
  for (const ed of vscode.window.visibleTextEditors.filter((e) => e.document === doc)) {
    ed.setDecorations(decoProposta, alte);
    ed.setDecorations(decoBassa, basse);
  }
  lenti.fire();
}

async function accetta(doc, proposte, valore) {
  const testo = doc.getText();
  const mods = proposte.length === 1 ? [n.modifica(testo, proposte[0], valore)].filter(Boolean) : n.modifiche(testo, proposte);
  if (!mods.length) {
    vscode.window.showWarningMessage('MCDX Sites: il punto non si trova più (file cambiato). Rianalizzo.');
    return analizza(doc);
  }
  const we = new vscode.WorkspaceEdit();
  for (const m of mods) we.replace(doc.uri, new vscode.Range(doc.positionAt(m.inizio), doc.positionAt(m.fine)), m.testo);
  await vscode.workspace.applyEdit(we);
  await doc.save();          // l'analisi legge il file dal disco (insieme alle altre pagine del template)
  await analizza(doc, true);
}

async function scegli(doc, p) {
  const v = await vscode.window.showQuickPick(n.VALORI.map(([k, d]) => ({ label: k, description: d, picked: k === p.valore })),
    { placeHolder: `Marca «${p.anteprima}» come…` });
  if (v) await accetta(doc, [p], v.label);
}

async function ignora(doc, ps) {
  const ign = ignorate();
  for (const p of ps) ign.add(n.chiave(doc.uri.fsPath, p));
  await ctx.workspaceState.update('mcdx.ignorate', [...ign]);
  const d = stato.get(doc.uri.toString());
  if (d) d.proposte = d.proposte.filter((p) => !ps.includes(p));
  mostra(doc);
}

class Lenti {
  constructor() { this.onDidChangeCodeLenses = lenti.event; }
  provideCodeLenses(doc) {
    const d = stato.get(doc.uri.toString());
    if (!d || !d.proposte.length) return [];
    const out = [];
    const top = new vscode.Range(0, 0, 0, 0);
    out.push(new vscode.CodeLens(top, { title: `MCDX: accetta tutte (${d.proposte.length})`, command: 'mcdx.accettaTutte', arguments: [doc.uri] }));
    out.push(new vscode.CodeLens(top, { title: 'ignora tutte', command: 'mcdx.ignoraTutte', arguments: [doc.uri] }));
    for (const p of d.proposte) {
      const r = intervallo(doc, p);
      if (!r) continue;
      const riga = new vscode.Range(r.start.line, 0, r.start.line, 0);
      const affid = p.affidabilita === 'alta' ? '' : ' (da controllare)';
      out.push(new vscode.CodeLens(riga, { title: `✓ ${p.valore}${affid}`, tooltip: nomeValore(p.valore), command: 'mcdx.accetta', arguments: [doc.uri, p] }));
      out.push(new vscode.CodeLens(riga, { title: 'cambia…', command: 'mcdx.cambia', arguments: [doc.uri, p] }));
      out.push(new vscode.CodeLens(riga, { title: '✗', tooltip: 'Ignora questa proposta', command: 'mcdx.ignora', arguments: [doc.uri, p] }));
    }
    return out;
  }
}

class Azioni {
  provideCodeActions(doc, _r, c) {
    const out = [];
    for (const dg of c.diagnostics.filter((x) => x.proposta)) {
      const p = dg.proposta;
      const a = new vscode.CodeAction(`Marca come ${p.valore}`, vscode.CodeActionKind.QuickFix);
      a.command = { title: a.title, command: 'mcdx.accetta', arguments: [doc.uri, p] };
      a.diagnostics = [dg];
      a.isPreferred = true;
      const b = new vscode.CodeAction('Marca come… (scegli)', vscode.CodeActionKind.QuickFix);
      b.command = { title: b.title, command: 'mcdx.cambia', arguments: [doc.uri, p] };
      const i = new vscode.CodeAction('Ignora la proposta', vscode.CodeActionKind.QuickFix);
      i.command = { title: i.title, command: 'mcdx.ignora', arguments: [doc.uri, p] };
      out.push(a, b, i);
    }
    return out;
  }
}

// completamento dei valori dentro data-mcdx="…"
class Valori {
  provideCompletionItems(doc, pos) {
    const prima = doc.lineAt(pos.line).text.slice(0, pos.character);
    if (!/data-mcdx="[^"]*$/.test(prima)) return [];
    return n.VALORI.map(([k, d]) => {
      const it = new vscode.CompletionItem(k, vscode.CompletionItemKind.EnumMember);
      it.detail = d;
      return it;
    });
  }
}

// ---------------------------------------------------------------- strumenti (in un terminale delle attività)
async function attivita(nome, script, args, cwd) {
  const py = await python();
  if (!py) return;
  const t = new vscode.Task({ type: 'mcdx', strumento: script }, vscode.TaskScope.Workspace, nome, 'MCDX Sites',
    new vscode.ProcessExecution(py[0], [...py.slice(1), path.join(SG, script), ...args], { cwd }));
  t.presentationOptions = { reveal: vscode.TaskRevealKind.Always, panel: vscode.TaskPanelKind.Dedicated, clear: true };
  return vscode.tasks.executeTask(t);
}

function cartellaDi(uri) {
  if (uri && uri.fsPath) return fs.statSync(uri.fsPath).isDirectory() ? uri.fsPath : path.dirname(uri.fsPath);
  const ed = vscode.window.activeTextEditor;
  if (ed && ed.document.uri.scheme === 'file') return path.dirname(ed.document.uri.fsPath);
  const ws = vscode.workspace.workspaceFolders;
  return ws && ws.length ? ws[0].uri.fsPath : null;
}

function progetto(uri) {   // la cartella con mcdx-schema.yaml, risalendo
  let d = cartellaDi(uri);
  while (d && !fs.existsSync(path.join(d, 'mcdx-schema.yaml'))) {
    const su = path.dirname(d);
    if (su === d) return null;
    d = su;
  }
  return d;
}

async function chiediProgetto(uri) {
  const p = progetto(uri);
  if (p) return p;
  const s = await vscode.window.showOpenDialog({ canSelectFolders: true, canSelectFiles: false, openLabel: 'Progetto Astro (con mcdx-schema.yaml)' });
  if (!s) return null;
  if (!fs.existsSync(path.join(s[0].fsPath, 'mcdx-schema.yaml'))) {
    vscode.window.showErrorMessage('In questa cartella non c\'è mcdx-schema.yaml: il progetto si crea con «MCDX: converti il template in Astro».');
    return null;
  }
  return s[0].fsPath;
}

async function converti(uri) {
  const src = cartellaDi(uri);
  if (!src) return;
  const def = vscode.Uri.file(src.replace(/[\\/]+$/, '') + '-astro');
  const out = await vscode.window.showSaveDialog({ defaultUri: def, saveLabel: 'Crea il progetto qui', title: 'Cartella del progetto Astro (nuova)' });
  if (!out) return;
  if (fs.existsSync(out.fsPath) && fs.readdirSync(out.fsPath).length) {
    vscode.window.showErrorMessage('La cartella esiste già e non è vuota: scegline una nuova.');
    return;
  }
  const sito = await vscode.window.showInputBox({ prompt: 'Indirizzo del sito (facoltativo, per sitemap e canonico)', placeHolder: 'https://www.cliente.it' });
  const args = [src, out.fsPath];
  if (sito) args.push('--sito', sito);
  await attivita('Converti in Astro', 'mcdx_template.py', args, src);
  const apri = await vscode.window.showInformationMessage('Progetto creato: poi npm install e npm run dev (pannello su /keystatic).', 'Apri il progetto');
  if (apri) vscode.commands.executeCommand('vscode.openFolder', out, { forceNewWindow: true });
}

async function importaWp(uri) {
  const p = await chiediProgetto(uri);
  if (!p) return;
  const f = (uri && uri.fsPath && uri.fsPath.endsWith('.xml')) ? [uri] :
    await vscode.window.showOpenDialog({ canSelectFiles: true, filters: { 'Esportazione di WordPress': ['xml'] }, openLabel: 'Importa questo file' });
  if (!f) return;
  const modo = await vscode.window.showQuickPick([
    { label: 'Prova', description: 'mostra cosa farebbe, senza scrivere', args: ['--prova'] },
    { label: 'Importa', description: 'aggiunge alle voci che ci sono', args: [] },
    { label: 'Importa sostituendo', description: 'toglie prima le voci d\'esempio del template', args: ['--sostituisci'] }],
  { placeHolder: 'Importazione da WordPress' });
  if (!modo) return;
  const sito = await vscode.window.showInputBox({ prompt: 'Da dove scaricare le immagini (vuoto: l\'indirizzo nell\'esportazione)', placeHolder: 'https://www.vecchio-sito.it' });
  await attivita('Importa da WordPress', 'mcdx_wp.py', [p, f[0].fsPath, ...modo.args, ...(sito ? ['--sito', sito] : [])], p);
}

async function importaCsv(uri) {
  const p = await chiediProgetto(uri);
  if (!p) return;
  const f = (uri && uri.fsPath && /\.(csv|xlsx)$/i.test(uri.fsPath)) ? [uri] :
    await vscode.window.showOpenDialog({ canSelectFiles: true, filters: { 'Foglio': ['csv', 'xlsx'] }, openLabel: 'Importa questo foglio' });
  if (!f) return;
  const modo = await vscode.window.showQuickPick([
    { label: 'Prova', description: 'mostra colonne, voci e avvisi, senza scrivere', args: ['--prova'] },
    { label: 'Importa', description: 'aggiunge e aggiorna le voci', args: [] },
    { label: 'Importa aggiungendo i campi', description: 'le colonne sconosciute diventano campi nuovi', args: ['--aggiungi-campi'] },
    { label: 'Importa sostituendo', description: 'toglie prima tutte le voci della collezione', args: ['--sostituisci'] }],
  { placeHolder: 'Importazione da ' + path.basename(f[0].fsPath) });
  if (!modo) return;
  await attivita('Importa il foglio', 'mcdx_csv.py', [p, f[0].fsPath, ...modo.args], p);
}

// ---------------------------------------------------------------- attivazione
function activate(context) {
  ctx = context;
  diag = vscode.languages.createDiagnosticCollection('mcdx');
  decoProposta = vscode.window.createTextEditorDecorationType({
    border: '1px dashed #2563eb', borderRadius: '2px',
    after: { color: '#2563eb', fontStyle: 'italic', margin: '0 8px 0 4px' } });
  decoBassa = vscode.window.createTextEditorDecorationType({
    border: '1px dashed #d97706', borderRadius: '2px',
    after: { color: '#d97706', fontStyle: 'italic', margin: '0 8px 0 4px' } });
  const doc = (u) => vscode.workspace.textDocuments.find((d) => d.uri.toString() === (u || vscode.window.activeTextEditor.document.uri).toString());
  const sub = context.subscriptions;
  sub.push(diag, decoProposta, decoBassa,
    vscode.languages.registerCodeLensProvider({ language: 'html', scheme: 'file' }, new Lenti()),
    vscode.languages.registerCodeActionsProvider({ language: 'html', scheme: 'file' }, new Azioni(), { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
    vscode.languages.registerCompletionItemProvider({ language: 'html', scheme: 'file' }, new Valori(), '"'),
    vscode.commands.registerCommand('mcdx.proponi', async (u) => {
      const d = u ? await vscode.workspace.openTextDocument(u) : vscode.window.activeTextEditor && vscode.window.activeTextEditor.document;
      if (!d || d.languageId !== 'html') return vscode.window.showWarningMessage('Apri una pagina HTML del template.');
      if (d.isDirty) await d.save();
      await vscode.window.showTextDocument(d);
      return vscode.window.withProgress({ location: vscode.ProgressLocation.Window, title: 'MCDX Sites: analisi del template' }, () => analizza(d));
    }),
    vscode.commands.registerCommand('mcdx.accetta', (u, p) => accetta(doc(u), [p])),
    vscode.commands.registerCommand('mcdx.cambia', (u, p) => scegli(doc(u), p)),
    vscode.commands.registerCommand('mcdx.ignora', (u, p) => ignora(doc(u), [p])),
    vscode.commands.registerCommand('mcdx.accettaTutte', (u) => {
      const d = doc(u), s = stato.get(d.uri.toString());
      return s && accetta(d, s.proposte);
    }),
    vscode.commands.registerCommand('mcdx.ignoraTutte', (u) => {
      const d = doc(u), s = stato.get(d.uri.toString());
      return s && ignora(d, [...s.proposte]);
    }),
    vscode.commands.registerCommand('mcdx.dimenticaIgnorate', async () => {
      await ctx.workspaceState.update('mcdx.ignorate', []);
      vscode.window.showInformationMessage('MCDX Sites: le proposte ignorate torneranno alla prossima analisi.');
    }),
    vscode.commands.registerCommand('mcdx.converti', converti),
    vscode.commands.registerCommand('mcdx.schema', async (u) => { const p = await chiediProgetto(u); if (p) attivita('Applica lo schema', 'mcdx_schema.py', [p], p); }),
    vscode.commands.registerCommand('mcdx.seo', async (u) => { const p = await chiediProgetto(u); if (p) attivita('Tabella SEO', 'mcdx_seo.py', [p], p); }),
    vscode.commands.registerCommand('mcdx.importaWp', importaWp),
    vscode.commands.registerCommand('mcdx.importaCsv', importaCsv),
    vscode.commands.registerCommand('mcdx.risorse', async (u) => { const p = progetto(u) || cartellaDi(u); if (p) attivita('Risorse in locale', 'mcdx_risorse.py', [p], p); }),
    vscode.commands.registerCommand('mcdx.traduci', async (u) => {
      const p = progetto(u) || cartellaDi(u); if (!p) return;
      const l = await vscode.window.showInputBox({ prompt: 'Lingua delle bozze (deve già essere una lingua del sito)', placeHolder: 'en' }); if (!l) return;
      const c = await vscode.window.showQuickPick([
        { label: 'deepl', description: 'DeepL (Germania): chiave in DEEPL_API_KEY' },
        { label: 'libretranslate', description: 'LibreTranslate, anche sul proprio server: LIBRETRANSLATE_URL' }],
      { placeHolder: 'Traduttore scelto dal cliente — le bozze restano «da rivedere» e non si pubblicano finché non sono riviste' }); if (!c) return;
      attivita('Bozze di traduzione', 'mcdx_traduci.py', [p, l.toLowerCase(), '--connettore', c.label], p);
    }),
    vscode.commands.registerCommand('mcdx.lingueSync', async (u) => { const p = progetto(u) || cartellaDi(u); if (p) attivita('Lingue del sito', 'mcdx_lingue.py', [p, 'sync'], p); }),
    vscode.commands.registerCommand('mcdx.lingueAdd', async (u) => {
      const p = progetto(u) || cartellaDi(u); if (!p) return;
      const l = await vscode.window.showInputBox({ prompt: 'Lingua da aggiungere (codice di 2 lettere)', placeHolder: 'en' }); if (!l) return;
      const a = await vscode.window.showInputBox({ prompt: 'Indirizzo: / (radice), /en/ (prefisso) o https://en.example.com/ (dominio)', value: '/' + l.toLowerCase() + '/' }); if (!a) return;
      attivita('Aggiungi una lingua', 'mcdx_lingue.py', [p, 'add', l.toLowerCase(), a], p);
    }),
    vscode.commands.registerCommand('mcdx.optimize', async (u) => { const p = progetto(u) || cartellaDi(u); if (p) attivita('MCDX Optimizer', 'mcdx_optimize.py', [p], p); }),
    vscode.commands.registerCommand('mcdx.layout', async (u) => { const p = progetto(u) || cartellaDi(u); if (p) attivita('Layout comune', 'mcdx_layout.py', [p], p); }),
    vscode.workspace.onDidSaveTextDocument((d) => {   // controllo delle marcature scritte a mano
      if (d.languageId !== 'html' || !vscode.workspace.getConfiguration('mcdx').get('controllaAlSalvataggio')) return;
      if (stato.has(d.uri.toString()) || /data-mcdx/.test(d.getText())) analizza(d, true);
    }),
    vscode.workspace.onDidChangeTextDocument((e) => { if (stato.has(e.document.uri.toString())) lenti.fire(); }),
    vscode.window.onDidChangeVisibleTextEditors(() => { for (const e of vscode.window.visibleTextEditors) if (stato.has(e.document.uri.toString())) mostra(e.document); }),
    vscode.workspace.onDidCloseTextDocument((d) => { stato.delete(d.uri.toString()); diag.delete(d.uri); }),
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
