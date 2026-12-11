#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites optimize — MCDX Audit: sito più leggero e nessun dato a terzi.

Uso:  mcdx_optimize.py <cartella-progetto> [--no-assets]

1. Privacy: font, icone e librerie dei CDN copiati nel sito (come mcdx sites assets).
2. Velocità, a ogni compilazione (npm run build, mcdx sites publish): immagini in WebP alla misura giusta (anche quelle
   caricate dal pannello), caricamento differito delle immagini sotto la prima schermata, CSS senza le regole che il
   sito non usa (Bootstrap, Tailwind, Font Awesome…).
3. Verifica: a fine compilazione il resoconto prima/dopo (peso delle immagini e dei CSS, peso della home).

Si spegne per una compilazione con MCDX_OPTIMIZER=0; le classi aggiunte da script particolari si salvano in
mcdx-optimizer.json ({"conserva": ["mia-classe", "prefisso-*"]}).
"""
import io, contextlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VERSIONI = {"sharp": "0.35.5", "purgecss": "7.0.2"}

INTEGRAZIONE = r"""// MCDX Audit (mcdx sites optimize) – Parte di MCDX Sites, https://mcdx.dev · Licenza MIT
// Dopo la compilazione: immagini in WebP alla misura giusta, caricamento differito, CSS senza le regole inutilizzate,
// resoconto prima/dopo. Spento con MCDX_OPTIMIZER=0. Classi da conservare: mcdx-optimizer.json { "conserva": [...] }.
import { readdirSync, readFileSync, writeFileSync, statSync, existsSync, mkdirSync, copyFileSync } from 'node:fs';
import { join, extname, relative, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';

const LARGHEZZA = 1600;          // oltre non serve: schermi grandi con densità 2 su colonne da 800
const PESO_MIN = 30 * 1024;      // sotto i 30 KB un'immagine resta com'è
const CONSERVA = ['show', 'showing', 'hiding', 'collapse', 'collapsing', 'fade', 'active', 'disabled', 'open', 'opened',
  'in', 'out', 'visible', 'hidden', 'sticky', 'fixed', 'scrolled', 'shrink', 'dark', 'light', 'loaded', 'loading'];
const PREFISSI = [/^is-/, /^has-/, /^was-/, /^js-/, /^modal/, /^offcanvas/, /^dropdown/, /^tooltip/, /^popover/, /^bs-/,
  /^carousel/, /^navbar/, /^aos/, /^animate/, /^tippy/, /^swiper/, /^glide/, /^splide/, /^mcdx/,
  /^data-/, /^aria-/, /^tns-/, /^owl-/, /^slick/, /^lg-/, /^glightbox/, /^lightbox/, /^pswp/];

const tutti = (d, out = []) => {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    if (statSync(p).isDirectory()) tutti(p, out); else out.push(p);
  }
  return out;
};
const kb = (n) => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.round(n / 1024) + ' KB';
const peso = (files) => files.reduce((s, f) => s + (existsSync(f) ? statSync(f).size : 0), 0);

async function immagini(dir, files, html, css, cache, log) {
  let sharp;
  try { sharp = (await import('sharp')).default; } catch { log('immagini: sharp non installato (npm install), saltate'); return {}; }
  const mappa = {};   // /percorso/foto.jpg → /percorso/foto.webp
  for (const f of files.filter((x) => /\.(jpe?g|png)$/i.test(x))) {
    const st = statSync(f);
    if (st.size < PESO_MIN) continue;
    const dati = readFileSync(f);
    const h = createHash('sha1').update(dati).digest('hex').slice(0, 16);
    const nascosto = join(cache, h + '.webp');
    let out;
    if (existsSync(nascosto)) out = readFileSync(nascosto);
    else {
      try {
        const img = sharp(dati, { failOn: 'none' }).rotate();
        const m = await img.metadata();
        out = await img.resize({ width: Math.min(m.width || LARGHEZZA, LARGHEZZA), withoutEnlargement: true })
          .webp({ quality: 78, effort: 4 }).toBuffer();
        mkdirSync(cache, { recursive: true });
        writeFileSync(nascosto, out);
      } catch { continue; }
    }
    if (out.length >= st.size * 0.95) continue;   // non conviene
    const w = f.replace(/\.(jpe?g|png)$/i, '.webp');
    if (existsSync(w) && w !== f) continue;       // c'è già un .webp con quel nome: non si tocca
    writeFileSync(w, out);
    mappa['/' + relative(dir, f).split('\\').join('/')] = '/' + relative(dir, w).split('\\').join('/');
  }
  // riferimenti: <img>, srcset, style="background-image", CSS (non le anteprime social: og:image resta)
  const rx = new RegExp('(' + Object.keys(mappa).map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')(?=["\')\\s?#,])', 'g');
  for (const f of [...html, ...css]) {
    if (!Object.keys(mappa).length) break;
    let t = readFileSync(f, 'utf8');
    const prima = t;
    if (f.endsWith('.html')) {
      t = t.replace(/<meta\b[^>]*>/gi, (m) => m.replace(/\.(jpe?g|png)/gi, '.$1\u0000'));   // og:image intatto
      t = t.replace(rx, (m) => mappa[m]).replace(/\u0000/g, '');
    } else t = t.replace(rx, (m) => mappa[m]);
    if (t !== prima) writeFileSync(f, t);
  }
  return mappa;
}

