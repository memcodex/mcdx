"""MCDX Sites – aspetto del sito: colori, font, regolazioni di MCDX Mood, logo e icone.

Comune al tema WordPress (mcdx_wptema) e al progetto Astro + Keystatic (pannello «Aspetto»):

  analizza(testi)      colori e font più usati nel CSS del template → tavolozza e font
  riscrivi(...)        il CSS legge colori e font da variabili (--mcdx-c-<nome>, --mcdx-f-testo|titoli),
                       con i valori del template come riserva: cambiarli non tocca il CSS
  regolazioni(testi)   arrotondamento, ombre e larghezza di MCDX Mood (--raggio, --ombra-forza, --larghezza)
  icone(soup)          favicon e icone per telefoni dichiarate nella testata del template
  astro(...)           pannello «Aspetto» in Keystatic e componente che applica le scelte
"""
import json
import os
import re

import mcdx_placeholders as ph

PREFERITI = ["primary", "secondary", "accent", "dark", "light", "body-color", "body-bg", "success", "info", "warning", "danger"]
RX_COLORE = r"(?<![\w-])(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})(?![0-9a-fA-F\w])"
SCURO = re.compile(r"scuro|dark|data-tema=\W?auto", re.I)   # varianti del tema scuro: non sono i colori del sito

# variabili di MCDX Mood regolabili dal pannello: chiave → (variabile, etichetta, descrizione, unità, min, max, passo)
REGOLABILI = [
    ("raggio", "--raggio", "Arrotondamento degli angoli (px)", "0 = angoli vivi; schede, pulsanti e immagini seguono", "px", 0, 40, 1),
    ("ombre", "--ombra-forza", "Intensità delle ombre", "0 = nessuna ombra, 1 = come nel template, 2 = più marcate", "", 0, 3, 0.1),
    ("larghezza", "--larghezza", "Larghezza del contenuto (px)", "Larghezza massima delle sezioni", "px", 720, 1600, 10),
]

FONT_SISTEMA = [
    ("Sistema (come il telefono o il computer)", "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"),
    ("Senza grazie classico (Helvetica, Arial)", "'Helvetica Neue', Helvetica, Arial, sans-serif"),
    ("Con grazie (Georgia)", "Georgia, 'Times New Roman', serif"),
    ("Arrotondato", "ui-rounded, 'SF Pro Rounded', 'Nunito', system-ui, sans-serif"),
    ("Monospaziato", "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"),
]


def norm(h):
    h = h.lower()
    return "#" + "".join(ch * 2 for ch in h[1:]) if len(h) == 4 else h


def descrivi(h):
    """nome comprensibile di un colore: «nero», «grigio chiaro», «rosso scuro», «giallo»…"""
    import colorsys
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    if l > .88 and s > .2 and 20 <= hh * 360 <= 70:
        return "crema"
    if s < .15 or (l > .9 and s < .5) or l < .08:
        return "bianco" if l > .94 else "grigio chiaro" if l > .75 else "grigio" if l > .4 else "grigio scuro" if l > .14 else "nero"
    deg = hh * 360
    tinte = [(15, "rosso"), (37, "arancio"), (68, "giallo"), (160, "verde"), (200, "azzurro"), (255, "blu"), (290, "viola"), (340, "rosa"), (361, "rosso")]
    n = next(nm for lim, nm in tinte if deg < lim)
    if n in ("arancio", "giallo") and l < .35:
        n = "marrone"
    return n + (" scuro" if l < .36 and n != "marrone" else " chiaro" if l > .8 else "")


