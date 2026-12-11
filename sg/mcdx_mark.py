#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites mark — legge un template HTML (Bootstrap o Tailwind) e propone le marcature data-mcdx.

Uso:  mcdx_mark.py <cartella-template> <cartella-uscita>
Esce: copia marcata di ogni pagina, una pagina *.anteprima.html con le regioni evidenziate, resoconto.md
"""
import os, re, sys, shutil, html, json, posixpath
from collections import Counter
from bs4 import BeautifulSoup, NavigableString, Tag
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph

MONTHS = ("january|february|march|april|may|june|july|august|september|october|november|december|"
          "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|"
          "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre|"
          "gen|mag|giu|lug|ago|set|ott|dic")
DATE_RE = re.compile(
    rf"\b(?:(?:{MONTHS})\.?\s+\d{{1,2}},?\s+\d{{4}}|\d{{1,2}}\s+(?:{MONTHS})\.?,?\s+\d{{4}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}})\b", re.I)
READ_RE = re.compile(r"\b\d+\s*(min(ute)?s?\.?\s*(read|di lettura)|minuti)\b", re.I)
MORE_RE = re.compile(r"^(read more|leggi( tutto| di più)?|continua( a leggere)?|continue reading|more|scopri di più|→|»)\W*$", re.I)
BY_RE = re.compile(r"\b(posted by|by|di|scritto da|autore)\b", re.I)
TITLE_CLS = re.compile(r"(^|[-_ ])(title|heading|headline)|font-(bold|extrabold|semibold)|fw-(bold|bolder|semibold)|(^| )h[1-5]( |$)|text-(xl|2xl|3xl)", re.I)
CAT_CLS = re.compile(r"badge|categor|tag|label|kicker|eyebrow|uppercase", re.I)
AVATAR = re.compile(r"avatar|rounded-full|rounded-circle|\bw-(6|8|10|12)\b", re.I)
AUTHOR_TXT = re.compile(r"(?:(?<=\bby )|(?<=\bdi )|(?<=\bda ))[A-Z][\w'.-]+(?: [A-Z][\w'.-]+){0,3}")
SKIP = {"script", "style", "noscript", "svg", "template"}
LAYOUT = {"nav", "footer"}


def cls(e):
    return " ".join(e.get("class", [])) if isinstance(e, Tag) else ""


def text(e):
    return re.sub(r"\s+", " ", e.get_text(" ", strip=True)) if isinstance(e, Tag) else ""


def in_layout(e):
    for p in [e] + list(e.parents):
        if isinstance(p, Tag) and (p.name in LAYOUT or re.search(r"\bnavbar\b|\bsite-footer\b", cls(p))):
            return True
    return False


def is_title(e):
    if e.name in ("h1", "h2", "h3", "h4", "h5"):
        return True
    t = text(e)
    return (e.name in ("div", "p", "span", "a") and TITLE_CLS.search(cls(e)) is not None
            and 4 <= len(t) <= 160 and not e.find(["div", "p", "h1", "h2", "h3", "img"])
            and not DATE_RE.search(t) and not READ_RE.search(t))


def titles_in(e):
    return [d for d in e.find_all(True) if is_title(d)]


def shape(e):
    """firma di struttura che ignora le classi di larghezza/colore (Tailwind) e il testo"""
    roles = set()
    for d in e.find_all(True):
        if d.name in SKIP:
            continue
        if d.name == "img" and AVATAR.search(cls(d)):
            continue          # un avatar non fa di un riquadro una scheda articolo
        roles.add("T" if is_title(d) else d.name)
    # presenza, non numero: un sottotitolo o un paragrafo in più non cambia la forma della scheda
    return tuple(sorted(r for r in roles if r in ("T", "img", "a", "time")))


def card_like(e):
    """un elemento che contiene un solo titolo e almeno due fra immagine, riassunto, link, data"""
    if e.name in SKIP or in_layout(e) or e.name in ("a",) and e.parent and e.parent.name == "li":
        return False
    ts = titles_in(e)
    if any(t.name == "h1" for t in ts):
        return False          # il titolo della pagina (hero), non una scheda
    # un titolo, al massimo seguito dal suo sottotitolo (due intestazioni vicine)
    if not ts or len(ts) > 2 or (len(ts) == 2 and ts[1].find_previous_sibling() is not ts[0]):
        return False
    t = text(e)
    if len(t) > 900 or len(t) < 8:
        return False
    feats = 0
    feats += 1 if e.find("img") else 0
    feats += 1 if any(len(text(p)) > 40 for p in e.find_all("p")) else 0
    feats += 1 if e.find("a", href=True) or (e.name == "a" and e.get("href")) else 0
    feats += 1 if DATE_RE.search(t) or READ_RE.search(t) else 0
    return feats >= 2


PRICE_RE = re.compile(r"[$€£]\s?\d|\d[\d.,]*\s?(€|eur\b|euro\b)", re.I)
PRODUCT_HREF = re.compile(r"(^|/)(products?|prodott[io]|shop|negozio)(/|[-_])", re.I)


def bss_loop_of(e):
    return e.find_parent(attrs={"data-bss-type": "cms-loop"})


def bss_loops(soup):
    """elenchi del CMS di Bootstrap Studio (data-bss-type="cms-loop"): struttura esplicita, nessuna supposizione.
    Restituisce (elenchi di articoli, elenchi di prodotti)."""
    found = []
    for lp in soup.find_all(attrs={"data-bss-type": "cms-loop"}):
        outer = bss_loop_of(lp)
        if outer is not None:
            continue          # elenco dentro una scheda (le etichette di un articolo)
        items = [i for i in lp.find_all(attrs={"data-bss-type": "cms-loop-item"}) if bss_loop_of(i) is lp]
        items = [i for i in items if titles_in(i)]
        if items:
            found.append((lp, items))
    articles, products = [], []
    for lp, items in found:
        t = " ".join(text(i) for i in items)
        hrefs = [a.get("href", "") for i in items for a in i.find_all("a", href=True)]
        (products if PRICE_RE.search(t) or any(PRODUCT_HREF.search(h) for h in hrefs) else articles).append((lp, items))
    loops = []
    for n, (lp, items) in enumerate(articles):
        # un elenco di una sola scheda subito prima di un altro, nella stessa sezione: è l'articolo in evidenza
        nxt = articles[n + 1] if n + 1 < len(articles) else None
        if len(items) == 1 and nxt and lp.find_parent("section") is not None and nxt[0].find_parent("section") is lp.find_parent("section"):
            nxt_items = nxt[1]
            anc = lp.parent
            while anc is not None and not any(p is anc for p in nxt[0].parents):
                anc = anc.parent
            loops.append({"items": nxt_items, "container": anc, "featured": items[0], "bss": True})
            articles[n + 1] = (None, [])
            continue
        if lp is None:
            continue
        loops.append({"items": items, "container": lp, "featured": None, "bss": True})
    return [l for l in loops if l["items"]], products


def page_container(e):
    """contenitore che comprende anche menu o piè di pagina: non è un elenco, è la pagina"""
    return e is None or e.name in ("body", "html") or e.find(["nav", "footer", "header"]) is not None \
        or e.find(class_=re.compile(r"\bnavbar\b")) is not None


def find_loops(soup, is_post=None):
    """gruppi di 'schede' con la stessa forma: l'elenco degli articoli e simili.
    is_post(scheda): se il template ha pagine articolo, separa le schede che vi portano dalle altre"""
    cands = [e for e in soup.body.find_all(True) if card_like(e)]
    # per ogni titolo, la scheda è il contenitore più ampio che contiene ancora solo quel titolo
    # attenzione: in BeautifulSoup due tag con lo stesso HTML sono "uguali": si confrontano per identità (id)
    best = {}
    for e in cands:
        t = titles_in(e)[0]
        if id(t) not in best or len(list(e.descendants)) > len(list(best[id(t)].descendants)):
            best[id(t)] = e
    seen, cards = set(), []
    for e in best.values():
        if id(e) not in seen:
            seen.add(id(e)); cards.append(e)
    groups = {}
    for c in cards:
        groups.setdefault((shape(c), is_post(c) if is_post else None), []).append(c)
    if is_post and not any(k[1] and len(v) >= 2 for k, v in groups.items()):
        groups = {}           # nessun gruppo di schede che porta agli articoli: si raggruppa solo per forma
        for c in cards:
            groups.setdefault((shape(c), None), []).append(c)
    loops = []
    for sig, items in groups.items():
        if len(items) < 2:
            continue
        # contenitore comune più vicino
        anc = items[0]
        while anc is not None and not all(any(p is anc for p in i.parents) for i in items):
            anc = anc.parent
        loops.append({"items": items, "container": anc, "sig": sig[0], "post": sig[1]})
    def fine(e):
        return tuple((d.name, tuple(sorted(d.get("class", [])))) for d in e.find_all(True) if d.name not in SKIP)
    # la prima scheda impaginata diversamente dalle altre è "in evidenza"
    for lp in loops:
        it = lp["items"]
        alone = not any(i.parent is it[0].parent for i in it[1:])
        lp["featured_first"] = len(it) >= 3 and alone and fine(it[0]) != fine(it[1]) and fine(it[1]) == fine(it[2])
    # una scheda "in evidenza" di forma diversa subito prima del gruppo, nello stesso contenitore
    for lp in loops:
        if lp.pop("featured_first"):
            lp["featured"] = lp["items"][0]
            lp["items"] = lp["items"][1:]
            continue
        ids = {id(i) for i in lp["items"]}
        others = [c for c in cards if id(c) not in ids and any(p is lp["container"] for p in c.parents)]
        lp["featured"] = others[0] if others and others[0].sourceline <= lp["items"][0].sourceline else None
        if lp["featured"]:
            # il contenitore deve comprendere anche la scheda in evidenza
            anc = lp["container"]
            while anc is not None and not any(p is anc for p in lp["featured"].parents):
                anc = anc.parent
            lp["container"] = anc
    loops = [lp for lp in loops if not page_container(lp["container"])]
    # tieni i gruppi più grandi, scarta quelli contenuti in un altro
    loops.sort(key=lambda l: -len(l["items"]))
    keep = []
    for lp in loops:
        def inside(i, k):
            return any(i is x for x in k["items"]) or any(p is k["container"] for p in i.parents)
        if not any(any(inside(i, k) for i in lp["items"]) for k in keep):
            keep.append(lp)
    return keep


def wrap_match(node_parent, regex, attr, report, where):
    """mette in uno <span data-mcdx=...> la parte di testo che corrisponde (data dentro 'Posted by ... on ...')"""
    for s in list(node_parent.find_all(string=True)):
        if isinstance(s, NavigableString) and s.parent.name not in SKIP:
            m = regex.search(str(s))
            if m and s.parent.get("data-mcdx") == attr:   # già marcata (anche a mano)
                return True
            if m:
                mid = m.group(0)
                if s.parent.get("data-mcdx") is None and text(s.parent) == m.group(0).strip():
                    s.parent["data-mcdx"] = attr
                else:
                    before, mid, after = str(s)[:m.start()], m.group(0), str(s)[m.end():]
                    span = BeautifulSoup("", "html.parser").new_tag("span")
                    span["data-mcdx"] = attr
                    span.string = mid
                    s.replace_with(NavigableString(before), span, NavigableString(after))
                report.append((where, attr, mid))
                return True
    return False


def mark(e, value, report, where, confidence="alta"):
    if e is None or e.get("data-mcdx"):
        return
    e["data-mcdx"] = value
    report.append((where, value, (text(e) or e.get("src", "") or e.name)[:70], confidence))


def mark_card(card, report, where, single_href):
    # Bootstrap Studio: le etichette dell'articolo sono un elenco dentro la scheda; la prima è il modello, le altre esempi
    for nested in card.find_all(attrs={"data-bss-type": "cms-loop"}):
        its = [i for i in nested.find_all(attrs={"data-bss-type": "cms-loop-item"}) if bss_loop_of(i) is nested]
        for extra in its[1:]:
            extra["data-mcdx"] = "esempio"
    ts = titles_in(card)
    t = next((x for x in ts if x.name in ("h1", "h2", "h3", "h4", "h5")), ts[0])
    mark(t, "titolo", report, where)
    img = next((i for i in card.find_all("img") if not re.search(r"avatar|rounded-full|rounded-circle", cls(i))), None)
    mark(img, "immagine", report, where)
    av = next((i for i in card.find_all("img") if re.search(r"avatar|rounded-full|rounded-circle", cls(i))), None)
    mark(av, "autore-immagine", report, where, "media")
    # riassunto: il paragrafo più lungo che non è titolo/data/categoria
    ps = [p for p in card.find_all(["p", "h3", "div"]) if not p.get("data-mcdx") and not p.find(["p", "div", "img", "h2", "h3"])
          and p is not t and len(text(p)) > 25 and not DATE_RE.search(text(p)) and not BY_RE.match(text(p))]
    if ps:
        sub = next((p for p in ps if p.name == "h3" or "subtitle" in cls(p)), None)
        if sub:
            mark(sub, "sottotitolo", report, where)
            ps = [p for p in ps if p is not sub]
        if ps:
            mark(max(ps, key=lambda p: len(text(p))), "riassunto", report, where)
    wrap_match(card, DATE_RE, "data", report, where)
    for s in card.find_all(["p", "span", "div"]):
        if READ_RE.search(text(s)) and not s.find(["p", "div"]):
            mark(s, "lettura", report, where, "media")
            break
    # categoria: badge o testo breve in maiuscolo prima del titolo
    for c in card.find_all(["a", "span", "p", "div"]):
        tc = text(c)
        if c.get("data-mcdx") or c.find(["p", "div", "img"]) or not tc or len(tc) > 30 or c is t:
            continue
        if CAT_CLS.search(cls(c)) or (tc.isupper() and not READ_RE.search(tc) and c.sourceline <= t.sourceline):
            mark(c, "categoria", report, where, "media")
            break
    # autore: link dopo "Posted by" / "by"
    for a in card.find_all("a"):
        prev = a.previous_sibling
        if isinstance(prev, NavigableString) and BY_RE.search(prev) and not a.get("data-mcdx"):
            mark(a, "autore", report, where)
            break
    # link all'articolo: quello che porta alla pagina articolo, o "Leggi", o il link che contiene il titolo
    links = card.find_all("a", href=True) + ([card] if card.name == "a" else [])
    target = (next((a for a in links if single_href and single_href(a["href"])), None)
              or next((a for a in links if MORE_RE.match(text(a))), None)
              or next((a for a in links if t in a.descendants), None)
              or (t.find_parent("a") if t.find_parent("a") else None)
              or next((a for a in links if a.find("img")), None))
    if target is not None and not target.get("data-mcdx"):
        mark(target, "link", report, where)
    elif target is not None:
        target["data-mcdx-link"] = "articolo"


def mark_single(soup, report, where):
    body = soup.body
    h1 = next((h for h in body.find_all("h1") if not in_layout(h)), None)
    # il contenitore del testo: l'elemento con più paragrafi diretti
    best, n = None, 0
    for e in body.find_all(["article", "section", "div", "main"]):
        if in_layout(e):
            continue
        k = len([c for c in e.find_all(["p", "h2", "h3", "ul", "ol", "blockquote", "pre"], recursive=False)])
        ps = len(e.find_all("p", recursive=False))
        if ps >= 3 and k > n:
            best, n = e, k
    if not h1 or not best:
        return False
    mark(h1, "titolo", report, where)
    head = h1.parent
    sub = h1.find_next_sibling(["h2", "p", "span"])
    if sub is not None and ("subheading" in cls(sub) or "lead" in cls(sub)) and len(text(sub)) > 10:
        mark(sub, "sottotitolo", report, where)
    elif sub is not None and sub.name == "p" and 20 <= len(text(sub)) <= 300 and not DATE_RE.search(text(sub)) \
            and not sub.find(["a", "img"]):
        mark(sub, "riassunto", report, where, "media")      # la frase sotto il titolo: di solito è il riassunto
    # data, autore e categorie nella testata (anche "04 JULY 2023 / GETTING STARTED")
    scope = head if head is not None else body
    for s in [scope, h1.find_previous(["p", "div"])]:
        if s is not None and wrap_match(s, DATE_RE, "data", report, where):
            break
    found = False
    for a in scope.find_all("a"):
        prev = a.previous_sibling
        if isinstance(prev, NavigableString) and BY_RE.search(prev):
            mark(a, "autore", report, where)
            found = True
    if not found:
        wrap_match(scope, AUTHOR_TXT, "autore", report, where)
    for a in ([] if scope.find(attrs={"data-mcdx": "categoria"}) else scope.find_all(["a", "span"])):   # una sola, anche se c'è già
        if re.search(r"badge|categor|tag", cls(a)) and not a.get("data-mcdx"):
            a["data-mcdx"] = "categoria"
            report.append((where, "categoria", text(a), "alta"))
            break
    # immagine principale: prima immagine grande fra testata e testo, o sfondo della testata
    # (ordine nel documento, non numero di riga: l'HTML compilato sta spesso su una riga sola)
    order = {id(x): n for n, x in enumerate(body.find_all(True))}
    img = next((i for i in body.find_all("img") if not in_layout(i)
                and not re.search(r"avatar|rounded-full|rounded-circle|logo|\bw-(8|10)\b", cls(i) + " " + i.get("src", ""))
                and order[id(h1)] - 5 <= order[id(i)] <= order[id(best)] + 2), None)
    if img is not None:
        mark(img, "immagine", report, where)
    else:
        bg = next((e for e in body.find_all(style=re.compile(r"background-image", re.I)) if not in_layout(e)), None)
        if bg is not None:
            mark(bg, "immagine-sfondo", report, where, "media")
    for r in scope.find_all(["p", "span", "div"]):   # tempo di lettura nella testata ("5 min read"): l'elemento più interno
        if READ_RE.search(text(r)) and not r.find(["p", "div"]) and not r.get("data-mcdx") \
                and not any(READ_RE.search(text(c)) for c in r.find_all(["span", "time", "small", "em", "strong"])):
            if len(text(r)) < 30:
                mark(r, "lettura", report, where, "media")
            else:   # insieme alla data ("9 October 2026 · 5 min read"): solo la parte del tempo
                wrap_match(r, READ_RE, "lettura", report, where)
            break
    mark(best, "testo", report, where)
    return True


def mark_widgets(soup, report, where):
    body = soup.body
    for hd in body.find_all(["h2", "h3", "h4", "h5", "div"]):
        t = text(hd).lower()
        if hd.find(["div", "ul"]) or len(t) > 30:
            continue
        box = hd.parent
        if re.fullmatch(r"(categories|categorie|category|categoria)", t):
            ul = box.find("ul") if box else None
            if ul is not None:
                tgt = ul if len(box.find_all("ul")) == 1 else box.find(class_=re.compile("card-body")) or ul
                mark(tgt, "categorie", report, where)
        if re.fullmatch(r"(search|cerca|ricerca)", t) and box and box.find("input"):
            mark(box, "ricerca", report, where)
    for p in body.find_all(["ul", "nav"]):
        if "pagination" in cls(p) or (p.get("aria-label") or "").lower().startswith("pagina"):
            mark(p, "paginazione", report, where)
            break
    else:
        older = next((a for a in body.find_all("a") if re.search(r"older posts|articoli precedenti|post più vecchi", text(a), re.I)), None)
        if older is not None:
            mark(older, "paginazione", report, where, "media")
    for f in body.find_all("form"):
        if f.find("textarea") and re.search(r"comment|commento", text(f.parent.parent) + cls(f) + str(f.get("id", "")), re.I) \
                or (f.find("textarea") and f.find_parent(class_=re.compile("card")) and "Commenter" in text(f.parent.parent)):
            mark(f.find_parent(["section"]) or f.parent, "commenti", report, where, "media")
            break
    for f in body.find_all("form"):
        if f.find_parent(attrs={"data-mcdx": True}):
            continue
        fields = f.find_all(["input", "textarea", "select"])
        visible = [x for x in fields if x.get("type") not in ("hidden", "submit", "button")]
        if f.find("textarea") and len(visible) >= 3:
            mark(f, "modulo:contatti", report, where, "media")
        elif f.find("input", attrs={"type": "password"}) or re.search(
                r"password|log ?in|sign ?in|sign ?up|account|accedi|registra|recupera", text(f.parent.parent) + " " + f.get("action", ""), re.I) \
                and not re.search(r"newsletter|subscribe|iscriviti", text(f.parent.parent), re.I):
            continue          # accesso, registrazione, recupero password: non sono newsletter
        elif len(visible) <= 2 and (f.find("input", attrs={"type": "email"}) or re.search(r"subscribe|iscriviti|newsletter", text(f.parent.parent), re.I)):
            box = f
            for _ in range(2):   # sale finché aggiunge solo un titolo o una frase (non logo, presentazione, altre colonne)
                up = box.parent
                if up is None or up.name in ("body", "footer", "main") or up.find("img") or up.find(["nav", "ul"]) \
                        or len(text(up)) - len(text(box)) > 80:
                    break
                box = up
            mark(box, "newsletter", report, where, "media")


PREVIEW_CSS = """
<style id="mcdx-anteprima">
[data-mcdx]{outline:2px dashed #e11d48!important;outline-offset:2px;position:relative}
[data-mcdx]::before{content:attr(data-mcdx);position:absolute;z-index:9999;top:-10px;left:0;
 background:#e11d48;color:#fff;font:600 11px/1.3 system-ui,sans-serif;padding:1px 6px;border-radius:3px;white-space:nowrap}
[data-mcdx="esempio"]{outline-color:#9ca3af!important;opacity:.45}
[data-mcdx="esempio"]::before{background:#6b7280}
[data-mcdx^="modello"],[data-mcdx^="elenco"],[data-mcdx="articolo"],[data-mcdx="elenco"],[data-mcdx="ultimi"],[data-mcdx="correlati"]{outline:3px solid #2563eb!important}
[data-mcdx^="modello"]::before,[data-mcdx^="elenco"]::before,[data-mcdx="articolo"]::before,[data-mcdx="elenco"]::before,[data-mcdx="ultimi"]::before,[data-mcdx="correlati"]::before{background:#2563eb}
img[data-mcdx]{outline:3px solid #16a34a!important}
</style>"""


SALTA = ("node_modules", "assets", "vendor", "package", "dist", "build", "src", "public", "css", "js", "img", "images", "fonts")


def main(src, out, json_for=None):
    pages = []
    out_abs = os.path.abspath(out) if out else None
    for d, dirs, files in os.walk(src):
        # sottocartelle di pagine (articles/, products/); non le copie di un altro sito (con un suo index.html)
        # (pagine in cartelle, blog/articolo/index.html, sì; una cartella con index.html e risorse proprie no)
        dirs[:] = sorted(x for x in dirs if not x.startswith((".", "_")) and x not in SALTA
                         and os.path.abspath(os.path.join(d, x)) != out_abs
                         and not (os.path.exists(os.path.join(d, x, "index.html"))
                                  and any(os.path.isdir(os.path.join(d, x, r)) for r in ("_astro", "assets", "css", "js", "static"))))
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), src).replace(os.sep, "/")
            if f.endswith(".html") and (" " not in f or rel == json_for) and not f.endswith(".anteprima.html"):
                pages.append(rel)
    pages.sort(key=lambda r: (r.count("/"), r))
    soups = {f: BeautifulSoup(open(os.path.join(src, f), encoding="utf-8", errors="replace").read(), "html.parser") for f in pages}
    prima = {}   # per le proposte (--json): le marcature che c'erano già, elemento per elemento
    for f, s in soups.items():
        for e in s.find_all(True):
            prima[id(e)] = {k: v for k, v in e.attrs.items() if k.startswith("data-mcdx")}
    report = []
    schema, entries, conflicts = ph.apply(soups, report)     # prima i segnaposto {{tipo.campo}}: sono indicazioni esplicite del grafico
    # pagina articolo: quella a cui puntano le schede, o con un nome tipico
    def resolve(page, href):
        """pagina del template a cui porta un link (relativo alla pagina o alla radice), o None"""
        h = href.split("#")[0].split("?")[0]
        if not h or re.match(r"^[a-z]+:|^//", h, re.I):
            return None
        p = posixpath.normpath(h.lstrip("/") if h.startswith("/") else posixpath.join(posixpath.dirname(page), h))
        for c in (p, p + ".html", posixpath.join(p, "index.html") if p != "." else "index.html"):
            if c in soups:
                return c
        return None
    linked = Counter()
    for f, s in soups.items():
        for a in s.find_all("a", href=True):
            h = resolve(f, a["href"])
            if h and h != f and not in_layout(a):
                linked[h] += 1
    by_name = [f for f in pages if re.search(r"post|single|article|articolo|blog-detail|blog-details", f, re.I)]
    index_rx = re.compile(r"(^|/)(blog|news|notizie|articoli|articles|posts)(\.html|/index\.html)$", re.I)   # pagine elenco
    by_name = [f for f in by_name if not index_rx.search(f)]
    singles = set(by_name) | {h for h, n in linked.items() if n >= 2 and re.search(r"post|single|article|blog", h, re.I) and not index_rx.search(h)}
    for f, s in soups.items():      # pagina articolo riconosciuta dalla struttura: <article> con il titolo h1
        art = s.find("article")
        if f not in singles and art is not None and art.find("h1") and len(art.find_all("p")) >= 3:
            singles.add(f)
    has_blog_page = any((re.match(r"(blog|news|articoli)[^/]*\.html$", f, re.I) or index_rx.search(f)) and f not in singles for f in pages)
    products_detail = {f for f in pages if PRODUCT_HREF.search(f)}
    # template di Bootstrap Studio: gli elenchi veri sono quelli del suo CMS; le altre schede ripetute sono grafica
    site_bss = any(s.find(attrs={"data-bss-type": "cms-loop"}) for s in soups.values())
    summary = []
    for f, soup in soups.items():
        where = f
        kind = []
        if f in singles and mark_single(soup, report, where):
            kind.append("articolo singolo")
        single_href = (lambda f: lambda h: resolve(f, h) in singles)(f)
        bss, bss_products = bss_loops(soup)
        for lp_el, its in bss_products:
            report.append((where, "prodotti", f"elenco di {len(its)} prodotti (CMS di Bootstrap Studio): scrivi {{{{ prodotto.nome }}}}, "
                           "{{ prodotto.prezzo | prezzo }}… nella prima scheda", "da fare a mano"))
            kind.append(f"elenco di prodotti ({len(its)})")
        if f in products_detail and f not in singles:
            kind.append("pagina prodotto")
        def is_post(c, sh=single_href):
            return any(sh(a["href"]) for a in ([c] if c.name == "a" and c.get("href") else []) + c.find_all("a", href=True))
        loops = bss if site_bss else find_loops(soup, is_post if singles else None)
        # se qualche gruppo di schede porta agli articoli, gli altri gruppi sono grafica (servizi, casi, vantaggi);
        # se nessuno ci porta (link "#" del template), si tengono tutti come prima
        con_link = any(lp.get("post") for lp in loops)
        for lp in loops:
            items = lp["items"]
            if con_link and lp.get("post") is False:
                continue
            taken = lambda e: any(isinstance(p, Tag) and p.get("data-mcdx") for p in [e] + list(e.parents))
            if any(taken(i) for i in items):
                continue          # già coperto dai segnaposto
            role = ("correlati" if f in singles else
                    "ultimi" if (f.startswith("index") and has_blog_page) or (f not in singles and not index_rx.search(f) and has_blog_page) else "elenco")
            c = lp["container"]
            if c is None or c.get("data-mcdx"):
                continue
            mark(c, role, report, where)
            if role == "ultimi":
                c["data-mcdx-quanti"] = str(len(items) + (1 if lp["featured"] else 0))
            if lp["featured"] is not None:
                mark(lp["featured"], "articolo", report, where)
                lp["featured"]["data-mcdx-variante"] = "evidenza"
                mark_card(lp["featured"], report, where, single_href)
            mark(items[0], "articolo", report, where)
            mark_card(items[0], report, where, single_href)
            for other in items[1:]:
                other["data-mcdx"] = "esempio"
            if len(items) > 1:
                n = len(items) - 1
                report.append((where, "esempio", f"{n} {'scheda' if n == 1 else 'schede'} di esempio da sostituire con gli articoli veri", "alta"))
            kind.append(f"{role} ({len(items) + (1 if lp['featured'] else 0)} schede)")
        mark_widgets(soup, report, where)
        for t, d in schema.items():
            if f in d["elenchi"]:
                kind.append(f"elenco di {t} (segnaposto)")
            if d["dettaglio"] == f:
                kind.append(f"pagina di dettaglio di {t} (segnaposto)")
        summary.append((f, ", ".join(kind) or "pagina semplice"))
    if json_for is not None:
        return proposte(soups, prima, report, summary, json_for)
    os.makedirs(out, exist_ok=True)
    for f, soup in soups.items():
        os.makedirs(os.path.dirname(os.path.join(out, f)), exist_ok=True)
        open(os.path.join(out, f), "w", encoding="utf-8").write(str(soup))
        prev = BeautifulSoup(str(soup), "html.parser")
        prev.head.append(BeautifulSoup(PREVIEW_CSS, "html.parser").style)
        open(os.path.join(out, f.replace(".html", ".anteprima.html")), "w", encoding="utf-8").write(str(prev))
    for d, dirs, files in os.walk(src):    # tutto il resto (immagini, css, js), anche nelle sottocartelle delle pagine
        dirs[:] = [x for x in dirs if not x.startswith(".") and os.path.abspath(os.path.join(d, x)) != out_abs]
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), src)
            dst = os.path.join(out, rel)
            if not f.endswith(".html") and not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(d, f), dst)
    if schema:
        json.dump(schema, open(os.path.join(out, "mcdx-schema.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        open(os.path.join(out, "keystatic-collezioni.ts"), "w", encoding="utf-8").write(ph.keystatic(schema) + "\n")
        if entries:
            json.dump(entries, open(os.path.join(out, "voci-esempio.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(out, "resoconto.md"), "w", encoding="utf-8") as r:
        r.write("# Marcature proposte\n\n## Pagine\n\n| Pagina | Riconosciuta come |\n|---|---|\n")
        for f, k in summary:
            r.write(f"| {f} | {k} |\n")
        r.write("\n## Marcature\n\n| Pagina | Marcatura | Contenuto trovato | Affidabilità |\n|---|---|---|---|\n")
        for row in report:
            w, v, t = row[0], row[1], row[2]
            conf = row[3] if len(row) > 3 else "alta"
            r.write(f"| {w} | `{v}` | {html.escape(t)[:70]} | {conf} |\n")
    print(open(os.path.join(out, "resoconto.md"), encoding="utf-8").read())


VALORI = ("elenco", "ultimi", "correlati", "articolo", "esempio", "titolo", "sottotitolo", "data", "autore", "autore-immagine",
          "immagine", "immagine-sfondo", "riassunto", "testo", "categoria", "categorie", "lettura", "link", "ricerca",
          "paginazione", "commenti", "newsletter", "modulo:contatti")
CAMPI = ("titolo", "sottotitolo", "data", "autore", "autore-immagine", "immagine", "riassunto", "categoria", "lettura", "link")


def proposte(soups, prima, report, summary, file):
    """--json: le marcature nuove con riga e colonna nel file originale, per l'estensione di VS Code"""
    soup = soups[file]
    conf = {}
    for row in report:
        if row[0] == file:
            conf.setdefault(row[1], row[3] if len(row) > 3 else "alta")
    out = []
    for e in soup.find_all(True):
        nuovi = {k: v for k, v in e.attrs.items() if k.startswith("data-mcdx") and prima.get(id(e), {}).get(k) != v}
        if not nuovi:
            continue
        v = nuovi.get("data-mcdx") or e.get("data-mcdx") or ""
        anteprima = (text(e) or e.get("src", "") or e.name)[:60]
        if e.sourceline is None:   # elemento nuovo (<span> intorno a una data nel testo): va avvolto
            par = next((p for p in e.parents if isinstance(p, Tag) and p.sourceline is not None), None)
            out.append({"tipo": "avvolgi", "valore": v, "testo": e.get_text(), "riga": par.sourceline if par else 1,
                        "colonna": par.sourcepos if par else 0, "tag": par.name if par else "", "anteprima": anteprima,
                        "affidabilita": conf.get(v, "alta")})
            continue
        out.append({"tipo": "attributi", "attributi": nuovi, "valore": v, "riga": e.sourceline, "colonna": e.sourcepos,
                    "tag": e.name, "anteprima": anteprima, "affidabilita": conf.get(v, "media" if v == "esempio" else "alta")})
    return {"file": file, "pagina": dict(summary).get(file, ""), "proposte": out, "avvisi": controlla(soup, file)}


def controlla(soup, file):
    """marcature già scritte a mano: valori sconosciuti, campi fuori da una scheda, campi doppi nella stessa scheda"""
    av = []
    pos = lambda e: {"riga": e.sourceline or 1, "colonna": e.sourcepos or 0}
    singola = soup.find(attrs={"data-mcdx": "titolo"}) is not None and not soup.find(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")})
    for e in soup.find_all(attrs={"data-mcdx": True}):
        v = e["data-mcdx"]
        base = v.split(":")[0]
        if base not in VALORI and base not in ("modello", "elenco", "variante", "pagina") and not ph.slugify(base):
            av.append(dict(pos(e), msg="Marcatura sconosciuta: %s" % v))
        elif base not in VALORI and base not in ("modello", "elenco", "variante", "pagina"):
            av.append(dict(pos(e), msg="Marcatura non riconosciuta da mcdx sites template: %s" % v, livello="info"))
        if base in CAMPI:
            scheda = e.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")})
            if scheda is None and not singola and not e.find_parent("article"):
                av.append(dict(pos(e), msg="«%s» è fuori da una scheda: marca la scheda con data-mcdx=\"articolo\"" % v))
            elif scheda is not None:
                gemelli = [x for x in scheda.find_all(attrs={"data-mcdx": v}) if x.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")}) is scheda]
                if len(gemelli) > 1 and gemelli[0] is not e:
                    av.append(dict(pos(e), msg="«%s» compare due volte nella stessa scheda" % v))
    for e in soup.find_all(attrs={"data-mcdx": re.compile(r"^(elenco|ultimi|correlati)$")}):
        if not e.find(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")}):
            av.append(dict(pos(e), msg="Elenco senza scheda modello: marca la prima scheda con data-mcdx=\"articolo\""))
    return av


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    if len(sys.argv) == 3 and sys.argv[1] == "--json":   # mcdx_mark.py --json pagina.html: proposte per l'editor
        f = os.path.abspath(sys.argv[2])
        if not os.path.isfile(f):
            sys.exit("File non trovato: %s" % f)
        sys.stdout.write(json.dumps(main(os.path.dirname(f), None, os.path.basename(f)), ensure_ascii=False))
    elif len(sys.argv) == 3:
        main(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__ + "\n      mcdx_mark.py --json <pagina.html>   proposte con riga e colonna (estensione di VS Code)")