function differite(html) {
  // loading="lazy" e decoding="async" alle immagini dopo le prime due della pagina (la prima schermata resta subito)
  for (const f of html) {
    let n = 0;
    const t = readFileSync(f, 'utf8');
    const nuovo = t.replace(/<img\b[^>]*>/gi, (tag) => {
      n += 1;
      if (n <= 2 || /\bloading=/i.test(tag)) return tag;
      return tag.replace(/<img\b/i, '<img loading="lazy" decoding="async"');
    });
    if (nuovo !== t) writeFileSync(f, nuovo);
  }
}

async function fogli(root, html, js, css, log) {
  let PurgeCSS;
  try { ({ PurgeCSS } = await import('purgecss')); } catch { log('CSS: purgecss non installato (npm install), saltato'); return; }
  let extra = [];
  try { extra = JSON.parse(readFileSync(join(root, 'mcdx-optimizer.json'), 'utf8')).conserva || []; } catch {}
  const greedy = extra.filter((x) => x.endsWith('*')).map((x) => new RegExp('^' + x.slice(0, -1).replace(/[.+?^${}()|[\]\\]/g, '\\$&')));
  const grandi = css.filter((f) => statSync(f).size > 8 * 1024);
  if (!grandi.length) return;
  const res = await new PurgeCSS().purge({
    content: [...html, ...js].map((f) => ({ raw: readFileSync(f, 'utf8'), extension: extname(f).slice(1) })),
    css: grandi.map((f) => ({ raw: readFileSync(f, 'utf8'), name: f })),
    safelist: { standard: [...CONSERVA, ...extra.filter((x) => !x.endsWith('*')), /^:/], deep: [], greedy: [...PREFISSI, ...greedy] },
    fontFace: false, keyframes: false, variables: false, rejected: false,
    defaultExtractor: (c) => c.match(/[\w-/:%.@!]+(?<!:)/g) || [],
  });
  grandi.forEach((f, i) => { if (res[i] && res[i].css && res[i].css.length > 200) writeFileSync(f, res[i].css); });
}