def analizza(testi):
    """testi = {file: css} → (palette [{slug, name, color}], famiglie [{slug: testo|titoli, name, fontFamily}])"""
    colori, nomi, font, font_ruolo, ruolo_var = {}, {}, {}, {}, {}
    for t in testi.values():
        for sel, corpo in re.findall(r"([^{}]*)\{([^{}]*)\}", t):
            if SCURO.search(sel):
                continue
            for m in re.finditer(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\s*(;|$)", corpo):
                nomi.setdefault(norm(m.group(2)), []).append(m.group(1))
            for m in re.finditer(RX_COLORE, corpo):
                colori[norm(m.group(1))] = colori.get(norm(m.group(1)), 0) + 1
            for m in re.finditer(r"(--[\w-]*font[\w-]*)\s*:\s*([^;}]+)", corpo):   # variabili dei font (Bootstrap, Tailwind…)
                n, v = m.group(1), m.group(2).strip()
                if not v or v.startswith("var(") or re.search(r"size|weight|height|style|feature|variation|mono|codice|code", n) or re.match(r"^[\d.]", v):
                    continue
                font[v] = font.get(v, 0) + 1
                if re.search(r"titol|heading", n) and "titoli" not in ruolo_var:   # MCDX Mood: --font-titoli, --font-testo
                    ruolo_var["titoli"] = v
                elif re.search(r"body|base|text|testo|corpo", n):
                    ruolo_var["testo"] = v   # vince il font del testo dichiarato (es. --bs-body-font-family)
                elif re.search(r"sans", n) and "testo" not in ruolo_var:
                    ruolo_var["testo"] = v
                elif re.search(r"head|display|title|serif", n) and "titoli" not in ruolo_var:
                    ruolo_var["titoli"] = v
            for m in re.finditer(r"(?<![\w-])font-family\s*:\s*([^;}]+)", corpo):
                v = m.group(1).strip()
                if v.startswith("var(") or "inherit" in v or "monospace" in v:
                    continue
                font[v] = font.get(v, 0) + 1
                sels = [x.strip() for x in re.sub(r"/\*.*?\*/", "", sel, flags=re.S).split(",")]
                if set(sels) & {"body", "html"} and "testo" not in font_ruolo:
                    font_ruolo["testo"] = v
                if set(sels) & {"h1", "h2", ".h1", ".h2"} and "titoli" not in font_ruolo:
                    font_ruolo["titoli"] = v
    for k, v in ruolo_var.items():
        font_ruolo.setdefault(k, v)

    def nome(h, i):
        ns = [re.sub(r"^--(bs-|color-|colour-|c-)?", "", n) for n in nomi.get(h, [])]
        ns = [n for n in ns if not n.endswith("-rgb")]
        for p in PREFERITI:
            if p in ns:
                return p
        return ns[0] if ns else "colore-%d" % (i + 1)
    scelti = [h for h, _ in sorted(colori.items(), key=lambda kv: -kv[1])][:8]
    palette, usati = [], set()
    for i, h in enumerate(scelti):
        slug = ph.slugify(nome(h, i)) or "colore-%d" % (i + 1)
        if slug in usati:
            slug = "%s-%d" % (slug, i + 1)
        usati.add(slug)
        base = re.sub(r"-\d+$", "", slug).replace("-", " ").capitalize()
        palette.append({"slug": slug, "name": "%s (%s)" % (base, descrivi(h)), "color": h})
    famiglie = []
    if font:
        ordinati = [f for f, _ in sorted(font.items(), key=lambda kv: -kv[1])]
        font_ruolo.setdefault("testo", ordinati[0])
        if "titoli" not in font_ruolo and len(ordinati) > 1:
            font_ruolo["titoli"] = next(f for f in ordinati if f != font_ruolo["testo"])
        for ruolo, v in font_ruolo.items():
            famiglie.append({"slug": ruolo, "name": "%s (%s)" % ("Testo" if ruolo == "testo" else "Titoli", v.split(",")[0].strip("'\" ")), "fontFamily": v})
    return palette, famiglie


def riscrivi(testi, palette, famiglie, selettore=lambda s: s):
    """il CSS legge colori e font da variabili, con i valori del template come riserva; restituisce {file: css nuovo} per i cambiati"""
    mappa_c = {p["color"]: p["slug"] for p in palette}
    mappa_f = {f["fontFamily"]: f["slug"] for f in famiglie}
    slugs = {f["slug"] for f in famiglie}
    out = {}
    for f, t in testi.items():
        def blocco_css(m):
            if SCURO.search(m.group(1)):   # il tema scuro tiene i suoi colori
                return selettore(m.group(1)) + "{" + m.group(2) + "}"
            corpo = re.sub(RX_COLORE, lambda c: "var(--mcdx-c-%s, %s)" % (mappa_c[norm(c.group(1))], c.group(1))
                           if norm(c.group(1)) in mappa_c else c.group(1), m.group(2))
            def font(c):
                v = c.group(2).strip()
                if v not in mappa_f:
                    return c.group(0)
                ruolo = mappa_f[v]
                if c.group(1).startswith("--"):   # la variabile dice il ruolo (titoli e testo possono avere lo stesso font)
                    if re.search(r"titol|heading|head|display", c.group(1)) and "titoli" in slugs:
                        ruolo = "titoli"
                    elif re.search(r"testo|body|text|base|corpo", c.group(1)) and "testo" in slugs:
                        ruolo = "testo"
                return c.group(1) + "var(--mcdx-f-%s, %s)" % (ruolo, v)
            corpo = re.sub(r"((?<![\w-])font-family\s*:\s*|--[\w-]*font[\w-]*\s*:\s*)([^;}]+)", font, corpo)
            return selettore(m.group(1)) + "{" + corpo + "}"
        nuovo = re.sub(r"([^{}]*)\{([^{}]*)\}", blocco_css, t)
        if nuovo != t:
            out[f] = nuovo
    return out


def regolazioni(testi):
    """le variabili di MCDX Mood presenti nel CSS, con il valore del template"""
    out = []
    tutto = "\n".join(testi.values())
    for k, var, et, desc, unita, mn, mx, passo in REGOLABILI:
        m = re.search(r"(?<![\w-])%s\s*:\s*(-?[\d.]+)(px|rem)?\s*[;}]" % re.escape(var), tutto)
        if not m:
            continue
        v = float(m.group(1))
        if m.group(2) == "rem":
            v *= 16
        out.append({"chiave": k, "var": var, "etichetta": et, "descrizione": desc, "unita": unita, "min": mn, "max": mx,
                    "passo": passo, "valore": int(v) if passo >= 1 else round(v, 2)})
    return out


def icone(soup):
    """<link rel="icon|apple-touch-icon|mask-icon"> della testata: [{rel, href, type, sizes}]"""
    out = []
    head = soup.head if soup is not None else None
    for l in (head.find_all("link", rel=True) if head is not None else []):
        rel = [r.lower() for r in (l.get("rel") if isinstance(l.get("rel"), list) else str(l.get("rel")).split())]
        if l.get("href") and ("icon" in rel or "apple-touch-icon" in rel or "mask-icon" in rel or "apple-touch-icon-precomposed" in rel):
            out.append({"rel": " ".join(rel), "href": l["href"], "type": l.get("type") or "", "sizes": l.get("sizes") or ""})
    return out


def icona_principale(lista, esiste=lambda h: True):
    """l'icona da usare come icona del sito: PNG/ICO più grande, poi la favicon"""
    def punti(i):
        h = i["href"].lower().split("?")[0]
        ext = h.rsplit(".", 1)[-1]
        if ext not in ("png", "ico", "jpg", "jpeg", "gif", "webp") or not esiste(i["href"]):
            return -1
        m = re.match(r"(\d+)x\d+", i["sizes"] or "")
        return (int(m.group(1)) if m else (180 if "apple" in i["rel"] else 32)) + (5 if ext == "png" else 0)
    validi = [i for i in lista if punti(i) >= 0]
    return max(validi, key=punti)["href"] if validi else None


def colore_valido(v):
    return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", str(v or "")))


# ------------------------------------------------------------------ Astro + Keystatic
def js_id(slug):
    s = re.sub(r"\W+", "_", slug).strip("_")
    return ("c_" + s) if not s or s[0].isdigit() else s


def astro(proj, pages, src_dir):
    """legge e riscrive il CSS del template nel progetto, toglie le icone dalle testate; restituisce i dati dell'aspetto"""
    pub = os.path.join(proj, "public")
    css = []
    for s in pages.values():
        if s.head is None:
            continue
        for l in s.head.find_all("link", rel=lambda r: r and "stylesheet" in r):
            h = (l.get("href") or "").split("?")[0]
            if h and not re.match(r"^([a-z]+:)?//", h, re.I):
                f = os.path.normpath(os.path.join(pub, h.lstrip("/")))
                if f.startswith(pub) and os.path.isfile(f) and f not in css:
                    css.append(f)
    testi = {f: open(f, encoding="utf-8", errors="replace").read() for f in css}
    palette, famiglie = analizza(testi)
    for f, t in riscrivi(testi, palette, famiglie).items():
        open(f, "w", encoding="utf-8").write(t)
    reg = regolazioni(testi)
    idx = pages.get("index") or next(iter(pages.values()), None)
    ic = icone(idx)
    for i in ic:
        h = i["href"]
        if not re.match(r"^([a-z]+:)?//", h, re.I) and not h.startswith("/"):
            i["href"] = "/" + h.lstrip("./")
    for s in pages.values():   # le icone le scrive il componente Aspetto (sostituibili dal pannello)
        for l in (s.head.find_all("link", rel=True) if s.head is not None else []):
            rel = " ".join(l.get("rel") if isinstance(l.get("rel"), list) else [str(l.get("rel"))]).lower()
            if "icon" in rel:
                l.decompose()
    esiste = lambda h: re.match(r"^([a-z]+:)?//", h, re.I) is None and os.path.isfile(os.path.join(pub, h.lstrip("/").split("?")[0]))
    return {"palette": palette, "famiglie": famiglie, "regolazioni": reg, "icone": ic,
            "favicon": icona_principale(ic, esiste) or next((i["href"] for i in ic if esiste(i["href"])), None)}


def singleton_astro(d):
    """definizione Keystatic del pannello «Aspetto»"""
    img = lambda et, desc: ("fields.image({ label: '%s', description: '%s', directory: 'public/immagini/aspetto', publicPath: '/immagini/aspetto/' })"
                            % (et, desc))
    out = ["    aspetto: singleton({", "      label: 'Aspetto',", "      path: 'src/content/impostazioni/aspetto',",
           "      format: { data: 'yaml' },", "      schema: {",
           "        logo: %s," % img("Logo", "Al posto del nome nel menu. Vuoto: come nel template"),
           "        favicon: %s," % img("Icona del sito (favicon)", "PNG o SVG quadrato, nella scheda del browser. Vuoto: quella del template"),
           "        icona_telefono: %s," % img("Icona per telefoni", "PNG quadrato di almeno 512×512 px: schermata Home di iPhone e Android")]
    if d["palette"]:
        out.append("        colori: fields.object({")
        for p in d["palette"]:
            out.append("          %s: fields.text({ label: '%s', description: 'Del template: %s (formato #rrggbb)', "
                       "validation: { pattern: { regex: /^(#[0-9a-fA-F]{6})?$/, message: 'Un colore come #1a73e8' } } }),"
                       % (js_id(p["slug"]), p["name"].replace("'", "\\'"), p["color"]))
        out.append("        }, { label: 'Colori', description: 'Vuoto o uguale: il colore del template' }),")
    if d["famiglie"]:
        out.append("        font: fields.object({")
        for f in d["famiglie"]:
            nome_t = f["fontFamily"].split(",")[0].strip("'\" ")
            opz = ["{ label: 'Come nel template (%s)', value: '' }" % nome_t.replace("'", "\\'")]
            altri = [x for x in d["famiglie"] if x["slug"] != f["slug"] and x["fontFamily"] != f["fontFamily"]]
            for a in altri:
                opz.append("{ label: '%s (%s)', value: 'tema:%s' }" % ("Come i titoli" if a["slug"] == "titoli" else "Come il testo",
                                                                    a["fontFamily"].split(",")[0].strip("'\" ").replace("'", "\\'"), a["slug"]))
            for i, (et, _st) in enumerate(FONT_SISTEMA):
                opz.append("{ label: '%s', value: 'sistema:%d' }" % (et, i))
            out.append("          %s: fields.select({ label: '%s', options: [%s], defaultValue: '' }),"
                       % (f["slug"], "Font del testo" if f["slug"] == "testo" else "Font dei titoli", ", ".join(opz)))
        out.append("        }, { label: 'Font' }),")
    if d["regolazioni"]:
        out.append("        regolazioni: fields.object({")
        for r in d["regolazioni"]:
            campo = "integer" if r["passo"] >= 1 else "number"
            extra = ", step: %s" % r["passo"] if campo == "number" else ""
            out.append("          %s: fields.%s({ label: '%s', description: '%s', defaultValue: %s, validation: { min: %s, max: %s }%s }),"
                       % (r["chiave"], campo, r["etichetta"], r["descrizione"].replace("'", "\\'"), r["valore"], r["min"], r["max"], extra))
        out.append("        }, { label: 'Regolazioni di MCDX Mood' }),")
    out += ["      },", "    }),"]
    return "\n".join(out) + "\n"


def yaml_astro(d, yv):
    out = []
    if d["palette"]:
        out.append("colori:")
        out += ["  %s: %s" % (js_id(p["slug"]), yv(p["color"])) for p in d["palette"]]
    if d["famiglie"]:
        out.append("font:")
        out += ["  %s: ''" % f["slug"] for f in d["famiglie"]]
    if d["regolazioni"]:
        out.append("regolazioni:")
        out += ["  %s: %s" % (r["chiave"], r["valore"]) for r in d["regolazioni"]]
    return "\n".join(out) + "\n" if out else "{}\n"


def componente_astro(d):
    """src/components/Aspetto.astro: icone e variabili CSS scelte nel pannello (nella testata di ogni pagina, dentro Seo)"""
    dati = {"colori": {js_id(p["slug"]): [p["slug"], p["color"]] for p in d["palette"]},
            "font": {f["slug"]: f["fontFamily"] for f in d["famiglie"]},
            "sistema": [s for _e, s in FONT_SISTEMA],
            "regolazioni": {r["chiave"]: [r["var"], r["valore"], r["unita"]] for r in d["regolazioni"]},
            "icone": d["icone"], "favicon": d["favicon"]}
    return ASPETTO_COMPONENT.replace("@@DATI@@", json.dumps(dati, ensure_ascii=False, indent=1))


ASPETTO_COMPONENT = r"""---
// Generato da mcdx sites template: l'aspetto scelto nel pannello («Aspetto»): icone del sito e variabili CSS
// (colori, font, regolazioni di MCDX Mood). Il CSS del template legge le variabili con i suoi valori come riserva.
import { aspetto } from '../lib/contenuti.js';

const T = @@DATI@@;
const a = await aspetto();
const css = [];
for (const [k, [slug, base]] of Object.entries(T.colori)) {
  const v = String((a.colori || {})[k] || '').trim();
  if (/^#[0-9a-fA-F]{6}$/.test(v) && v.toLowerCase() !== base) css.push(`--mcdx-c-${slug}:${v}`);
}
for (const k of Object.keys(T.font)) {
  const v = String((a.font || {})[k] || '');
  const stack = v.startsWith('tema:') ? T.font[v.slice(5)] : v.startsWith('sistema:') ? T.sistema[+v.slice(8)] : '';
  if (stack) css.push(`--mcdx-f-${k}:${stack}`);
}
for (const [k, [nome, base, unita]] of Object.entries(T.regolazioni)) {
  const v = (a.regolazioni || {})[k];
  if (typeof v === 'number' && v !== base) css.push(`${nome}:${v}${unita}`);
}
const stile = '.mcdx-logo{max-height:2.5rem;width:auto;vertical-align:middle}' + (css.length ? `:root:root{${css.join(';')}}` : '');
const tipo = (u) => (/\.svg(\?|$)/i.test(u) ? 'image/svg+xml' : /\.png(\?|$)/i.test(u) ? 'image/png' : /\.ico(\?|$)/i.test(u) ? 'image/x-icon' : undefined);
const telefono = a.icona_telefono || (!a.favicon && T.favicon && /\.png(\?|$)/i.test(T.favicon) ? T.favicon : null);
const icone = a.favicon ? [{ rel: 'icon', href: a.favicon, type: tipo(a.favicon) }] : T.icone.filter((i) => !(telefono && i.rel.includes('apple-touch-icon')));
---
{icone.map((i) => <link rel={i.rel} href={i.href} type={i.type || tipo(i.href)} sizes={i.sizes || undefined} />)}
{telefono && <link rel="apple-touch-icon" href="/icone/apple-touch-icon.png" />}
{telefono && <link rel="manifest" href="/icone/manifest.webmanifest" />}
<style is:inline set:html={stile}></style>
"""

ICONE_ENDPOINT = r"""// Generato da mcdx sites template: icone per telefoni (schermata Home di iPhone e Android) ricavate
// dall'icona scelta nel pannello («Aspetto» → Icona per telefoni), alla compilazione.
import fs from 'node:fs';
import path from 'node:path';
import sharp from 'sharp';
import { aspetto, seoSito } from '../../lib/contenuti.js';

const MISURE = { 'apple-touch-icon.png': 180, 'icona-192.png': 192, 'icona-512.png': 512 };
const FAVICON = @@FAVICON@@;

async function sorgente() {
  const a = await aspetto();
  const u = a.icona_telefono || (!a.favicon && FAVICON && /\.png(\?|$)/i.test(FAVICON) ? FAVICON : null);
  if (!u) return null;
  const f = path.join(process.cwd(), 'public', String(u).split('?')[0].replace(/^\/+/, ''));
  return fs.existsSync(f) ? f : null;
}

export async function getStaticPaths() {
  return (await sorgente()) ? [...Object.keys(MISURE), 'manifest.webmanifest'].map((icona) => ({ params: { icona } })) : [];
}

export async function GET({ params }) {
  const f = await sorgente();
  if (params.icona === 'manifest.webmanifest') {
    const s = await seoSito();
    return new Response(JSON.stringify({
      name: s.sito || '', short_name: String(s.sito || '').split(/\s[—–|-]\s/)[0], display: 'browser', start_url: '/',
      icons: [192, 512].map((n) => ({ src: `/icone/icona-${n}.png`, sizes: `${n}x${n}`, type: 'image/png' })),
    }), { headers: { 'Content-Type': 'application/manifest+json' } });
  }
  const n = MISURE[params.icona];
  const apple = params.icona.startsWith('apple');   // iPhone: niente trasparenza (sfondo bianco)
  let img = sharp(f).resize(n, n, { fit: 'contain', background: { r: 255, g: 255, b: 255, alpha: apple ? 1 : 0 } });
  if (apple) img = img.flatten({ background: '#ffffff' });
  const png = await img.png().toBuffer();
  return new Response(png, { headers: { 'Content-Type': 'image/png' } });
}
"""


def scrivi_astro(proj, d, yv):
    """componente, rotta delle icone, valori iniziali; il pannello lo aggiunge mcdx_template (singletons)"""
    comp = os.path.join(proj, "src", "components")
    os.makedirs(comp, exist_ok=True)
    open(os.path.join(comp, "Aspetto.astro"), "w", encoding="utf-8").write(componente_astro(d))
    ic = os.path.join(proj, "src", "pages", "icone")
    os.makedirs(ic, exist_ok=True)
    open(os.path.join(ic, "[icona].ts"), "w", encoding="utf-8").write(ICONE_ENDPOINT.replace("@@FAVICON@@", json.dumps(d["favicon"])))
    imp = os.path.join(proj, "src", "content", "impostazioni")
    os.makedirs(imp, exist_ok=True)
    open(os.path.join(imp, "aspetto.yaml"), "w", encoding="utf-8").write(yaml_astro(d, yv))
