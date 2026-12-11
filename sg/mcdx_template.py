#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites template — da un template HTML marcato a un progetto Astro + Keystatic.

Uso:  mcdx_template.py <cartella-template> <cartella-progetto> [--site https://example.com] [--schema schema.yaml] [--no-assets]
                       [--lingua en|it|…]   (predefinita: il lang del template se c'è sg/lingue/<lang>.json, altrimenti en)

Il template può essere marcato in due modi (anche insieme):
  - segnaposto alla Liquid: {{ prodotto.nome }}, {{ prodotto.prezzo | prezzo | obbligatorio }} …
  - marcatura automatica di "mcdx sites mark": data-mcdx="articolo", "titolo", "data", "immagine" …

Esce un progetto Astro pronto per mcdx (sorgente git o caricamento):
  - una pagina .astro per ogni pagina del template, con gli elenchi generati dai contenuti;
  - una pagina di dettaglio per ogni tipo di contenuto (/<tipo>/<slug>/);
  - keystatic.config.ts con le collezioni (il data entry del cliente) e le voci d'esempio;
  - i file statici del template (css, js, immagini) in public/.
"""
import json, os, posixpath, re, shutil, sys
from bs4 import BeautifulSoup, Comment, Doctype, NavigableString, Tag

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph
import mcdx_nav
import mcdx_testi

VERSIONS = {  # versioni provate insieme
    "astro": "7.4.12", "@keystatic/core": "0.6.10", "@keystatic/astro": "6.0.0", "@astrojs/react": "7.1.9",
    "react": "19.3.1", "react-dom": "19.3.1", "@markdoc/markdoc": "0.5.13",
}
# marcatura automatica (mcdx sites mark) → campo del tipo "articolo"
AUTO_FIELDS = {"titolo": "titolo", "sottotitolo": "riassunto", "riassunto": "riassunto", "data": "data", "autore": "autore",
               "immagine": "immagine", "immagine-sfondo": "immagine", "categoria": "categoria", "testo": "testo",
               "link": "link", "lettura": "lettura"}
LIST_MARKS = ("elenco", "ultimi", "correlati")


# ----------------------------------------------------------------------------- 1. marcatura automatica → segnaposto
def ph_text(t, f):
    return "{{ %s.%s }}" % (t, f)


def set_field(el, t, f):
    """mette il segnaposto del campo nell'elemento marcato"""
    if f == "link":
        a = el if el.name == "a" else el.find("a")
        if a is not None:
            a["href"] = ph_text(t, "link")
        return
    if f == "immagine":
        img = el if el.name == "img" else el.find("img")
        if img is not None:
            img["alt"] = ph_text(t, "immagine")
            return
        st = el.get("style", "")
        if "url(" in st:   # immagine di sfondo
            el["style"] = re.sub(r"url\((['\"]?)[^)'\"]*\1\)", "url('%s')" % ph_text(t, "immagine"), st)
        return
    el.clear()
    el.append(ph_text(t, f))


AUTO_ENTRIES = []   # contenuti originali delle schede modello e delle pagine di dettaglio marcate


def original_value(el, f):
    if f == "immagine":
        img = el if el.name == "img" else el.find("img")
        if img is not None:
            return img.get("src")
        m = re.search(r"url\((['\"]?)([^)'\"]+)\1\)", el.get("style", ""))
        return m.group(2) if m else None
    if f == "testo":
        return html_to_markdoc(el)
    if f == "link":
        return None
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) or None


def normalize_auto(soup):
    """data-mcdx="articolo"/"titolo"/... (mcdx sites mark) → segnaposto; restituisce quanti campi convertiti"""
    n = 0
    for card in soup.find_all(attrs={"data-mcdx": "articolo"}):
        orig = {}
        for el in card.find_all(attrs={"data-mcdx": True}):
            f = AUTO_FIELDS.get(el["data-mcdx"])
            if f:
                v = original_value(el, f)
                if v: orig[f] = v
                set_field(el, "articolo", f); del el["data-mcdx"]; n += 1
        if orig.get("titolo"):
            AUTO_ENTRIES.append(orig)
        card["data-mcdx-scheda"] = "articolo"
        if card.name == "a" or card.get("data-mcdx-link"):
            card["href"] = ph_text("articolo", "link")
        for el in card.find_all(attrs={"data-mcdx-link": True}):
            el["href"] = ph_text("articolo", "link"); del el["data-mcdx-link"]
        card["data-mcdx"] = "modello:articolo"
    # campi rimasti fuori dalle schede: la pagina è il dettaglio di un articolo
    orig = {}
    for el in soup.find_all(attrs={"data-mcdx": True}):
        f = AUTO_FIELDS.get(el["data-mcdx"])
        if f and not el.find_parent(attrs={"data-mcdx": "esempio"}) and not el.find_parent(attrs={"data-mcdx-scheda": True}):
            v = original_value(el, f)
            if v: orig[f] = v
            set_field(el, "articolo", f); del el["data-mcdx"]; n += 1
    if orig.get("titolo"):
        AUTO_ENTRIES.append(orig)
    for el in soup.find_all(attrs={"data-mcdx": True}):
        if el["data-mcdx"] in LIST_MARKS:
            el["data-mcdx-elenco"] = el["data-mcdx"]; del el["data-mcdx"]
    return n


def html_to_markdoc(el):
    """testo dell'articolo d'esempio → Markdoc (paragrafi, titoli, citazioni, elenchi, link, grassetto, corsivo)"""
    def inline(n):
        out = []
        for c in n.children:
            if isinstance(c, NavigableString):
                out.append(re.sub(r"\s+", " ", str(c)))
            elif c.name in ("strong", "b"):
                out.append("**%s**" % inline(c).strip())
            elif c.name in ("em", "i"):
                out.append("_%s_" % inline(c).strip())
            elif c.name == "a":
                out.append("[%s](%s)" % (inline(c).strip(), c.get("href", "")))
            elif c.name == "br":
                out.append("\n")
            else:
                out.append(inline(c))
        return "".join(out)
    blocks = []
    for c in el.find_all(["p", "h2", "h3", "h4", "blockquote", "ul", "ol", "img"], recursive=True):
        if c.find_parent(["blockquote", "ul", "ol"]) not in (None,) and c.name != "img" and c.find_parent(["blockquote", "ul", "ol"]) is not el:
            if c.name == "p" and c.find_parent("blockquote"):
                continue
        if c.name == "p" and not c.find_parent("blockquote"):
            t = inline(c).strip()
            if t: blocks.append(t)
        elif c.name in ("h2", "h3", "h4"):
            blocks.append("#" * int(c.name[1]) + " " + inline(c).strip())
        elif c.name == "blockquote":
            blocks.append("> " + re.sub(r"\s+", " ", c.get_text(" ", strip=True)))
        elif c.name in ("ul", "ol"):
            blocks.append("\n".join(("- " if c.name == "ul" else "1. ") + inline(li).strip() for li in c.find_all("li", recursive=False)))
        elif c.name == "img" and c.get("src"):
            src = c["src"] if re.match(r"^([a-z]+:|/)", c["src"]) else "/" + re.sub(r"^(\./)+", "", c["src"])
            blocks.append("![%s](%s)" % (c.get("alt", ""), src))
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------- 2. pagine Astro
TOKEN = "MCDXTOK%dX"


class Page:
    def __init__(self, schema, routes, kind="page", t=None, var=None):
        self.schema, self.routes, self.kind, self.t = schema, routes, kind, t
        self.var = var                 # nome della variabile della voce (dettaglio: "entry")
        self.filtro = None             # pagina riepilogativa: (tipo dell'elenco, campo, multiplo)
        self.seo_import = ""
        self.nav_import = ""   # menu e piè di pagina dal pannello (mcdx_nav)
        self.vuoto = False
        self.tokens, self.uses, self.rich = {}, set(), set()

    def tok(self, expr):
        k = TOKEN % len(self.tokens)
        self.tokens[k] = expr
        return k


def field_type(schema, t, f):
    return (schema.get(t, {}).get("campi", {}).get(f) or {}).get("tipo", "text")


def canon_type(t):
    return next((k for k, v in ph.STANDARD.items() if t in v["alias"]), t)


def expr_for(page, t, f, var):
    """espressione Astro che mostra il campo f della voce var"""
    t = canon_type(t)
    tp = field_type(page.schema, t, f)
    if f in ("link", "url") and tp in ("url", "text"):
        return "`%s${%s.slug}/`" % (page.routes[t], var)
    if tp.startswith("ref:"):
        page.uses.add("ref:" + tp[4:])
        return "nomeDi(%s, %s.%s)" % (json.dumps(tp[4:]), var, f)
    if tp == "date":
        return "dataIt(%s.%s)" % (var, f)
    if tp == "rich":
        page.rich.add(f)
        return "%s.%s_html" % (var, f)
    if tp == "list":
        return "(%s.%s || []).join(', ')" % (var, f)
    if f == "lettura":
        return "%s.lettura" % var
    return "(%s.%s ?? '')" % (var, f)


def replace_placeholders(page, root, var_for):
    """sostituisce i segnaposto con segnalini; var_for(tipo) → variabile della voce in quel punto"""
    for s in list(root.find_all(string=ph.PH)):
        if s.parent is None or s.parent.name in ("script", "style"):
            continue
        txt = str(s)
        only = ph.PH.fullmatch(txt.strip())
        if only:
            t, f = canon_type(only.group(1)), only.group(2)
            tp = field_type(page.schema, t, f)
            el = s.parent
            if tp == "rich" and len([c for c in el.contents if not (isinstance(c, NavigableString) and not c.strip())]) == 1:
                v = var_for(t)
                el["set:html"] = page.tok("%s.%s_html" % (v, f)); page.rich.add(f)
                s.replace_with("")
                continue
            if tp == "list" and el.name == "li":
                v = var_for(t)
                keep_spaces(el)
                el.insert_before(page.tok("@@MAPSTART (%s.%s || []).map((voce) => (" % (v, f)))
                s.replace_with(page.tok("voce"))
                el.insert_after(page.tok("@@MAPEND"))
                continue
        out = ph.PH.sub(lambda m: page.tok(expr_for(page, m.group(1), m.group(2), var_for(canon_type(m.group(1))))), txt)
        s.replace_with(out)
    for e in root.find_all(True):
        for a in list(e.attrs):
            v = e.get(a)
            if not isinstance(v, str) or not ph.PH.search(v):
                continue
            ms = list(ph.PH.finditer(v))
            m0 = ms[0]
            t, f = canon_type(m0.group(1)), m0.group(2)
            tp = field_type(page.schema, t, f)
            if tp == "image" and e.name == "img" and a in ("alt", "src", "data-src"):
                var = var_for(t)
                e["src"] = page.tok("%s.%s" % (var, f))
                name = next((g for g in ("nome", "titolo") if g in page.schema.get(t, {}).get("campi", {})), None)
                e["alt"] = page.tok("%s.%s ?? ''" % (var, name)) if name else ""
                e.attrs.pop("data-src", None)
                continue
            if len(ms) == 1 and m0.group(0) == v.strip():
                e[a] = page.tok(expr_for(page, t, f, var_for(t)))
            else:   # segnaposto dentro un testo più lungo: stringa modello
                parts, pos = [], 0
                for m in ms:
                    parts.append(v[pos:m.start()].replace("`", "\\`").replace("${", "\\${"))
                    parts.append("${%s}" % expr_for(page, canon_type(m.group(1)), m.group(2), var_for(canon_type(m.group(1)))))
                    pos = m.end()
                parts.append(v[pos:].replace("`", "\\`").replace("${", "\\${"))
                e[a] = page.tok("`" + "".join(parts) + "`")


REF_RX = re.compile(r'^nomeDi\("(\w+)", (\w+)\.(\w+)\)$')


def link_refs(page, root):
    """nome di una voce collegata dentro un link (categoria, autore) → link alla sua pagina riepilogativa"""
    for a in root.find_all("a"):
        refs = [page.tokens[k] for k in page.tokens if k in a.get_text() and REF_RX.match(page.tokens[k])]
        href = a.get("href", "")
        if len(refs) != 1 or (href and href in page.tokens):
            continue
        rest = a.get_text()
        for k in page.tokens:
            rest = rest.replace(k, "")
        if len(rest.strip()) > 3 or a.find(["img", "h1", "h2", "h3", "p", "div"]):   # link di tutta la scheda: non è il nome
            continue
        r, var, f = REF_RX.match(refs[0]).groups()
        if r not in SUMMARY_TYPES:
            continue
        a["href"] = page.tok("`/%s/${%s.%s}/`" % (seg(r), var, f))


def fix_links(soup, pages, detail_files):
    """index.html → /, chi-siamo.html → /chi-siamo/; css, js e immagini relativi → assoluti; esempi di dettaglio → /tipo/"""
    for e in soup.find_all(True):
        for a in ("href", "src", "data-src", "action", "poster"):
            v = e.get(a)
            if not isinstance(v, str) or not v or v.startswith(("#", "MCDXTOK", "mailto:", "tel:", "data:", "javascript:")) \
                    or re.match(r"^[a-z]+://|^//", v, re.I):
                continue
            path, _, frag = v.partition("#")
            path = re.sub(r"^(\./)+", "", path)
            if path.endswith(".html"):
                name = os.path.basename(path)[:-5]
                if name in detail_files:
                    e[a] = detail_files[name]
                else:
                    e[a] = "/" if name == "index" else "/%s/" % name
                if frag:
                    e[a] += "#" + frag
            elif not path.startswith("/"):
                e[a] = "/" + path + (("#" + frag) if frag else "")
        st = e.get("style")
        if isinstance(st, str) and "url(" in st:
            e["style"] = re.sub(r"url\((['\"]?)(?!['\"]?(?:[a-z]+:|/|MCDXTOK))([^)'\"]+)\1\)", r"url(\1/\2\1)", st)


def to_astro(page, soup, frontmatter):
    """serializza e sostituisce i segnalini con le espressioni Astro"""
    for c in soup.find_all(string=lambda x: isinstance(x, Comment)):
        c.extract()
    if soup.body is not None:
        soup.body.attrs.pop("data-mcdx-pagina", None)
    for s in soup.find_all("script"):
        if not s.get("type") or s.get("type") in ("text/javascript", "module"):
            s["is:inline"] = ""
    # le graffe del testo normale per Astro sono espressioni: si proteggono
    for s in list(soup.find_all(string=True)):
        if isinstance(s, (Comment, Doctype)) or (s.parent is not None and s.parent.name in ("script", "style")):
            continue
        if "{" in s or "}" in s:
            s.replace_with(s.replace("{", "MCDXLBRACE").replace("}", "MCDXRBRACE"))
    html = soup.decode(formatter="minimal")
    html = html.replace('is:inline=""', "is:inline")
    html = html.replace("MCDXLBRACE", "{'{'}").replace("MCDXRBRACE", "{'}'}")
    for k, expr in sorted(page.tokens.items(), key=lambda kv: -len(kv[0])):
        if expr.startswith("@@MAPSTART "):
            html = html.replace(k, "{" + expr[len("@@MAPSTART "):])
        elif expr == "@@MAPEND":
            html = html.replace(k, "))}")
        elif expr.startswith("@@LISTSTART "):
            html = html.replace(k, "{" + expr[len("@@LISTSTART "):])
        elif expr == "@@LISTEND":
            html = html.replace(k, "))}")
        elif expr.startswith("@@RAW "):
            html = html.replace(k, expr[len("@@RAW "):])
        elif expr == "@@LISTEND</Fragment>":
            html = html.replace(k, "</Fragment>))}")
        else:
            html = re.sub(r'(\s[\w:-]+)="%s"' % k, lambda m: "%s={%s}" % (m.group(1), expr), html)
            html = html.replace(k, "{%s}" % expr)
    return "---\n" + frontmatter + "---\n" + html + "\n"


def frontmatter(page, need):
    """need: insieme dei tipi da caricare; per il dettaglio: page.t"""
    out = ["import { leggi, nomeDi, dataIt } from '../lib/contenuti.js';" if page.kind == "page"
           else "import { leggi, nomeDi, dataIt } from '../../lib/contenuti.js';"]
    if page.kind == "detail":
        out.append("export async function getStaticPaths() {")
        out.append("  const voci = await leggi(%s);" % json.dumps(page.t))
        out.append("  return voci.map((entry) => ({ params: { slug: entry.slug }, props: { entry } }));")
        out.append("}")
        out.append("const { entry } = Astro.props;")
    for t in sorted(need):
        out.append("const voci_%s = await leggi(%s);" % (t, json.dumps(t)))
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------- 3. Keystatic
def ks_label(s):
    return re.sub(r"\s+", " ", s).strip().replace("\\", "\\\\").replace("'", "\\'")   # su una riga


def ks_field(t, f, v, slug_field):
    l = ks_label(v.get("etichetta") or ph.label(f))
    req = bool(v.get("obbligatorio"))
    desc = (", description: '%s'" % ks_label(v["aiuto"])) if v.get("aiuto") else ""
    tp = v["tipo"]
    if f == slug_field:
        return "fields.slug({ name: { label: '%s'%s } })" % (l, ", validation: { length: { min: 1 } }" if True else "")
    if tp in ("text", "multiline", "price"):
        val = []
        if req:
            val.append("min: 1")
        if v.get("max"):
            val.append("max: %d" % v["max"])
        extra = (", validation: { length: { %s } }" % ", ".join(val)) if val else ""
        ml = ", multiline: true" if tp == "multiline" else ""
        lab = l + (" (es. 24,90)" if tp == "price" else "")
        return "fields.text({ label: '%s'%s%s%s })" % (lab, desc, ml, extra)
    if tp.startswith("ref:"):
        ref = tp[4:]
        if v.get("molti"):
            return "fields.multiRelationship({ label: '%s', collection: '%s'%s })" % (l, ref, desc)
        return "fields.relationship({ label: '%s', collection: '%s'%s%s })" % (l, ref, desc, ", validation: { isRequired: true }" if req else "")
    if tp == "select":
        opts = ", ".join("{ label: '%s', value: '%s' }" % (ks_label(c), ph.slugify(c)) for c in v.get("scelte") or ["—"])
        first = ph.slugify((v.get("scelte") or ["—"])[0]) or "x"
        return "fields.select({ label: '%s'%s, options: [%s], defaultValue: '%s' })" % (l, desc, opts, first)
    if tp == "rich":
        return "fields.markdoc({ label: '%s'%s, extension: 'mdoc' })" % (l, desc)
    if tp == "image":
        return ("fields.image({ label: '%s'%s, directory: 'public/immagini/%s', publicPath: '/immagini/%s/'%s })"
                % (l, desc, t, t, ", validation: { isRequired: true }" if req else ""))
    if tp == "gallery":
        return ("fields.array(fields.image({ label: 'Immagine', directory: 'public/immagini/%s', publicPath: '/immagini/%s/' }), { label: '%s' })"
                % (t, t, l))
    if tp == "number":
        return "fields.integer({ label: '%s'%s })" % (l, desc)
    if tp == "date":
        return "fields.date({ label: '%s'%s%s })" % (l, desc, ", validation: { isRequired: true }" if req else "")
    if tp == "url":
        return "fields.url({ label: '%s'%s })" % (l, desc)
    if tp == "list":
        return "fields.array(fields.text({ label: 'Voce' }), { label: '%s', itemLabel: (p) => p.value })" % l
    if tp == "bool":
        return "fields.checkbox({ label: '%s'%s })" % (l, desc)
    return "fields.text({ label: '%s'%s })" % (l, desc)


def slug_field_of(campi):
    return next((f for f in ("nome", "titolo", "title", "name") if f in campi), next(iter(campi)))


def rich_field_of(campi):
    return next((f for f, v in campi.items() if v["tipo"] == "rich"), None)


def keystatic_config(schema, proj=None):
    out = ["// Generato da mcdx sites template: il data entry del sito (collezioni ricavate dal template).",
           "// Si può modificare: i campi aggiunti qui compaiono nel pannello; per mostrarli va aggiornata la pagina.",
           "import { config, collection, singleton, fields } from '@keystatic/core';", "",
           "export default config({",
           "  storage: { kind: 'local' },",
           "  ui: { brand: { name: 'Contenuti del sito' } },",
           "  collections: {"]
    for t, d in schema.items():
        campi = {f: v for f, v in d["campi"].items() if f not in ("link", "url", "lettura")}
        if not campi:
            continue
        order = list(ph.STANDARD.get(t, {}).get("campi", {}))   # tipi standard: ordine abituale dei campi
        campi = dict(sorted(campi.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order)))
        slug, rich = slug_field_of(campi), rich_field_of(campi)
        out += ["    %s: collection({" % t,
                "      label: '%s'," % ks_label(d.get("etichetta") or ph.label(t)),
                "      slugField: '%s'," % slug,
                "      path: 'src/content/%s/*'," % t,
                "      format: { contentField: '%s' }," % rich if rich else "      format: { data: 'yaml' },",
                "      schema: {"]
        for f, v in campi.items():
            out.append("        %s: %s," % (f, ks_field(t, f, v, slug)))
        out += ["        seo_titolo: fields.text({ label: 'Titolo per Google', description: 'Se vuoto: il %s' }),"
                % ph.label(slug).lower(),
                "        seo_descrizione: fields.text({ label: 'Descrizione per Google', multiline: true, validation: { length: { max: 160 } } }),",
                "      },", "    }),"]
    extra = os.path.join(proj, ".mcdx", "singletons.ts") if proj else ""
    extra = open(extra, encoding="utf-8").read() if extra and os.path.isfile(extra) else ""
    sing = SEO_SINGLETON.splitlines()
    if extra:   # impostazioni in più (menu e piè di pagina): prima della chiusura di singletons
        sing = sing[:-1] + extra.rstrip("\n").splitlines() + sing[-1:]
    if proj:   # sito in più lingue: le copie per lingua di collezioni e impostazioni
        import mcdx_lingue
        i0 = out.index("  collections: {") + 1
        c_ts, s_ts = mcdx_lingue.varianti_keystatic("\n".join(out[i0:]) + "\n", "\n".join(sing[1:-1]) + "\n", proj)
        if c_ts:
            out += c_ts.rstrip("\n").splitlines()
        if s_ts:
            sing = sing[:-1] + s_ts.rstrip("\n").splitlines() + sing[-1:]
    out += ["  },"] + sing + ["});", ""]
    return "\n".join(out)