function pesoHome(dir) {
  const f = join(dir, 'index.html');
  if (!existsSync(f)) return null;
  const t = readFileSync(f, 'utf8');
  const refs = new Set();
  for (const m of t.matchAll(/(?:src|href)=["'](\/[^"'#?]+)["']/g)) if (/\.(css|js|jpe?g|png|webp|gif|svg|avif|woff2?)$/i.test(m[1])) refs.add(m[1]);
  for (const m of t.matchAll(/url\(['"]?(\/[^)'"?#]+)/g)) refs.add(m[1]);
  let tot = Buffer.byteLength(t);
  for (const r of refs) { const p = join(dir, decodeURIComponent(r)); if (existsSync(p)) tot += statSync(p).size; }
  const esterni = [...t.matchAll(/<(?:script|link|img)\b[^>]*(?:src|href)=["'](https?:)?\/\/(?!localhost)[^"']+["']/gi)]
    .filter((m) => !/rel=["']?(canonical|alternate)/i.test(m[0])).length;
  return { tot, file: refs.size + 1, esterni };
}

export default function ottimizza() {
  let root;
  return {
    name: 'mcdx-optimizer',
    hooks: {
      'astro:config:done': ({ config }) => { root = fileURLToPath(config.root); },
      'astro:build:done': async ({ dir, logger }) => {
        if (process.env.MCDX_OPTIMIZER === '0') return;
        const d = fileURLToPath(dir);
        const log = (m) => (logger ? logger.info(m) : console.log('[mcdx-optimizer] ' + m));
        const files = tutti(d);
        const html = files.filter((f) => f.endsWith('.html'));
        const js = files.filter((f) => f.endsWith('.js') || f.endsWith('.mjs'));
        const css = files.filter((f) => f.endsWith('.css'));
        const img = files.filter((f) => /\.(jpe?g|png|webp|gif|avif)$/i.test(f));
        const homePrima = pesoHome(d);
        const pImg = peso(img), pCss = peso(css);
        const mappa = await immagini(d, files, html, css, join(root, 'node_modules', '.cache', 'mcdx-optimizer'), log);
        differite(html);
        await fogli(root, html, js, css, log);
        const usate = img.map((f) => mappa['/' + relative(d, f).split('\\').join('/')] ? join(d, mappa['/' + relative(d, f).split('\\').join('/')].slice(1)) : f);
        const homeDopo = pesoHome(d);
        log(`MCDX Audit: immagini ${kb(pImg)} → ${kb(peso(usate))} (${Object.keys(mappa).length} in WebP), CSS ${kb(pCss)} → ${kb(peso(css))}`
          + (homePrima ? `, home ${kb(homePrima.tot)} → ${kb(homeDopo.tot)}, richieste esterne ${homeDopo.esterni}` : ''));
        try {
          mkdirSync(join(root, '.mcdx'), { recursive: true });
          writeFileSync(join(root, '.mcdx', 'optimizer.json'), JSON.stringify({ data: new Date().toISOString(),
            immagini: [pImg, peso(usate)], css: [pCss, peso(css)], home: homePrima && [homePrima.tot, homeDopo.tot], esterni: homeDopo && homeDopo.esterni,
            webp: Object.keys(mappa).length }, null, 1));
        } catch {}
      },
    },
  };
}
"""


def installa(proj):
    """integrazione nel progetto: file, astro.config.mjs, package.json"""
    d = os.path.join(proj, "src", "integrations")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "mcdx-optimizer.mjs"), "w", encoding="utf-8").write(INTEGRAZIONE)
    cfg = os.path.join(proj, "astro.config.mjs")
    fatto = []
    if os.path.isfile(cfg):
        t = open(cfg, encoding="utf-8").read()
        if "mcdx-optimizer" not in t:
            t = re.sub(r"(import \{ defineConfig \} from 'astro/config';\n)", r"\1import ottimizza from './src/integrations/mcdx-optimizer.mjs';\n", t, count=1)
            if "mcdx-optimizer" not in t:
                t = "import ottimizza from './src/integrations/mcdx-optimizer.mjs';\n" + t
            i = t.find("export default defineConfig(")   # la configurazione vera, non le integrazioni di sviluppo
            j = t.find("integrations:", i) if i >= 0 else -1
            if j >= 0:
                k = t.index("[", j) + 1
                t = t[:k] + "ottimizza(), " + t[k:]
            else:
                t = re.sub(r"defineConfig\(\{", "defineConfig({\n  integrations: [ottimizza()],", t, count=1)
            open(cfg, "w", encoding="utf-8").write(t)
            fatto.append("astro.config.mjs")
    pj = os.path.join(proj, "package.json")
    if os.path.isfile(pj):
        p = json.load(open(pj, encoding="utf-8"))
        dep = p.setdefault("dependencies", {})
        nuovi = [k for k in VERSIONI if k not in dep and k not in p.get("devDependencies", {})]
        for k in nuovi:
            dep[k] = VERSIONI[k]
        if nuovi:
            json.dump(p, open(pj, "w", encoding="utf-8"), indent=2)
            fatto.append("package.json (%s: poi npm install)" % ", ".join(nuovi))
    return fatto


RX_FA = re.compile(r"""<script\b[^>]*\bsrc=["'](/vendor/([^"']*fontawesome[^"']*?)/js/(?:all|fontawesome)(?:\.min)?\.js)["'][^>]*>\s*</script>""", re.I)


def fa_css(proj):
    """Font Awesome con il JavaScript (le icone diventano SVG nel browser, ~1 MB) → la versione CSS con i caratteri"""
    import mcdx_risorse
    R = mcdx_risorse.Risorse(proj)
    n = 0
    for path in mcdx_risorse.file_progetto(proj):
        if not path.endswith((".astro", ".html")):
            continue
        t = open(path, encoding="utf-8").read()
        def sost(m):
            css = R.file("https://%s/css/all.min.css" % m.group(2))
            return '<link rel="stylesheet" href="%s"/>' % css if css else m.group(0)
        nuovo = RX_FA.sub(sost, t)
        if nuovo != t:
            open(path, "w", encoding="utf-8").write(nuovo)
            n += 1
    return n


def main(proj, risorse=True):
    if not os.path.isfile(os.path.join(proj, "astro.config.mjs")):
        sys.exit("%s: non è un progetto Astro (manca astro.config.mjs)." % proj)
    print("MCDX Audit")
    if risorse:
        import mcdx_risorse
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            R = mcdx_risorse.main(proj)
        print("  1. privacy: %d risorse esterne copiate nel sito%s" % (len(R.fatti), (", %d restano esterne" % (len(R.esterni) + len(R.errori))) if R.esterni or R.errori else ""))
        for u in sorted(R.esterni) + sorted(R.errori):
            print("     ! resta esterna: %s" % u)
    fa = fa_css(proj)
    if fa:
        print("     Font Awesome: da JavaScript (~1 MB) a CSS e caratteri, in %d file" % fa)
    fatto = installa(proj)
    print("  2. velocità: ottimizzazione a ogni compilazione%s" % ((" (" + ", ".join(fatto) + ")") if fatto else ", già attiva"))
    print("  3. verifica: il resoconto prima/dopo esce a fine npm run build (e in .mcdx/optimizer.json)")
    tw = [f for f in os.popen("grep -rl 'cdn.tailwindcss.com' %s/src 2>/dev/null" % json.dumps(proj)).read().split() if f]
    if tw:
        print("  ! Tailwind «play» (cdn.tailwindcss.com) in %d pagine: compila nel browser, va sostituito con Tailwind compilato" % len(tw))


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = [x for x in sys.argv[1:] if x != "--senza-risorse"]
    if len(a) != 1 or not os.path.isdir(a[0]):
        sys.exit(__doc__)
    main(a[0], "--senza-risorse" not in sys.argv)
