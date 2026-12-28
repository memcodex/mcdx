#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites blocks — i mattoni di MCDX Pages ricavati da un template HTML.

Uso:  mcdx_mattoni.py <cartella-template> [<file.json>] [--preview <file.html>]

Ogni sezione delle pagine (tra menu e piè di pagina) diventa un mattone: il suo HTML con i segnaposto e i campi.
- titoli, paragrafi, testi → campi di testo; immagini e sfondi → campi immagine; link e pulsanti → testo + indirizzo
- elementi uguali uno accanto all'altro (schede, testimonianze, domande) → un elenco da allungare e riordinare
- elenchi di articoli marcati (data-mcdx="elenco"/"ultimi") → mattone «dal sito» con gli articoli veri
- classi, colonne e struttura restano fisse: la grafica non si rompe
Sezioni uguali in più pagine diventano un solo mattone. Un nome si può imporre con data-mcdx-mattone="Nome".
Nomi dei campi dal template: data-mcdx-campo="Prezzo" su un elemento (testo, immagine, pulsante, contenitore di un elenco);
data-mcdx-voce="Servizio" sulla prima voce di un elenco; data-mcdx-elenco="Paragrafi" sulla prima voce se il contenitore
non ha un nome. Le etichette della prima voce valgono per tutte le voci. Gli attributi non finiscono nel sito.