SEO_SINGLETON = """  singletons: {
    seo: singleton({
      label: 'SEO del sito',
      path: 'src/content/impostazioni/seo',
      format: { data: 'yaml' },
      schema: {
        sito: fields.text({ label: 'Nome del sito', description: 'Dopo il titolo di ogni pagina e nelle anteprime social' }),
        separatore: fields.text({ label: 'Separatore tra titolo e nome', defaultValue: '–' }),
        descrizione: fields.text({ label: 'Descrizione predefinita', description: 'Per le pagine senza descrizione', multiline: true, validation: { length: { max: 160 } } }),
        immagine: fields.image({ label: 'Immagine per i social', description: 'Anteprima su WhatsApp, Facebook, LinkedIn (1200×630)', directory: 'public/immagini/seo', publicPath: '/immagini/seo/' }),
        pagine: fields.array(
          fields.object({
            percorso: fields.text({ label: 'Pagina', description: 'Indirizzo, es. /chi-siamo/ (la home è /)' }),
            titolo: fields.text({ label: 'Titolo per Google', validation: { length: { max: 70 } } }),
            descrizione: fields.text({ label: 'Descrizione per Google', multiline: true, validation: { length: { max: 160 } } }),
            immagine: fields.image({ label: 'Immagine per i social', directory: 'public/immagini/seo', publicPath: '/immagini/seo/' }),
            noindex: fields.checkbox({ label: 'Non mostrare su Google' }),
          }),
          { label: 'Pagine del sito', itemLabel: (p) => p.fields.percorso.value || '/' }
        ),
      },
    }),
  },"""


