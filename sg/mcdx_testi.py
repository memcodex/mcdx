# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Testi delle pagine del template (home, chi siamo, contatti…) → impostazioni "Testi · <pagina>" nel pannello.

Diventano modificabili titoli, paragrafi semplici, sottotitoli e pulsanti fuori da menu, piè di pagina, elenchi
e moduli. Il markup resta quello del template; il valore iniziale è il testo del template.
"""
import json, re
from bs4 import NavigableString, Tag

PAGINE = {}     # nome della pagina → [(campo, tipo, etichetta, valore)]
MAX = 40
FUORI = ("nav", "footer", "form", "script", "style", "noscript", "svg", "button", "select", "label", "head")


def semplice(el):
    """solo testo (con <br>, grassetto e corsivo che si perdono nel campo? no: solo testo puro)"""
    return all(isinstance(c, NavigableString) or (isinstance(c, Tag) and c.name == "br") for c in el.children)


def testo(el):
    return re.sub(r"[ \t]+", " ", "".join("\n" if isinstance(c, Tag) else str(c) for c in el.children)).strip()


def ok(el):
    if any(p.name in FUORI for p in el.parents) or el.name in FUORI:
        return False
    if any(p.get("data-mcdx-elenco") or p.get("data-mcdx") for p in [el] + list(el.parents) if isinstance(p, Tag)):
        return False
    s = str(el)
    return "MCDXTOK" not in s and "{" not in s


def blocks(page, soup, nome, depth):
    body = soup.body or soup
    campi, usati = [], set()

    def campo(base):
        k, n = base, 2
        while k in usati:
            k = "%s_%d" % (base, n); n += 1
        usati.add(k)
        return k
    for el in body.find_all(["h1", "h2", "h3", "h4", "h5", "p", "span", "a", "blockquote", "small"]):
        if len(campi) >= MAX or el.parent is None or not ok(el):
            continue
        cl = " ".join(el.get("class", []))
        if el.name == "a":
            if not re.search(r"\bbtn\b|button|cta", cl) or not semplice(el) or not testo(el):
                continue
            k = campo("pulsante")
            val = {"testo": testo(el), "link": el.get("href") or ""}
            el.clear()
            el.append(page.tok("testi.%s?.testo" % k))
            el["href"] = page.tok("testi.%s?.link" % k)
            el["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "singleton/%s" : undefined' % chiave(nome))
            campi.append((k, "pulsante", "Pulsante: " + val["testo"][:30], val))
            continue
        if el.name == "span" and not re.search(r"subheading|lead|subtitle|sottotitolo|eyebrow|tagline", cl):
            continue
        if el.name in ("small",) and el.find_parent(["h1", "h2", "h3", "p"]):
            continue
        if not semplice(el) or not testo(el) or len(testo(el)) < 2:
            continue
        t = testo(el)
        if el.name in ("h1", "h2", "h3", "h4", "h5"):
            k, tipo = campo("titolo" if el.name == "h1" else "titolo_" + el.name), "breve"
        elif el.name == "span" or (el.name == "p" and re.search(r"lead|subheading|subtitle", cl)):
            k, tipo = campo("sottotitolo"), "breve"
        else:
            k, tipo = campo("testo"), "lungo"
        el.clear()
        el["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "singleton/%s" : undefined' % chiave(nome))
        el.append(page.tok("@@RAW <Fragment set:html={a_capo(testi.%s)} />" % k) if "\n" in t or tipo == "lungo" else page.tok("testi.%s" % k))
        campi.append((k, tipo, ("Titolo" if k.startswith("titolo") else "Sottotitolo" if k.startswith("sotto") else "Testo") + ": " + t[:40], t))
    if campi:
        PAGINE[nome] = campi
        page.nav_import += ("import { testiPagina, a_capo } from '%slib/contenuti.js';\nconst testi = await testiPagina(%s);\n"
                           % ("../" * depth, json.dumps(nome)))
    return len(campi)


def chiave(nome):
    return "testi_" + re.sub(r"\W+", "_", nome).strip("_")


def singleton():
    out = []
    for nome, campi in PAGINE.items():
        out += ["    %s: singleton({" % chiave(nome),
                "      label: 'Testi · %s'," % ("Home" if nome == "index" else nome.replace("-", " ").capitalize()),
                "      path: 'src/content/impostazioni/%s'," % chiave(nome),
                "      schema: {"]
        for k, tipo, et, _v in campi:
            et = re.sub(r"\s+", " ", et).strip().replace("\\", "").replace("'", "\\'")   # una riga
            if tipo == "pulsante":
                out.append("        %s: fields.object({ testo: fields.text({ label: 'Testo' }), link: fields.text({ label: 'Indirizzo' }) }, { label: '%s' }),"
                           % (k, et))
            else:
                out.append("        %s: fields.text({ label: '%s'%s })," % (k, et, ", multiline: true" if tipo == "lungo" else ""))
        out += ["      },", "    }),"]
    return "\n".join(out) + ("\n" if out else "")


def valori(yv):
    files = {}
    for nome, campi in PAGINE.items():
        righe = []
        for k, tipo, _et, v in campi:
            if tipo == "pulsante":
                righe.append("%s:\n  testo: %s\n  link: %s" % (k, yv(v["testo"]), yv(v["link"])))
            else:
                righe.append("%s: %s" % (k, yv(v)))
        files[chiave(nome)] = "\n".join(righe) + "\n"
    return files
