"""MCDX Sites – ruolo delle pagine di un template.

Ogni pagina del template ha un ruolo, che decide cosa diventa in WordPress e in Astro + Keystatic:

  home       la homepage: una sola (WordPress: pagina «Home» come prima pagina; Astro: index.astro)
  pagina     pagina interna: le pagine con la stessa struttura condividono un layout e diventano voci
             (WordPress: modello «page»; Astro: collezione «Pagine»)
  articolo   il dettaglio di un articolo (WordPress: «single»; Astro: collezione «Articoli»)
  elenco     l'elenco degli articoli (WordPress: «home», pagina «Blog» se la home è un'altra)
  categoria  l'elenco di una categoria (WordPress: «category», «archive»; Astro: /categoria/<slug>/)
  speciale   pagina con struttura propria (contatti, landing): modello o pagina a sé
  dettaglio  il dettaglio di un'altra collezione (data-mcdx-pagina="prodotto"): in Astro la sua collezione

Si riconosce da solo (nome del file e marcatura) o si dichiara: <body data-mcdx-pagina="pagina">.
"""
import re

from bs4 import BeautifulSoup, Tag

RUOLI = ("home", "pagina", "articolo", "elenco", "categoria", "speciale")
SINONIMI = {"home": "home", "homepage": "home", "pagina": "pagina", "page": "pagina", "articolo": "articolo", "post": "articolo",
            "elenco": "elenco", "blog": "elenco", "list": "elenco", "categoria": "categoria", "category": "categoria",
            "archivio": "categoria", "archive": "categoria", "speciale": "speciale", "special": "speciale"}
SCHEDE = re.compile(r"^(articolo|esempio|modello)")


def segnato(soup):
    """ruolo dichiarato con data-mcdx-pagina (altri valori: il tipo di una collezione, non un ruolo)"""
    v = (soup.body.get("data-mcdx-pagina") or "").strip().lower() if soup.body is not None else ""
    return SINONIMI.get(v)


def ruoli(pagine):
    """nome della pagina → ruolo"""
    fuori = lambda s, m: any(not x.find_parent(attrs={"data-mcdx": SCHEDE}) for x in s.find_all(attrs={"data-mcdx": m}))
    elenchi = [n for n, s in pagine.items() if s.find(attrs={"data-mcdx": "elenco"})]
    cat = lambda n: segnato(pagine[n]) == "categoria" or (not segnato(pagine[n]) and re.match(r"(categor|archiv|tag)", n, re.I))
    principali = [n for n in elenchi if not cat(n)]
    r = {}
    for n, s in pagine.items():
        if segnato(s):
            r[n] = segnato(s)
        elif s.body is not None and s.body.get("data-mcdx-pagina"):   # dettaglio di un'altra collezione (es. prodotto)
            r[n] = "dettaglio"
        elif n in elenchi and cat(n):
            r[n] = "categoria"
        elif n == "index":   # la home; se è l'unico elenco degli articoli, la home è il blog
            r[n] = "elenco" if principali == ["index"] else "home"
        elif n in elenchi:
            r[n] = "elenco"
        elif fuori(s, "testo") and fuori(s, "titolo"):
            r[n] = "articolo"
        else:
            r[n] = "pagina"
    if pagine and "home" not in r.values() and "elenco" not in r.values():   # nessuna home: la prima pagina
        primo = next(iter(pagine))
        if r[primo] in ("pagina", "speciale"):
            r[primo] = "home"
    for ruolo in ("home", "elenco", "categoria"):   # una sola per ruolo: le altre sono speciali
        for n in [n for n in r if r[n] == ruolo][1:]:
            r[n] = "speciale"
    return r


def testo_principale(s):
    """il contenitore del testo di una pagina: più paragrafi, fuori da testata, menu, piè di pagina e moduli"""
    best, punti = None, 0
    if s.body is None:   # frammento HTML senza <body> (es. un file salvato da una mail)
        return None
    for c in s.body.find_all(["div", "section", "main", "article"]):
        if c.find_parent(["nav", "footer", "form"]) or c.find("form") or c.find("h1"):
            continue
        ps = c.find_all("p", recursive=False)
        p = sum(len(x.get_text()) for x in ps)
        if len(ps) >= 1 and p > punti:
            best, punti = c, p
    return best


def sottotitolo(s):
    """il sottotitolo sotto l'h1 della testata (classi subheading, lead, subtitle, tagline)"""
    h1 = s.find("h1")
    if h1 is None:
        return None
    cont = h1.parent
    x = cont.find(class_=re.compile(r"subheading|lead|subtitle|tagline")) if cont is not None else None
    if x is not None and all(c.name in ("strong", "em", "b", "i", "a", "span", "br", "small") for c in x.find_all(True)):
        return x
    return None


def firma(s):
    """struttura di una pagina (tag e classi, senza testi né il testo principale): stessa firma, stesso layout"""
    c = BeautifulSoup(str(s), "html.parser")
    p = testo_principale(c)
    if p is not None:
        p.clear()

    def f(e):
        figli = [f(x) for x in e.children if isinstance(x, Tag) and x.name not in ("script", "br")]
        return e.name + "." + ".".join(sorted(e.get("class") or [])) + ("(" + ",".join(figli) + ")" if figli else "")
    return f(c.body) if c.body is not None else ""