def yaml_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "\n" + "\n".join("  - " + yaml_val(x) for x in v) if v else "[]"
    return json.dumps(str(v), ensure_ascii=False)


def to_number(v):
    m = re.search(r"\d+", str(v))
    return int(m.group(0)) if m else None


OGGI = __import__('datetime').date.today().isoformat()


def write_entries(proj, schema, entries):
    n = 0
    for t, items in entries.items():
        campi = schema.get(t, {}).get("campi", {})
        if not campi:
            continue
        slug_f, rich = slug_field_of(campi), rich_field_of(campi)
        d = os.path.join(proj, "src", "content", t)
        os.makedirs(d, exist_ok=True)
        for e in items:
            slug = e.get("slug") or ph.slugify(str(e.get(slug_f, "voce")))
            data = []
            for f, v in campi.items():
                if f in ("link", "url", "lettura", rich, slug_f) or f not in e:
                    continue
                val = e[f]
                if v["tipo"] == "number":
                    val = to_number(val)
                    if val is None:
                        continue
                if v["tipo"] == "select":
                    val = ph.slugify(str(val))
                if v["tipo"] == "list" and not isinstance(val, list):
                    val = [x.strip() for x in str(val).split(",") if x.strip()]
                if v["tipo"] == "date":
                    val = iso_date(val)
                    if not val:
                        continue
                if v.get("max") and isinstance(val, str) and len(val) > int(v["max"]):   # testo d'esempio troppo lungo
                    val = val[:int(v["max"]) - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
                if str(v["tipo"]).startswith("ref:"):
                    val = [ph.slugify(str(x)) for x in val] if isinstance(val, list) else ph.slugify(str(val))
                data.append("%s: %s" % (f, yaml_val(val)))
            for f, v in campi.items():   # campo obbligatorio senza valore nel modello: data di oggi
                if v["tipo"] == "date" and v.get("obbligatorio", True) and f not in e and f in campi:
                    data.append("%s: %s" % (f, yaml_val(OGGI)))
            head = "%s: %s\n" % (slug_f, yaml_val(e.get(slug_f, slug))) + "".join(x + "\n" for x in data)
            if rich and not e.get(rich):   # testo d'esempio: il riassunto della scheda, se c'è
                e[rich] = next((e[f] for f, v in campi.items() if v["tipo"] == "multiline" and e.get(f)), "")
            if rich:
                open(os.path.join(d, slug + ".mdoc"), "w", encoding="utf-8").write("---\n" + head + "---\n" + str(e.get(rich, "")) + "\n")
            else:
                open(os.path.join(d, slug + ".yaml"), "w", encoding="utf-8").write(head)
            n += 1
    return n


MESI = {m: i for i, m in enumerate(("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre").split(), 1)}
MESI.update({m: i for i, m in enumerate(("january february march april may june july august september october november december").split(), 1)})


def iso_date(s):
    s = str(s).strip().lower()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return m.group(0)
    m = re.match(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s)
    if m:
        return "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1)))
    m = re.match(r"([a-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})", s) or None
    if m and m.group(1)[:3] in [k[:3] for k in MESI]:
        mo = next(v for k, v in MESI.items() if k[:3] == m.group(1)[:3])
        return "%s-%02d-%02d" % (m.group(3), mo, int(m.group(2)))
    m = re.match(r"(\d{1,2})\s+([a-z]+)\.?,?\s+(\d{4})", s)
    if m and m.group(2)[:3] in [k[:3] for k in MESI]:
        mo = next(v for k, v in MESI.items() if k[:3] == m.group(2)[:3])
        return "%s-%02d-%02d" % (m.group(3), mo, int(m.group(1)))
    return None


LINGUE_JS = r"""// Generato da mcdx sites (mcdx-lingue.yaml): lingue del sito e indirizzi. Non modificare a mano: mcdx sites languages <progetto> sync
export const BASE = %(base)s;
export const LINGUE = %(lingue)s;
export const VOCI = %(voci)s;   // collezione → indirizzo delle sue pagine nella lingua principale
const SITO = (typeof process !== 'undefined' && process.env.MCDX_SITE) || %(sito)s;
// in sviluppo (npm run dev, sito di sviluppo di mcdx sites dev) le lingue su un dominio si vedono con il prefisso /<lingua>/
const SVILUPPO = import.meta.env.DEV || (typeof process !== 'undefined' && !!process.env.MCDX_NOINDEX);
const COLL_DI = Object.fromEntries(Object.entries(VOCI).filter(([, v]) => v !== '/').map(([c, v]) => [v.split('/')[1], c]));

// indirizzo di una pagina (scritto nella lingua principale: /chi-siamo/, /articolo/x/) nella lingua indicata
export function url(lingua, percorso, da = lingua, assoluto = false) {
  if (typeof percorso !== 'string' || !percorso.startsWith('/') || percorso.startsWith('//')) return percorso;
  const L = LINGUE[lingua] || LINGUE[BASE];
  const parti = percorso.split('/');
  const c = COLL_DI[parti[1]];
  if (c && L.seg && L.seg[c]) parti[1] = L.seg[c];
  let p = parti.join('/');
  const host = SVILUPPO ? '' : (L.host || '');
  if (host) return da === lingua && !assoluto ? p : host.replace(/\/$/, '') + p;
  p = (SVILUPPO && L.host ? '/' + lingua : L.prefisso || '') + p;
  return assoluto && !SVILUPPO ? SITO.replace(/\/$/, '') + p : p;   // in sviluppo tutto sullo stesso indirizzo
}
"""


LIB = r"""// Generato da mcdx sites template: lettura dei contenuti scritti con Keystatic.
import { createReader } from '@keystatic/core/reader';
import Markdoc from '@markdoc/markdoc';
import config from '../../keystatic.config';

import { BASE, url, LINGUE, VOCI } from './lingue.js';
export { url };

const reader = createReader(process.cwd(), config);
// collezioni e impostazioni delle altre lingue: articolo_en, navigazione_en… (mcdx sites languages)
const chiave = (nome, lingua) => (!lingua || lingua === BASE ? nome : `${nome}_${lingua}`);
// nel server di sviluppo (pannello, anteprima) si rilegge sempre: le modifiche si vedono subito
const fresco = import.meta.env.DEV;
const cache = new Map();

// tutte le voci di una collezione, con slug, contenuti in HTML e tempo di lettura
export async function leggi(nome, lingua) {
  const k = chiave(nome, lingua);
  if (cache.has(k) && !fresco) return cache.get(k);
  const col = reader.collections[k];
  const voci = [];
  if (!col) return voci;
  for (const { slug, entry } of await col.all()) {
    // traduzione automatica non ancora rivista: si vede nell'anteprima del pannello, non nel sito pubblicato
    if (k !== nome && entry.revisione === 'da-rivedere' && !fresco) continue;
    const v = { ...entry, slug };
    for (const [k, val] of Object.entries(entry)) {
      if (typeof val === 'function') {           // campo di testo ricco (Markdoc)
        const { node } = await val();
        v[k + '_html'] = Markdoc.renderers.html(Markdoc.transform(node))
          .replace(/<img /g, '<img loading="lazy" style="max-width:100%;height:auto" ');   // le immagini del testo stanno nella colonna
        const parole = v[k + '_html'].replace(/<[^>]+>/g, ' ').split(/\s+/).filter(Boolean).length;
        v.lettura = Math.max(1, Math.round(parole / 200)) + ' min';
      }
    }
    voci.push(v);
  }
  const ordine = (v) => v.data || '';
  voci.sort((a, b) => (ordine(b) > ordine(a) ? 1 : ordine(b) < ordine(a) ? -1 : 0));
  cache.set(k, voci);
  return voci;
}

const nomi = new Map();
// nome leggibile di una voce collegata (es. la categoria di un prodotto)
export function nomeDi(collezione, slug) {
  if (!slug) return '';
  const elenco = nomi.get(collezione) || [];
  const v = elenco.find((x) => x.slug === slug);
  return v ? (v.nome || v.titolo || slug) : slug;
}
export async function preparaNomi(collezioni, lingua) {
  for (const c of collezioni) nomi.set(c, await leggiUnite(c, lingua));
}
// collezioni collegate (categorie, autori) in un'altra lingua: le voci della lingua principale, con nome e testi
// tradotti dove c'è la traduzione; l'indirizzo resta quello della lingua principale (i collegamenti puntano lì)
export async function leggiUnite(nome, lingua) {
  const base = await leggi(nome);
  if (!lingua || lingua === BASE) return base;
  const tr = await leggi(nome, lingua);
  return base.map((v) => {
    const t = tr.find((x) => x.traduzione === v.slug);
    return t ? { ...v, ...t, slug: v.slug, unita: true } : { ...v, unita: true };
  });
}

const impostazioni = new Map();
async function singleton(nome, lingua) {
  const k = chiave(nome, lingua);
  if (!impostazioni.has(k) || fresco) impostazioni.set(k, (reader.singletons[k] && await reader.singletons[k].read()) || {});
  return impostazioni.get(k);
}
// menu e piè di pagina (pannello: "Menu e piè di pagina")
export async function navigazione(lingua) {
  const n = await singleton('navigazione', lingua);
  const a = await aspetto();
  return a.logo ? { ...n, logo: a.logo } : n;
}

// aspetto del sito (pannello: "Aspetto"): logo, icone, colori, font, regolazioni; uguale in tutte le lingue
export async function aspetto() {
  return singleton('aspetto');
}

// la voce del menu è la pagina corrente (o la sezione: /articolo/ per /articolo/mia-voce/)
export function attiva(percorso, link) {
  const n = (x) => String(x || '').split(/[?#]/)[0].replace(/\/?$/, '/');
  if (!link || /^[a-z]+:|^#/i.test(link)) return false;
  return n(link) === '/' ? n(percorso) === '/' : n(percorso).startsWith(n(link));
}

// testi di una pagina del template (pannello: "Testi · <pagina>")
export async function testiPagina(nome, lingua) {
  return singleton('testi_' + nome.replace(/\W+/g, '_'), lingua);
}
// testo su più righe: a capo → <br>, il resto senza HTML
export function a_capo(t) {
  return String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]).replace(/\n/g, '<br>');
}

// impostazioni SEO del sito (pannello: "SEO del sito"): nome, descrizione, immagine, tabella delle pagine
export async function seoSito(lingua) {
  return singleton('seo', lingua);
}

// la stessa pagina nelle altre lingue (hreflang, selettore): pagine fisse per indirizzo, voci per «traduzione»
export async function alternativePagina(percorso) {
  return Object.keys(LINGUE).map((l) => ({ lingua: l, url: url(l, percorso, null, true), link: url(l, percorso, null) }));
}
export async function alternativeVoce(collezione, entry, lingua) {
  if (entry.unita) return alternativePagina(percorsoVoce(collezione, entry.slug));
  const base = !lingua || lingua === BASE ? entry.slug : entry.traduzione;
  const out = [];
  for (const l of Object.keys(LINGUE)) {
    if (l === (lingua || BASE)) { out.push({ lingua: l, url: url(l, percorsoVoce(collezione, entry.slug), null, true), link: url(l, percorsoVoce(collezione, entry.slug), null) }); continue; }
    const voci = await leggi(collezione, l);
    const v = l === BASE ? voci.find((x) => x.slug === base) : voci.find((x) => x.traduzione === base);
    if (base && v) out.push({ lingua: l, url: url(l, percorsoVoce(collezione, v.slug), null, true), link: url(l, percorsoVoce(collezione, v.slug), null) });
  }
  return out;
}
const percorsoVoce = (collezione, slug) => (VOCI[collezione] ?? `/${collezione}/`) + slug + '/';

const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'];
export function dataIt(iso) {
  if (!iso) return '';
  const [a, m, g] = String(iso).split('-').map(Number);
  return `${g} ${MESI[m - 1]} ${a}`;
}
"""


def main(src, proj, site, over=None, risorse=True, lingua=None):
    if os.path.exists(proj) and os.listdir(proj):
        sys.exit("La cartella %s non è vuota." % proj)
    os.makedirs(proj, exist_ok=True)
    pages = {}
    for root, _d, files in os.walk(src):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), src)
            if f.endswith(".html") and not f.endswith(".anteprima.html") and os.sep not in rel:
                txt = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
                if re.search(r"\s(v-for|v-if|x-for|x-data|ng-repeat)=", txt):
                    print("  %s: pagina con template JavaScript (Vue/Alpine/Angular), esclusa" % f)
                    continue
                pages[re.sub(r"\W+", "-", f[:-5]).strip("-")] = BeautifulSoup(txt, "html.parser")
            elif not f.endswith((".html", ".md", ".json", ".ts")) and f not in ("LICENSE", "resoconto.md") and "node_modules" not in rel:
                dst = os.path.join(proj, "public", rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(root, f), dst)
    import mcdx_ruoli
    for nome_, soup_ in mcdx_ruoli.sottocartelle(src, pages).items():   # articles/titolo.html: modello della pagina articolo
        pages[nome_] = soup_
        print("  %s: pagina di dettaglio presa da una sottocartella del template" % nome_)
    report = []
    # aspetto: il CSS legge colori e font da variabili, le icone le scrive il componente Aspetto (pannello «Aspetto»)
    import mcdx_aspetto
    aspetto_d = mcdx_aspetto.astro(proj, pages, src) if pages else None
    # ruolo delle pagine: le pagine interne con la stessa struttura diventano voci della collezione «Pagine» con un layout comune
    import mcdx_ruoli
    ruoli_p = mcdx_ruoli.ruoli(pages)
    comuni, _speciali = mcdx_ruoli.interne(pages, ruoli_p)
    CATEGORIA_PAGINA.clear()
    CATEGORIA_PAGINA.extend(n for n in pages if ruoli_p[n] == "categoria")
    voci_pagine = []
    if comuni:
        for i, n in enumerate(comuni):
            s_ = pages[n]
            h1 = s_.find("h1")
            sub = mcdx_ruoli.sottotitolo(s_)
            sfondo = next((x for x in (h1.parents if h1 is not None else []) if isinstance(x.get("style"), str) and "url(" in x.get("style")), None)
            princ = mcdx_ruoli.testo_principale(s_)
            v = {"slug": ph.slugify(n), "titolo": h1.get_text(" ", strip=True) if h1 is not None else n.replace("-", " ").title()}
            for f_, el_ in (("sottotitolo", sub), ("immagine", sfondo), ("testo", princ)):
                if el_ is not None:
                    v[f_] = original_value(el_, f_)
            voci_pagine.append(v)
            if i == 0:   # la prima pagina è il layout: i suoi testi diventano i campi della voce
                for f_, el_ in (("titolo", h1), ("sottotitolo", sub), ("immagine", sfondo), ("testo", princ)):
                    if el_ is not None:
                        set_field(el_, "pagina", f_)
                s_.body["data-mcdx-pagina"] = "pagina"
        for n in comuni[1:]:
            del pages[n]
        report.append(("pagine", "Pagine", "%s: voci della collezione «Pagine», layout comune da %s.html" % (", ".join(comuni), comuni[0]), "alta"))
    auto = sum(normalize_auto(s) for s in pages.values())
    if auto:
        report.append(("template", "marcatura automatica", "%d campi convertiti in segnaposto" % auto, "alta"))
    schema, entries, conflicts = ph.apply(pages, report)
    if voci_pagine and "pagina" in schema:
        entries["pagina"] = voci_pagine
        campi_p = schema["pagina"]["campi"]
        if any(v.get("immagine") for v in voci_pagine):   # immagine di sfondo della testata (nello stile: il segnaposto non si vede)
            campi_p.setdefault("immagine", {"tipo": "image", "obbligatorio": False})
        if "sottotitolo" in campi_p:
            campi_p["sottotitolo"]["tipo"] = "text"
    for d_, f_, soup_ in mcdx_ruoli.articoli_sottocartelle(src):   # articles/*.html: testo completo delle voci
        orig = {}
        for el in soup_.find_all(attrs={"data-mcdx": True}):
            k = AUTO_FIELDS.get(el["data-mcdx"])
            if k and k != "link" and not el.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|esempio|correlati|elenco|ultimi)$")}):
                v = original_value(el, k)
                if v and k == "immagine" and not re.match(r"^([a-z]+:|/)", v):
                    v = posixpath.normpath(posixpath.join(d_, v))
                if v: orig.setdefault(k, v)
        if orig.get("titolo"):
            orig["_dettaglio"] = True
            gia = next((o for o in AUTO_ENTRIES if o.get("titolo") == orig["titolo"]), None)
            if gia is None:
                AUTO_ENTRIES.append(orig)
            else:
                for k, v in orig.items():
                    if k in ("testo", "data", "autore", "_dettaglio") or not gia.get(k):
                        gia[k] = v
    for orig in AUTO_ENTRIES:   # schede modello e pagina di dettaglio marcate: anche loro sono voci d'esempio
        lst = entries.setdefault("articolo", [])
        twin = next((e for e in lst if e.get("titolo") == orig["titolo"]), None)
        dett = orig.pop("_dettaglio", False)   # dalla pagina dell'articolo: contenuto vero, vale più dei valori ricavati
        if twin is not None:
            for k, v in orig.items():
                if dett and k in ("testo", "data", "autore", "categoria") or not twin.get(k):
                    twin[k] = v
        else:
            lst.insert(0, dict(orig))
    for t_, lst in entries.items():   # immagini relative del template → indirizzi del sito
        for e in lst:
            for k, v in list(e.items()):
                if (schema.get(t_, {}).get("campi", {}).get(k) or {}).get("tipo") == "image" and isinstance(v, str) \
                        and not re.match(r"^([a-z]+:|/)", v):
                    e[k] = "/" + re.sub(r"^(\./)+", "", v)
    for t_, lst in entries.items():   # la stessa voce in più elenchi (home e blog): una sola, con tutti i campi
        uniche, per_slug = [], {}
        for e in lst:
            k = e.get("slug") or ph.slugify(str(e.get("titolo") or e.get("nome") or ""))
            if k and k in per_slug:
                for f, v in e.items():
                    if not per_slug[k].get(f): per_slug[k][f] = v
                continue
            if k: per_slug[k] = e
            uniche.append(e)
        lst[:] = uniche
    for e in entries.get("articolo", []):
        e.setdefault("slug", ph.slugify(e["titolo"]))
        if e.get("autore") and "autore" in schema and str(schema["articolo"]["campi"].get("autore", {}).get("tipo", "")).startswith("ref:"):
            name = e["autore"]
            if not any(x.get("nome") == name or x.get("slug") == ph.slugify(name) for x in entries.get("autore", [])):
                entries.setdefault("autore", []).append({"nome": name, "slug": ph.slugify(name)})
            e["autore"] = ph.slugify(name)
    if "categoria" in schema:   # elenchi di categorie nel template (barra laterale): diventano le voci
        have = {x.get("slug") or ph.slugify(str(x.get("nome", ""))) for x in entries.get("categoria", [])}
        for soup in pages.values():
            for w in soup.find_all(attrs={"data-mcdx": "categorie"}):
                for a in w.find_all("a"):
                    nm = a.get_text(" ", strip=True)
                    if nm and ph.slugify(nm) not in have:
                        have.add(ph.slugify(nm))
                        entries.setdefault("categoria", []).append({"nome": nm, "slug": ph.slugify(nm)})
    for par, d in schema.items():   # voci d'esempio senza categoria: se ne assegna una, per vedere le pagine riepilogative
        for f, v in d["campi"].items():
            r = str(v["tipo"])[4:] if str(v["tipo"]).startswith("ref:") else None
            cats = [x.get("slug") or ph.slugify(str(x.get("nome", ""))) for x in entries.get(r or "", [])] if r == "categoria" else []
            items = entries.get(par, [])
            if cats and items and not any(e.get(f) for e in items):
                for i, e in enumerate(items):
                    e[f] = cats[i % len(cats)]
                report.append(("schema", "voci:%s.%s" % (par, f), "categorie d'esempio assegnate a rotazione", "media"))
    if over:   # schema scritto a mano: i suoi campi e le sue collezioni hanno la precedenza su quelli ricavati
        import mcdx_schema
        try:
            extra = mcdx_schema.load(open(over, encoding="utf-8").read())
        except mcdx_schema.Errore as e:
            sys.exit("%s: %s" % (over, e))
        for t_, d_ in extra.items():
            cur = schema.setdefault(t_, {"campi": {}, "elenchi": [], "dettaglio": None})
            if d_.get("etichetta"):
                cur["etichetta"] = d_["etichetta"]
            if d_.get("collegato_a"):
                cur.setdefault("collegato_a", d_["collegato_a"])
            for f_, v_ in d_["campi"].items():
                cur["campi"][f_] = v_
        report.append(("schema", "mcdx-schema.yaml", "da %s: %d collezioni" % (os.path.basename(over), len(extra)), "alta"))
    if not schema:
        sys.exit("Nessun segnaposto né marcatura trovati: prima mcdx sites mark (o i segnaposto {{ tipo.campo }}).")
    # tipi delle voci d'esempio: nomi canonici (articolo, prodotto…)
    import mcdx_lingua   # lingua del progetto: testi del pannello e indirizzi delle pagine
    lang_t = next((s_.html.get("lang") for s_ in [pages.get("index")] + list(pages.values()) if s_ is not None and s_.html is not None and s_.html.get("lang")), None)
    lingua = mcdx_lingua.scegli(lingua, lang_t)
    PERCORSI.clear()
    PERCORSI.update((mcdx_lingua.catalogo(lingua) or {}).get("_percorsi") or {})
    routes = {t: "/%s/" % seg(t) for t in schema}
    details = {}   # pagina del template → tipo di cui è il dettaglio
    for name, soup in pages.items():
        t = soup.body.get("data-mcdx-pagina") if soup.body else None
        if t and mcdx_ruoli.SINONIMI.get(t.strip().lower()) in ("home", "elenco", "categoria", "speciale"):
            t = None   # un ruolo, non il tipo di una collezione
        if t:
            details[name] = canon_type(t)
    # tipi con un elenco ma senza pagina di dettaglio nel template: se ne ricava una dalla pagina dell'elenco
    for t, d in schema.items():
        if t in details.values() or not d.get("elenchi") or d.get("collegata"):
            continue
        name = synth_detail(pages, t, d, report)
        if name:
            details[name] = t
    # collezioni collegate (categoria, autore…): una pagina riepilogativa per voce, con le voci collegate
    summaries = {}
    PAGES_LISTING.update({t: list(dict.fromkeys(d.get("elenchi", []))) for t, d in schema.items()})
    for r, rd in schema.items():
        par = rd.get("collegato_a")
        if not par or r in details.values() or not schema.get(par, {}).get("elenchi"):
            continue
        f = next((k for k, v in schema[par]["campi"].items() if v["tipo"] == "ref:" + r), None)
        if not f:
            continue
        name = synth_summary(pages, r, rd, par, report)
        if name:
            summaries[name] = (r, (par, f, bool(schema[par]["campi"][f].get("molti"))))
            SUMMARY_TYPES.add(r)
            if r == "categoria" and CATEGORIA_PAGINA:   # la pagina delle categorie è diventata /categoria/<slug>/
                pages.pop(CATEGORIA_PAGINA[0], None)
    detail_files = {name: routes[t] for name, t in details.items() if not (t == "pagina" and voci_pagine)}   # pagine: /<slug>/

    os.makedirs(os.path.join(proj, "src", "pages"), exist_ok=True)
    os.makedirs(os.path.join(proj, "src", "lib"), exist_ok=True)
    made = []
    mcdx_nav.reset()
    mcdx_testi.PAGINE.clear()
    seo_rows, site_name = seo_prefill(pages, set(details) | set(summaries))
    for name, soup in pages.items():
        if name in summaries:
            t, filtro = summaries[name]
            page = Page(schema, routes, "detail", t, "entry")
            page.filtro = filtro
            need = list_blocks(page, soup)
            replace_placeholders(page, soup, lambda tt: "entry")
            fix_links(soup, pages, detail_files)
            mcdx_nav.blocks(page, soup, 2)
            if soup.body is not None:
                soup.body["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "collection/%s/item/" + entry.slug' % t + ' : undefined')
            nf = slug_field_of(schema[t]["campi"])
            seo_head(page, soup, {"titolo": "entry.seo_titolo || entry.%s" % nf,
                                  "descrizione": "entry.seo_descrizione || entry.descrizione || ''"}, 2)
            fm = frontmatter(page, need | {r[4:] for r in page.uses if r.startswith("ref:")})
            fm += refs_prepare(page, need)
            out = os.path.join(proj, "src", "pages", seg(t), "[slug].astro")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, "w", encoding="utf-8").write(to_astro(page, soup, page.seo_import + page.nav_import + fm))
            made.append("src/pages/%s/[slug].astro" % seg(t))
        elif name in details:
            t = details[name]
            page = Page(schema, routes, "detail", t, "entry")
            # elenchi dentro la pagina di dettaglio (es. correlati)
            need = list_blocks(page, soup)
            replace_placeholders(page, soup, lambda tt: "entry" if tt == t else "entry")
            link_refs(page, soup)
            fix_links(soup, pages, detail_files)
            mcdx_nav.blocks(page, soup, 2)
            if soup.body is not None:
                soup.body["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "collection/%s/item/" + entry.slug' % t + ' : undefined')
            props = seo_props_detail(schema, t)
            if "nomeDi('autore'" in props.get("dati", ""):
                page.uses.add("ref:autore")
            seo_head(page, soup, props, 2)
            fm = frontmatter(page, need | {r[4:] for r in page.uses if r.startswith("ref:")})
            fm += refs_prepare(page, need)
            out = os.path.join(proj, "src", "pages", seg(t), "[slug].astro")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, "w", encoding="utf-8").write(to_astro(page, soup, page.seo_import + page.nav_import + fm))
            made.append("src/pages/%s/[slug].astro" % seg(t))
        else:
            page = Page(schema, routes)
            need = list_blocks(page, soup)
            replace_placeholders(page, soup, lambda tt: "item")
            fix_links(soup, pages, detail_files)
            mcdx_nav.blocks(page, soup, 1)
            mcdx_testi.blocks(page, soup, name, 1)
            row = next((r for r in seo_rows if r["nome"] == name), {})
            seo_head(page, soup, {"titolo": json.dumps(row.get("titolo_template", ""), ensure_ascii=False),
                                  "descrizione": json.dumps(row.get("descrizione", ""), ensure_ascii=False)}, 1)
            fm = frontmatter(page, need | {r[4:] for r in page.uses if r.startswith("ref:")}) + refs_prepare(page, need)
            out = os.path.join(proj, "src", "pages", ("index" if name == "index" else name) + ".astro")
            open(out, "w", encoding="utf-8").write(to_astro(page, soup, page.seo_import + page.nav_import + fm))
            made.append("src/pages/%s.astro" % ("index" if name == "index" else name))
    if voci_pagine and "pagina" in details.values():   # pagine interne all'indirizzo /<slug>/, non /pagina/<slug>/
        det = os.path.join(proj, "src", "pages", seg("pagina"), "[slug].astro")
        riservati = {re.sub(r"\.astro$", "", x) for x in os.listdir(os.path.join(proj, "src", "pages"))} - {seg("pagina")}
        if os.path.exists(det) and rotta_pagine(proj, det, schema["pagina"]["campi"], schema["pagina"]["campi"], "pagina", riservati,
                                                "Pagine interne: layout comune"):
            shutil.rmtree(os.path.dirname(det))
            made.remove("src/pages/%s/[slug].astro" % seg("pagina"))
            made.append("src/pages/[pagina].astro")
    # tipi senza pagina di dettaglio nel template: niente link alle voci
    for t in schema:
        if t not in details.values():
            routes[t] = routes[t]
    open(os.path.join(proj, "src", "lib", "contenuti.js"), "w", encoding="utf-8").write(LIB)
    os.makedirs(os.path.join(proj, "src", "components"), exist_ok=True)
    open(os.path.join(proj, "src", "components", "Seo.astro"), "w", encoding="utf-8").write(SEO_COMPONENT)
    open(os.path.join(proj, "src", "components", "Modifica.astro"), "w", encoding="utf-8").write(MODIFICA_COMPONENT)
    os.makedirs(os.path.join(proj, "src", "content", "impostazioni"), exist_ok=True)
    with open(os.path.join(proj, "src", "content", "impostazioni", "seo.yaml"), "w", encoding="utf-8") as fo:
        fo.write("sito: %s\nseparatore: \"–\"\n" % yaml_val(site_name))
        home = next((r for r in seo_rows if r["percorso"] == "/"), None)
        if home and home.get("descrizione"):
            fo.write("descrizione: %s\n" % yaml_val(home["descrizione"]))
        fo.write("pagine:\n" if seo_rows else "pagine: []\n")
        for r in seo_rows:
            fo.write("  - percorso: %s\n    titolo: %s\n    descrizione: %s\n    noindex: false\n"
                     % (yaml_val(r["percorso"]), yaml_val(r["titolo"]), yaml_val(r.get("descrizione", ""))))
    report.append(("seo", "SEO del sito", "%d pagine nella tabella del pannello; sitemap.xml e robots.txt a ogni compilazione" % len(seo_rows), "alta"))
    if details and not any(t in schema for t in ("pagina", "pagine", "page")):   # pagine nuove scritte dal cliente
        t0 = "articolo" if "articolo" in details.values() else next(iter(details.values()))
        schema["pagina"] = {"etichetta": "Pagine", "elenchi": [], "dettaglio": None,
                            "campi": {"titolo": {"tipo": "text", "obbligatorio": True}, "immagine": {"tipo": "image", "obbligatorio": False},
                                      "riassunto": {"tipo": "multiline", "obbligatorio": False}, "testo": {"tipo": "rich", "obbligatorio": True}}}
        riservati = {re.sub(r"\.astro$", "", x) for x in os.listdir(os.path.join(proj, "src", "pages"))}
        if rotta_pagine(proj, os.path.join(proj, "src", "pages", seg(t0), "[slug].astro"), schema[t0]["campi"], schema["pagina"]["campi"],
                        "pagina", riservati):
            made.append("src/pages/[pagina].astro")
            report.append(("pagine", "Pagine", "pagine nuove dal pannello, all'indirizzo /<nome>/ (grafica del dettaglio di %s)" % t0, "alta"))
    sing = mcdx_nav.singleton() + mcdx_testi.singleton()   # menu, piè di pagina e testi delle pagine: impostazioni del pannello
    if aspetto_d is not None:   # logo, icone, colori, font, regolazioni di MCDX Mood
        sing += mcdx_aspetto.singleton_astro(aspetto_d)
        mcdx_aspetto.scrivi_astro(proj, aspetto_d, yaml_val)
        report.append(("aspetto", "Aspetto", "%d colori, %d font%s, logo e icone modificabili dal pannello"
                       % (len(aspetto_d["palette"]), len(aspetto_d["famiglie"]),
                          ", regolazioni di MCDX Mood" if aspetto_d["regolazioni"] else ""), "alta"))
    os.makedirs(os.path.join(proj, ".mcdx"), exist_ok=True)
    open(os.path.join(proj, ".mcdx", "singletons.ts"), "w", encoding="utf-8").write(sing)
    for k_, v_ in mcdx_testi.valori(yaml_val).items():
        open(os.path.join(proj, "src", "content", "impostazioni", k_ + ".yaml"), "w", encoding="utf-8").write(v_)
    for n_, c_ in mcdx_testi.PAGINE.items():
        report.append((n_, "testi modificabili", "%d campi nel pannello (Testi · %s)" % (len(c_), n_), "alta"))
    if mcdx_nav.singleton():
        open(os.path.join(proj, "src", "content", "impostazioni", "navigazione.yaml"), "w", encoding="utf-8").write(mcdx_nav.valori_yaml(yaml_val))
        report.append(("menu", "Menu e piè di pagina", ", ".join(k for k in ("marchio", "menu", "piede", "piede_link", "social") if mcdx_nav.DATI[k])
                       + " modificabili dal pannello", "alta"))
    for n_ in sorted(mcdx_nav.DATI["note"]):
        report.append(("menu", "da controllare", n_, "media"))
    import mcdx_schema   # lo schema passa dal file che si modifica a mano: pannello e file restano allineati
    yml = mcdx_schema.dump(schema)
    ks = mcdx_schema.load(yml)
    open(os.path.join(proj, "mcdx-schema.yaml"), "w", encoding="utf-8").write(yml)
    os.makedirs(os.path.join(proj, ".mcdx"), exist_ok=True)
    json.dump(ks, open(os.path.join(proj, ".mcdx", "schema.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(proj, "keystatic.config.ts"), "w", encoding="utf-8").write(keystatic_config(ks, proj))
    n = write_entries(proj, schema, entries)
    for t in schema:   # collezioni vuote: la cartella deve esistere
        os.makedirs(os.path.join(proj, "src", "content", t), exist_ok=True)
    write_project(proj, site)
    import io, contextlib, mcdx_layout, mcdx_risorse
    mcdx_lingua.localizza_progetto(proj, lingua)   # testi del pannello e del sito nella lingua del progetto
    import mcdx_lingue   # src/lib/lingue.js: una lingua alla radice (altre con mcdx sites languages)
    mcdx_lingue.scrivi_lingue_js(proj, {"base": lingua, "lingue": {lingua: "/"}, "radice": lingua}, json.dumps(site or "https://example.com"))
    report.append(("lingua", lingua, "testi del pannello e del sito (sg/lingue/%s.json)" % lingua, "alta"))
    lay = mcdx_layout.main(proj, quiet=True)   # parti comuni in src/layouts/Base.astro
    if lay:
        report.append(("layout", "src/layouts/Base.astro", "testata, menu e piè di pagina comuni a %d pagine%s"
                       % (lay["pagine"], (", %d con grafica propria restano intere" % lay["fuori"]) if lay["fuori"] else ""), "alta"))
    if risorse:   # font e librerie dei CDN nel sito (privacy dei visitatori, nessuna dipendenza dai CDN)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            R = mcdx_risorse.main(proj)
        if R.fatti:
            report.append(("risorse", "public/vendor", "%d risorse esterne copiate nel sito (font, librerie)" % len(R.fatti), "alta"))
        for u in sorted(R.esterni) + sorted(R.errori):
            report.append(("risorse", "resta esterna", u, "media"))
        import mcdx_optimize
        if mcdx_optimize.fa_css(proj):
            report.append(("optimizer", "Font Awesome", "versione CSS al posto del JavaScript (~1 MB in meno)", "alta"))
    import mcdx_optimize   # MCDX Audit: immagini WebP e CSS ripulito a ogni compilazione
    mcdx_optimize.installa(proj)
    report.append(("optimizer", "MCDX Audit", "immagini WebP, caricamento differito, CSS senza regole inutili a ogni npm run build", "alta"))
    with open(os.path.join(proj, "resoconto.md"), "w", encoding="utf-8") as r:
        r.write("# Dal template al progetto Astro + Keystatic\n\n| Pagina | Cosa | Dettaglio |\n|---|---|---|\n")
        for p, what, det, _c in report:
            r.write("| %s | %s | %s |\n" % (p, what, det))
        r.write("\n## Pagine generate\n\n" + "".join("- %s\n" % m for m in made))
        r.write("\n## Collezioni (data entry)\n\n" + "".join("- %s: %d campi\n" % (t, len(d["campi"])) for t, d in schema.items()))
        if conflicts:
            r.write("\n## Da controllare\n\n" + "".join("- %s\n" % c for c in conflicts))
    print("Progetto Astro in %s: %d pagine, %d collezioni, %d voci d'esempio" % (proj, len(made), len(schema), n))
    for c in conflicts:
        print("  da controllare:", c)


PERCORSI = {}   # collezione → cartella degli indirizzi nella lingua del progetto (articolo → blog in inglese)


def seg(t):
    return PERCORSI.get(t, t)


EXPR = "MCDXEXPR%dX"


def rotta_pagine(proj, path, campi_modello, campi_pagina, pag="pagina", riservati=(), nota="Pagine scritte nel pannello"):
    """src/pages/[pagina].astro: copia della pagina di dettaglio (path) senza i campi che le pagine non hanno"""
    dest = os.path.join(proj, "src", "pages", "[%s].astro" % pag)
    if os.path.exists(dest):
        return False
    coll = re.search(r'leggi\("(\w+)"\)', open(path, encoding="utf-8").read()).group(1)
    src = open(path, encoding="utf-8").read()
    m = re.match(r"---\n([\s\S]*?)\n---\n", src)
    fm, body = m.group(1), src[m.end():]
    # stessi ruoli con nomi diversi (prodotto.nome → pagina.titolo, descrizione → testo…)
    ruoli = {}
    for f_m, f_p in ((slug_field_of(campi_modello), slug_field_of(campi_pagina)), (rich_field_of(campi_modello), rich_field_of(campi_pagina)),
                     (next((f for f in ("riassunto", "descrizione_breve", "sottotitolo", "estratto") if f in campi_modello), None), "riassunto"),
                     (next((f for f, v in campi_modello.items() if v["tipo"] == "image"), None), "immagine")):
        if f_m and f_p and f_m != f_p and f_p in campi_pagina:
            ruoli[f_m] = f_p
    if ruoli:
        rx_r = re.compile(r"\bentry\.(%s)(_html)?\b" % "|".join(map(re.escape, ruoli)))
        body = rx_r.sub(lambda mm: "entry." + ruoli[mm.group(1)] + (mm.group(2) or ""), body)
    mancano = [f for f in campi_modello if f not in campi_pagina and f not in ruoli] + ["lettura"]
    facoltativi = [f for f, v in campi_pagina.items() if v["tipo"] == "image" and not v.get("obbligatorio")]
    exprs = []
    out, i, depth, start = [], 0, 0, 0
    while i < len(body):   # espressioni {…} (graffe bilanciate) → segnalini; negli attributi tra virgolette
        ch = body[i]
        if depth == 0 and ch == "<" and re.match(r"<(script|style)\b", body[i:i + 7], re.I):   # nei script e style le graffe sono testo
            fine = re.compile(r"</%s\s*>" % re.match(r"<(\w+)", body[i:]).group(1), re.I).search(body, i)
            j = fine.end() if fine else len(body)
            out.append(body[i:j])
            i = j
            continue
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                exprs.append(body[start:i + 1])
                k = EXPR % (len(exprs) - 1)
                out.append('"%s"' % k if body[:start].endswith("=") else k)
                i += 1
                continue
        if depth == 0:
            out.append(ch)
        i += 1
    body = "".join(out)
    comp = []   # componenti Astro (<Seo …/>): html.parser scriverebbe il nome in minuscolo

    def cmp(mm):
        if mm.group(2) not in comp:
            comp.append(mm.group(2))
        return "<%smcdxc%d" % (mm.group(1), comp.index(mm.group(2)))
    body = re.sub(r"<(/?)([A-Z][\w.]*)", cmp, body)
    soup = BeautifulSoup(body, "html.parser")

    def manca(k):
        e = exprs[int(k)]
        return any(re.search(r"\bentry\.%s\b" % re.escape(f), e) for f in mancano)

    def presente(k):
        e = exprs[int(k)]
        return bool(re.search(r"\bentry\.", e)) and not manca(k)
    rx = re.compile(r"MCDXEXPR(\d+)X")
    for el in list(soup.find_all(True)):
        if el.parent is None:
            continue
        for a, val in list(el.attrs.items()):
            ks = rx.findall(" ".join(val) if isinstance(val, list) else str(val))
            if ks and any(manca(k) for k in ks):
                if a in ("dati", "tipo") or not el.get_text(strip=True):
                    del el.attrs[a]
    for s in list(soup.find_all(string=rx)):
        ks = rx.findall(str(s))
        if not any(manca(k) for k in ks) or s.parent is None:
            continue
        el = s.parent
        while el.parent is not None and el.parent.name not in ("body", "main", "article", "header", "section", "html", "[document]"):
            par = el.parent
            pk = rx.findall(str(par))
            testo = rx.sub("", par.get_text(" ", strip=True))
            if any(presente(k) for k in pk) or len(testo) > 60:
                break
            el = par
        el.extract()
    n_img = 0
    for im in soup.find_all("img"):   # immagine facoltativa: niente <img> vuoto
        ks = rx.findall(str(im.get("src", "")))
        f = next((f for f in facoltativi for k in ks if re.search(r"\bentry\.%s\b" % f, exprs[int(k)])), None)
        if f:
            exprs.append("@@IF entry.%s" % f)
            im.insert_before(EXPR % (len(exprs) - 1))
            exprs.append("@@ENDIF")
            im.insert_after(EXPR % (len(exprs) - 1))
            n_img += 1
    html_ = soup.decode(formatter="minimal").replace('is:inline=""', "is:inline")
    html_ = re.sub(r"MCDXEXPR(\d+)X", lambda mm: ("{%s && (" % exprs[int(mm.group(1))][5:]) if exprs[int(mm.group(1))].startswith("@@IF ")
                   else (")}" if exprs[int(mm.group(1))] == "@@ENDIF" else mm.group(0)), html_)
    html_ = re.sub(r"<(/?)mcdxc(\d+)", lambda mm: "<%s%s" % (mm.group(1), comp[int(mm.group(2))]), html_)
    html_ = re.sub(r'="MCDXEXPR(\d+)X"', lambda mm: "=" + exprs[int(mm.group(1))], html_)
    html_ = rx.sub(lambda mm: exprs[int(mm.group(1))], html_)
    html_ = re.sub(r"tipo=\{'(article|product)'\}", "tipo={'website'}", html_)
    html_ = html_.replace('"collection/%s/item/"' % coll, '"collection/%s/item/"' % pag)
    fm = fm.replace('leggi("%s")' % coll, 'leggi("%s")' % pag)
    fm = re.sub(r"(const voci = await leggi\(\"%s\"\);)" % pag,
                r'\1\n  const riservati = %s;   // pagine del template: hanno la loro .astro' % json.dumps(sorted(riservati)), fm)
    fm = fm.replace("return voci.map(", "return voci.filter((v) => !riservati.includes(v.slug)).map(")
    fm = fm.replace("params: { slug: entry.slug }", "params: { %s: entry.slug }" % pag)
    open(dest, "w", encoding="utf-8").write("---\n// %s: copia del dettaglio di %s senza i campi che le pagine non hanno.\n%s\n---\n%s"
                                            % (nota, coll, fm.replace("../../", "../"), html_))
    return True


def synth_summary(pages, r, rd, par, report):
    """pagina riepilogativa (es. /categoria/viaggi/): la pagina dell'elenco, filtrato, con il nome come titolo"""
    src = "index" if "index" in pages and "index" in pages_listing(par) else pages_listing(par)[0]
    if r == "categoria" and CATEGORIA_PAGINA and CATEGORIA_PAGINA[0] in pages \
            and pages[CATEGORIA_PAGINA[0]].find(attrs={"data-mcdx": "modello:%s" % par}) is not None:
        src = CATEGORIA_PAGINA[0]   # la pagina delle categorie del template
    if src not in pages:
        return None
    soup = BeautifulSoup(str(pages[src]), "html.parser")
    model = soup.find(attrs={"data-mcdx": "modello:%s" % par})
    if model is None:
        return None
    name_f = slug_field_of(rd["campi"])
    h1 = next((h for h in soup.find_all("h1") if model not in h.parents and not h.find_parent(attrs={"data-mcdx": True})), None)
    if h1 is not None:
        h1.clear()
        h1.append("{{ %s.%s }}" % (r, name_f))
        sub = h1.find_next_sibling(["p", "span", "h2"])
        if sub is not None:
            if "descrizione" in rd["campi"]:
                sub.clear(); sub.append("{{ %s.descrizione }}" % r)
            else:
                sub.decompose()
    else:
        cont = model.parent
        head = BeautifulSoup("<h1>{{ %s.%s }}</h1>" % (r, name_f), "html.parser")
        cont.insert_before(head)
    if soup.body is not None:
        soup.body["data-mcdx-pagina"] = r
    name = "%s-riepilogo" % r
    pages[name] = soup
    report.append((src, "riepilogo:%s" % r, "pagina /%s/<slug>/ con gli elementi di %s collegati" % (seg(r), par), "alta"))
    return name


PAGES_LISTING = {}
CATEGORIA_PAGINA = []   # pagina del template con il ruolo «categoria»
SUMMARY_TYPES = set()   # tipi collegati con la pagina riepilogativa: i loro nomi diventano link


def pages_listing(t):
    return PAGES_LISTING.get(t, [])


def synth_detail(pages, t, d, report):
    """pagina di dettaglio generica: la pagina dell'elenco, con l'articolo al posto dell'elenco"""
    src = d["elenchi"][0]
    if src not in pages:
        return None
    soup = BeautifulSoup(str(pages[src]), "html.parser")
    model = soup.find(attrs={"data-mcdx": "modello:%s" % t})
    if model is None or model.parent is None or model.parent.name == "body":
        return None
    region = model.parent
    region.clear()
    region.attrs.pop("data-mcdx", None)
    campi = d["campi"]
    slug_f = slug_field_of(campi)
    parts = ['<article class="mcdx-voce">']
    for f, v in campi.items():
        if v["tipo"] == "image":
            parts.append('<img class="img-fluid mb-4" style="max-width:100%%;height:auto" src="{{ %s.%s }}" alt="">' % (t, f))
            break
    parts.append("<h1>{{ %s.%s }}</h1>" % (t, slug_f))
    meta = [f for f, v in campi.items() if v["tipo"] == "date" or str(v["tipo"]).startswith("ref:")]
    if meta:
        parts.append('<p class="small text-muted">%s</p>' % " ".join('<span style="margin-right:1em">{{ %s.%s }}</span>' % (t, f) for f in meta))
    for f, v in campi.items():
        if v["tipo"] == "rich":
            parts.append("<div>{{ %s.%s }}</div>" % (t, f))
    parts.append("</article>")
    region.append(BeautifulSoup("".join(parts), "html.parser"))
    if soup.body is not None:
        soup.body["data-mcdx-pagina"] = t
    name = "%s-dettaglio" % t
    pages[name] = soup
    report.append((src, "dettaglio:%s" % t, "il template non ha la pagina della voce: ricavata da %s (da rifinire)" % src, "media"))
    return name


SEO_COMPONENT = r"""---
// Generato da mcdx sites template: titolo, descrizione, indirizzo canonico, anteprime social e dati
// strutturati di ogni pagina. I valori vengono, nell'ordine: dalla tabella "SEO del sito" nel pannello
// (riga con l'indirizzo della pagina), dalla voce (titolo e descrizione per Google), dal template.
import { seoSito } from '../lib/contenuti.js';
import Modifica from './Modifica.astro';
import Aspetto from './Aspetto.astro';

const { titolo = '', descrizione = '', immagine = '', tipo = 'website', dati = null } = Astro.props;
const s = await seoSito();
const chiuso = typeof process !== 'undefined' && !!process.env.MCDX_NOINDEX;   // sito di sviluppo
const norm = (p) => ('/' + String(p || '').trim().replace(/^\/+|\/+$/g, '') + '/').replace(/^\/\/$/, '/');
const qui = norm(Astro.url.pathname);
const riga = (s.pagine || []).find((r) => norm(r.percorso) === qui) || {};
const nome = s.sito || '';
const t = (riga.titolo || titolo || '').trim();
const titoloPieno = !t ? nome : (!nome || t.includes(nome)) ? t : `${t} ${s.separatore || '–'} ${nome}`;
const pulisci = (x) => String(x || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
let desc = pulisci(riga.descrizione || descrizione || s.descrizione);
if (desc.length > 160) desc = desc.slice(0, 157).replace(/\s+\S*$/, '') + '…';
const assoluto = (u) => { try { return u && Astro.site ? new URL(u, Astro.site).href : u || undefined; } catch { return undefined; } };
const img = assoluto(riga.immagine || immagine || s.immagine);
const canonico = Astro.site ? new URL(Astro.url.pathname, Astro.site).href : undefined;
const ld = [];
if (qui === '/') ld.push({ '@context': 'https://schema.org', '@type': 'WebSite', name: nome || t, url: canonico });
if (dati && dati['@type']) ld.push({ '@context': 'https://schema.org', ...(img ? { image: img } : {}), ...(desc ? { description: desc } : {}), ...dati, url: canonico });
---
<title>{titoloPieno}</title>
{desc && <meta name="description" content={desc} />}
{canonico && <link rel="canonical" href={canonico} />}
{(riga.noindex || chiuso) && <meta name="robots" content="noindex, nofollow" />}
<meta property="og:type" content={tipo} />
<meta property="og:title" content={t || nome} />
{desc && <meta property="og:description" content={desc} />}
{canonico && <meta property="og:url" content={canonico} />}
{img && <meta property="og:image" content={img} />}
{nome && <meta property="og:site_name" content={nome} />}
<meta name="twitter:card" content={img ? 'summary_large_image' : 'summary'} />
{ld.map((x) => <script is:inline type="application/ld+json" set:html={JSON.stringify(x)} />)}
<Aspetto />
{import.meta.env.DEV && <Modifica />}
"""


MODIFICA_COMPONENT = r"""---
// Generato da mcdx sites template: l'anteprima modificabile. Solo con il server di sviluppo (npm run dev,
// pannello sul server con mcdx sites editor): passando sopra un testo, una scheda, il menu o il piè di pagina
// compare «Modifica», che apre il modulo giusto del pannello accanto alla pagina. Nel sito pubblicato non c'è.
---
<style is:inline>
  [data-mcdx-modifica].mcdx-sopra { outline: 2px dashed #111; outline-offset: 3px; }
  #mcdx-btn, #mcdx-fissi a, #mcdx-fissi button { font: 600 13px/1 system-ui, sans-serif; background: #111; color: #fff; border: 0; border-radius: 4px;
    padding: 7px 10px; cursor: pointer; text-decoration: none; box-shadow: 0 2px 8px rgba(0,0,0,.25); }
  #mcdx-btn { position: absolute; z-index: 2147483000; display: none; }
  #mcdx-fissi { position: fixed; right: 16px; bottom: 16px; z-index: 2147483000; display: flex; gap: 6px; }
  #mcdx-pannello { position: fixed; top: 0; right: 0; bottom: 0; width: min(620px, 100%); z-index: 2147483001; background: #fff;
    box-shadow: -4px 0 24px rgba(0,0,0,.25); display: none; flex-direction: column; }
  #mcdx-pannello.aperto { display: flex; }
  #mcdx-pannello header { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; background: #111; color: #fff;
    font: 600 13px system-ui, sans-serif; }
  #mcdx-pannello header button { background: none; border: 0; color: #fff; font-size: 20px; cursor: pointer; }
  #mcdx-pannello iframe { flex: 1; border: 0; width: 100%; }
  body.mcdx-nascosto [data-mcdx-modifica].mcdx-sopra { outline: none; }
</style>
<script is:inline>
(() => {
  const NASCOSTO = 'mcdx-modifica-nascosto', APERTO = 'mcdx-modifica-aperto';
  const prendi = (k) => { try { return sessionStorage.getItem(k); } catch { return null; } };
  const metti = (k, v) => { try { v == null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v); } catch {} };
  const nomi = { 'singleton/navigazione': 'Modifica menu e piè di pagina', 'singleton/seo': 'SEO' };
  const pronto = () => {
    const btn = document.createElement('button'); btn.id = 'mcdx-btn'; btn.type = 'button';
    const pan = document.createElement('div'); pan.id = 'mcdx-pannello';
    const PANNELLO = 'Pannello', CHIUDI = 'Chiudi';
    pan.innerHTML = '<header><span>' + PANNELLO + '</span><button type="button" aria-label="' + CHIUDI + '">×</button></header><iframe title="' + PANNELLO + '"></iframe>';
    const fissi = document.createElement('div'); fissi.id = 'mcdx-fissi';
    document.body.append(btn, pan, fissi);
    const fr = pan.querySelector('iframe');
    const apri = (dove) => { fr.src = '/keystatic/' + dove; pan.classList.add('aperto'); metti(APERTO, dove); };
    fr.addEventListener('load', () => {   // salvataggio nel pannello → la pagina si ricarica con i testi nuovi
      try {
        const w = fr.contentWindow, f0 = w.fetch.bind(w);
        w.fetch = async (u, o) => {
          const r = await f0(u, o);
          if (r.ok && /\/api\/keystatic\/update/.test(String(u && u.url || u)) && (o && o.method || 'GET').toUpperCase() === 'POST')
            setTimeout(() => location.reload(), 400);
          return r;
        };
      } catch {}
    });
    const chiudi = () => { pan.classList.remove('aperto'); metti(APERTO, null); };
    pan.querySelector('header button').onclick = chiudi;
    let corrente = null;
    btn.onclick = (e) => { e.preventDefault(); if (corrente) apri(corrente.dataset.mcdxModifica); };
    const pagina = document.body.dataset.mcdxModifica;
    const aggiungi = (testo, fn) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = testo; b.onclick = fn; fissi.append(b); return b; };
    if (pagina) aggiungi('✎ Modifica questa pagina', () => apri(pagina));
    aggiungi('SEO', () => apri('singleton/seo'));
    aggiungi('Aspetto', () => apri('singleton/aspetto'));
    const occhio = aggiungi('', () => { metti(NASCOSTO, prendi(NASCOSTO) ? null : '1'); stato(); });
    const stato = () => { const no = !!prendi(NASCOSTO); document.body.classList.toggle('mcdx-nascosto', no); occhio.textContent = no ? 'Mostra modifica' : 'Nascondi'; btn.style.display = 'none'; };
    stato();
    document.addEventListener('mouseover', (e) => {
      if (prendi(NASCOSTO) || pan.contains(e.target) || e.target === btn) return;
      const el = e.target.closest('[data-mcdx-modifica]');
      if (!el || el === document.body) return;
      if (corrente && corrente !== el) corrente.classList.remove('mcdx-sopra');
      corrente = el; el.classList.add('mcdx-sopra');
      const r = el.getBoundingClientRect();
      btn.textContent = nomi[el.dataset.mcdxModifica] || '✎ Modifica';
      btn.style.display = 'block';
      btn.style.top = Math.max(0, r.top + scrollY - 6) + 'px';
      btn.style.left = Math.max(0, Math.min(r.right + scrollX - btn.offsetWidth, innerWidth - btn.offsetWidth - 8)) + 'px';
    });
    const riapri = prendi(APERTO);   // dopo il salvataggio la pagina si ricarica: il modulo resta aperto
    if (riapri) apri(riapri);
  };
  if (window.top !== window) return;   // dentro il pannello stesso: niente
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', pronto) : pronto();
})();
</script>
"""

DATI_LD = {   # tipo standard → dati strutturati della pagina di dettaglio (schema.org)
    "articolo": "{ '@type': 'BlogPosting', headline: entry.titolo, datePublished: entry.data || undefined%s }",
    "prodotto": ("{ '@type': 'Product', name: entry.nome, offers: entry.prezzo ? { '@type': 'Offer', priceCurrency: 'EUR', "
                 "price: String(entry.prezzo).replace(/[^0-9,.]/g, '').replace(/\\.(?=\\d{3})/g, '').replace(',', '.'), "
                 "availability: entry.disponibile === false ? 'https://schema.org/OutOfStock' : 'https://schema.org/InStock' } : undefined }"),
}


def seo_prefill(pages, skip):
    """righe della tabella SEO: una per pagina fissa del template, con titolo e descrizione che aveva"""
    rows = []
    titles = {}
    for name, soup in pages.items():
        if name in skip or soup.head is None:
            continue
        t = soup.head.title.get_text(" ", strip=True) if soup.head.title else ""
        md = soup.head.find("meta", attrs={"name": "description"})
        h1 = soup.find("h1")
        h1t = h1.get_text(" ", strip=True) if h1 is not None and not ph.PH.search(h1.get_text()) else ""
        titles[name] = t
        rows.append({"nome": name, "percorso": "/" if name == "index" else "/%s/" % name, "title": t, "h1": h1t,
                     "descrizione": (md.get("content") or "").strip()[:160] if md is not None else ""})
    vals = [v for v in titles.values() if v]
    site = (titles.get("index") or (vals[0] if vals else "")).strip()
    same = len(set(vals)) <= 1
    for r in rows:   # titoli tutti uguali (tipico dei template): il titolo della pagina è il suo H1
        r["titolo"] = (r["h1"] if same or not r["title"] else r["title"])[:70]
        if r["percorso"] == "/" and same:
            r["titolo"] = ""
        r["titolo_template"] = r["titolo"]
    rows.sort(key=lambda r: (r["percorso"] != "/", r["percorso"]))
    return rows, site


def seo_head(page, soup, props, depth):
    """sostituisce title, description, og:… del template con il componente Seo"""
    head = soup.head
    if head is None:
        return False
    for e in head.find_all("title"):
        e.decompose()
    for e in head.find_all("meta"):
        n = (e.get("name") or e.get("property") or "").lower()
        if n in ("description", "robots", "keywords") or n.startswith(("og:", "twitter:")):
            e.decompose()
    for e in head.find_all("link", rel=lambda r: r and "canonical" in r):
        e.decompose()
    attrs = " ".join("%s={%s}" % (k, v) for k, v in props.items() if v)
    anchor = head.find("meta", attrs={"charset": True}) or head.find("meta", attrs={"name": "viewport"})
    tok = page.tok("@@RAW <Seo %s />" % attrs)
    if anchor is not None:
        anchor.insert_after(tok)
    else:
        head.insert(0, tok)
    page.seo_import = "import Seo from '%scomponents/Seo.astro';\n" % ("../" * depth)
    return True


def seo_props_detail(schema, t, var="entry"):
    campi = schema.get(t, {}).get("campi", {})
    name_f = slug_field_of(campi) if campi else "titolo"
    desc_f = next((f for f in ("riassunto", "descrizione_breve", "descrizione", "sottotitolo") if f in campi
                   and campi[f]["tipo"] in ("multiline", "text")), None)
    img_f = next((f for f, v in campi.items() if v["tipo"] == "image"), None)
    props = {"titolo": "%s.seo_titolo || %s.%s" % (var, var, name_f),
             "descrizione": "%s.seo_descrizione || %s" % (var, ("%s.%s" % (var, desc_f)) if desc_f else
                                                           ("%s.%s_html" % (var, rich_field_of(campi)) if rich_field_of(campi) else "''")),
             "immagine": "%s.%s" % (var, img_f) if img_f else None}
    canon = canon_type(t)
    if canon in DATI_LD:
        extra = ""
        if canon == "articolo" and str(campi.get("autore", {}).get("tipo", "")).startswith("ref:"):
            extra = ", author: entry.autore ? { '@type': 'Person', name: nomeDi('autore', entry.autore) } : undefined"
            page_uses = True
        props["dati"] = DATI_LD[canon] % extra if "%s" in DATI_LD[canon] else DATI_LD[canon]
        props["tipo"] = "'article'" if canon == "articolo" else "'product'"
    return props


def list_blocks(page, soup):
    """schede modello (data-mcdx="modello:tipo") → .map() sulle voci; restituisce i tipi da caricare"""
    need, offset = set(), {}
    for model in soup.find_all(attrs={"data-mcdx": re.compile(r"^modello:")}):
        t = canon_type(model["data-mcdx"].split(":", 1)[1])
        cont = model.parent
        for ex in cont.find_all(attrs={"data-mcdx": "esempio"}, recursive=False):
            ex.decompose()
        # separatore tra le schede (es. <hr>): resta dentro l'elenco, uno per voce
        sep = model.find_next_sibling()
        sep = sep if sep is not None and sep.name == "hr" else None
        for h in cont.find_all("hr", recursive=False):
            if h is not sep:
                h.decompose()
        start = offset.get(t, 0)
        if model.get("data-mcdx-variante") == "evidenza":
            n = "1"
        else:
            n = model.get("data-mcdx-quanti") or cont.get("data-mcdx-quanti")
        sel = "voci_%s" % t
        if page.kind == "detail" and page.t == t:
            sel = "voci_%s.filter((x) => x.slug !== entry.slug)" % t
            n = n or "3"
        elif page.filtro and page.filtro[0] == t:   # pagina riepilogativa: solo le voci della categoria/autore
            _t, f, multi = page.filtro
            sel = ("voci_%s.filter((x) => (x.%s || []).includes(entry.slug))" if multi
                   else "voci_%s.filter((x) => x.%s === entry.slug)") % (t, f)
            if not page.vuoto:   # nessuna voce collegata: una riga al posto dell'elenco
                page.vuoto = True
                cont.insert_after(page.tok("%s.length === 0 && <p class=\"mcdx-vuoto\">Ancora nessun contenuto.</p>" % sel))
        if n and str(n).isdigit():
            sel += ".slice(%d, %d)" % (start, start + int(n))
            if model.get("data-mcdx-variante") == "evidenza":
                offset[t] = start + 1
        elif start:
            sel += ".slice(%d)" % start
        need.add(t)
        for a in ("data-mcdx", "data-mcdx-quanti", "data-mcdx-variante", "data-mcdx-scheda"):
            model.attrs.pop(a, None)
        for a in ("data-mcdx", "data-mcdx-quanti", "data-mcdx-elenco"):
            cont.attrs.pop(a, None)
        keep_spaces(model)
        replace_placeholders(page, model, lambda tt: "item")
        link_refs(page, model)
        for a in model.find_all("a", href=re.compile(r"^#!?$")):   # link vuoti della scheda → pagina della voce
            a["href"] = page.tok("`%s${item.slug}/`" % page.routes.get(t, "/%s/" % t))
        model["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "collection/%s/item/" + item.slug' % t + ' : undefined')
        if sep is not None:
            model.insert_before(page.tok("@@LISTSTART %s.map((item) => (<Fragment>" % sel))
            sep.insert_after(page.tok("@@LISTEND</Fragment>"))
        else:
            model.insert_before(page.tok("@@LISTSTART %s.map((item) => (" % sel))
            model.insert_after(page.tok("@@LISTEND"))
    for w in soup.find_all(attrs={"data-mcdx": "categorie"}):   # elenco delle categorie (barra laterale, menu)
        if "categoria" not in SUMMARY_TYPES:
            continue
        links = w.find_all("a")
        if not links:
            continue
        first = links[0]
        model = first.find_parent("li") if first.find_parent("li") is not None and w in first.find_parent("li").parents else first
        for a in links[1:]:
            li = a.find_parent("li")
            (li if li is not None and w in li.parents and li is not model else a).decompose()
        for ul in w.find_all("ul"):   # colonne rimaste vuote
            if not ul.find("li") and ul is not model.parent:
                col = ul.parent if ul.parent is not w and len(ul.parent.find_all(True)) == 1 else ul
                col.decompose()
        a = model if model.name == "a" else model.find("a")
        a.clear()
        a.append(page.tok("item.nome"))
        a["href"] = page.tok("`/%s/${item.slug}/`" % seg("categoria"))
        model["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "collection/categoria/item/" + item.slug : undefined')
        model.insert_before(page.tok("@@LISTSTART voci_categoria.map((item) => ("))
        model.insert_after(page.tok("@@LISTEND"))
        need.add("categoria")
    for e in soup.find_all(attrs={"data-mcdx": "paginazione"}):   # numeri di pagina finti: tutte le voci in una pagina
        e.decompose()
    for e in soup.find_all(attrs={"data-mcdx": "esempio"}):
        e.decompose()
    for e in soup.find_all(attrs={"data-mcdx": True}):   # altre marcature (newsletter, paginazione…): restano statiche
        del e["data-mcdx"]
    return need


def keep_spaces(el):
    """dentro un .map() Astro segue le regole di JSX: gli a capo tra testo ed elementi sparirebbero"""
    for t in list(el.find_all(string=True)):
        if isinstance(t, (Comment, Doctype)) or (t.parent is not None and t.parent.name in ("script", "style", "pre", "textarea")):
            continue
        if "\n" in t:
            t.replace_with(re.sub(r"\s*\n\s*", " ", str(t)))


def refs_prepare(page, need):
    refs = sorted({r[4:] for r in page.uses if r.startswith("ref:")})
    if not refs:
        return ""
    imp = "../lib/contenuti.js" if page.kind == "page" else "../../lib/contenuti.js"
    return "import { preparaNomi } from '%s';\nawait preparaNomi(%s);\n" % (imp, json.dumps(refs))


ASTRO_CONFIG = """// Generato da mcdx sites template
import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import keystatic from '@keystatic/astro';
import { readdirSync, readFileSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

// sitemap.xml e robots.txt dopo la compilazione: tutte le pagine tranne quelle "non indicizzare" e la 404
let sito;
const mappa = {
  name: 'mcdx-sitemap',
  hooks: {
    'astro:config:done': ({ config }) => { sito = config.site; },
    'astro:build:done': ({ dir }) => {
      if (!sito) return;
      const root = fileURLToPath(dir);
      if (process.env.MCDX_NOINDEX) {   // sito di sviluppo (mcdx sites dev): niente sitemap, robot fuori
        writeFileSync(join(root, 'robots.txt'), 'User-agent: *\\nDisallow: /\\n');
        return;
      }
      // lingue con un loro dominio o sottodominio (mcdx sites languages): le pagine in dist/<lingua>/ vanno nella loro sitemap
      let host = {};
      try { host = JSON.parse(readFileSync('.mcdx/lingue.json', 'utf8')).host || {}; } catch {}
      const urls = [], perHost = {};
      const giro = (d) => {
        for (const f of readdirSync(d)) {
          const p = join(d, f);
          if (statSync(p).isDirectory()) { giro(p); continue; }
          if (!f.endsWith('.html') || f === '404.html') continue;
          if (/<meta name="robots" content="noindex/.test(readFileSync(p, 'utf8'))) continue;
          let rel = p.slice(root.length).split('\\\\').join('/').replace(/index\\.html$/, '');
          if (!rel.startsWith('/')) rel = '/' + rel;
          const l = Object.keys(host).find((x) => rel.startsWith('/' + x + '/'));
          if (l) (perHost[l] = perHost[l] || []).push(new URL(rel.slice(l.length + 1), host[l]).href);
          else urls.push(new URL(rel, sito).href);
        }
      };
      giro(root);
      const oggi = new Date().toISOString().slice(0, 10);
      writeFileSync(join(root, 'sitemap.xml'), '<?xml version="1.0" encoding="UTF-8"?>\\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\\n'
        + urls.sort().map((u) => `  <url><loc>${u}</loc><lastmod>${oggi}</lastmod></url>`).join('\\n') + '\\n</urlset>\\n');
      if (!existsSync(join(root, 'robots.txt'))) {
        writeFileSync(join(root, 'robots.txt'), `User-agent: *\\nAllow: /\\n\\nSitemap: ${new URL('/sitemap.xml', sito).href}\\n`);
      }
      for (const [l, lista] of Object.entries(perHost)) {
        writeFileSync(join(root, l, 'sitemap.xml'), '<?xml version="1.0" encoding="UTF-8"?>\\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\\n'
          + lista.sort().map((u) => `  <url><loc>${u}</loc><lastmod>${oggi}</lastmod></url>`).join('\\n') + '\\n</urlset>\\n');
        writeFileSync(join(root, l, 'robots.txt'), `User-agent: *\\nAllow: /\\n\\nSitemap: ${new URL('/sitemap.xml', host[l]).href}\\n`);
      }
    },
  },
};

// il pannello /keystatic serve solo con "astro dev" (mcdx sites editor): il sito pubblicato è tutto statico
const pannello = {
  name: 'mcdx-pannello',
  hooks: {
    'astro:config:setup': ({ command, updateConfig }) => {
      if (command === 'dev') updateConfig({ integrations: [react(), keystatic()] });
    },
  },
};

export default defineConfig({
  // MCDX_SITE: l'indirizzo del sito che si sta compilando (sviluppo o produzione), lo imposta mcdx
  site: process.env.MCDX_SITE || %s,
  integrations: [pannello, mappa],
});
"""


def write_project(proj, site):
    pkg = {"name": "sito", "private": True, "type": "module",
           "scripts": {"dev": "astro dev", "build": "astro build", "preview": "astro preview"},
           "dependencies": {k: VERSIONS[k] for k in VERSIONS}}
    json.dump(pkg, open(os.path.join(proj, "package.json"), "w"), indent=2)
    open(os.path.join(proj, "astro.config.mjs"), "w").write(ASTRO_CONFIG % json.dumps(site or "https://example.com"))
    open(os.path.join(proj, ".gitignore"), "w").write("node_modules/\ndist/\n.astro/\n")


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    args = sys.argv[1:]
    site = over = None
    if "--sito" in args:
        i = args.index("--sito"); site = args[i + 1]; del args[i:i + 2]
    if "--schema" in args:
        i = args.index("--schema"); over = args[i + 1]; del args[i:i + 2]
    lingua = None
    if "--lingua" in args:
        i = args.index("--lingua"); lingua = args[i + 1]; del args[i:i + 2]
    if lingua:
        import mcdx_lingua
        mcdx_lingua.scegli(lingua)   # lingua senza file: errore prima di creare il progetto
    risorse = "--senza-risorse" not in args
    args = [x for x in args if x != "--senza-risorse"]
    if len(args) != 2:
        sys.exit(__doc__)
    main(args[0], args[1], site, over, risorse, lingua)