Segnaposto (motore identico in JS, PHP e Python): {{campo}} testo, {{{campo}}} HTML, {{#elenco}}…{{/elenco}} ripetizione,
{{#campo}}…{{/campo}} solo se il campo ha un valore. Valori «tema:percorso» = file del tema o del sito.
"""
import copy, hashlib, html as H, json, os, re, sys
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph

INLINE = {"a", "span", "strong", "b", "em", "i", "small", "code", "sup", "sub", "mark", "abbr", "time", "br", "u", "s"}
FISSI = {"script", "style", "noscript", "svg", "iframe", "form", "canvas", "video", "audio", "template", "select", "textarea", "button", "input"}
NOMI = [  # parole nelle classi e negli id → nome del mattone
    (r"hero|masthead|banner|jumbotron|intro|splash", "Testata"),
    (r"feature|service|servizi|benefit|vantagg", "Servizi"),
    (r"testimonial|review|recension|quote", "Testimonianze"),
    (r"pricing|price|prezz|plan|piani", "Prezzi"),
    (r"faq|question|domand|accordion", "Domande frequenti"),
    (r"contact|contatt", "Contatti"),
    (r"about|chi-siamo|story|storia", "Chi siamo"),
    (r"team|staff|squadra", "Team"),
    (r"portfolio|gallery|galler|works|lavori|showcase", "Galleria"),
    (r"case-?stud|\bwork\b|progett|projects|casi", "Lavori"),
    (r"call-to-action|cta|signup|newsletter|subscribe", "Invito all'azione"),
    (r"(^|[\s_-])stats?\b|counter|numer|facts", "Numeri"),
    (r"client|partner|logo|brand|img-brand", "Clienti"),
    (r"timeline|history|process|steps", "Percorso"),
]
ETICHETTE = {"h1": "Titolo", "h2": "Titolo", "h3": "Titolo", "h4": "Titoletto", "h5": "Titoletto", "h6": "Titoletto", "p": "Testo",
             "li": "Voce", "span": "Testo", "small": "Nota", "div": "Testo", "blockquote": "Citazione", "figcaption": "Didascalia"}
CARD = {"titolo": "titolo", "sottotitolo": "sottotitolo", "data": "data", "autore": "autore", "riassunto": "riassunto",
        "categoria": "categoria", "lettura": "lettura"}


def forma_compatta(e):
    """come forma(), ma figli uguali consecutivi contano una volta: voci con un numero diverso di righe hanno la stessa struttura"""
    if isinstance(e, NavigableString):
        return "t" if str(e).strip() else ""
    if not isinstance(e, Tag):
        return ""
    parti = []
    for c in e.children:
        f = forma_compatta(c)
        if f and (not parti or parti[-1] != f):
            parti.append(f)
    return "<%s>%s</>" % (e.name, "".join(parti))


def sottoinsieme(voce, modello):
    """voce con meno elementi del modello (es. una scheda senza link): i suoi figli sono, in ordine, figli del modello"""
    if not (isinstance(voce, Tag) and isinstance(modello, Tag)) or voce.name != modello.name:
        return False
    fm = [forma(c) for c in modello.children if forma(c)]
    k = 0
    for c in voce.children:
        f = forma(c)
        if not f:
            continue
        while k < len(fm) and fm[k] != f:
            k += 1
        if k == len(fm):
            return False
        k += 1
    return True


def solo_inline(e):
    return all(isinstance(c, NavigableString) or (isinstance(c, Tag) and c.name in INLINE and solo_inline(c)) for c in e.children)


def forma(e):
    """struttura senza classi: voci di un elenco possono differire per una classe (es. «timeline-inverted», l'icona)"""
    if isinstance(e, NavigableString):
        return "t" if str(e).strip() else ""
    if not isinstance(e, Tag):
        return ""
    return "<%s>%s</>" % (e.name, "".join(forma(c) for c in e.children))


def firma(e):
    """struttura di un elemento senza i testi: per riconoscere elementi ripetuti e sezioni uguali"""
    if isinstance(e, NavigableString):
        return "t" if str(e).strip() else ""
    if not isinstance(e, Tag):
        return ""
    figli = "".join(firma(c) for c in e.children)
    return "<%s.%s>%s</>" % (e.name, ".".join(sorted(e.get("class", []))), figli)


def url_tema(v):
    if not v or re.match(r"^([a-z]+:|//|#|data:)", v, re.I):
        return v
    return "tema:" + re.sub(r"^(\./|/)+", "", v)


PAGINA_RE = re.compile(r"^(?:\./|/)?((?:[\w-]+/)*)([\w-]+)\.html(#[\w-]*)?$")


def link_pagina(v):
    """link a una pagina del template → indirizzo del sito (index.html → /, chi-siamo.html → /chi-siamo/), come nel tema"""
    if not isinstance(v, str):
        return v
    m = PAGINA_RE.match(v.strip())
    if not m:
        return v
    nome = m.group(2)
    return ("/" if nome == "index" else "/%s%s/" % (m.group(1), ph.slugify(nome))) + (m.group(3) or "")


def link_pagine(html, valori):
    href = lambda t: re.sub(r'href="([^"]+)"', lambda m: 'href="%s"' % link_pagina(m.group(1)), t)
    html = href(html)
    def giro(x):
        if isinstance(x, dict):
            return {k: giro(v) for k, v in x.items()}
        if isinstance(x, list):
            return [giro(v) for v in x]
        return href(x) if isinstance(x, str) and "href=" in x else link_pagina(x)   # testi formattati con link
    return html, giro(valori)


# ---------------------------------------------------------------- motore dei segnaposto (come builder/php/motore.php)
def _analizza(s):
    radice, pila, pos = [], [], 0
    corrente = radice
    for m in re.finditer(r"\{\{\{\s*([\w.]+)\s*\}\}\}|\{\{\s*([#^/]?)\s*([\w.]+)\s*\}\}", s):
        if m.start() > pos:
            corrente.append(s[pos:m.start()])
        pos = m.end()
        if m.group(1):
            corrente.append(("grezzo", m.group(1)))
        elif m.group(2) in "#^" and m.group(2):
            nodo = ("sezione" if m.group(2) == "#" else "inversa", m.group(3), [])
            corrente.append(nodo)
            pila.append(corrente)
            corrente = nodo[2]
        elif m.group(2) == "/":
            corrente = pila.pop() if pila else radice
        else:
            corrente.append(("valore", m.group(3)))
    if pos < len(s):
        corrente.append(s[pos:])
    return radice


def _cerca(nome, contesti):
    for c in reversed(contesti):
        if isinstance(c, dict) and nome in c:
            return c[nome]
    return None


def componi(modello, dati, risolvi=lambda v: v):
    def giro(nodi, contesti):
        out = []
        for n in nodi:
            if isinstance(n, str):
                out.append(n)
                continue
            tipo, nome = n[0], n[1]
            v = _cerca(nome, contesti)
            if tipo == "valore":
                out.append(H.escape(risolvi(str(v)) if v is not None else "", quote=True))
            elif tipo == "grezzo":
                out.append(str(v) if v is not None else "")
            elif tipo == "sezione":
                if isinstance(v, list):
                    for x in v:
                        out.append(giro(n[2], contesti + [x]))
                elif v not in (None, "", False, 0):
                    out.append(giro(n[2], contesti + ([v] if isinstance(v, dict) else [])))
            elif tipo == "inversa":
                if v in (None, "", False, 0) or v == []:
                    out.append(giro(n[2], contesti))
        return "".join(out)
    return senza_link_vuoti(giro(_analizza(modello), [dati]))


def senza_link_vuoti(h):
    """un link lasciato senza indirizzo resta testo (come in motore.php)"""
    if 'href=""' not in h:
        return h
    return re.sub(r'<a\b([^>]*?)\s+href=""([^>]*)>((?:(?!</?a\b).)*)</a>', r'<span\1\2>\3</span>', h, flags=re.S | re.I)


# ---------------------------------------------------------------- estrazione dei campi
class Campi:
    def __init__(self):
        self.lista, self.nomi = [], set()

    def nome(self, base):
        base = ph.slugify(base).replace("-", "_") or "campo"
        n, i = base, 2
        while n in self.nomi:
            n, i = "%s_%d" % (base, i), i + 1
        self.nomi.add(n)
        return n

    def aggiungi(self, base, tipo, etichetta, valore, **extra):
        n = self.nome(base)
        self.lista.append(dict(nome=n, tipo=tipo, etichetta=etichetta, predefinito=valore, **extra))
        return n


RISERVA = {}   # pezzi di modello già pronti (elenchi), rimessi al loro posto dopo la conversione in testo


def sciogli(t):
    while "\x00R" in t:
        t = re.sub(r"\x00R\d+\x00", lambda m: RISERVA[m.group(0)], t)
    return t


def interno(e):
    return "".join(str(c) for c in e.children).strip()


def etichetta(c, base, et):
    """data-mcdx-campo="Prezzo" sull'elemento: nome ed etichetta del campo scelti dal template (l'attributo si toglie)"""
    lab = c.get("data-mcdx-campo") if isinstance(c, Tag) else None
    if not lab:
        return base, et
    del c["data-mcdx-campo"]
    return (ph.slugify(lab).replace("-", "_") or base), lab


def ricava(sezione, campi, valori):
    """sostituisce testi, immagini e link della sezione con segnaposto; valori: i dati d'esempio"""
    def visita(e):
        if not isinstance(e, Tag) or e.name in FISSI:
            if isinstance(e, Tag) and e.name == "form":
                for x in e.find_all(["h1", "h2", "h3", "h4", "p", "label"]):
                    pass
            return
        # elementi uguali uno accanto all'altro → elenco
        figli = [c for c in e.children if isinstance(c, Tag)]
        gruppi, i = [], 0
        while i < len(figli):
            j = i + 1
            f = forma(figli[i])
            if figli[i].get("data-mcdx-voce"):
                # voce dichiarata: fanno parte dell'elenco anche le voci seguenti con la stessa struttura a meno
                # del numero di elementi ripetuti (es. gruppi con un numero diverso di righe)
                fc = forma_compatta(figli[i])
                while j < len(figli) and not figli[j].get("data-mcdx-voce") and \
                        (forma(figli[j]) == f or forma_compatta(figli[j]) == fc or
                         (figli[j].get("class", []) == figli[i].get("class", []) and sottoinsieme(figli[j], figli[i]))):
                    j += 1
            else:
                while j < len(figli) and forma(figli[j]) == f:
                    j += 1
            stesse = len({" ".join(x.get("class", [])) for x in figli[i:j]}) == 1
            nomi = [x.get("data-mcdx-campo") for x in figli[i:j]]
            # celle di una riga (colonne) e elementi con nomi di campo diversi: campi distinti, non un elenco
            distinti = figli[i].name in ("td", "th") or (all(nomi) and len(set(nomi)) == len(nomi))
            if not distinti and figli[i].get("data-mcdx-voce") and j - i >= 2:
                gruppi.append(figli[i:j])
            elif not distinti and (j - i >= 3 or (j - i == 2 and stesse)) and (figli[i].get_text(strip=True) or figli[i].find("img") or figli[i].name == "img") \
                    and figli[i].name not in ("br", "hr"):
                gruppi.append(figli[i:j])
            i = j
        for g in gruppi:
            elenco(e, g)
        for c in [c for c in e.children if isinstance(c, Tag)]:
            if c.get("data-mcdx-gia"):
                continue
            foglia(c) or visita(c)
        stile(e)

    def stile(e):
        st = e.get("style")
        if isinstance(st, str) and "url(" in st:
            m = re.search(r"url\((['\"]?)([^)'\"]+)\1\)", st)
            n = campi.aggiungi("sfondo", "immagine", "Immagine di sfondo", url_tema(m.group(2)))
            valori[n] = url_tema(m.group(2))
            e["style"] = st[:m.start()] + "url('{{%s}}')" % n + st[m.end():]

    def se_pieno(c, n):
        """l'elemento compare solo se il campo ha un valore: svuotato il campo, sparisce anche il tag"""
        c.insert_before(NavigableString("{{#%s}}" % n))
        c.insert_after(NavigableString("{{/%s}}" % n))

    def foglia(c):
        """True se l'elemento è stato trasformato in campo (non serve scendere)"""
        if c.get("data-mcdx-campo") and c.find(["p", "h2", "h3", "h4", "ul", "ol", "blockquote", "table"], recursive=False) is not None \
                and c.find(attrs={"data-mcdx-campo": True}) is None:
            # campo marcato che contiene paragrafi, titoli, elenchi: un unico testo formattato (es. privacy, condizioni)
            b, et = etichetta(c, "testo", "Testo")
            testo = interno(c)
            n = campi.aggiungi(b, "ricco", et, testo)
            valori[n] = testo
            c.clear()
            c.append("{{{%s}}}" % n)
            return True
        if c.name == "img":
            b, et = etichetta(c, "immagine", "Immagine")
            n = campi.aggiungi(b, "immagine", et, url_tema(c.get("src", "")))
            valori[n] = url_tema(c.get("src", ""))
            c["src"] = "{{%s}}" % n
            if c.get("alt") is not None:
                na = campi.aggiungi(n + "_alt", "testo", "Testo alternativo" if et == "Immagine" else et + " – testo alternativo", c.get("alt", ""))
                valori[na] = c.get("alt", "")
                c["alt"] = "{{%s}}" % na
            for a in ("srcset", "data-src"):
                if c.get(a):
                    del c[a]
            se_pieno(c, n)
            return True
        if c.name == "a" and c.get("href") is not None:
            lab = c.get("data-mcdx-campo")
            b, et_a = etichetta(c, "link", "Indirizzo")
            nh = campi.aggiungi(b + "_link" if lab else b, "link", (lab + " – indirizzo") if lab else et_a, c["href"])
            valori[nh] = c["href"]
            c["href"] = "{{%s}}" % nh
            if solo_inline(c) and c.get_text(strip=True) and not c.find(["img", "i", "svg"]) \
                    and c.find(attrs={"data-mcdx-campo": True}) is None:   # dentro campi con il loro nome: si scende
                et = lab or ("Pulsante" if re.search(r"btn|button", " ".join(c.get("class", []))) else "Testo del link")
                nt = campi.aggiungi(b if lab else ("pulsante" if et == "Pulsante" else "testo_link"), "testo", et, c.get_text(" ", strip=True))
                valori[nt] = c.get_text(" ", strip=True)
                c.clear(); c.append("{{%s}}" % nt)
                se_pieno(c, nt)
                return True
            return False
        if c.find(attrs={"data-mcdx-campo": True}) is not None and c.name != "a":
            return False   # dentro ci sono campi con il loro nome: si scende
        if c.name == "p" and not c.attrs and solo_inline(c) and c.get_text(strip=True) and not c.find(["img", "i", "svg"]) \
                and (c.find(True) is not None or len(c.get_text()) > 120):
            # paragrafo senza classi: testo formattato a più paragrafi (il campo contiene i <p>)
            b, et = etichetta(c, "testo", "Testo")
            n = campi.aggiungi(b, "ricco", et, str(c))
            valori[n] = str(c)
            chiave = "\x00R%d\x00" % len(RISERVA)
            RISERVA[chiave] = "{{{%s}}}" % n
            c.replace_with(NavigableString(chiave))
            return True
        if solo_inline(c) and c.get_text(strip=True) and c.name not in ("a",) and not c.find(["img", "i", "svg"]):
            ricco = c.find(True) is not None
            testo = interno(c) if ricco else c.get_text(" ", strip=True)
            lungo = len(c.get_text()) > 120
            base = {"h1": "titolo", "h2": "titolo", "h3": "titolo", "h4": "titoletto", "h5": "titoletto", "h6": "titoletto"}.get(c.name, "testo")
            tipo = "ricco" if ricco else ("testo_lungo" if lungo else "testo")
            base, et = etichetta(c, base, ETICHETTE.get(c.name, "Testo"))
            n = campi.aggiungi(base, tipo, et, testo, **({"in_linea": True} if ricco else {}))
            valori[n] = testo
            c.clear()
            c.append("{{{%s}}}" % n if ricco else "{{%s}}" % n)
            se_pieno(c, n)
            return True
        if c.name in ("i",) and not c.get_text(strip=True) and re.search(r"\b(fa|bi|icon)\b|-(fa|bi)-|^(fa|bi)", " ".join(c.get("class", []))):
            # icona: la classe dell'icona diventa un campo (es. «fas fa-mobile-alt»)
            classi = c.get("class", [])
            fisse = [k for k in classi if not re.match(r"^(fa-(?!stack|inverse|lg|\dx|fw)|bi-|icon-)", k)]
            var = [k for k in classi if k not in fisse]
            if var:
                n = campi.aggiungi("icona", "testo", "Icona (classe)", " ".join(var))
                valori[n] = " ".join(var)
                c["class"] = fisse + ["{{%s}}" % n]
            return True
        return False

    def elenco(padre, gruppo):
        sotto, sv = Campi(), {}
        modello = copy.copy(gruppo[0])
        voci = []
        # campi della prima voce, poi gli stessi percorsi per le altre
        copie = [BeautifulSoup(str(g), "html.parser").find(True) for g in gruppo]
        # classi diverse nello stesso punto delle voci → campo della voce (aspetto alternato, icona…)
        tutti = [[c] + c.find_all(True) for c in copie]
        varie = {}
        for k in range(min(len(t) for t in tutti)):   # voci di lunghezza diversa (es. gruppi di righe): solo la parte comune
            cl = [" ".join(t[k].get("class", [])) for t in tutti]
            if len(set(cl)) > 1:
                icona = tutti[0][k].name in ("i", "svg") or re.search(r"\b(fa|bi)-", cl[0])
                varie[k] = ("icona" if icona else "aspetto", "Icona (classe)" if icona else "Aspetto (classi)")
        for k, x in enumerate(tutti[0]):
            for att in ("data-mcdx-campo", "data-mcdx-elenco", "data-mcdx-voce"):
                if x.get(att):
                    for t in tutti[1:]:
                        if k < len(t) and t[k].name == x.name and not t[k].get(att):
                            t[k][att] = x[att]
        primo = copie[0]
        nomi_v = {}
        for k, (base, et) in varie.items():
            nomi_v[k] = sotto.aggiungi(base, "classe", et, " ".join(tutti[0][k].get("class", [])))
        for idx, t in enumerate(tutti):
            for k in varie:
                t[k]["data-mcdx-classe"] = " ".join(t[k].get("class", []))
                t[k]["class"] = "{{%s}}" % nomi_v[k]
        ricava_radice(primo, sotto, sv)
        for k in varie:
            sv[nomi_v[k]] = tutti[0][k]["data-mcdx-classe"]
            del tutti[0][k]["data-mcdx-classe"]
        voci.append(sv)
        for idx, g in enumerate(copie[1:], 1):
            altro, av = g, {}
            for k in varie:
                av[nomi_v[k]] = tutti[idx][k]["data-mcdx-classe"]
            c2 = Campi()
            c2.nomi |= set(nomi_v.values())
            ricava_radice(altro, c2, av)
            # stesso ordine di estrazione → stessi nomi
            voci.append({k: av[k] for k in av})
        nome_el = ph.slugify(" ".join(padre.get("class", [])[:1]) or "elementi").replace("-", "_")
        nome_el = nome_el if nome_el not in ("row", "container", "col") else "elementi"
        nome_el, et_el = etichetta(padre, nome_el, "Elementi")   # data-mcdx-campo sul contenitore: nome dell'elenco
        if et_el == "Elementi" and primo.get("data-mcdx-elenco"):   # oppure data-mcdx-elenco sulla prima voce
            et_el = primo["data-mcdx-elenco"]; nome_el = ph.slugify(et_el).replace("-", "_") or nome_el
        for x in [primo] + list(copie[1:]):
            if x.get("data-mcdx-elenco") is not None:
                del x["data-mcdx-elenco"]
        voce = primo.get("data-mcdx-voce") or ""                 # data-mcdx-voce sulla prima voce: nome di una voce
        for x in [primo] + list(copie[1:]):
            if x.get("data-mcdx-voce") is not None:
                del x["data-mcdx-voce"]
        n = campi.aggiungi(nome_el, "elenco", et_el, voci, campi=sotto.lista, **({"voce": voce} if voce else {}))
        valori[n] = voci
        chiave = "\x00R%d\x00" % len(RISERVA)
        RISERVA[chiave] = "{{#%s}}%s{{/%s}}" % (n, str(primo), n)
        segnaposto = NavigableString(chiave)
        gruppo[0].replace_with(segnaposto)
        for g in gruppo[1:]:
            g.decompose()

    def ricava_radice(r, cc, vv):
        nonlocal campi, valori
        salva = (campi, valori)
        campi, valori = cc, vv
        try:
            if not foglia(r):
                visita(r)
            stile(r) if r.name != "img" else None
        finally:
            campi, valori = salva

    visita(sezione)
    stile(sezione)


def nome_mattone(s, n):
    if s.get("data-mcdx-mattone"):
        return s["data-mcdx-mattone"]
    chiave = " ".join(s.get("class", [])) + " " + (s.get("id") or "")
    for x in s.find_all(True, limit=3):
        chiave += " " + " ".join(x.get("class", []))
    for rx, nome in NOMI:
        if re.search(rx, chiave, re.I):
            return nome
    if s.find("h1") is not None:
        return "Testata"          # la sezione con il titolo della pagina
    h = s.find(["h2", "h3"])
    if h is not None and h.get_text(strip=True):
        t = h.get_text(" ", strip=True)
        if len(t) > 32:   # il titolo della sezione, accorciato a parola intera
            t = t[:32].rsplit(" ", 1)[0].rstrip(",.;:–-") + "…"
        return t
    if s.find("form") is not None:
        return "Modulo"
    if len(s.find_all("p")) >= 2:
        return "Testo"
    return "Sezione %d" % n


def sezioni(soup):
    """le sezioni della pagina tra menu e piè di pagina"""
    corpo = soup.body or soup
    figli = [c for c in corpo.children if isinstance(c, Tag) and c.name not in ("script", "style", "noscript", "link")]
    # contenitori con un solo figlio rilevante (wrapper, main): si scende
    while len(figli) and any(c.name == "main" for c in figli):
        nuovi = []
        for c in figli:
            nuovi.extend([x for x in c.children if isinstance(x, Tag)] if c.name == "main" else [c])
        figli = nuovi
    while len(figli) == 1 and figli[0].name in ("div", "main") and len([x for x in figli[0].children if isinstance(x, Tag)]) > 1:
        figli = [x for x in figli[0].children if isinstance(x, Tag)]
    out = []
    for i, c in enumerate(figli):
        cl = " ".join(c.get("class", []))
        if c.name == "nav" or (c.name == "header" and c.find("nav") and not any(x.name in ("section", "main") for x in figli[:i])) \
                or c.name == "footer" or (c.name == "a" and (c.get("href") or "").startswith("#")) \
                or re.search(r"\bmodal\b|offcanvas|cookie", cl) or c.name in ("script", "style"):
            continue
        if c.get("data-mcdx") == "testo" or c.find(attrs={"data-mcdx": "testo"}) is not None:
            continue   # il testo di un articolo: è contenuto, non un mattone
        if not c.get_text(strip=True) and not c.find("img"):
            continue
        out.append(c)
    return out


def mattone_dal_sito(sez):
    """sezione con un elenco di articoli marcato: la scheda modello ripetuta sugli articoli veri"""
    s = BeautifulSoup(str(sez), "html.parser").find(True)
    model = s.find(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")})
    if model is None:
        return None
    for x in s.find_all(attrs={"data-mcdx": "esempio"}):
        prev = x.find_previous_sibling()
        if prev is not None and prev.name == "hr":
            pass
        x.decompose()
    for x in s.find_all(attrs={"data-mcdx": "paginazione"}):
        x.decompose()
    for x in model.find_all(attrs={"data-mcdx": True}):
        m = x["data-mcdx"]
        if m == "link":
            x["href"] = "{{link}}"
        elif m == "immagine" and x.name == "img":
            x["src"] = "{{immagine}}"; x["alt"] = "{{titolo}}"
        elif m in CARD:
            x.clear(); x.append("{{%s}}" % CARD[m])
            if x.name == "a" and m == "autore":
                x["href"] = "#"
        del x["data-mcdx"]
    for a in model.find_all("a", href=re.compile(r"^(#!?|post\.html)$")):
        a["href"] = "{{link}}"
    del model["data-mcdx"]
    # immagini della scheda non collegate all'articolo: un campo del mattone, uguale per tutte le schede
    campi, valori = Campi(), {}
    for img in model.find_all("img"):
        if "{{" in img.get("src", ""):
            continue
        n = campi.aggiungi("immagine_scheda", "immagine", "Immagine delle schede", url_tema(img.get("src", "")))
        valori[n] = url_tema(img.get("src", ""))
        img["src"] = "{{%s}}" % n
    sep = model.find_next_sibling()
    giro = str(model) + (str(sep) if sep is not None and sep.name == "hr" else "")
    if sep is not None and sep.name == "hr":
        sep.decompose()
    chiave = "\x00R%d\x00" % len(RISERVA)
    RISERVA[chiave] = "{{#articoli}}" + giro + "{{/articoli}}"
    model.replace_with(NavigableString(chiave))
    for x in s.find_all(attrs={"data-mcdx": True}):
        del x["data-mcdx"]
    # titoli fuori dalla scheda restano modificabili (e gli elementi con data-mcdx-campo: etichetta, pulsante…)
    for h in s.find_all(lambda t: t.name in ("h1", "h2", "h3", "p") or t.get("data-mcdx-campo")):
        if "{{" in str(h) or not solo_inline(h) or not h.get_text(strip=True):
            continue
        if h.name == "a" and h.get("href") is not None:
            b, et = etichetta(h, "link", "Pulsante")
            nh = campi.aggiungi(b + "_link", "link", et + " – indirizzo", h["href"]); valori[nh] = h["href"]; h["href"] = "{{%s}}" % nh
        else:
            b, et = etichetta(h, "titolo" if h.name != "p" else "testo", ETICHETTE.get(h.name, "Testo"))
        n = campi.aggiungi(b, "testo", et, h.get_text(" ", strip=True))
        valori[n] = h.get_text(" ", strip=True)
        h.clear(); h.append("{{%s}}" % n)
    for x in s.find_all(attrs={"data-mcdx-campo": True}):
        del x["data-mcdx-campo"]
    nq = campi.aggiungi("quanti", "numero", "Quanti articoli", 3)
    campi.lista[-1].update(min=1, max=12)
    campi.aggiungi("categoria", "categoria", "Categoria", "")   # vuota: tutte
    return sciogli(str(s)), campi.lista, dict(valori, quanti=3, categoria="")


def pagine_di(cartella):
    pagine = {}
    for f in sorted(os.listdir(cartella)):
        if f == "404.html":
            continue          # la pagina d'errore non dà mattoni
        if f.endswith(".html") and not f.endswith((".anteprima.html", ".mattoni.html")):
            pagine[f[:-5]] = BeautifulSoup(open(os.path.join(cartella, f), encoding="utf-8", errors="replace").read(), "html.parser")
    return pagine


def candidati(soup):
    """le sezioni della pagina, più gli elementi interni segnati con data-mcdx-mattone (una scheda, un riquadro…)"""
    sez = sezioni(soup)
    interni = [e for e in soup.find_all(attrs={"data-mcdx-mattone": True}) if e not in sez]
    return [(x, False) for x in sez] + [(x, True) for x in interni]


NOMI_ELENCO = {"ultimi": "Ultimi articoli", "elenco": "Elenco degli articoli", "correlati": "Articoli correlati"}


def estrai(cartella, dettagli=None):
    """dettagli (facoltativo) riceve: fisse (sezioni senza campi), composizioni (pagina → mattoni in ordine),
    incomplete (pagine con sezioni che non sono diventate mattoni)"""
    pagine = pagine_di(cartella)
    ordine = sorted(pagine, key=lambda n: (n != "index", n))
    mattoni, visti, nomi = [], {}, set()
    comp = dettagli.setdefault("composizioni", {}) if dettagli is not None else {}
    incomplete = dettagli.setdefault("incomplete", set()) if dettagli is not None else set()
    vals = dettagli.setdefault("valori", {}) if dettagli is not None else {}   # pagina → i valori di ogni sua sezione, in ordine
    for p in ordine:
        comp[p] = []
        vals[p] = []
        for sez, interno in candidati(pagine[p]):
            pos = {"pagina": p + ".html", "riga": sez.sourceline or 1, "colonna": sez.sourcepos or 0, "tag": sez.name}
            if not interno and (sez.find(attrs={"data-mcdx": re.compile(r"^(elenco|ultimi|correlati)$")}) is not None or sez.get("data-mcdx") in ("elenco", "ultimi")):
                r = mattone_dal_sito(sez)
                if r is None:
                    incomplete.add(p)
                    continue
                html_m, campi, valori = r
                tipo = "dal-sito"
            else:
                s = BeautifulSoup(str(sez), "html.parser").find(True)
                for x in s.find_all(True):
                    for a in list(x.attrs):
                        if a.startswith("data-mcdx") and a not in ("data-mcdx-campo", "data-mcdx-voce", "data-mcdx-elenco"):
                            del x[a]
                for a in list(s.attrs):
                    if a.startswith("data-mcdx") and a != "data-mcdx-mattone":
                        del s[a]
                c, valori = Campi(), {}
                ricava(s, c, valori)
                if "data-mcdx-mattone" in s.attrs:
                    del s["data-mcdx-mattone"]
                html_m, campi, tipo = sciogli(str(s)), c.lista, "statico"
                if not campi and not sez.get("data-mcdx-mattone"):   # sezione tutta fissa: mattone solo se ha un nome
                    if dettagli is not None:
                        dettagli.setdefault("fisse", []).append(pos)
                    if not interno:
                        incomplete.add(p)
                    continue
            html_m, valori = link_pagine(html_m, valori)
            campi = link_pagine("", campi)[1]   # anche i valori iniziali dei campi nell'editor
            impronta = hashlib.sha1(re.sub(r"\s+", " ", html_m).encode()).hexdigest()[:12]
            if impronta in visti:
                visti[impronta]["pagine"].append(p)
                visti[impronta]["posizioni"].append(pos)
                if not interno:
                    comp[p].append(visti[impronta]["id"])
                    vals[p].append(valori)
                continue
            if tipo == "statico":
                nome = nome_mattone(sez, len(mattoni) + 1)
            else:   # dal nome della marcatura: ultimi (home), elenco (pagina del blog), correlati (articolo)
                el = sez if sez.get("data-mcdx") in NOMI_ELENCO else sez.find(attrs={"data-mcdx": re.compile(r"^(elenco|ultimi|correlati)$")})
                nome = NOMI_ELENCO.get(el.get("data-mcdx") if el is not None else "", "Ultimi articoli")
            base, k = nome, 2
            while nome in nomi:
                nome, k = "%s %d" % (base, k), k + 1
            nomi.add(nome)
            m = {"id": ph.slugify(nome).replace("-", "_") or "mattone", "nome": nome, "tipo": tipo,
                 "categoria": "Dal sito" if tipo == "dal-sito" else ("Elementi" if interno else ("Testate" if nome.startswith("Testata") else "Sezioni")),
                 "html": html_m, "campi": campi, "predefiniti": valori, "pagine": [p], "posizioni": [pos]}
            visti[impronta] = m
            mattoni.append(m)
            if not interno:
                comp[p].append(m["id"])
                vals[p].append(valori)
    for m in mattoni:   # dato solo per gli strumenti: non serve a MCDX Pages
        m.setdefault("posizioni", [])
    return mattoni


# ---------------------------------------------------------------- controlli per l'editor (estensione di VS Code)
BLOCCHI = {"div", "p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "section", "article", "header", "footer", "figure", "blockquote", "table", "form", "nav"}


def sfondi_css(cartella, soup):
    """classi che hanno uno sfondo con immagine nei fogli di stile locali della pagina"""
    classi = set()
    for l in soup.find_all("link", rel=lambda r: r and "stylesheet" in r):
        h = l.get("href") or ""
        if re.match(r"^([a-z]+:|//)", h):
            continue
        f = os.path.join(cartella, h.split("?")[0])
        if not os.path.isfile(f):
            continue
        t = open(f, encoding="utf-8", errors="replace").read()
        for sel, corpo in re.findall(r"([^{}]+)\{([^{}]*)\}", t):
            if re.search(r"background(-image)?\s*:[^;}]*url\(", corpo):
                for c in re.findall(r"\.([\w-]+)\s*(?:,|$|:)", sel.strip()):
                    classi.add(c)
    return classi


def avvisi(cartella, file):
    """sezioni della pagina: cosa non diventerà modificabile e perché (gli errori frequenti della guida)"""
    soup = BeautifulSoup(open(os.path.join(cartella, file), encoding="utf-8", errors="replace").read(), "html.parser")
    out = []
    pos = lambda e, msg, livello="warning": out.append({"riga": e.sourceline or 1, "colonna": e.sourcepos or 0, "msg": msg, "livello": livello})
    bg = sfondi_css(cartella, soup)
    for sez, _interno in candidati(soup):
        dentro_form = lambda e: e.name == "form" or e.find_parent("form") is not None
        for e in [sez] + [x for x in sez.find_all(True) if not dentro_form(x)]:
            cl = set(e.get("class", []))
            if cl & bg and "url(" not in (e.get("style") or ""):
                pos(e, "L'immagine di sfondo di .%s è nel CSS: nel mattone non sarà modificabile. Mettila nell'elemento (style=\"background-image: url(…)\") o usa un <img>." % sorted(cl & bg)[0])
                break
        for e in [sez] + [x for x in sez.find_all(True) if not dentro_form(x)]:
            if e.name in FISSI or not isinstance(e, Tag):
                continue
            sparso = [t for t in e.children if isinstance(t, NavigableString) and not isinstance(t, Comment) and t.strip()]
            if sparso and any(isinstance(c, Tag) and c.name in BLOCCHI for c in e.children):
                pos(e, "Testo sparso tra i tag («%s»): resta fisso. Mettilo in un tag suo (<p>, <span>) per renderlo modificabile." % sparso[0].strip()[:40])
            figli = [c for c in e.children if isinstance(c, Tag)]
            gruppi = {}
            for c in figli:
                gruppi.setdefault((c.name, " ".join(c.get("class", []))), []).append(c)
            for (tag, cl), g in gruppi.items():
                impaginazione = re.match(r"^(row|col|container|g[xy]?-|d-|flex|grid|w-|mb?-|mt-|py?-|px-)", cl)
                if any(x.get("data-mcdx") for x in g):   # schede di un elenco marcato: le gestisce la marcatura
                    continue
                if len(g) >= 3 and len({forma(x) for x in g}) > 1 and tag not in ("br", "hr", "p", "span", "a", "li") and cl and not impaginazione:
                    pos(g[0], "%d elementi <%s class=\"%s\"> hanno strutture diverse: non diventano un elenco da allungare. Dai loro gli stessi tag." % (len(g), tag, cl))
        for b in sez.find_all("button"):
            if b.get_text(strip=True) and not b.find_parent("form"):
                pos(b, "Il testo di un <button> resta fisso: per un pulsante modificabile usa <a class=\"…\" href=\"…\">.", "info")
    det = {}
    estrai(cartella, det)
    for f in det.get("fisse", []):
        if f["pagina"] == file:
            out.append({"riga": f["riga"], "colonna": f["colonna"], "livello": "info",
                        "msg": "Questa sezione ha solo elementi fissi: non diventa un mattone. Dalle un nome con data-mcdx-mattone per usarla comunque come sezione."})
    return out


def riassunto(m):
    el = [c for c in m["campi"] if c["tipo"] == "elenco"]
    return {"nome": m["nome"], "id": m["id"], "tipo": m["tipo"], "categoria": m["categoria"], "posizioni": m.get("posizioni", []),
            "campi": [{"nome": c["nome"], "tipo": c["tipo"], "etichetta": c["etichetta"],
                       "voci": len(c["predefinito"]) if c["tipo"] == "elenco" else None,
                       "campi": [{"nome": x["nome"], "tipo": x["tipo"], "etichetta": x["etichetta"]} for x in c.get("campi", [])]} for c in m["campi"]],
            "descrizione": "%d %s%s" % (len(m["campi"]), "campo" if len(m["campi"]) == 1 else "campi", "".join(", elenco di %d" % len(c["predefinito"]) for c in el))}


def json_editor(percorso):
    """--json: per l'estensione di VS Code. Su un file: i mattoni di quella pagina e gli avvisi; su una cartella: tutti i mattoni"""
    if os.path.isdir(percorso):
        return {"cartella": percorso, "mattoni": [riassunto(m) for m in estrai(percorso)]}
    cartella, file = os.path.dirname(os.path.abspath(percorso)), os.path.basename(percorso)
    tutti = estrai(cartella)
    qui = [dict(riassunto(m), posizioni=[x for x in m["posizioni"] if x["pagina"] == file],
                altrove=[x["pagina"] for x in m["posizioni"] if x["pagina"] != file]) for m in tutti if any(x["pagina"] == file for x in m["posizioni"])]
    return {"file": file, "mattoni": qui, "avvisi": avvisi(cartella, file)}


MATTONE_HTML = {"id": "html", "nome": "Codice HTML", "tipo": "html", "categoria": "Avanzati", "html": "{{{codice}}}",
                "campi": [{"nome": "codice", "tipo": "codice", "etichetta": "Codice HTML", "predefinito": ""},
                          {"nome": "larghezza", "tipo": "scelta", "etichetta": "Larghezza", "predefinito": "colonna",
                           "opzioni": [["Nella colonna del testo", "colonna"], ["A tutta larghezza", "piena"]]}],
                "predefiniti": {"codice": "<p>Il tuo codice qui.</p>", "larghezza": "colonna"}}


ELEMENTI = [   # mattoni di base, uguali per tutti i siti: colonne (con altri mattoni dentro), testo, immagine, spazio
    {"id": "colonne", "nome": "Colonne", "tipo": "colonne", "categoria": "Impaginazione", "html": "",
     "campi": [{"nome": "colonne", "tipo": "scelta", "etichetta": "Colonne", "predefinito": "2", "opzioni": [["2", "2"], ["3", "3"], ["4", "4"]]},
               {"nome": "proporzioni", "tipo": "scelta", "etichetta": "Larghezza delle colonne", "predefinito": "uguali",
                "opzioni": [["Uguali", "uguali"], ["2 colonne: stretta e larga (1/3 · 2/3)", "1-2"], ["2 colonne: larga e stretta (2/3 · 1/3)", "2-1"],
                            ["2 colonne: 1/4 · 3/4", "1-3"], ["2 colonne: 3/4 · 1/4", "3-1"], ["3 colonne: larga al centro", "1-2-1"],
                            ["3 colonne: larga a sinistra", "2-1-1"], ["3 colonne: larga a destra", "1-1-2"]]},
               {"nome": "spazio", "tipo": "scelta", "etichetta": "Spazio tra le colonne", "predefinito": "normale",
                "opzioni": [["Normale", "normale"], ["Piccolo", "piccolo"], ["Grande", "grande"]]},
               {"nome": "allinea", "tipo": "scelta", "etichetta": "Allineamento verticale", "predefinito": "alto",
                "opzioni": [["In alto", "alto"], ["Al centro", "centro"], ["In basso", "basso"]]},
               {"nome": "larghezza", "tipo": "scelta", "etichetta": "Larghezza", "predefinito": "contenuta",
                "opzioni": [["Contenuta", "contenuta"], ["A tutta larghezza", "piena"]]},
               {"nome": "col_1", "tipo": "slot", "etichetta": "Colonna 1"}, {"nome": "col_2", "tipo": "slot", "etichetta": "Colonna 2"},
               {"nome": "col_3", "tipo": "slot", "etichetta": "Colonna 3"}, {"nome": "col_4", "tipo": "slot", "etichetta": "Colonna 4"}],
     "predefiniti": {"colonne": "2", "proporzioni": "uguali", "spazio": "normale", "allinea": "alto", "larghezza": "contenuta", "col_1": [], "col_2": [], "col_3": [], "col_4": []}},
    {"id": "testo", "nome": "Testo", "tipo": "statico", "categoria": "Impaginazione", "html": '<div class="mcdx-testo-semplice">{{{testo}}}</div>',
     "campi": [{"nome": "testo", "tipo": "ricco", "etichetta": "Testo", "predefinito": "<p>Scrivi qui il testo.</p>"}],
     "predefiniti": {"testo": "<p>Scrivi qui il testo.</p>"}},
    {"id": "immagine", "nome": "Immagine", "tipo": "statico", "categoria": "Impaginazione",
     "html": '<figure class="mcdx-immagine-semplice mcdx-img-{{dimensione}} mcdx-img-{{posizione}} mcdx-img-{{angoli}}"><img src="{{immagine}}" alt="{{alt}}" loading="lazy">{{#didascalia}}<figcaption>{{didascalia}}</figcaption>{{/didascalia}}</figure>',
     "campi": [{"nome": "immagine", "tipo": "immagine", "etichetta": "Immagine", "predefinito": ""},
               {"nome": "alt", "tipo": "testo", "etichetta": "Testo alternativo", "predefinito": ""},
               {"nome": "didascalia", "tipo": "testo", "etichetta": "Didascalia", "predefinito": ""},
               {"nome": "dimensione", "tipo": "scelta", "etichetta": "Dimensione", "predefinito": "piena",
                "opzioni": [["Riempie lo spazio (colonna o pagina)", "piena"], ["Dimensione originale", "originale"], ["Metà", "meta"]]},
               {"nome": "posizione", "tipo": "scelta", "etichetta": "Allineamento", "predefinito": "centro",
                "opzioni": [["A sinistra", "sinistra"], ["Al centro", "centro"], ["A destra", "destra"]]},
               {"nome": "angoli", "tipo": "scelta", "etichetta": "Angoli", "predefinito": "squadrati",
                "opzioni": [["Squadrati", "squadrati"], ["Arrotondati", "arrotondati"], ["Tonda (ritaglio quadrato)", "tonda"]]}],
     "predefiniti": {"immagine": "", "alt": "", "didascalia": "", "dimensione": "piena", "posizione": "centro", "angoli": "squadrati"}},
    {"id": "spazio", "nome": "Spazio", "tipo": "statico", "categoria": "Impaginazione", "html": '<div class="mcdx-spazio" style="height: {{altezza}}px"></div>',
     "campi": [{"nome": "altezza", "tipo": "numero", "etichetta": "Altezza (pixel)", "predefinito": 48, "min": 8, "max": 400}],
     "predefiniti": {"altezza": 48}},
]
MATTONE_VIDEO = {
    "id": "video", "nome": "Video", "tipo": "video", "categoria": "Media", "html": "",
    "campi": [{"nome": "video", "tipo": "video", "etichetta": "Video (file del sito, YouTube o Vimeo)", "predefinito": ""},
              {"nome": "copertina", "tipo": "immagine", "etichetta": "Copertina", "predefinito": ""},
              {"nome": "titolo", "tipo": "testo", "etichetta": "Titolo del video", "predefinito": ""},
              {"nome": "didascalia", "tipo": "testo", "etichetta": "Didascalia", "predefinito": ""},
              {"nome": "formato", "tipo": "scelta", "etichetta": "Formato", "predefinito": "16:9",
               "opzioni": [["16:9 (orizzontale)", "16:9"], ["4:3", "4:3"], ["1:1 (quadrato)", "1:1"], ["9:16 (verticale)", "9:16"]]},
              {"nome": "larghezza", "tipo": "scelta", "etichetta": "Larghezza", "predefinito": "colonna",
               "opzioni": [["Nella colonna del testo", "colonna"], ["A tutta larghezza", "piena"]]}],
    "predefiniti": {"video": "", "copertina": "", "titolo": "", "didascalia": "", "formato": "16:9", "larghezza": "colonna"}}
MATTONE_EVIDENZA = {   # un articolo scelto, messo in rilievo: immagine grande, titolo, riassunto, pulsante
    "id": "evidenza", "nome": "Articolo in evidenza", "tipo": "evidenza", "categoria": "Dal sito",
    "html": '<article class="mcdx-evidenza mcdx-evidenza-{{posizione}}">'
            '{{#immagine}}<a class="mcdx-evidenza-img" href="{{link}}" tabindex="-1" aria-hidden="true"><img src="{{immagine}}" alt="" loading="lazy"></a>{{/immagine}}'
            '<div class="mcdx-evidenza-testo">{{#etichetta}}<p class="mcdx-evidenza-etichetta">{{etichetta}}</p>{{/etichetta}}'
            '<p class="mcdx-evidenza-meta">{{#categoria}}<span>{{categoria}}</span>{{/categoria}}<time>{{data}}</time></p>'
            '<h2 class="mcdx-evidenza-titolo"><a href="{{link}}">{{titolo}}</a></h2>{{#riassunto}}<p class="mcdx-evidenza-riassunto">{{riassunto}}</p>{{/riassunto}}'
            '{{#pulsante}}<a class="mcdx-evidenza-pulsante" href="{{link}}">{{pulsante}}</a>{{/pulsante}}</div></article>',
    "campi": [{"nome": "articolo", "tipo": "articolo", "etichetta": "Articolo", "predefinito": ""},
              {"nome": "etichetta", "tipo": "testo", "etichetta": "Etichetta", "predefinito": "In evidenza"},
              {"nome": "pulsante", "tipo": "testo", "etichetta": "Pulsante", "predefinito": "Leggi l'articolo"},
              {"nome": "posizione", "tipo": "scelta", "etichetta": "Immagine", "predefinito": "sinistra",
               "opzioni": [["A sinistra", "sinistra"], ["A destra", "destra"], ["Sopra", "sopra"]]}],
    "predefiniti": {"articolo": "", "etichetta": "In evidenza", "pulsante": "Leggi l'articolo", "posizione": "sinistra"}}
MATTONI_BASE = ELEMENTI + [MATTONE_EVIDENZA, MATTONE_VIDEO, MATTONE_HTML]

CSS_SITO = """/* Articolo in evidenza: colori e font del template (eredita), proporzioni sue */
.mcdx-evidenza { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: clamp(1.5rem, 4vw, 3.5rem); align-items: center;
  max-width: var(--mcdx-evidenza-larghezza, 1140px); margin-inline: auto; padding: 2.5rem 1.25rem; box-sizing: border-box; }
.mcdx-evidenza-dentro { padding-inline: 0; max-width: none; }
.mcdx-evidenza-destra .mcdx-evidenza-img { order: 2; }
.mcdx-evidenza.mcdx-evidenza-sopra { grid-template-columns: minmax(0, 1fr); max-width: 860px; }
.mcdx-evidenza:not(:has(.mcdx-evidenza-img)) { grid-template-columns: minmax(0, 1fr); max-width: 860px; }
.mcdx-evidenza-img { display: block; overflow: hidden; border-radius: var(--mcdx-raggio, 6px); aspect-ratio: 4 / 3; background: rgba(127,127,127,.12); }
.mcdx-evidenza-sopra .mcdx-evidenza-img { aspect-ratio: 16 / 9; }
.mcdx-evidenza-img img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform .4s ease; }
.mcdx-evidenza-img:hover img { transform: scale(1.03); }
@media (prefers-reduced-motion: reduce) { .mcdx-evidenza-img img { transition: none; } .mcdx-evidenza-img:hover img { transform: none; } }
.mcdx-evidenza-testo { display: flex; flex-direction: column; gap: .8rem; align-items: flex-start; }
.mcdx-evidenza-etichetta { margin: 0; font-size: .8rem; letter-spacing: .14em; text-transform: uppercase; }
.mcdx-evidenza-meta { margin: 0; display: flex; flex-wrap: wrap; gap: .4rem 1rem; font-size: .9rem; opacity: .75; }
.mcdx-evidenza-titolo { margin: 0; font-size: clamp(1.7rem, 3.2vw, 2.6rem); line-height: 1.12; }
.mcdx-evidenza-titolo a { color: inherit; text-decoration: none; }
.mcdx-evidenza-titolo a:hover { text-decoration: underline; text-underline-offset: .15em; }
.mcdx-evidenza-riassunto { margin: 0; font-size: 1.05rem; line-height: 1.6; opacity: .85; }
.mcdx-evidenza-pulsante { display: inline-block; margin-top: .4rem; padding: .75em 1.4em; border: 1px solid currentColor; border-radius: var(--mcdx-raggio, 4px);
  color: inherit; text-decoration: none; }
.mcdx-evidenza-pulsante:hover { opacity: .75; }
@media (max-width: 760px) { .mcdx-evidenza { grid-template-columns: minmax(0, 1fr); } .mcdx-evidenza-destra .mcdx-evidenza-img { order: 0; } }
.mcdx-colonne { display: grid; gap: var(--mcdx-colonne-spazio, 2rem); grid-template-columns: var(--mcdx-cols, repeat(var(--mcdx-n, 2), minmax(0, 1fr))); max-width: var(--mcdx-colonne-larghezza, 1140px); margin-inline: auto; padding: 2rem 1rem; }
.mcdx-colonne-piene { max-width: none; padding-inline: 0; }
.mcdx-colonne-cella { min-width: 0; }
@media (max-width: 760px) { .mcdx-colonne { grid-template-columns: minmax(0, 1fr); } }
.mcdx-sfondo { background-size: cover; background-position: center; background-repeat: no-repeat; }
.mcdx-sfondo-pieno > :is(section, div, article, header, aside) { background: transparent !important; }   /* lo sfondo scelto non resta sotto quello del template */
/* spazio scelto: sostituisce quello del template, dentro la sezione (così il suo sfondo resta attorno al contenuto) */
.mcdx-sp-piccolo { --mcdx-sp: 1.5rem; } .mcdx-sp-medio { --mcdx-sp: 3rem; } .mcdx-sp-grande { --mcdx-sp: 6rem; }
.mcdx-sfondo:is(.mcdx-sp-piccolo, .mcdx-sp-medio, .mcdx-sp-grande) > :is(section, div, article, header, aside) { padding-block: var(--mcdx-sp) !important; }
.mcdx-sfondo:is(.mcdx-sp-piccolo, .mcdx-sp-medio, .mcdx-sp-grande) > :not(section, div, article, header, aside) { margin-block: var(--mcdx-sp); }
.mcdx-chiaro { color: #fff; } .mcdx-chiaro :is(div, section, article, h1, h2, h3, h4, h5, h6, p, li, a:not(.btn), span, blockquote, figcaption, strong, em, time) { color: inherit !important; }
.mcdx-testo-semplice { max-width: 760px; margin-inline: auto; padding-inline: 1rem; }
.mcdx-colonne .mcdx-testo-semplice { max-width: none; padding-inline: 0; }
.mcdx-testo-contenitore > .mcdx-testo-semplice { margin-inline: 0; padding-inline: 0; }
.mcdx-colonne .mcdx-testo-contenitore { padding-inline: 0; max-width: none; }
.mcdx-immagine-semplice { margin: 0; } .mcdx-immagine-semplice img { max-width: 100%; height: auto; display: block; }
.mcdx-img-piena img { width: 100%; } .mcdx-img-meta img { width: 50%; }
.mcdx-img-centro img { margin-inline: auto; } .mcdx-img-destra img { margin-left: auto; }
.mcdx-img-centro figcaption { text-align: center; } .mcdx-img-destra figcaption { text-align: right; }
.mcdx-img-arrotondati img { border-radius: 1rem; } .mcdx-img-tonda img { border-radius: 50%; aspect-ratio: 1; object-fit: cover; }
@media (max-width: 760px) { .mcdx-img-meta img { width: 100%; } }
.mcdx-immagine-semplice figcaption { font-size: .9em; opacity: .75; margin-top: .5em; }
.mcdx-video { margin-block: 1.5rem; }
.mcdx-video video, .mcdx-video-cornice, .mcdx-video-vuoto { display: block; width: 100%; aspect-ratio: var(--mcdx-formato, 16 / 9); background: #111; border-radius: 6px; }
.mcdx-video-cornice { position: relative; overflow: hidden; color: #fff; }
.mcdx-video-cornice img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .85; }
.mcdx-video-cornice iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }
.mcdx-video-avvia { position: absolute; inset: 0; margin: auto; width: 76px; height: 76px; border-radius: 50%; border: 0; background: rgba(0,0,0,.72); cursor: pointer; transition: transform .15s, background .15s; }
.mcdx-video-avvia:hover, .mcdx-video-avvia:focus-visible { transform: scale(1.06); background: rgba(0,0,0,.88); }
.mcdx-video-avvia span { display: block; margin-left: 30px; width: 0; height: 0; border-style: solid; border-width: 13px 0 13px 22px; border-color: transparent transparent transparent #fff; }
.mcdx-video-avviso { position: absolute; left: 0; right: 0; bottom: 0; margin: 0; padding: .6rem .9rem; font: 12px/1.4 system-ui, sans-serif; background: linear-gradient(transparent, rgba(0,0,0,.75)); color: #fff; }
.mcdx-video-vuoto { display: grid; place-items: center; color: #aaa; font: 14px system-ui, sans-serif; }
.mcdx-video figcaption { font-size: .9em; opacity: .75; margin-top: .5em; }
"""


def main(cartella, uscita=None, anteprima=None):
    if not any(f.endswith(".html") for f in os.listdir(cartella)):
        for d, _dirs, fs in os.walk(cartella):
            if "index.html" in fs:
                cartella = d
                break
    mattoni = estrai(cartella)
    dati = {"versione": 1, "mattoni": mattoni + MATTONI_BASE}
    if uscita:
        json.dump(dati, open(uscita, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open(uscita, "a").write("\n")
    for m in mattoni:
        el = [c for c in m["campi"] if c["tipo"] == "elenco"]
        print("  %-22s %-9s %2d campi%s  (%s)" % (m["nome"][:22], m["tipo"], len(m["campi"]),
              "".join(", elenco di %d" % len(c["predefinito"]) for c in el), ", ".join(m["pagine"])))
    print("  %-22s %-9s" % ("Codice HTML", "html"))
    if anteprima:   # le sezioni ricomposte dai mattoni con i valori d'esempio: devono essere uguali all'originale
        idx = BeautifulSoup(open(os.path.join(cartella, "index.html"), encoding="utf-8").read(), "html.parser")
        sez = sezioni(idx)
        nuove = [m for m in mattoni if "index" in m["pagine"]]
        corpo = "\n".join(componi(m["html"], m["predefiniti"], lambda v: v[5:] if v.startswith("tema:") else v) if m["tipo"] == "statico"
                          else "" for m in nuove)
        if sez:
            primo = sez[0]
            for s in sez[1:]:
                s.decompose()
            primo.replace_with(BeautifulSoup(corpo, "html.parser"))
        open(anteprima, "w", encoding="utf-8").write(str(idx))
    return dati


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--json":   # per l'estensione di VS Code
        json.dump(json_editor(a[1]), sys.stdout, ensure_ascii=False)
        sys.exit(0)
    prev = None
    if "--anteprima" in a:
        i = a.index("--anteprima"); prev = a[i + 1]; del a[i:i + 2]
    if not a:
        sys.exit(__doc__)
    main(a[0], a[1] if len(a) > 1 else None, prev)