def interne(pagine, r):
    """(comuni, speciali): le pagine interne con la struttura più frequente condividono il layout, le altre sono speciali"""
    gruppi = {}
    for n in [n for n in pagine if r[n] == "pagina"]:
        gruppi.setdefault(firma(pagine[n]), []).append(n)
    comuni = max(gruppi.values(), key=len) if gruppi else []
    speciali = [n for n in pagine if r[n] in ("speciale", "dettaglio") or (r[n] == "pagina" and n not in comuni)]
    return comuni, speciali


NOMI = {"home": "homepage", "pagina": "pagina interna (layout comune)", "articolo": "articolo", "elenco": "elenco degli articoli",
        "categoria": "elenco di una categoria", "speciale": "pagina speciale", "dettaglio": "dettaglio"}


def descrivi(pagine):
    """nome → {ruolo, etichetta, dichiarato, layout}: per l'estensione di VS Code e il riassunto"""
    r = ruoli(pagine)
    comuni, speciali = interne(pagine, r)
    out = {}
    for n, s in pagine.items():
        ruolo = "speciale" if n in speciali and r[n] == "pagina" else r[n]
        et = "dettaglio di «%s»" % s.body.get("data-mcdx-pagina") if ruolo == "dettaglio" else NOMI[ruolo]
        if ruolo == "pagina" and len(comuni) > 1:
            et += ", con " + ", ".join(x + ".html" for x in comuni if x != n)
        if n in speciali and r[n] == "pagina":
            et += " (struttura diversa dalle pagine interne)"
        out[n] = {"ruolo": ruolo, "etichetta": et, "dichiarato": bool(segnato(s))}
    return out


def riassunto(pagine, r=None):
    """righe leggibili: «about.html → pagina interna»"""
    return ["%s.html → %s" % (n, d["etichetta"]) for n, d in descrivi(pagine).items()]


def leggi(d):
    import os
    p = {f[:-5]: BeautifulSoup(open(os.path.join(d, f), encoding="utf-8", errors="replace").read(), "html.parser")
         for f in sorted(os.listdir(d)) if f.endswith(".html") and not f.endswith(".anteprima.html")}
    p.update(sottocartelle(d, p))
    return p


URL_ATTR = ("href", "src", "data-src", "action", "poster", "srcset")


def sottocartelle(src, gia=()):
    """pagine nelle sottocartelle (es. articles/titolo.html, tipiche dei template esportati da Bootstrap Studio):
    di ogni cartella di articoli serve una sola pagina, il modello del dettaglio; le altre sono esempi.
    Gli indirizzi relativi (../assets/…) diventano relativi alla radice del template, come nelle pagine principali."""
    import os, posixpath
    out = {}
    for d in sorted(os.listdir(src)):
        cart = os.path.join(src, d)
        if not os.path.isdir(cart) or d.startswith((".", "_")) or d in ("assets", "node_modules", "vendor", "src", "public", "package", "dist", "build") \
                or os.path.exists(os.path.join(cart, "index.html")):
            continue
        for f in sorted(os.listdir(cart)):
            if not f.endswith(".html") or f.endswith(".anteprima.html"):
                continue
            soup = BeautifulSoup(open(os.path.join(cart, f), encoding="utf-8", errors="replace").read(), "html.parser")
            marcata = soup.find(attrs={"data-mcdx": "testo"}) is not None or (soup.body is not None and soup.body.get("data-mcdx-pagina"))
            if not marcata:
                continue          # pagine non marcate nelle sottocartelle (es. prodotti senza segnaposto): restano fuori
            for e in soup.find_all(True):
                for a in URL_ATTR:
                    v = e.get(a)
                    if not isinstance(v, str) or not v or a == "srcset" or v.startswith(("#", "/", "mailto:", "tel:", "data:", "javascript:", "{{")) \
                            or re.match(r"^[a-z]+:|^//", v, re.I):
                        continue
                    e[a] = posixpath.normpath(posixpath.join(d, v))
            nome = re.sub(r"\W+", "-", d).strip("-")
            if nome in gia or nome in out:
                nome = nome + "-dettaglio"
            out[nome] = soup
            break             # una sola pagina per cartella: il modello
    return out


def articoli_sottocartelle(src):
    """tutte le pagine articolo marcate nelle sottocartelle: i loro contenuti completi diventano le voci d'esempio"""
    import os
    for d in sorted(os.listdir(src)):
        cart = os.path.join(src, d)
        if not os.path.isdir(cart) or d.startswith((".", "_")) or d in ("assets", "node_modules", "vendor", "src", "public", "package", "dist", "build") \
                or os.path.exists(os.path.join(cart, "index.html")):
            continue
        for f in sorted(os.listdir(cart)):
            if f.endswith(".html") and not f.endswith(".anteprima.html"):
                soup = BeautifulSoup(open(os.path.join(cart, f), encoding="utf-8", errors="replace").read(), "html.parser")
                if soup.find(attrs={"data-mcdx": "testo"}) is not None:
                    yield d, f, soup


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    import json
    import os
    import sys
    a = sys.argv[1:]
    js = "--json" in a
    a = [x for x in a if x != "--json"]
    if not a:
        sys.exit("Uso: mcdx_ruoli.py [--json] <cartella del template>")
    d = a[0] if os.path.isdir(a[0]) else os.path.dirname(os.path.abspath(a[0]))
    pg = leggi(d)
    if js:
        print(json.dumps(descrivi(pg), ensure_ascii=False))
    else:
        print("\n".join(riassunto(pg)))
