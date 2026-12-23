#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites template --wordpress — da un template HTML marcato a un tema WordPress a blocchi (con ACF per i campi).

Uso:  mcdx_wptema.py <cartella-template> <cartella-uscita> [--name "Nome del tema"]

Esce: il tema (cartella e .zip da installare), contenuti-wp.json con articoli, pagine e menu d'esempio, e
installa-wp.php da lanciare con wp-cli (wp eval-file) per installare tutto in un WordPress (lo fa mcdx).

- La struttura delle pagine diventa blocchi (gruppi, titoli, paragrafi, elenchi, immagini) con le classi del template;
  ciò che non è un blocco (moduli, pulsanti del menu, svg) resta HTML.
- Schede degli elenchi, testata dell'articolo e meta (autore, data) sono blocchi dinamici del tema: l'HTML del
  template con i dati di WordPress, così la grafica resta identica.
- Menu: Aspetto → Menu, con le classi del template. Campi fuori dal testo (sottotitolo…): ACF.
- Tipo di contenuto: data-mcdx-tipo="Recensione" (e data-mcdx-tipo-plurale="Recensioni") sul <body> della scheda →
  le voci sono un post type proprio (menu «Recensioni», indirizzi /recensione/…), con campi, tassonomie, categorie e
  «In evidenza»; gli articoli che c'erano vengono spostati lì la prima volta. Senza: le voci sono gli articoli.
"""
import hashlib, html as H, json, os, re, shutil, sys, zipfile
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph
import mcdx_ruoli
import mcdx_aspetto
import mcdx_anteprima

GRUPPI = {"div", "section", "header", "footer", "main", "article", "aside"}
GREZZI = {"script", "style", "noscript", "form", "svg", "iframe", "button", "input", "select", "textarea", "canvas", "video",
          "audio", "picture", "table", "hr", "br", "nav", "label", "dl", "blockquote", "figure"}
INLINE = {"a", "span", "strong", "b", "em", "i", "small", "code", "sup", "sub", "mark", "abbr", "time", "br", "img", "u", "s"}
SINGOLA_DATI = re.compile(r"^(titolo|sottotitolo|data|autore|immagine-sfondo|immagine|categoria|campo:.+|tassonomia:.+)$")
CAMPI_SCHEDA = {"titolo": "{{titolo}}", "sottotitolo": "{{campo:sottotitolo}}", "data": "{{data}}", "autore": "{{autore}}",
                "riassunto": "{{riassunto}}", "categoria": "{{categoria}}", "lettura": "{{lettura}}"}


def esc_attr(s):
    return json.dumps(s, ensure_ascii=False)[1:-1].replace("--", "\\u002d\\u002d").replace("<", "\\u003c").replace(">", "\\u003e")


def blocco(nome, attrs=None, interno=None):
    a = (" " + json.dumps(attrs, ensure_ascii=False).replace("--", "\\u002d\\u002d")) if attrs else ""
    if interno is None:
        return "<!-- wp:%s%s /-->" % (nome, a)
    return "<!-- wp:%s%s -->\n%s\n<!-- /wp:%s -->" % (nome, a, interno, nome)


def grezzo(s):
    s = s.strip()
    return blocco("html", None, s) if s else ""


def cls(e):
    return " ".join(e.get("class", [])) if isinstance(e, Tag) else ""


def solo_inline(e):
    return all(isinstance(c, NavigableString) or (isinstance(c, Tag) and c.name in INLINE and solo_inline(c)) for c in e.children)


def apri(e):
    a = "".join(' %s="%s"' % (k, H.escape(" ".join(v) if isinstance(v, list) else str(v), quote=True)) for k, v in e.attrs.items())
    return "<%s%s>" % (e.name, a)


class Tema:
    def contenitore(self):
        """la classe del contenitore delle sezioni (es. "wrap", "container"): il primo figlio con classe delle <section>,
        il più frequente. Serve ad allineare ai margini delle sezioni i blocchi di WordPress messi tra una sezione e l'altra."""
        conta = {}
        for soup in self.pagine.values():
            for sez in soup.find_all("section"):
                f = sez.find(True, recursive=False)
                if f is not None and f.name in ("div", "article") and f.get("class"):
                    c = f["class"][0]
                    if re.fullmatch(r"[A-Za-z_][\w-]*", c): conta[c] = conta.get(c, 0) + 1
        return max(conta, key=conta.get) if conta and max(conta.values()) >= 2 else ""

    def __init__(self, src, out, nome):
        self.src, self.out, self.nome = src, out, nome
        self.slug = ph.slugify(nome) or "tema-mcdx"
        self.pagine = {}
        for f in sorted(os.listdir(src)):
            if f.endswith(".html") and not f.endswith(".anteprima.html"):
                self.pagine[f[:-5]] = BeautifulSoup(open(os.path.join(src, f), encoding="utf-8", errors="replace").read(), "html.parser")
        import mcdx_ruoli
        self.pagine.update(mcdx_ruoli.sottocartelle(src, self.pagine))   # articles/titolo.html: modello dell'articolo
        self.stili, self.script, self.css_extra = [], [], []
        self.acf = {}          # gruppo → campi (nome → etichetta, oppure (etichetta, tipo, extra))
        self.tassonomie = {}   # slug → (nome, singolare, slug negli indirizzi)
        self.evidenza = False
        self.contenuti = {"articoli": [], "pagine": [], "menu": {}, "categorie": []}
        self.menu_classi = None
        self.n_query = 0
        self.per_pagina = 0
        # tipo di contenuto delle voci (data-mcdx-tipo="Recensione" su <body> o <html> della scheda): un post type proprio,
        # con i suoi campi, tassonomie e categorie; senza, le voci sono gli articoli di WordPress
        self.tipo = None
        for n in sorted(self.pagine, key=lambda n: n != "index"):
            for x in self.pagine[n].find_all(attrs={"data-mcdx-tipo": True}):
                if self.tipo is None and x["data-mcdx-tipo"].strip():
                    sing = x["data-mcdx-tipo"].strip()
                    plur = (x.get("data-mcdx-tipo-plurale") or "").strip() or (
                        sing[:-1] + "i" if sing[-1:] in "oe" else sing[:-1] + "e" if sing[-1:] == "a" else sing)
                    slug = ph.slugify(sing).replace("-", "_")[:20].strip("_") or "voce"
                    if slug in ("post", "page", "attachment", "revision", "nav_menu_item", "action", "author", "order", "theme"):
                        slug = "mcdx_" + slug
                    self.tipo = {"singolare": sing, "plurale": plur, "slug": slug, "indirizzo": ph.slugify(sing)}
                for a in ("data-mcdx-tipo", "data-mcdx-tipo-plurale"):
                    if x.has_attr(a):
                        del x[a]

    @property
    def pt(self):
        """post type delle voci"""
        return self.tipo["slug"] if self.tipo else "post"

    # ------------------------------------------------------------ percorsi e risorse
    def url_asset(self, v):
        if not v or re.match(r"^([a-z]+:|//|#|data:|mailto:|tel:)", v, re.I):
            return v
        v = re.sub(r"^(\./)+", "", v).lstrip("/")
        return "{{tema}}/" + v

    def link_pagina(self, v):
        """index.html → /, about.html → /about/, post.html → link dell'articolo nelle schede"""
        if not v or re.match(r"^([a-z]+:|//|#|mailto:|tel:)", v, re.I):
            return v
        base, _, frag = v.partition("#")
        nome = os.path.basename(base)
        if nome.endswith(".html"):
            n = nome[:-5]
            return ("/" if n == "index" else "/%s/" % ph.slugify(n)) + ("#" + frag if frag else "")
        if not re.search(r"\.[a-z0-9]{2,5}$", base, re.I):   # cartelle e indirizzi del sito: «/», «./», «blog/»
            return "/" + re.sub(r"^(\./|/)+", "", base) + ("#" + frag if frag else "")
        return self.url_asset(v)

    def fissa_url(self, root):
        for e in root.find_all(True):
            for a in ("src", "data-src", "poster"):
                if e.get(a):
                    e[a] = self.url_asset(e[a])
            if e.get("href") and e.name != "a":
                e["href"] = self.url_asset(e["href"])
            if e.name == "a" and e.get("href"):
                e["href"] = self.link_pagina(e["href"])
            st = e.get("style")
            if isinstance(st, str) and "url(" in st:
                e["style"] = re.sub(r"url\((['\"]?)([^)'\"]+)\1\)", lambda m: "url(%s%s%s)" % (m.group(1), self.url_asset(m.group(2)), m.group(1)), st)

    # ------------------------------------------------------------ blocchi
    def converti(self, e, ctx):
        """un elemento → blocchi (testo)"""
        if isinstance(e, Comment):
            return ""
        if isinstance(e, NavigableString):
            return grezzo(H.escape(str(e))) if str(e).strip() else ""
        if e.get("data-mcdx-sidebar"):
            return '<!-- wp:template-part {"slug":"sidebar","tagName":"div"} /-->'
        if e.get("data-mcdx-parte"):   # parte segnata prima (archivio, social…): un solo blocco con i dati
            nome = e["data-mcdx-parte"]
            c = BeautifulSoup(str(e), "html.parser")
            del c.find(True)["data-mcdx-parte"]
            return blocco("mcdx/parte", {"html": str(c).strip(), "nome": nome})
        m = e.get("data-mcdx")
        if m == "ricerca":
            return self.widget_ricerca(e)
        if m == "categorie":
            return self.widget_categorie(e)
        if m in ("esempio", "paginazione"):
            return self.paginazione(e) if m == "paginazione" else ""
        if m in ("elenco", "ultimi", "correlati"):
            return self.elenco(e, m, ctx)
        if m and m.startswith("elenco:"):   # elenco:evidenza → gli articoli fissati in alto
            return self.elenco(e, m.split(":", 1)[1], ctx)
        if m == "condividi":
            return self.condividi(e)
        if any(isinstance(c, Tag) and re.match(r"^(articolo|modello)", c.get("data-mcdx") or "") for c in e.children):
            return self.elenco(e, ctx.get("tipo_elenco", "elenco"), ctx)
        if ctx.get("stato") and any(isinstance(c, Tag) and c.get("data-mcdx") == "esempio" for c in e.children):
            # colonna con sole schede d'esempio: stesso modello della colonna precedente
            c = BeautifulSoup(str(e), "html.parser").find(True)
            primo = c.find(attrs={"data-mcdx": "esempio"}, recursive=False)
            primo.replace_with(BeautifulSoup(ctx["stato"]["modello"], "html.parser").find(True))
            return self.elenco(c, ctx.get("tipo_elenco", "elenco"), ctx)   # altre schede dello stesso elenco (es. griglia dopo la scheda in evidenza)
        if m == "testo":
            return self.contenuto(e)
        if m in ("modulo:contatti", "newsletter", "commenti"):
            return grezzo(self.html(e))
        if ctx.get("singola") and (e.find(attrs={"data-mcdx": SINGOLA_DATI}) or SINGOLA_DATI.match(m or "")) \
                and not e.find(attrs={"data-mcdx": "testo"}) and e.get("data-mcdx") != "testo" \
                and not e.find(attrs={"data-mcdx": re.compile(r"^(ultimi|correlati|elenco)")}):   # una colonna di altri articoli non è la testata
            return self.dinamico(e, ctx)   # testata dell'articolo: titolo, sottotitolo, meta, immagine
        if ctx.get("pagina") and (e.find("h1") is not None or e.name == "h1") and not e.find(attrs={"data-mcdx": "testo"}) \
                and e.get("data-mcdx") != "testo" and not e.find("nav"):
            return self.testata_pagina(e, ctx)
        n = e.name
        if n == "nav" and self.ha_menu(e) and not e.find(attrs={"data-mcdx": "paginazione"}):
            return self.navigazione(e)
        if n in GREZZI or e.find(["form", "svg", "iframe", "button", "input", "select", "textarea"]) and n not in GRUPPI:
            return grezzo(self.html(e))
        if re.match(r"h[1-6]$", n) and solo_inline(e):
            a = {"level": int(n[1])}
            if cls(e):
                a["className"] = cls(e)
            c = ("wp-block-heading " + cls(e)).strip()
            return blocco("heading", a, '<%s class="%s">%s</%s>' % (n, c, self.interno(e), n))
        if n == "p" and solo_inline(e):
            a = {"className": cls(e)} if cls(e) else None
            return blocco("paragraph", a, "<p%s>%s</p>" % (' class="%s"' % cls(e) if cls(e) else "", self.interno(e)))
        if n in ("ul", "ol") and all(isinstance(li, NavigableString) and not str(li).strip() or (isinstance(li, Tag) and li.name == "li" and not li.attrs and solo_inline(li)) for li in e.children):
            voci = "\n".join(blocco("list-item", None, "<li>%s</li>" % self.interno(li)) for li in e.find_all("li", recursive=False))
            a = {"ordered": True} if n == "ol" else {}
            if cls(e):
                a["className"] = cls(e)
            return blocco("list", a or None, '<%s class="%s">%s</%s>' % (n, ("wp-block-list " + cls(e)).strip(), voci, n))
        if n == "img":
            a = {"url": e.get("src", ""), "alt": e.get("alt", "")}
            if cls(e):
                a["className"] = cls(e)
            return blocco("image", a, '<figure class="%s"><img src="%s" alt="%s"/></figure>' % (("wp-block-image " + cls(e)).strip(), H.escape(a["url"]), H.escape(a["alt"])))
        if n in GRUPPI and not solo_inline(e):
            if ctx.get("contenuto") and not set(k for k in e.attrs if not k.startswith("data-mcdx")) <= {"class", "id"}:
                return grezzo(self.html(e))
            dentro = "\n".join(x for x in (self.converti(c, ctx) for c in e.children) if x)
            return self.gruppo(e, dentro)
        if n == "a" and len([c for c in e.children if isinstance(c, Tag)]) == 1 and e.find("img", recursive=False) is not None \
                and not e.get_text(strip=True):   # immagine con link: blocco Immagine di WordPress
            img = e.find("img")
            a = {"url": img.get("src", ""), "alt": img.get("alt", ""), "href": e.get("href", ""), "linkDestination": "custom"}
            if cls(img):
                a["className"] = cls(img)
            return blocco("image", a, '<figure class="%s"><a href="%s"><img src="%s" alt="%s"/></a></figure>' % (
                ("wp-block-image " + cls(img)).strip(), H.escape(a["href"]), H.escape(a["url"]), H.escape(a["alt"])))
        if ctx.get("contenuto"):   # nel testo di articoli e pagine solo blocchi di WordPress: il contenuto non dipende dal tema
            return grezzo(self.html(e))
        if n in ("div", "span", "small") and solo_inline(e) and set(e.attrs) <= {"class", "id"} and e.get_text(strip=True) \
                and not re.search(r"\{\{", str(e)):
            a = {"tag": n, "testo": self.interno(e)}   # testo modificabile nell'editor, con il suo tag e le sue classi
            if cls(e):
                a["className"] = cls(e)
            if e.get("id"):
                a["anchor"] = e["id"]
            return blocco("mcdx/testo", a)
        if re.search(r"\{\{", str(e)):
            return blocco("mcdx/parte", {"html": str(e), "nome": "Parte del template"})
        return grezzo(self.html(e))   # un elemento intero, mai HTML spezzato in più blocchi

    def gruppo(self, e, dentro):
        """contenitore: Gruppo di WordPress se ha solo classi e id, altrimenti Contenitore del tema (tutti gli attributi)"""
        n = e.name
        attrs = {k: (" ".join(v) if isinstance(v, list) else v) for k, v in e.attrs.items() if not k.startswith("data-mcdx")}
        if set(attrs) <= {"class", "id"}:
            a = {}
            if n != "div":
                a["tagName"] = n
            if cls(e):
                a["className"] = cls(e)
            if e.get("id"):
                a["anchor"] = e["id"]
            idattr = ' id="%s"' % e["id"] if e.get("id") else ""
            return blocco("group", a or None, '<%s%s class="%s">%s</%s>' % (n, idattr, ("wp-block-group " + cls(e)).strip(), "\n" + dentro + "\n", n))
        return blocco("mcdx/contenitore", {"tag": n, "attrs": attrs}, dentro)

    def interno(self, e):
        return "".join(str(c) for c in e.children).strip()

    def html(self, e):
        return str(e)

    def ha_menu(self, nav):
        return any(ul.find_all("li", recursive=False) for ul in nav.find_all("ul"))

    # ------------------------------------------------------------ parti dinamiche
    def dinamico(self, e, ctx):
        """HTML del template con i dati della voce (scheda, testata dell'articolo)"""
        c = BeautifulSoup(str(e), "html.parser")
        for x in c.find_all(attrs={"data-mcdx": True}):
            m = x["data-mcdx"]
            if m == "link":
                x["href"] = "{{link}}"
            elif m == "autore":
                x.clear(); x.append("{{autore}}")
                if x.name == "a":
                    x["href"] = "{{autore_link}}"
            elif m == "immagine" and x.name == "img":   # senza immagine in evidenza resta quella del template
                x["src"] = "{{immagine|%s}}" % (x.get("src") or "").replace("{{tema}}/", ""); x["alt"] = "{{immagine_alt}}"
            elif m == "immagine-sfondo":
                st = x.get("style", "")
                if "url(" in st:
                    vecchio = re.sub(r"['\"]", "", re.search(r"url\(([^)]*)\)", st).group(1)).replace("{{tema}}/", "")
                    x["style"] = re.sub(r"url\(([^)]*)\)", lambda _m: "url('{{immagine|%s}}')" % vecchio, st)
            elif m == "categoria":
                x.clear(); x.append("{{categoria}}")
                if x.name == "a":
                    x["href"] = "{{categoria_link}}"
            elif m in CAMPI_SCHEDA:
                x.clear(); x.append(CAMPI_SCHEDA[m])
                if m == "data" and x.has_attr("datetime"):
                    x["datetime"] = "{{data_iso}}"
            elif m.startswith("campo:"):
                self.campo(x, m[6:])
            elif m.startswith("tassonomia:"):
                self.tassonomia(x, m.split(":", 1)[1])
            del x["data-mcdx"]
            for a in ("data-mcdx-singolare", "data-mcdx-plurale"):
                if x.has_attr(a):
                    del x[a]
        for a in c.find_all("a", href=re.compile(r"^(#!?|post\.html|/post/)$")):
            a["href"] = "{{link}}"
        if "sottotitolo" in str(e):
            self.acf.setdefault("post", {})["sottotitolo"] = "Sottotitolo"
        return blocco("mcdx/parte", {"html": str(c).strip(), "nome": ctx.get("nome_parte", "Parte del template")})

    def etichetta_di(self, x, nome):
        dt = x.find_previous_sibling("dt") if x.name == "dd" else None
        return dt.get_text(" ", strip=True) if dt is not None else nome.replace("_", " ").capitalize()

    def campo(self, x, k):
        """campo della voce (ACF): voto in stelle, video a clic, numeri con l'unità del template, testo"""
        etichetta = self.etichetta_di(x, k)
        if k == "voto":
            x.clear(); x.append("{{voto}}")
            self.acf.setdefault("post", {})[k] = (etichetta, "number", {"min": 0, "max": 5, "step": 0.5})
            return
        if x.has_attr("data-video") or "mcdx-video" in (x.get("class") or []):   # video: copertina locale, YouTube solo dopo il clic
            x["data-video"] = "{{video_id:%s}}" % k
            img = x.find("img")
            if img is not None:
                img["src"] = "{{video_copertina:%s}}" % k; img["alt"] = ""
                img.insert_before(NavigableString("{{se:video_copertina:%s}}" % k)); img.insert_after(NavigableString("{{/se}}"))
            b = x.find("button")
            if b is not None and b.get("aria-label"):
                b["aria-label"] = re.sub(r"(\bdi\s+).*$", r"\1{{titolo}}", b["aria-label"])
            x.insert_before(NavigableString("{{se:campo:%s}}" % k))
            x.insert_after(NavigableString("{{/se}}"))
            self.acf.setdefault("post", {})[k] = (etichetta if etichetta.lower() != k else "Video (YouTube)", "url", {})
            return
        t = x.get_text(" ", strip=True)
        n = re.match(r"^(\D*?)(\d[\d.,]*)(.*)$", t)
        x.clear()
        if n:
            x.append(n.group(1) + "{{campo:%s}}" % k + n.group(3))
            self.acf.setdefault("post", {})[k] = (etichetta, "number", {})
        else:
            x.append("{{campo:%s}}" % k)
            self.acf.setdefault("post", {})[k] = (etichetta, "text", {})

    def tassonomia(self, x, t):
        """tassonomia della voce (regia, attori…): link alle pagine d'archivio, oppure solo i nomi (nelle schede)"""
        nome = self.etichetta_di(x, t)
        sing = x.get("data-mcdx-singolare") or nome
        plur = x.get("data-mcdx-plurale") or nome
        self.tassonomie.setdefault(t, (plur, sing, ph.slugify(sing)))
        links = x.find_all("a")
        if links:
            a0 = cls(links[0])
            x.clear(); x.append("{{tax:%s|link|0|%s}}" % (t, a0))
        else:
            quanti = len([v for v in x.get_text(" ", strip=True).split(",") if v.strip()])
            x.clear(); x.append("{{tax:%s|testo|%d}}" % (t, quanti))

    def condividi(self, e):
        """collegamenti di condivisione: indirizzo e titolo della voce, nessuno script dei social"""
        from urllib.parse import quote
        c = BeautifulSoup(str(e), "html.parser")
        r = c.find(True)
        url, testo = r.get("data-mcdx-url") or "", r.get("data-mcdx-testo") or ""
        for a in ("data-mcdx", "data-mcdx-url", "data-mcdx-testo"):
            if r.has_attr(a):
                del r[a]
        for a in c.find_all("a", href=True):
            h = a["href"]
            for v, seg in ((url, "{{url_enc}}"), (testo, "{{condividi_testo_enc}}")):
                if v:
                    for enc in (quote(v, safe=""), quote(v, safe="/:"), quote(v)):
                        h = h.replace(enc, seg)
            a["href"] = h
        for b in c.find_all(attrs={"data-mcdx-copia": True}):
            b["data-mcdx-copia"] = "{{link}}"
        return blocco("mcdx/parte", {"html": str(c).strip(), "nome": "Condivisione"})

    def testata_pagina(self, e, ctx):
        """testata di una pagina (h1 + sottotitolo): titolo della pagina e campo ACF «sottotitolo»"""
        c = BeautifulSoup(str(e), "html.parser")
        h1 = c.find("h1")
        if h1 is not None:
            h1.clear(); h1.append("{{titolo}}")
        sub = c.find(class_=re.compile(r"subheading|lead|subtitle|tagline"))
        if sub is not None and solo_inline(sub):
            self.acf.setdefault("page", {})["sottotitolo"] = "Sottotitolo"
            ctx.setdefault("campi", {})["sottotitolo"] = sub.get_text(" ", strip=True)
            sub.clear(); sub.append("{{campo:sottotitolo}}")
        return blocco("mcdx/parte", {"html": str(c).strip(), "nome": "Testata della pagina"})

    def contenuto(self, e):
        """il testo dell'articolo o della pagina: il blocco Contenuto con le classi del contenitore"""
        a = {"className": cls(e)} if cls(e) else None
        if e.name != "div" and e.name in GRUPPI:
            a = dict(a or {}, tagName=e.name)
        return blocco("post-content", a)

    def elenco(self, cont, tipo, ctx):
        """contenitore delle schede → Query (ciclo degli articoli) con la scheda modello, il resto del contenitore resta"""
        model = cont.find(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")})
        if model is None:
            return grezzo(self.html(cont))
        sep = model.find_next_sibling()
        separatore = sep if sep is not None and sep.name == "hr" and sep.find_next_sibling(attrs={"data-mcdx": "esempio"}) else None
        schede = 1 + len([c for c in cont.find_all(attrs={"data-mcdx": "esempio"}) if c.find_parent() is model.find_parent()])
        altri = [x for x in cont.find_all(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")}) if x is not model and not x.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|modello)")}) and not model in x.parents]
        stato = ctx.get("stato")
        if stato is None or tipo in ("ultimi", "correlati", "evidenza"):
            # più schede diverse nello stesso elenco (in evidenza + griglia): cicli in fila, ognuno dal punto in cui finisce il precedente
            tutte = [x for x in cont.find_all(attrs={"data-mcdx": re.compile(r"^(articolo|modello|esempio)")})
                     if not x.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|modello|esempio)")})]
            stato = {"n": 0, "totale": len(tutte), "multiplo": bool(altri)}
            if altri and tipo == "elenco":
                self.per_pagina = len(tutte)
        stato["modello"] = str(model)
        partenza = stato["n"]
        multiplo = stato["multiplo"]
        quanti = int(cont.get("data-mcdx-quanti") or 0) or (3 if tipo in ("ultimi", "correlati") else (schede if multiplo or tipo == "evidenza" else 10))
        stato["n"] += quanti
        self.n_query += 1
        elenco_li = model.name == "li" and cont.name in ("ul", "ol")
        if elenco_li:   # elenco puntato: l'elenco lo fa il ciclo (ul > li), la scheda diventa il contenuto del li
            m2 = BeautifulSoup(str(model), "html.parser").find(True)
            m2.name = "div"
            scheda = self.dinamico(m2, {"nome_parte": "Scheda dell'articolo"})
        else:
            scheda = self.dinamico(model, {"nome_parte": "Scheda dell'articolo"})
        if separatore is not None:
            scheda += "\n" + grezzo(str(separatore))
        q = {"queryId": self.n_query, "query": {"perPage": quanti, "pages": 0, "offset": 0, "postType": self.pt, "order": "desc",
                                                 "orderBy": "date", "inherit": tipo == "elenco" and not multiplo}, "className": "mcdx-ciclo"}
        if tipo == "evidenza":   # solo gli articoli «fissati in alto»; gli altri elenchi della pagina li escludono
            q["query"]["sticky"] = "only"
            self.evidenza = True
        elif tipo == "ultimi" and self.evidenza:
            q["query"]["sticky"] = "exclude"
        if multiplo:
            q["query"]["offset"] = partenza
            if tipo == "elenco":
                q["query"]["mcdxTotale"] = stato["totale"]   # il tema sposta i cicli insieme sulle pagine successive
        ctx = dict(ctx, stato=stato, tipo_elenco=tipo)
        pt = {"className": cls(cont)} if elenco_li and cls(cont) else None
        ciclo = blocco("query", q, '<div class="wp-block-query mcdx-ciclo">' + blocco("post-template", pt, scheda) + "\n" + "%%PAGINAZIONE%%" + "</div>")
        # il contenitore: gli altri figli restano (titoli, paginazione…), al posto della scheda modello il ciclo
        prima, dopo, visto = [], [], False
        for c in cont.children:
            if c is model:
                visto = True
                continue
            if isinstance(c, Tag) and (c.get("data-mcdx") == "esempio" or c is separatore or (separatore is not None and visto and str(c) == str(separatore))):
                continue
            (dopo if visto else prima).append(c)
        pag = ""
        for c in list(dopo) if not multiplo else []:   # con più cicli la paginazione resta al suo posto, dopo l'ultimo
            if isinstance(c, Tag) and (c.get("data-mcdx") == "paginazione" or c.find(attrs={"data-mcdx": "paginazione"})):
                pag = self.paginazione(c)
                dopo.remove(c)
        ciclo = ciclo.replace("%%PAGINAZIONE%%", pag + "\n" if pag else "")
        dentro = "\n".join(x for x in [self.converti(c, ctx) for c in prima] + [ciclo] + [self.converti(c, ctx) for c in dopo] if x)
        if elenco_li:   # niente ul attorno al ciclo: l'ul con le classi del template è quello del ciclo
            return dentro
        return self.gruppo(cont, dentro)

    def paginazione(self, e):
        """«Articoli precedenti»: il link alla pagina successiva del ciclo, con le classi del template;
        paginazione numerata (Precedenti 1 2 3 … Successivi): le pagine vere di WordPress"""
        lis = e.find_all("li")
        if len(lis) >= 3:
            c = BeautifulSoup(str(e), "html.parser")
            ul = c.find(["ul", "ol"])
            lis = ul.find_all("li", recursive=False)
            pulisci = lambda x: " ".join(k for k in cls(x).split() if k not in ("active", "disabled"))
            att = next((li for li in lis if "active" in cls(li) or li.find(attrs={"aria-current": True})), lis[1])
            num = next((li for li in lis[1:-1] if li is not att and li.get_text(strip=True).isdigit()), att)
            a_ = lambda li: li.find("a") or li.find("span") or li
            parti = [pulisci(num), pulisci(a_(num)), cls(att), cls(a_(att)), pulisci(lis[0]), pulisci(a_(lis[0])), lis[0].get_text(" ", strip=True),
                     pulisci(lis[-1]), pulisci(a_(lis[-1])), lis[-1].get_text(" ", strip=True)]
            ul.clear()
            ul.append("{{pagine|%s}}" % "|".join(x.replace("|", "") for x in parti))
            r = c.find(True)
            if r.get("data-mcdx"):
                del r["data-mcdx"]
            return blocco("mcdx/parte", {"html": "{{se:pagine_piu}}" + str(c).strip() + "{{/se}}", "nome": "Paginazione"})
        a = e if e.name == "a" else e.find("a")
        if a is None:
            return ""
        return blocco("mcdx/parte", {"html": '<div class="%s"><a class="%s" href="{{pagina_successiva}}">%s</a></div>'
                                     % (H.escape(cls(e) if e is not a else ""), H.escape(cls(a)), a.decode_contents().strip()),
                                     "nome": "Pagina successiva"})

    def navigazione(self, nav):
        """menu del template → blocco Menu del tema (Aspetto → Menu) dentro l'HTML della barra"""
        c = BeautifulSoup(str(nav), "html.parser")
        ul = max(c.find_all("ul"), key=lambda u: len(u.find_all("li", recursive=False)))
        lis = ul.find_all("li", recursive=False)
        voci = [(li.get_text(" ", strip=True), (li.find("a") or {}).get("href", "/")) for li in lis]
        li0 = lis[0]
        a0 = li0.find("a")
        self.menu_classi = {"ul": cls(ul), "li": cls(li0), "a": cls(a0) if a0 else "", "attiva": "active"}
        self.contenuti["menu"]["principale"] = [{"titolo": t, "url": self.link_pagina(h)} for t, h in voci]
        segno = "MCDXMENU"
        ul.replace_with(NavigableString(segno))
        brand = c.find("a", class_=re.compile(r"brand|logo|marchio"))
        if brand is not None:
            self.segna_marchio(brand)
        h = str(c).replace(segno, "{{menu:principale|%s|%s|%s}}" % (self.menu_classi["ul"], self.menu_classi["li"], self.menu_classi["a"]))
        return blocco("mcdx/parte", {"html": h, "nome": "Barra del menu (voci da Aspetto → Menu)"})

    # ------------------------------------------------------------ barra laterale
    def widget_ricerca(self, e):
        """riquadro di ricerca del template collegato alla ricerca di WordPress"""
        c = BeautifulSoup(str(e), "html.parser")
        r = c.find(True)
        del r["data-mcdx"]
        inp = c.find("input", type=lambda t: t in (None, "text", "search")) or c.find("input")
        if inp is None:
            return grezzo(str(c))
        inp["name"] = "s"
        inp["value"] = "{{ricerca}}"
        form = c.find("form")
        if form is None:
            form = c.new_tag("form", attrs={"class": "mcdx-form", "role": "search"})
            inp.parent.wrap(form)
        form["action"] = "{{home}}"
        form["method"] = "get"
        for b in form.find_all("button"):
            b["type"] = "submit"
        return blocco("mcdx/parte", {"html": str(c).strip(), "nome": "Ricerca"})

    def widget_categorie(self, e):
        """categorie: quelle di WordPress, nelle colonne e con le classi del template"""
        c = BeautifulSoup(str(e), "html.parser")
        del c.find(True)["data-mcdx"]
        uls = [u for u in c.find_all("ul") if u.find("a")]
        if not uls:
            return grezzo(str(c))
        conta = any(a.find("small") for u in uls for a in u.find_all("a"))
        for u in uls:
            for li in u.find_all("li"):
                for sm in li.find_all("small"):
                    sm.extract()
                t = li.get_text(" ", strip=True)
                if t and t not in self.contenuti["categorie"]:
                    self.contenuti["categorie"].append(t)
        for i, u in enumerate(uls):
            li0 = u.find("li")
            a0 = li0.find("a") if li0 is not None else None
            u.clear()
            u.append("{{categorie:%d:%d|%s|%s%s}}" % (i, len(uls), cls(li0), cls(a0), "|conteggio" if conta else ""))
        return blocco("mcdx/parte", {"html": str(c).strip(), "nome": "Categorie"})

    def segna_sidebar(self):
        """la colonna dei riquadri (ricerca, categorie, ultimi articoli): una parte del modello comune, «Barra laterale»"""
        self.sidebar = None
        for s in self.pagine.values():
            w = s.find_all(attrs={"data-mcdx": re.compile(r"^(ricerca|categorie)$")})
            if not w:
                continue
            el = w[0]
            # il primo antenato che contiene tutti i riquadri e non il testo o l'elenco principale
            dentro = lambda el: all(x is el or el in x.parents for x in w)
            while el.parent is not None and el.parent.name != "body" and not dentro(el):
                el = el.parent
            while el.parent is not None and el.parent.name != "body" and el.parent.find(attrs={"data-mcdx": re.compile(r"^(testo|elenco)$")}) is None \
                    and len([c for c in el.parent.children if isinstance(c, Tag)]) == 1:
                el = el.parent
            if el.find(attrs={"data-mcdx": re.compile(r"^(testo|elenco)$")}) is not None or el.name == "body":
                continue
            if self.sidebar is None:
                self.sidebar = BeautifulSoup(str(el), "html.parser").find(True)
            el["data-mcdx-sidebar"] = "1"

    # ------------------------------------------------------------ impostazioni del tema (social, contatti, copyright)
    SOCIAL = ["facebook", "instagram", "twitter", "x-twitter", "linkedin", "youtube", "github", "tiktok", "pinterest", "whatsapp",
              "telegram", "threads", "mastodon", "dribbble", "behance", "vimeo", "medium", "discord", "reddit", "twitch"]

    def segna_opzioni(self):
        """social, email, telefono e copyright del template → impostazioni del tema (Aspetto → Impostazioni del tema)"""
        self.opzioni = {}
        for s in self.pagine.values():
            # social: link a un social (dall'indirizzo o dall'icona) → visibile solo se impostato
            for a in s.find_all("a"):
                if a.find_parent(attrs={"data-mcdx": re.compile(r"^(articolo|esempio|testo)")}):
                    continue
                testo = (a.get("href") or "") + " " + " ".join(" ".join(x.get("class", [])) for x in [a] + a.find_all(True)) + " " + a.get("aria-label", "")
                rete = next((r for r in self.SOCIAL if re.search(r"(?<![a-z])%s(?![a-z])" % r.replace("x-twitter", "x-twitter"), testo, re.I)), None)
                if rete is None or not (a.get_text(strip=True) == "" or a.find(["i", "svg", "img"])):
                    continue
                rete = "twitter" if rete == "x-twitter" else rete
                h = a.get("href") or "#"
                self.opzioni.setdefault("social_" + rete, {"etichetta": rete.title(), "tipo": "url", "valore": h})
                a["href"] = "{{opzione:social_%s}}" % rete
                el = a.parent if a.parent.name == "li" and len(a.parent.find_all("a")) == 1 else a
                el.insert_before(NavigableString("{{se:opzione:social_%s}}" % rete))
                el.insert_after(NavigableString("{{/se}}"))
                cont = el.parent
                while cont.parent is not None and cont.parent.name != "body" and len(cont.find_all("a")) == len(cont.find_all(href=re.compile(r"opzione:social"))) \
                        and cont.name in ("li", "span"):
                    cont = cont.parent
                cont["data-mcdx-parte"] = "Social (Aspetto → Impostazioni del tema)"
            # email e telefono
            for a in s.find_all("a", href=re.compile(r"^(mailto|tel):", re.I)):
                tipo = "email" if a["href"].lower().startswith("mailto") else "telefono"
                v = a["href"].split(":", 1)[1]
                self.opzioni.setdefault(tipo, {"etichetta": "Email" if tipo == "email" else "Telefono", "tipo": "text", "valore": v})
                if a.get_text(strip=True) == v:
                    a.string = "{{opzione:%s}}" % tipo
                a["href"] = ("mailto:" if tipo == "email" else "tel:") + "{{opzione:%s}}" % tipo
            # copyright: il testo con l'anno che si aggiorna da solo
            for x in s.find_all(string=re.compile(r"©|&copy;|copyright", re.I)):
                el = x.parent
                if el is None or el.name in ("script", "style") or not solo_inline(el) or len(el.get_text()) > 200:
                    continue
                v = re.sub(r"\b(19|20)\d{2}\b(?!.*\b(19|20)\d{2}\b)", "{anno}", el.decode_contents().strip())
                self.opzioni.setdefault("copyright", {"etichetta": "Testo del copyright ({anno} = anno in corso)", "tipo": "html", "valore": v})
                el.clear()
                el.append("{{opzione:copyright}}")
                el["data-mcdx-parte"] = "Copyright (Aspetto → Impostazioni del tema)"
            # classi fisse per testata e piè di pagina del sito: Aspetto MCDX ne cambia sfondo e colore del testo
            figli_b = [c for c in (s.body.find_all(True, recursive=False) if s.body else []) if not (c.name == "a" and (c.get("href") or "").startswith("#"))]
            if figli_b and figli_b[0].name in ("header", "nav"):
                figli_b[0]["class"] = cls(figli_b[0]).split() + (["mcdx-testata"] if "mcdx-testata" not in cls(figli_b[0]).split() else [])
                self.menu_telefono(figli_b[0])
            piede_b = [c for c in figli_b if c.name == "footer"]
            if piede_b:
                piede_b[-1]["class"] = cls(piede_b[-1]).split() + (["mcdx-piede-sito"] if "mcdx-piede-sito" not in cls(piede_b[-1]).split() else [])
            # marchio nella testata (testo o logo): logo da Impostazioni del tema, altrimenti il testo, modificabile lì
            testa = s.find("header") or s.body
            for br in (testa.find_all("a", class_=re.compile(r"brand|logo|marchio")) if testa else [])[:1]:
                self.segna_marchio(br)
                if not br.find_parent("nav"):
                    br["data-mcdx-parte"] = "Marchio (logo o nome: Aspetto → Impostazioni del tema)"
            # link del piè di pagina (Privacy, Cookie, Contatti…) → menu «Piè di pagina» (Aspetto → Menu)
            piedi = s.find_all("footer")
            if piedi:
                for ul in piedi[-1].find_all("ul"):
                    lis = ul.find_all("li", recursive=False)
                    if len(lis) < 2 or any(len(li.find_all("a")) != 1 or "opzione:" in str(li) for li in lis):
                        continue
                    a0 = lis[0].find("a")
                    self.contenuti["menu"].setdefault("piede", [{"titolo": li.get_text(" ", strip=True), "url": self.link_pagina(li.find("a").get("href", "/"))} for li in lis])
                    segnaposto = "{{menu:piede|%s|%s|%s}}" % (cls(ul), cls(lis[0]), cls(a0) if a0 else "")
                    padre = ul.parent
                    ul.replace_with(NavigableString(segnaposto))
                    if padre is not None and padre.name not in ("body", "footer"):
                        for x in padre.find_all(attrs={"data-mcdx-parte": True}):
                            del x["data-mcdx-parte"]
                        padre["data-mcdx-parte"] = "Piè di pagina (menu da Aspetto → Menu, testo da Impostazioni del tema)"
                    break

    def menu_telefono(self, testa):
        """testata con un menu ma senza pulsante per il telefono: MCDX aggiunge le tre righe (stile e script nel tema)"""
        nav = testa if testa.name == "nav" else testa.find("nav")
        if nav is None or testa.find(attrs={"aria-expanded": True}) or testa.find(class_=re.compile(r"toggl|burger|menu-apri|navbar-toggler|menu-btn|menu-button")):
            return
        if nav is testa:
            return   # la testata è il menu stesso: niente da mettere accanto
        nav["id"] = nav.get("id") or "menu-principale"
        b = BeautifulSoup('<button class="mcdx-menu-apri" type="button" aria-expanded="false" aria-controls="%s"><span class="mcdx-menu-righe"></span>'
                          '<span class="solo-lettori screen-reader-text" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">Menu</span></button>' % nav["id"],
                          "html.parser").button
        nav.insert_before(b)
        testa["class"] = cls(testa).split() + ["mcdx-menu-auto"]
        self.menu_auto = True

    def segna_marchio(self, br):
        """il marchio del sito: logo scelto, oppure il testo del template (con il suo HTML, es. «Nuovissimo <span>Mille</span> Film»)"""
        img = br.find("img")
        if img is not None:
            img["src"] = "{{logo_url|%s}}" % img.get("src", "").replace("{{tema}}/", "")
            img["alt"] = "{{sito}}"
        elif not br.find("svg") and br.get_text(strip=True) and "{{logo}}" not in br.decode_contents():
            self.contenuti["sito"] = br.get_text(" ", strip=True)
            self.opzioni.setdefault("marchio", {"etichetta": "Marchio senza logo (vuoto = nome del sito; l'HTML del template resta, es. <span>)",
                                                 "tipo": "html", "valore": br.decode_contents().strip()})
            br.clear(); br.append("{{logo}}")
        br["href"] = "{{home}}"

    # ------------------------------------------------------------ colori e font (Aspetto → Editor → Stili)
    def stili_modificabili(self):
        """colori e font più usati nel CSS del template → tavolozza e font del tema; il CSS li legge da variabili"""
        files = [os.path.join(self.out, u.replace("{{tema}}/", "")) for u in self.stili if u and u.startswith("{{tema}}/")]
        files = [f for f in files if os.path.isfile(f)]
        testi = {f: open(f, encoding="utf-8", errors="replace").read() for f in files}
        palette, famiglie = mcdx_aspetto.analizza(testi)
        self.palette = palette
        self.regolazioni = mcdx_aspetto.regolazioni(testi)
        # il CSS del tema legge colori e font da variabili, con i valori del template come riserva
        for f, t in mcdx_aspetto.riscrivi(testi, palette, famiglie, figli_diretti).items():
            open(f, "w", encoding="utf-8").write(t)
        return palette, famiglie

    # ------------------------------------------------------------ pagine del tema
    def corpo(self, soup, ctx):
        figli = [c for c in soup.body.children if not isinstance(c, Comment)]
        return [(c, self.converti(c, ctx)) for c in figli if not (isinstance(c, Tag) and c.name == "script")]

    def genera(self):
        idx = self.pagine.get("index") or next(iter(self.pagine.values()))
        for s in self.pagine.values():
            self.fissa_url(s)
        self.segna_opzioni()
        self.segna_sidebar()
        # icone del template: icona del sito di WordPress (Impostazioni → Generali); finché non c'è, quelle del template
        self.icone = mcdx_aspetto.icone(idx)
        princ = mcdx_aspetto.icona_principale(self.icone, lambda h: h.startswith("{{tema}}/") and os.path.isfile(os.path.join(self.src, h[9:].split("?")[0])))
        self.contenuti["icona"] = princ[9:].split("?")[0] if princ else ""
        # risorse dalla testata e script in fondo
        for l in idx.find_all("link", rel=lambda r: r and "stylesheet" in r):
            self.stili.append(l.get("href"))
        self.moduli = set()   # script ES module (Astro, Vite): restano type="module"
        for sc in idx.find_all("script", src=True):
            if sc.find_parent("head") is not None and sc.get("type") != "module":
                continue          # script classici della testata: come prima, solo quelli in fondo alla pagina
            if sc.get("type") == "module":
                self.moduli.add(len(self.script))
            self.script.append(sc["src"])
        inline = [str(sc) for sc in idx.body.find_all("script", src=False) if sc.string and sc.string.strip()]
        corpo_cls = cls(idx.body)
        # parti comuni: la prima (menu) e l'ultima (piè di pagina) del corpo
        figli = [c for c in idx.body.children if isinstance(c, Tag) and c.name != "script"]
        # la testata comune: il primo elemento, saltando il link «Vai al contenuto» (accessibilità) che spesso la precede
        primo = next((f for f in figli if not (f.name == "a" and (f.get("href") or "").startswith("#"))), None)
        testa_el = primo if primo is not None and (primo.name in ("nav", "header") and (primo.name == "nav" or primo.find("nav"))) else None
        piede_el = figli[-1] if figli and figli[-1].name == "footer" else None
        os.makedirs(os.path.join(self.out, "parts"), exist_ok=True)
        os.makedirs(os.path.join(self.out, "templates"), exist_ok=True)
        parte = lambda nome, testo: open(os.path.join(self.out, "parts", nome + ".html"), "w", encoding="utf-8").write(testo + "\n")
        parte("header", self.converti(testa_el, {}) if testa_el is not None else "")
        parte("footer", (self.converti(piede_el, {}) if piede_el is not None else "") + ("\n" + grezzo("\n".join(inline)) if inline else ""))
        if self.sidebar is not None:
            parte("sidebar", self.converti(self.sidebar, {}))
        firme = {str(testa_el), str(piede_el)}

        def salto(c):   # link «Vai al contenuto»
            return c.name == "a" and (c.get("href") or "").startswith("#")

        def e_testa(c, el):   # la testata di questa pagina (il primo elemento dopo i link di salto), uguale a quella comune
            prima = next((x for x in el if not salto(x)), None)
            return testa_el is not None and c is prima and c.name == testa_el.name and cls(c) == cls(testa_el)

        def testa_propria(el):   # testata diversa da quella comune (es. non trasparente nella scheda): resta la sua
            prima = next((x for x in el if not salto(x)), None)
            return testa_el is not None and prima is not None and prima.name == testa_el.name and cls(prima) != cls(testa_el)

        def modello(soup, ctx, nome):
            righe = ['<!-- wp:template-part {"slug":"header","tagName":"div"} /-->']
            el = [c for c in soup.body.children if isinstance(c, Tag) and c.name != "script"]
            if testa_propria(el):
                righe = []
            for i, c in enumerate(el):
                if str(c) in firme or e_testa(c, el) or (c.name == "footer" and piede_el is not None):
                    continue
                if salto(c) and testa_el is not None and righe[:1] == ['<!-- wp:template-part {"slug":"header","tagName":"div"} /-->'] and len(righe) == 1:
                    righe.insert(0, self.converti(c, ctx))   # prima della testata, come nel template
                    continue
                righe.append(self.converti(c, ctx))
            righe.append('<!-- wp:template-part {"slug":"footer","tagName":"div"} /-->')
            open(os.path.join(self.out, "templates", nome + ".html"), "w", encoding="utf-8").write("\n".join(x for x in righe if x) + "\n")

        # ruolo di ogni pagina del template: home (una), pagina interna (layout comune), articolo, elenco, categoria, speciale
        ruoli = mcdx_ruoli.ruoli(self.pagine)
        self.ruoli_pagine = ruoli
        di = lambda r: [n for n in self.pagine if ruoli[n] == r]
        elenco_nome = (di("elenco") or [None])[0]
        singole = di("articolo")
        singola_nome = singole[0] if singole else None
        home_nome = (di("home") or [None])[0]
        cat_nome = (di("categoria") or [None])[0]
        self.varianti = []

        def archivio(src):
            arch = BeautifulSoup(str(src), "html.parser")
            h1 = arch.find("h1")
            if h1 is not None:
                h1.clear(); h1.append("{{archivio}}")
                sub = h1.find_next_sibling(attrs={"data-mcdx": "descrizione"}) or h1.find_next_sibling(class_=re.compile(r"subheading|lead|subtitle"))
                eti = h1.find_previous_sibling(class_="etichetta")
                if eti is not None:
                    d = eti.get_text(" ", strip=True)
                    eti.clear(); eti.append("{{archivio_tipo|%s}}" % d)
                if h1.get("data-mcdx"):
                    del h1["data-mcdx"]
                if sub is not None:
                    sub.clear(); sub.append("{{archivio_descrizione}}")
                    sub.insert_before(NavigableString("{{se:archivio_descrizione}}")); sub.insert_after(NavigableString("{{/se}}"))
                cont = h1.find_parent(["header", "section", "div"])
                while cont is not None and cont.parent is not None and cont.parent.name not in ("body", "main"):
                    cont = cont.parent
                if cont is not None:
                    cont["data-mcdx-parte"] = "Testata dell'archivio"
            return arch
        if elenco_nome:   # elenco degli articoli: home del blog (o pagina «Blog» se la home è un'altra), ricerca
            modello(self.pagine[elenco_nome], {}, "index")
            modello(self.pagine[elenco_nome], {}, "home")
            modello(archivio(self.pagine[elenco_nome]), {}, "search")
            if home_nome:
                s = self.pagine[elenco_nome]
                self.contenuti["pagine"].append({"slug": ph.slugify(elenco_nome), "titolo": s.find("h1").get_text(" ", strip=True) if s.find("h1") else "Blog",
                                                  "modello": "", "ruolo": "blog", "contenuto": "", "campi": {}})
        if cat_nome or elenco_nome:   # categorie, autori, date: la pagina delle categorie o una copia dell'elenco
            modello(archivio(self.pagine[cat_nome or elenco_nome]), {}, "archive")
            if cat_nome:
                modello(archivio(self.pagine[cat_nome]), {}, "category")
        if singola_nome:
            modello(self.pagine[singola_nome], {"singola": True}, "single")
        for n in singole[1:]:   # altre versioni dell'articolo: modelli a scelta nell'editor
            self.varianti.append(n)
            modello(self.pagine[n], {"singola": True}, "single-" + ph.slugify(n))
        if home_nome:   # la home: una pagina «Home» con tutte le sezioni nel contenuto, impostata come prima pagina
            s = self.pagine[home_nome]
            el = [c for c in s.body.children if isinstance(c, Tag) and c.name != "script"]
            sezioni = [c for i, c in enumerate(el) if str(c) not in firme and not e_testa(c, el) and not salto(c)
                       and not (c.name == "footer" and piede_el is not None)]
            contenuto = "\n".join(x for x in (self.converti(c, {}) for c in sezioni) if x)
            open(os.path.join(self.out, "templates", "front-page.html"), "w", encoding="utf-8").write(
                '<!-- wp:template-part {"slug":"header","tagName":"div"} /-->\n' + blocco("post-content", {"className": "mcdx-home"})
                + '\n<!-- wp:template-part {"slug":"footer","tagName":"div"} /-->\n')
            self.contenuti["pagine"].append({"slug": "home", "titolo": "Home", "modello": "", "ruolo": "home", "contenuto": contenuto, "campi": {},
                                              "sorgente": home_nome})
        # pagine interne: quelle con la stessa struttura condividono il modello «page», le altre sono speciali (modello proprio)
        comuni, speciali = mcdx_ruoli.interne(self.pagine, ruoli)
        for n in comuni + speciali:
            ctx = {"pagina": True}
            s = BeautifulSoup(str(self.pagine[n]), "html.parser")
            principale = self.testo_principale(s)
            contenuto = ""
            if principale is not None:
                contenuto = "\n".join(x for x in (self.converti(c, {"contenuto": True}) for c in principale.children) if x)
                principale["data-mcdx"] = "testo"
            nome_m = "page" if n in comuni else "page-" + ph.slugify(n)
            sezioni = principale is None or principale.find_parent(attrs={"data-mcdx-mattone": True}) is not None
            if n in comuni and n == comuni[0] and sezioni:
                # pagina interna fatta tutta di sezioni (le pagine così si aprono comunque a sezioni): il modello «page»,
                # usato dalle pagine nuove (privacy, condizioni…), tiene solo la testata con il titolo e il testo della pagina,
                # non le sezioni di quella pagina in particolare
                s = self.modello_pagina_semplice(s)
                principale = s.find(attrs={"data-mcdx": "testo"})
            if n not in comuni or n == comuni[0]:
                modello(s, ctx, nome_m)
            else:
                for c in s.body.find_all(True, recursive=False):   # solo i campi (sottotitolo) di questa pagina
                    self.converti(c, ctx)
            titolo = (s.find("h1").get_text(" ", strip=True) if s.find("h1") else n.replace("-", " ").title())
            self.contenuti["pagine"].append({"slug": ph.slugify(n), "titolo": titolo, "modello": "" if n in comuni else nome_m,
                                              "ruolo": "pagina" if n in comuni else "speciale", "contenuto": contenuto, "campi": ctx.get("campi", {}),
                                              "sorgente": n})
        # 404: testata e piè di pagina con un messaggio
        open(os.path.join(self.out, "templates", "404.html"), "w", encoding="utf-8").write(
            '<!-- wp:template-part {"slug":"header","tagName":"div"} /-->\n' + blocco("group", {"tagName": "main", "className": "container py-5 mcdx-404"},
            '<main class="wp-block-group container py-5 mcdx-404">' + blocco("heading", {"level": 1}, '<h1 class="wp-block-heading">404</h1>')
            + blocco("paragraph", None, "<p>Pagina non trovata.</p>") + "</main>") + '\n<!-- wp:template-part {"slug":"footer","tagName":"div"} /-->\n')
        t = os.path.join(self.out, "templates")
        if not os.path.exists(os.path.join(t, "index.html")):   # WordPress vuole sempre index.html
            for alt in ("front-page", "page", "single"):
                if os.path.exists(os.path.join(t, alt + ".html")):
                    shutil.copyfile(os.path.join(t, alt + ".html"), os.path.join(t, "index.html"))
                    break
        self.esempi(elenco_nome or next((n for n in (home_nome, cat_nome) if n and self.pagine[n].find(attrs={"data-mcdx": "ultimi"})), None), singola_nome)
        self.scrivi_file(corpo_cls, speciali)

    def modello_pagina_semplice(self, s):
        """copia della pagina con testata (la sezione del titolo h1), un'area di testo per il contenuto e niente altro"""
        s = BeautifulSoup(str(s), "html.parser")
        main = s.find("main") or s.body
        if main is None:
            return s
        figli = [c for c in main.find_all(True, recursive=False)]
        testa = next((c for c in figli if c.find("h1") is not None or c.name == "h1"), None)
        for c in figli:
            if c is not testa:
                c.decompose()
        if testa is not None:   # nella testata restano titolo ed etichetta: niente sottotitolo e pulsanti di quella pagina
            for x in testa.find_all(["p", "a"]):
                if x.find_parent("h1") is None and "etichetta" not in (x.get("class") or []):
                    x.decompose()
            for x in testa.find_all(class_="fila"):
                x.decompose()
            for x in testa.find_all(class_="etichetta"):
                x.decompose()
            for x in testa.find_all(class_="immagine"):
                x.decompose()
        sez = s.new_tag("section", attrs={"class": "sezione"})
        cont = s.new_tag("div", attrs={"class": "contenitore"})
        testo = s.new_tag("div", attrs={"class": "testo-lungo mcdx-testo-pagina", "data-mcdx": "testo"})
        testo.append(s.new_tag("p"))
        cont.append(testo); sez.append(cont); main.append(sez)
        return s

    def dinamico_testo(self, h):
        return {"html": h, "nome": "Testata dell'archivio"}

    def testo_principale(self, s):
        return mcdx_ruoli.testo_principale(s)

    def esempi(self, elenco_nome, singola_nome):
        """articoli d'esempio dalle schede del template (titolo, sottotitolo, data, autore) e il testo dell'articolo"""
        testo = ""
        if singola_nome:
            t = self.pagine[singola_nome].find(attrs={"data-mcdx": "testo"})
            if t is not None:
                testo = "\n".join(x for x in (self.converti(c, {"contenuto": True}) for c in t.children) if x)
        if not elenco_nome:
            if singola_nome:
                s = self.pagine[singola_nome]
                g = lambda m: s.find(attrs={"data-mcdx": m}).get_text(" ", strip=True) if s.find(attrs={"data-mcdx": m}) else ""
                import mcdx_template as tpl
                dt = g("data")
                m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}", dt)
                self.contenuti["articoli"].append({"titolo": g("titolo") or "Articolo", "sottotitolo": g("sottotitolo"),
                                                   "data": tpl.iso_date(m.group(0) if m else dt) if dt else "", "autore": g("autore"), "contenuto": testo})
            return
        s = self.pagine[elenco_nome]
        primo = s.find(attrs={"data-mcdx": "autore"})
        autore0 = primo.get_text(" ", strip=True) if primo is not None else ""
        def percorso(x, radice):
            p = []
            while x is not radice:
                p.insert(0, [c for c in x.parent.children if isinstance(c, Tag)].index(x))
                x = x.parent
            return p

        def segui(radice, p):
            x = radice
            for i in p:
                figli = [c for c in x.children if isinstance(c, Tag)]
                if i >= len(figli):
                    return None
                x = figli[i]
            return x
        modello = None
        for card in s.find_all(attrs={"data-mcdx": re.compile(r"^(articolo|esempio)$")}):
            if card.get("data-mcdx") == "articolo":
                modello = card
            mappa = {x["data-mcdx"]: percorso(x, modello) for x in modello.find_all(attrs={"data-mcdx": True})} if modello is not None else {}

            def img_di(card, mappa):
                x = card.find(attrs={"data-mcdx": "immagine"})
                if x is None and "immagine" in mappa:
                    x = segui(card, mappa["immagine"])
                if x is None or x.name != "img":
                    return ""
                return (x.get("src") or "").replace("{{tema}}/", "")

            def g(m, card=card, mappa=mappa):
                x = card.find(attrs={"data-mcdx": m})
                if x is None and m in mappa:
                    x = segui(card, mappa[m])
                return x.get_text(" ", strip=True) if x is not None else ""
            tit = g("titolo") or (card.find(["h2", "h3"]).get_text(" ", strip=True) if card.find(["h2", "h3"]) else "")
            if not tit:
                continue
            sub = g("sottotitolo") or (card.find(class_=re.compile("subtitle")).get_text(" ", strip=True) if card.find(class_=re.compile("subtitle")) else "")
            dt = g("data") or ""
            if not dt:
                m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}", card.get_text(" "))
                dt = m.group(0) if m else ""
            campi, termini = {}, {}
            for k in sorted({*mappa, *(x["data-mcdx"] for x in card.find_all(attrs={"data-mcdx": True}))}):
                if k.startswith("campo:"):
                    v = re.sub(r"^\D*?(\d[\d.,]*).*$", r"\1", g(k)) if k != "campo:voto" else re.sub(r"^.*?(\d(?:[.,]\d)?)\s*/\s*5.*$", r"\1", g(k))
                    if v:
                        campi[k[6:]] = v.replace(",", ".") if k == "campo:voto" else v
                elif k.startswith("tassonomia:"):
                    termini[k[11:]] = [t.strip() for t in g(k).split(",") if t.strip()]
            import mcdx_template as tpl
            self.contenuti["articoli"].append({"titolo": tit, "sottotitolo": sub, "data": tpl.iso_date(dt) if dt else "",
                                               "autore": g("autore") or autore0, "riassunto": g("riassunto"), "contenuto": testo,
                                               "immagine": img_di(card, mappa), "campi": campi, "termini": termini,
                                               "evidenza": bool(card.find_parent(attrs={"data-mcdx": "elenco:evidenza"}))})

    # ------------------------------------------------------------ file del tema
    def scrivi_file(self, corpo_cls, pagine):
        o = self.out
        open(os.path.join(o, "style.css"), "w", encoding="utf-8").write("""/*
Theme Name: %s
Description: Tema a blocchi generato da MCDX Sites (mcdx sites template --wordpress) dal template HTML.
Version: 1.0.0
Requires at least: 6.6
Requires PHP: 7.4
License: MIT
Text Domain: %s
*/
/* i contenitori che WordPress aggiunge non devono cambiare la grafica del template */
.wp-site-blocks, .wp-block-template-part, .wp-block-query.mcdx-ciclo, .wp-block-post-template, .wp-block-post-template > li { display: contents; }
.wp-block-post-template { list-style: none; margin: 0; padding: 0; }
.wp-block-image { margin: 0; }
.wp-block-image img { max-width: 100%%; height: auto; }
.mcdx-parte, .mcdx-form, .mcdx-home { display: contents; }
/* blocchi di WordPress aggiunti tra le sezioni: il tema li mette nel contenitore delle sezioni (stessi margini) */
.mcdx-tra-sezioni { margin-block: 1.5rem; }
.mcdx-tra-sezioni:not([class*=" "]) { box-sizing: border-box; max-width: 1200px; margin-inline: auto; padding-inline: 1.25rem; }
.mcdx-tra-sezioni > :first-child { margin-top: 0; } .mcdx-tra-sezioni > :last-child { margin-bottom: 0; }
.mcdx-logo { max-height: 2.5rem; width: auto; vertical-align: middle; }
/* sottomenu (Aspetto → Menu): a tendina sul computer, rientrati sotto la voce sul telefono */
.mcdx-ha-sottomenu { position: relative; }
.mcdx-ha-sottomenu > a::after { content: ""; display: inline-block; width: .38em; height: .38em; margin-left: .45em; border: solid currentColor;
  border-width: 0 1.5px 1.5px 0; transform: translateY(-.2em) rotate(45deg); opacity: .7; }
.mcdx-sottomenu { list-style: none; margin: 0; padding: .4rem 0; position: absolute; top: 100%%; left: -.75rem; min-width: 13rem; z-index: 60;
  display: none; flex-direction: column; gap: 0; background: var(--sfondo, #fff); color: var(--testo, #141414);
  border: 1px solid rgba(0,0,0,.1); border-radius: 8px; box-shadow: 0 10px 30px rgba(0,0,0,.08); }
.mcdx-sottomenu .mcdx-sottomenu { top: -.4rem; left: 100%%; }
.mcdx-ha-sottomenu:hover > .mcdx-sottomenu, .mcdx-ha-sottomenu:focus-within > .mcdx-sottomenu { display: flex; }
.mcdx-sottomenu a { display: block; padding: .45rem 1rem; color: inherit !important; white-space: nowrap; text-decoration: none; }
.mcdx-sottomenu a:hover, .mcdx-sottomenu a[aria-current] { background: rgba(0,0,0,.05); }
.mcdx-sotto-apri { display: none; }
@media (max-width: 720px) {
  .mcdx-sottomenu, .mcdx-sottomenu .mcdx-sottomenu { position: static; display: flex; min-width: 0; padding: 0 0 0 1rem; background: none; color: inherit;
    border: 0; box-shadow: none; }
  .mcdx-sottomenu a { color: inherit !important; white-space: normal; }
  .mcdx-ha-sottomenu > a::after { display: none; }
  /* a tendina: la voce resta un link, il pulsante a destra apre e chiude il sottomenu */
  .mcdx-js .mcdx-ha-sottomenu { display: flex; flex-wrap: wrap; align-items: stretch; }
  .mcdx-js .mcdx-ha-sottomenu > a { flex: 1 1 0; min-width: 0; }
  .mcdx-js .mcdx-ha-sottomenu > .mcdx-sottomenu { flex-basis: 100%%; }
  .mcdx-js .mcdx-ha-sottomenu:not(.sotto-aperto) > .mcdx-sottomenu { display: none; }
  .mcdx-js .mcdx-sotto-apri { display: grid; place-items: center; flex: 0 0 44px; min-height: 44px; padding: 0; border: 0; background: none;
    color: inherit; cursor: pointer; border-top: var(--bordo-sottile, 0); }
  .mcdx-sotto-apri::before { content: ""; width: .5em; height: .5em; border: solid currentColor; border-width: 0 1.5px 1.5px 0;
    transform: translateY(-.15em) rotate(45deg); transition: transform .2s; }
  .sotto-aperto > .mcdx-sotto-apri::before { transform: translateY(.15em) rotate(-135deg); }
}
/* menu sul telefono aggiunto da MCDX quando il template non ne ha uno (testata .mcdx-menu-auto) */
.mcdx-menu-auto .mcdx-menu-apri { display: none; width: 44px; height: 44px; place-items: center; padding: 0; margin-left: auto; border: 0;
  background: none; color: inherit; cursor: pointer; }
.mcdx-menu-auto .mcdx-menu-righe, .mcdx-menu-auto .mcdx-menu-righe::before, .mcdx-menu-auto .mcdx-menu-righe::after {
  display: block; width: 22px; height: 2px; background: currentColor; border-radius: 2px; transition: transform .2s; }
.mcdx-menu-auto .mcdx-menu-righe { position: relative; }
.mcdx-menu-auto .mcdx-menu-righe::before, .mcdx-menu-auto .mcdx-menu-righe::after { content: ""; position: absolute; left: 0; }
.mcdx-menu-auto .mcdx-menu-righe::before { top: -7px; } .mcdx-menu-auto .mcdx-menu-righe::after { top: 7px; }
.mcdx-menu-auto.menu-aperto .mcdx-menu-righe { background: transparent; }
.mcdx-menu-auto.menu-aperto .mcdx-menu-righe::before { transform: translateY(7px) rotate(45deg); }
.mcdx-menu-auto.menu-aperto .mcdx-menu-righe::after { transform: translateY(-7px) rotate(-45deg); }
@media (max-width: 720px) {
  .mcdx-menu-auto :is(.contenitore, .container, .container-fluid, .wrap, .inner) { flex-wrap: wrap; row-gap: 0; }
  .mcdx-menu-auto { padding-block: .4rem; }
  .mcdx-menu-auto .mcdx-menu-apri { display: inline-grid; }
  .mcdx-menu-auto nav { display: none; flex-basis: 100%%; width: 100%%; }
  .mcdx-menu-auto.menu-aperto { background: var(--sfondo, #fff) !important; color: var(--testo, #141414) !important; }
  .mcdx-menu-auto.menu-aperto nav { display: block; }
  .mcdx-menu-auto nav ul { display: flex; flex-direction: column; gap: 0; margin: 0; padding: 0 0 .75rem; list-style: none; }
  .mcdx-menu-auto nav a { display: block; padding: .7rem 0; color: inherit !important; border-top: 1px solid color-mix(in srgb, currentColor 15%%, transparent); }
  .mcdx-menu-auto.menu-aperto .mcdx-marchio, .mcdx-menu-auto.menu-aperto .mcdx-marchio * { color: inherit; }
}
""" % (self.nome, self.slug))
        # file del template (css, js, immagini, font)
        for d in os.listdir(self.src):
            p = os.path.join(self.src, d)
            if os.path.isdir(p):
                shutil.copytree(p, os.path.join(o, d), dirs_exist_ok=True)
            elif not d.endswith((".html", ".md")) and d not in ("LICENSE",):
                shutil.copyfile(p, os.path.join(o, d))
        palette, famiglie = self.stili_modificabili()
        impost = {"appearanceTools": False, "layout": {}, "spacing": {"blockGap": None},
                  "color": {"defaultPalette": False, "defaultGradients": False, "defaultDuotone": False, "custom": True, "palette": palette},
                  "typography": {"defaultFontSizes": False, "fontFamilies": famiglie}}
        parti = [{"name": "header", "title": "Intestazione", "area": "header"}, {"name": "footer", "title": "Piè di pagina", "area": "footer"}]
        if self.sidebar is not None:
            parti.append({"name": "sidebar", "title": "Barra laterale", "area": "uncategorized"})
        json.dump({"$schema": "https://schemas.wp.org/trunk/theme.json", "version": 3, "settings": impost, "styles": {},
                   "customTemplates": [{"name": "page-" + ph.slugify(n), "title": "Template: " + n, "postTypes": ["page"]} for n in pagine]
                   + [{"name": "single-" + ph.slugify(n), "title": (self.tipo["singolare"] if self.tipo else "Articolo") + ": " + n, "postTypes": [self.pt]} for n in self.varianti],
                   "templateParts": parti},
                  open(os.path.join(o, "theme.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        self.palette, self.famiglie = palette, famiglie
        php_stili = "\n".join("    wp_enqueue_style('mcdx-%d', %s, [], %s);" % (i, php_url(u), php_ver(u)) for i, u in enumerate(self.stili) if u)
        php_script = "\n".join("    wp_enqueue_script('mcdx-s%d', %s, [], %s, true);" % (i, php_url(u), php_ver(u)) for i, u in enumerate(self.script) if u)
        if getattr(self, "moduli", None):
            php_script += ("\n});\nadd_filter('script_loader_tag', function ($tag, $handle) {\n"
                           "    if (in_array($handle, [%s], true)) $tag = str_replace('<script ', '<script type=\"module\" ', $tag);\n"
                           "    return $tag;\n}, 10, 2);\nadd_action('wp_enqueue_scripts', function () {") % ", ".join("'mcdx-s%d'" % i for i in sorted(self.moduli))
        acf = []
        for tipo, campi in self.acf.items():
            def campo_acf(k, v):
                eti, t, extra = v if isinstance(v, tuple) else (v, "text", {})
                return "            ['key' => 'field_mcdx_%s_%s', 'label' => %s, 'name' => '%s', 'type' => '%s', 'allow_in_bindings' => 1%s]" % (
                    tipo, k, php_str(eti), k, t, "".join(", '%s' => %s" % (a, php_val(b)) for a, b in extra.items()))
            fields = ",\n".join(campo_acf(k, v) for k, v in campi.items())
            acf.append("""    acf_add_local_field_group([
        'key' => 'group_mcdx_%s', 'title' => 'Campi del tema', 'position' => 'acf_after_title',
        'location' => [[['param' => 'post_type', 'operator' => '==', 'value' => '%s']]],
        'fields' => [
%s
        ],
    ]);""" % (tipo, self.pt if tipo == "post" else tipo, fields))
        menu = self.menu_classi or {}
        open(os.path.join(o, "functions.php"), "w", encoding="utf-8").write(FUNCTIONS % {
            "stili": php_stili, "editor": "[" + ", ".join(php_str(u.replace("{{tema}}/", "")) for u in self.stili if u) + ", 'style.css']", "script": php_script, "acf": "\n".join(acf), "corpo": php_str(corpo_cls),
            "tassonomie": "\n".join(
                "    register_taxonomy(%s, MCDX_TIPO ?: 'post', ['labels' => ['name' => %s, 'singular_name' => %s, 'menu_name' => %s], 'public' => true, 'hierarchical' => false,"
                " 'show_in_rest' => true, 'show_admin_column' => true, 'sort' => true, 'rewrite' => ['slug' => %s]]);"
                % (php_str(t), php_str(pl), php_str(si), php_str(pl), php_str(sl)) for t, (pl, si, sl) in self.tassonomie.items()),
            "slug": self.slug, "opzioni": php_val(self.opzioni), "tipo": php_val(self.tipo or {}), "per_pagina": self.per_pagina,
            "icone": php_val(self.icone), "regolazioni": php_val({r["chiave"]: r for r in self.regolazioni}),
            "contenitore": php_str(self.contenitore())})
        os.makedirs(os.path.join(o, "assets"), exist_ok=True)
        open(os.path.join(o, "assets", "mcdx-blocchi.js"), "w", encoding="utf-8").write(BLOCCHI_JS)
        self.builder(corpo_cls)
        # i segnaposto {{tema}} nei template e nelle parti: l'indirizzo del tema lo mette il blocco (PHP)
        self.contenuti["tipo"] = self.pt
        json.dump(self.contenuti, open(os.path.join(os.path.dirname(o.rstrip("/")), "contenuti-wp.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open(os.path.join(os.path.dirname(o.rstrip("/")), "installa-wp.php"), "w", encoding="utf-8").write(INSTALLA % {"slug": self.slug})
        if getattr(self, "menu_auto", False):   # menu del telefono aggiunto da MCDX: apre e chiude
            open(os.path.join(o, "functions.php"), "a", encoding="utf-8").write("""
// ---- menu sul telefono aggiunto da MCDX (il template non ne aveva uno)
add_action('wp_footer', function () {
    echo '<script>document.addEventListener("click",function(e){var b=e.target.closest(".mcdx-menu-auto .mcdx-menu-apri");if(!b)return;'
       . 'var h=b.closest(".mcdx-menu-auto"),a=h.classList.toggle("menu-aperto");b.setAttribute("aria-expanded",a?"true":"false")});</script>';
});
""")
        # immagine d'anteprima in Aspetto → Temi
        self.anteprima = mcdx_anteprima.crea(self.src, o, {c["slug"]: c["color"] for c in (getattr(self, "palette", None) or []) if c.get("slug")})
        z = os.path.join(os.path.dirname(o.rstrip("/")), self.slug + ".zip")
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for d, _dirs, fs in os.walk(o):
                for f in fs:
                    p = os.path.join(d, f)
                    zf.write(p, os.path.join(self.slug, os.path.relpath(p, o)))
        return z


def cartella_builder():
    """MCDX Pages (PHP e blocchi di Gutenberg): dal repository (builder/) o estratto da mcdx (MCDX_BUILDER_DIR)"""
    qui = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get("MCDX_BUILDER_DIR", ""), os.path.join(qui, "builder"), os.path.join(qui, "..", "builder")):
        if d and os.path.isfile(os.path.join(d, "blocchi.js")) and os.path.isdir(os.path.join(d, "php")):
            return d
    return None


def classi_testo(src):
    """classi del testo dell'articolo marcato (data-mcdx="testo"), senza quelle di margini e larghezza"""
    for f in sorted(os.listdir(src)):
        if not f.endswith(".html") or f.endswith(".anteprima.html"):
            continue
        t = open(os.path.join(src, f), encoding="utf-8", errors="replace").read()
        m = re.search(r'<[a-z]+[^>]*data-mcdx="testo"[^>]*>', t)
        if not m:
            continue
        c = re.search(r'class="([^"]*)"', m.group(0))
        if not c:
            return ""
        tieni = [x for x in c.group(1).split() if not re.match(r"^([a-z0-9]+:)*(-?m[trblxyse]?-|mx-auto|max-w-|w-|p[trblxyse]?-|col-|offset-|container|row|order-)", x)]
        return " ".join(tieni)
    return ""


def colori_sfondo(src, stili, palette=None):
    """colori per gli sfondi delle sezioni: le variabili --color-* del template (Tailwind 4, Bootstrap…), senza le scale
    di sfumature (red-50…), poi la tavolozza del tema; bianco e nero sempre"""
    out, visti = [], set()
    def metti(nome, c):
        c = c.lower()
        if re.fullmatch(r"#[0-9a-f]{3}", c):
            c = "#" + "".join(ch * 2 for ch in c[1:])
        if c in visti or len(out) >= 12:
            return
        visti.add(c); out.append([nome, c])
    for u in stili or []:
        if not u or re.match(r"^(https?:)?//", u):
            continue
        f = os.path.join(src, u.replace("{{tema}}/", "").lstrip("/").split("?")[0])
        try:
            css = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for nome, c in re.findall(r"--(?:color|bs)-([a-z][\w-]*?)\s*:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", css):
            if re.search(r"-\d{2,3}$|-rgb$|ring|shadow|border|focus|tw-", nome):
                continue
            metti(nome.replace("-", " ").capitalize(), c)
    for x in palette or []:
        if isinstance(x, dict) and x.get("color") and not re.search(r"ring|shadow|border|focus|tw-|btn", x.get("slug", "")):
            metti(x.get("name") or x["color"], x["color"])
    metti("Bianco", "#ffffff"); metti("Nero", "#000000")
    return out


def _builder(self, corpo_cls):
    """MCDX Pages: i mattoni ricavati dal template, i blocchi di Gutenberg e il loro rendering sul sito"""
    import mcdx_mattoni
    b = cartella_builder()
    o = self.out
    if b is None:
        print("  (MCDX Pages non incluso: manca la cartella builder/)")
        self.mattoni = []
        return
    det = {}
    dati = {"versione": 1, "mattoni": mcdx_mattoni.estrai(self.src, det) + mcdx_mattoni.MATTONI_BASE}
    self.mattoni = dati["mattoni"]
    dati["colori"] = colori_sfondo(self.src, self.stili, getattr(self, "palette", None))
    # il mattone «Testo» con lo stile dei testi degli articoli del template (titoli, liste, citazioni…)
    cls_testo = classi_testo(self.src)
    # dentro il contenitore del template (se c'è): il testo parte allineato alle altre sezioni invece di stare centrato
    cont = any(x.find(class_="contenitore") for x in self.pagine.values())
    for m in self.mattoni:
        if m["id"] == "testo" and (cls_testo or cont):
            h = '<div class="mcdx-testo-semplice%s">{{{testo}}}</div>' % (" " + cls_testo if cls_testo else "")
            m["html"] = '<div class="contenitore mcdx-testo-contenitore">%s</div>' % h if cont else h
    # pagine del template fatte tutte di mattoni (la home, le pagine interne): si aprono già composte di sezioni
    # (blocchi «Sezioni del sito»), invece che vuote. Le pagine con sezioni che non sono mattoni restano di blocchi.
    per_id = {m["id"]: m for m in self.mattoni}
    for pg in self.contenuti["pagine"]:
        src = pg.pop("sorgente", None)
        ids = det.get("composizioni", {}).get(src) or []
        if not src or not ids or src in det.get("incomplete", set()):
            continue
        # anche una pagina «speciale» (struttura diversa dalle interne), se è fatta tutta di mattoni:
        # le sue sezioni si modificano come le altre invece di restare in un modello fisso
        # i testi e le immagini di QUESTA pagina (non quelli della prima pagina dove compare il mattone)
        vp = det.get("valori", {}).get(src) or []
        pg["builder"] = {"content": [{"type": i, "props": dict(per_id[i].get("predefiniti", {}), **(vp[k] if k < len(vp) else {}), id="%s-%d" % (i, k + 1))}
                                     for k, i in enumerate(ids)], "root": {"props": {}}}
        pg["modello"] = "page-builder"
        pg["contenuto"] = ""
    d = os.path.join(o, "builder")
    os.makedirs(os.path.join(d, "lingue"), exist_ok=True)
    json.dump(dati, open(os.path.join(d, "mattoni.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for f in ("motore.php", "builder-wp.php", "blocchi-wp.php", "aspetto-wp.php", "admin-wp.php"):
        shutil.copyfile(os.path.join(b, "php", f), os.path.join(d, f))
    shutil.copyfile(os.path.join(b, "blocchi.js"), os.path.join(d, "blocchi.js"))   # i mattoni come blocchi di Gutenberg
    if os.path.isdir(os.path.join(b, "fonts")):   # Questrial per l'amministrazione in stile Mood
        shutil.copytree(os.path.join(b, "fonts"), os.path.join(d, "fonts"), dirs_exist_ok=True)
    for f in os.listdir(os.path.join(b, "lingue")):
        shutil.copyfile(os.path.join(b, "lingue", f), os.path.join(d, "lingue", f))
    h = hashlib.sha1()
    for f in ("blocchi.js",) + tuple("php/" + x for x in sorted(os.listdir(os.path.join(b, "php")))):
        h.update(open(os.path.join(b, f), "rb").read())
    ver = h.hexdigest()[:8]
    open(os.path.join(o, "functions.php"), "a", encoding="utf-8").write("""
// ---- MCDX Pages: pagine composte con i mattoni del template (blocchi «Sezioni del sito» in Gutenberg)
define('MCDX_BUILDER_VERSIONE', '%s');
require get_theme_file_path('builder/blocchi-wp.php');   // carica anche builder-wp.php
require get_theme_file_path('builder/aspetto-wp.php');   // Aspetto → Aspetto MCDX: colori, font e forme con l'anteprima
require get_theme_file_path('builder/admin-wp.php');     // bacheca, accesso e menu con l'identità del sito
""" % ver)
    open(os.path.join(o, "templates", "page-builder.html"), "w", encoding="utf-8").write(
        '<!-- wp:template-part {"slug":"header","tagName":"div"} /-->\n<!-- wp:post-content {"className":"mcdx-pagina-composta"} /-->\n'
        '<!-- wp:template-part {"slug":"footer","tagName":"div"} /-->\n')
    tj = json.load(open(os.path.join(o, "theme.json"), encoding="utf-8"))
    tj["customTemplates"].append({"name": "page-builder", "title": "Pagina a sezioni (tutta larghezza)", "postTypes": ["page"]})
    json.dump(tj, open(os.path.join(o, "theme.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(o, "style.css"), "a", encoding="utf-8").write("""
/* MCDX Pages */
.mcdx-pagina-composta { display: contents; }
.mcdx-colonna { max-width: 760px; margin-inline: auto; padding-inline: 1rem; }
.mcdx-esterno { max-width: 760px; margin: 1.5rem auto; padding: 1.5rem; border: 1px solid rgba(0,0,0,.15); border-radius: 6px; text-align: center; font-size: .95rem; }
.mcdx-esterno button { margin-top: .75rem; padding: .5em 1.1em; border: 1px solid currentColor; border-radius: 4px; background: transparent; color: inherit; cursor: pointer; }
""" + mcdx_mattoni.CSS_SITO)


INVOLUCRI = [" > :where(.wp-block-template-part) > ", " > :where(.wp-block-query) > :where(.wp-block-post-template) > :where(.wp-block-post) > "]


def figli_diretti(sel):
    """«.row > *» vale anche quando tra i due c'è un contenitore di WordPress (parte del modello, ciclo degli articoli)"""
    sel = re.sub(r"/\*.*?\*/", "", sel, flags=re.S)   # i commenti possono contenere «>» (es. «<html>»)
    testa = sel[:len(sel) - len(sel.lstrip())]
    corpo = sel.strip()
    if ">" not in corpo or corpo.startswith("@") or "wp-block" in corpo:
        return sel
    pezzi, prof, cur = [], 0, ""
    for ch in corpo:   # virgole fuori dalle parentesi
        prof += (ch in "([") - (ch in ")]")
        if ch == "," and prof == 0:
            pezzi.append(cur); cur = ""
        else:
            cur += ch
    pezzi.append(cur)
    extra = []
    for p in pezzi:
        p = p.strip()
        pos = [m.start() for m in re.finditer(r"\s*>\s*", p) if "(" not in p[:m.start()] or p[:m.start()].count("(") == p[:m.start()].count(")")]
        for i in pos:
            m = re.match(r"\s*>\s*", p[i:])
            for inv in INVOLUCRI:
                extra.append(p[:i] + inv + p[i + m.end():])
    return testa + ", ".join([x.strip() for x in pezzi] + extra) if extra else sel


Tema.builder = _builder


def php_val(v):
    """valore Python → letterale PHP"""
    if isinstance(v, dict):
        return "[" + ", ".join("%s => %s" % (php_str(k), php_val(x)) for k, x in v.items()) + "]"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(php_val(x) for x in v) + "]"
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    return php_str(v)


def php_str(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"


def php_url(u):
    if re.match(r"^(https?:)?//", u):
        return php_str(u)
    return "get_theme_file_uri(%s)" % php_str(u.replace("{{tema}}/", ""))


def php_ver(u):
    """versione del file del tema per la cache (browser, Cloudflare): cambia quando il file cambia"""
    if re.match(r"^(https?:)?//", u):
        return "null"
    f = php_str(u.replace("{{tema}}/", "").split("?")[0])
    return "(file_exists(get_theme_file_path(%s)) ? (string) filemtime(get_theme_file_path(%s)) : null)" % (f, f)


FUNCTIONS = r"""<?php
// Generato da MCDX Sites (mcdx sites template --wordpress) – https://mcdx.dev · Licenza MIT
if (!defined('ABSPATH')) exit;
define('MCDX_PER_PAGINA', %(per_pagina)d);   // articoli per pagina quando l'elenco ha più cicli (0: Impostazioni → Lettura)
define('MCDX_TIPO_DATI', %(tipo)s);   // tipo di contenuto delle voci (vuoto: gli articoli)
define('MCDX_TIPO', MCDX_TIPO_DATI['slug'] ?? '');

add_action('after_setup_theme', function () {
    add_theme_support('title-tag');
    add_theme_support('post-thumbnails');
    add_theme_support('disable-layout-styles');   // nessuno stile di impaginazione dei blocchi: comanda il CSS del template
    remove_action('wp_head', 'print_emoji_detection_script', 7);
    remove_action('wp_print_styles', 'print_emoji_styles');
    register_nav_menus(['principale' => 'Menu principale', 'piede' => 'Piè di pagina']);
    add_theme_support('custom-logo');
    add_theme_support('editor-styles');   // nell'editor la stessa grafica del sito
    add_editor_style(%(editor)s);
});

add_action('wp_enqueue_scripts', function () {
%(stili)s
    wp_enqueue_style('mcdx-tema', get_stylesheet_uri(), [], (string) @filemtime(get_stylesheet_directory() . '/style.css'));
%(script)s
    // gli stili dei blocchi di WordPress cambierebbero la grafica del template
    foreach (['wp-block-library', 'wp-block-library-theme', 'global-styles', 'classic-theme-styles', 'core-block-supports'] as $h) wp_dequeue_style($h);
}, 20);

add_filter('should_load_separate_core_block_assets', '__return_false');   // un solo foglio dei blocchi, tolto qui sopra
function mcdx_togli_stili_blocchi() {   // anche i fogli dei singoli blocchi, aggiunti mentre la pagina si compone
    global $wp_styles;
    if (empty($wp_styles)) return;
    foreach ((array) $wp_styles->queue as $h) {
        if (preg_match('/^(wp-block-(?!template-skip-link)|global-styles|classic-theme-styles|core-block-supports)/', $h)) wp_dequeue_style($h);
    }
}
add_action('wp_print_styles', 'mcdx_togli_stili_blocchi', 0);
add_action('wp_print_footer_scripts', 'mcdx_togli_stili_blocchi', 0);
add_filter('body_class', function ($c) { return array_merge($c, array_filter(explode(' ', %(corpo)s))); });

// tipo di contenuto delle voci (data-mcdx-tipo nel template): menu proprio nella bacheca, categorie, «In evidenza»
if (MCDX_TIPO) {
    add_action('init', function () {
        $s = MCDX_TIPO_DATI['singolare']; $p = MCDX_TIPO_DATI['plurale']; $m = function_exists('mb_strtolower') ? 'mb_strtolower' : 'strtolower';
        register_post_type(MCDX_TIPO, [
            'labels' => ['name' => $p, 'singular_name' => $s, 'menu_name' => $p, 'all_items' => $p, 'add_new' => 'Aggiungi',
                         'add_new_item' => 'Aggiungi ' . $m($s), 'edit_item' => 'Modifica ' . $m($s), 'new_item' => $s, 'view_item' => 'Vedi ' . $m($s),
                         'search_items' => 'Cerca', 'not_found' => 'Nessun risultato', 'not_found_in_trash' => 'Nessun risultato nel cestino'],
            'public' => true, 'show_in_rest' => true, 'menu_position' => 5, 'menu_icon' => 'dashicons-format-aside', 'has_archive' => false,
            'supports' => ['title', 'editor', 'excerpt', 'thumbnail', 'author', 'revisions', 'custom-fields'],
            'taxonomies' => ['category'], 'rewrite' => ['slug' => MCDX_TIPO_DATI['indirizzo'], 'with_front' => false],
        ]);
    }, 5);
    // elenchi del sito (home del blog, categorie, autori, date, feed, ricerca): le voci al posto degli articoli
    add_action('pre_get_posts', function ($q) {
        if (is_admin() || !$q->is_main_query() || $q->get('post_type')) return;
        if ($q->is_home() || $q->is_category() || $q->is_tag() || $q->is_tax() || $q->is_author() || $q->is_date() || $q->is_feed()) $q->set('post_type', MCDX_TIPO);
        elseif ($q->is_search()) $q->set('post_type', [MCDX_TIPO, 'page']);
    });
    // «In evidenza» (fissati in alto): WordPress lo offre solo per gli articoli, qui una casella nella barra laterale
    add_action('add_meta_boxes_' . MCDX_TIPO, function () {
        add_meta_box('mcdx-evidenza', 'In evidenza', function ($post) {
            wp_nonce_field('mcdx-evidenza', 'mcdx_evidenza_nonce');
            echo '<label><input type="checkbox" name="mcdx_evidenza" value="1"' . checked(is_sticky($post->ID), true, false) . '> Mostra in evidenza</label>';
        }, null, 'side');
    });
    add_action('save_post_' . MCDX_TIPO, function ($id) {
        if (!isset($_POST['mcdx_evidenza_nonce']) || !wp_verify_nonce($_POST['mcdx_evidenza_nonce'], 'mcdx-evidenza') || wp_is_post_revision($id)) return;
        if (!empty($_POST['mcdx_evidenza'])) stick_post($id); else unstick_post($id);
    });
}

// tassonomie del template (regia, attori…): pagine d'archivio proprie, ordine dei termini come inserito
add_action('init', function () {
%(tassonomie)s
});

// campi delle voci fuori dal testo (sottotitolo…): ACF, collegati ai blocchi
add_action('acf/init', function () {
    if (!function_exists('acf_add_local_field_group')) return;
%(acf)s
});

// ---- blocchi del tema: parti del template con i dati di WordPress, menu con le classi del template
function mcdx_valore($chiave, $post) {
    $chiave = trim($chiave);
    if (strpos($chiave, 'menu:') === 0) {
        $p = explode('|', substr($chiave, 5));
        return mcdx_menu(['luogo' => $p[0], 'ul' => $p[1] ?? '', 'li' => $p[2] ?? '', 'a' => $p[3] ?? '']);
    }
    if (strpos($chiave, 'categorie:') === 0) {   // categorie:<colonna>:<colonne>|classe li|classe a
        $p = explode('|', substr($chiave, 10));
        list($col, $n) = array_map('intval', explode(':', $p[0]) + [0, 1]);
        $cat = get_categories(['hide_empty' => true]);
        $per = max(1, (int) ceil(count($cat) / max(1, $n)));
        $out = '';
        foreach (array_slice($cat, $col * $per, $per) as $c) {
            $qui = is_category($c->term_id) ? ' aria-current="page"' : '';
            $n = ($p[3] ?? '') === 'conteggio' ? ' <small>' . (int) $c->count . '</small>' : '';
            $out .= '<li class="' . esc_attr($p[1] ?? '') . '"><a class="' . esc_attr($p[2] ?? '') . '"' . $qui . ' href="' . esc_url(get_category_link($c)) . '">' . esc_html($c->name) . $n . '</a></li>';
        }
        return $out;
    }
    if (strpos($chiave, 'pagine|') === 0) {   // paginazione numerata con le classi del template
        $p = array_pad(explode('|', $chiave), 11, '');
        list(, $li, $a, $lia, $aa, $lip, $ap, $tp, $lin, $an, $tn) = $p;
        $tot = (int) $GLOBALS['wp_query']->max_num_pages;
        $cur = max(1, (int) get_query_var('paged'));
        $voce = function ($cli, $ca, $href, $testo, $off = false) {
            return '<li class="' . esc_attr(trim($cli . ($off ? ' disabled' : ''))) . '"><a class="' . esc_attr($ca) . '" href="' . esc_url($off ? '#' : $href) . '"'
                . ($off ? ' tabindex="-1" aria-disabled="true"' : '') . '>' . esc_html($testo) . '</a></li>';
        };
        $out = $voce($lip, $ap, get_pagenum_link($cur - 1), $tp, $cur <= 1);
        $pagine = $tot <= 7 ? range(1, $tot) : array_values(array_unique(array_filter([1, $cur - 1, $cur, $cur + 1, $tot], function ($n) use ($tot) { return $n >= 1 && $n <= $tot; })));
        $prima = 0;
        foreach ($pagine as $n) {
            if ($prima && $n > $prima + 1) $out .= $voce($li, $a, '#', '…', true);
            $out .= $n === $cur
                ? '<li class="' . esc_attr($lia) . '" aria-current="page"><a class="' . esc_attr($aa) . '" href="' . esc_url(get_pagenum_link($n)) . '">' . $n . '</a></li>'
                : $voce($li, $a, get_pagenum_link($n), (string) $n);
            $prima = $n;
        }
        return $out . $voce($lin, $an, get_pagenum_link($cur + 1), $tn, $cur >= $tot);
    }
    if (strpos($chiave, 'opzione:') === 0) {
        $k = substr($chiave, 8);
        $v = mcdx_opzione($k);
        if ($k === 'copyright') return wp_kses_post(str_replace('{anno}', date('Y'), $v));
        return strpos($k, 'social_') === 0 ? esc_url($v) : esc_html($v);
    }
    $fallback = '';
    if ($chiave === 'voto') {
        $v = $post ? (float) str_replace(',', '.', (string) mcdx_campo('voto', $post)) : 0;
        if ($v <= 0) return '';
        $v = max(0, min(5, round($v * 2) / 2)); $pi = (int) floor($v); $me = ($v - $pi) >= .5;
        $st = str_repeat('★', $pi) . ($me ? '½' : '') . str_repeat('☆', 5 - $pi - ($me ? 1 : 0));
        $n = str_replace('.', ',', (string) $v);
        return '<span aria-hidden="true">' . $st . '</span><span class="solo-lettori">Voto: </span><span class="mf-n">' . esc_html($n) . '/5</span>';
    }
    if (strpos($chiave, 'tax:') === 0) {   // tax:<tassonomia>|link|<quanti>|<classe a>  oppure  tax:<tassonomia>|testo|<quanti>
        $p = explode('|', substr($chiave, 4));
        if (!$post || !taxonomy_exists($p[0])) return '';
        $t = wp_get_object_terms($post->ID, $p[0], ['orderby' => 'term_order']);
        if (!$t || is_wp_error($t)) return '';
        if ((int) ($p[2] ?? 0) > 0) $t = array_slice($t, 0, (int) $p[2]);
        $o = [];
        foreach ($t as $x) $o[] = ($p[1] ?? '') === 'link' ? '<a' . (($p[3] ?? '') !== '' ? ' class="' . esc_attr($p[3]) . '"' : '') . ' href="' . esc_url(get_term_link($x)) . '">' . esc_html($x->name) . '</a>' : esc_html($x->name);
        return implode(', ', $o);
    }
    if (strpos($chiave, 'video_id:') === 0) return esc_attr(mcdx_youtube_id(mcdx_campo(substr($chiave, 9), $post)));
    if (strpos($chiave, 'video_copertina:') === 0) {
        $u = $post ? mcdx_youtube_copertina(mcdx_youtube_id(mcdx_campo(substr($chiave, 16), $post)), $post->ID) : '';
        if (!$u && $post) $u = get_the_post_thumbnail_url($post, 'large');
        return esc_url((string) $u);
    }
    if ($chiave === 'url_enc') return $post ? rawurlencode(get_permalink($post)) : '';
    if ($chiave === 'condividi_testo_enc') {
        if (!$post) return '';
        $a = mcdx_campo('anno', $post);
        return rawurlencode(wp_strip_all_tags(get_the_title($post)) . ($a ? ' (' . $a . ')' : '') . ' – ' . get_bloginfo('name'));
    }
    if (strpos($chiave, 'archivio_tipo') === 0) {
        $d = explode('|', $chiave, 2)[1] ?? '';
        $o = get_queried_object();
        if (!is_category() && $o instanceof WP_Term && ($tx = get_taxonomy($o->taxonomy))) return esc_html($tx->labels->singular_name);
        return esc_html($d);
    }
    if (strpos($chiave, '|') !== false) list($chiave, $fallback) = explode('|', $chiave, 2);
    switch ($chiave) {
        case 'tema': return get_theme_file_uri();
        case 'home': return home_url('/');
        case 'sito': return esc_html(get_bloginfo('name'));
        case 'anno': return date('Y');
        case 'ricerca': return esc_attr(get_search_query());
        case 'logo':
            $id = mcdx_logo_id();
            if ($id) return wp_get_attachment_image($id, 'full', false, ['class' => 'mcdx-logo', 'alt' => get_bloginfo('name'), 'loading' => false, 'fetchpriority' => 'high']);
            $m = function_exists('mcdx_opzione') ? trim((string) mcdx_opzione('marchio')) : '';
            return $m !== '' ? wp_kses_post($m) : esc_html(get_bloginfo('name'));
        case 'logo_url':
            $id = mcdx_logo_id();
            if ($id) return esc_url(wp_get_attachment_image_url($id, 'full'));
            return esc_url(preg_match('#^(https?:)?//#', $fallback) ? $fallback : get_theme_file_uri($fallback));
        case 'titolo': return $post ? esc_html(get_the_title($post)) : '';
        case 'link': return $post ? esc_url(get_permalink($post)) : '#';
        case 'data': return $post ? esc_html(get_the_date('', $post)) : '';
        case 'data_iso': return $post ? esc_attr(get_the_date('Y-m-d', $post)) : '';
        case 'riassunto':   // nella pagina dell'articolo solo il riassunto scritto a mano (quello automatico ripete l'inizio del testo)
            if (!$post) return '';
            if (is_singular() && get_queried_object_id() === (int) $post->ID) return esc_html(trim((string) $post->post_excerpt));
            return esc_html(get_the_excerpt($post));
        case 'autore': return $post ? esc_html(get_the_author_meta('display_name', $post->post_author)) : '';
        case 'autore_link': return $post ? esc_url(get_author_posts_url($post->post_author)) : '#';
        case 'immagine':
            $u = $post ? get_the_post_thumbnail_url($post, 'full') : '';
            if (!$u && $fallback) $u = preg_match('#^(https?:)?//#', $fallback) ? $fallback : get_theme_file_uri($fallback);
            return esc_url($u);
        case 'immagine_alt': return $post ? esc_attr(get_post_meta(get_post_thumbnail_id($post), '_wp_attachment_image_alt', true)) : '';
        case 'categoria':
        case 'categoria_link':
            $t = $post ? get_the_category($post->ID) : [];
            if (!$t) return '';
            return $chiave === 'categoria' ? esc_html($t[0]->name) : esc_url(get_category_link($t[0]));
        case 'lettura':
            return $post ? max(1, (int) round(str_word_count(wp_strip_all_tags($post->post_content)) / 200)) . ' min' : '';
        case 'archivio':
            if (is_search()) return esc_html(sprintf('Risultati per «%%s»', get_search_query()));
            return esc_html(wp_strip_all_tags(get_the_archive_title()));
        case 'archivio_descrizione':
            if (is_search()) { global $wp_query; return esc_html(sprintf(_n('%%d risultato', '%%d risultati', $wp_query->found_posts), $wp_query->found_posts)); }
            return esc_html(wp_strip_all_tags(get_the_archive_description()));
        case 'pagine_piu': return $GLOBALS['wp_query']->max_num_pages > 1 ? '1' : '';
        case 'pagina_successiva':
            $l = get_next_posts_page_link();
            return $l ? esc_url($l) : '';
    }
    if (strpos($chiave, 'campo:') === 0) {
        $k = substr($chiave, 6);
        $v = $post ? (function_exists('get_field') ? get_field($k, $post->ID) : get_post_meta($post->ID, $k, true)) : '';
        return esc_html(is_scalar($v) ? (string) $v : '');
    }
    return '';
}

function mcdx_campo($k, $post) {
    if (!$post) return '';
    $v = function_exists('get_field') ? get_field($k, $post->ID) : get_post_meta($post->ID, $k, true);
    return is_scalar($v) ? trim((string) $v) : '';
}

function mcdx_youtube_id($u) {
    return preg_match('~(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/))([A-Za-z0-9_-]{6,20})~', (string) $u, $m) ? $m[1] : '';
}

// copertina del video copiata una volta nella libreria: nessuna richiesta a YouTube dalla pagina prima del clic
function mcdx_youtube_copertina($id, $post_id) {
    if (!$id) return '';
    $att = (int) get_post_meta($post_id, '_mcdx_yt_' . $id, true);
    if (!$att) {
        require_once ABSPATH . 'wp-admin/includes/media.php';
        require_once ABSPATH . 'wp-admin/includes/file.php';
        require_once ABSPATH . 'wp-admin/includes/image.php';
        $r = media_sideload_image('https://i.ytimg.com/vi/' . $id . '/hqdefault.jpg', $post_id, 'Copertina del video', 'id');
        if (is_wp_error($r)) return '';
        $att = (int) $r;
        update_post_meta($post_id, '_mcdx_yt_' . $id, $att);
    }
    return (string) wp_get_attachment_image_url($att, 'large');
}

function mcdx_video_facciata($id, $post_id, $titolo) {   // autonomo: funziona anche senza lo script del template
    $img = mcdx_youtube_copertina($id, $post_id);
    $avvia = "(function(b){var c=b.closest('.mcdx-video-cornice'),f=document.createElement('iframe');f.src=c.getAttribute('data-src');"
        . "f.title=c.getAttribute('data-titolo')||'Video';f.allow='autoplay; fullscreen; picture-in-picture';f.setAttribute('allowfullscreen','');c.replaceChildren(f);f.focus();})(this)";
    return '<figure class="mcdx-video"><div class="mcdx-video-cornice" data-src="https://www.youtube-nocookie.com/embed/' . esc_attr($id) . '?autoplay=1&amp;rel=0" data-titolo="' . esc_attr($titolo ?: 'Video') . '">'
        . ($img ? '<img src="' . esc_url($img) . '" alt="" loading="lazy">' : '')
        . '<button class="mcdx-video-avvia" type="button" onclick="' . esc_attr($avvia) . '" aria-label="' . esc_attr($titolo ? 'Guarda il video: ' . $titolo : 'Guarda il video') . '"><span></span></button>'
        . '<p class="mcdx-video-avviso">Il video è su YouTube: parte solo se premi play, prima non viene caricato nulla.</p></div></figure>';
}

// video di YouTube nel testo (blocco Incorpora): lo stesso video a clic
add_filter('render_block_core/embed', function ($html, $b) {
    $id = mcdx_youtube_id($b['attrs']['url'] ?? '');
    return $id ? mcdx_video_facciata($id, get_the_ID(), wp_strip_all_tags($b['attrs']['caption'] ?? '')) : $html;
}, 10, 2);

add_filter('get_the_archive_title_prefix', '__return_empty_string');

function mcdx_parte($attrs, $content, $block) {
    $id = isset($block->context['postId']) ? $block->context['postId'] : get_the_ID();
    $post = $id ? get_post($id) : null;
    if (!$post && (is_singular() || in_the_loop())) $post = get_post();
    $html = isset($attrs['html']) ? $attrs['html'] : '';
    if (strpos($html, '{{pagina_successiva}}') !== false && max(1, (int) get_query_var('paged')) >= (int) $GLOBALS['wp_query']->max_num_pages) return '';
    return mcdx_sostituisci($html, $post);
}

function mcdx_sostituisci($html, $post) {
    // {{se:chiave}}…{{/se}}: la parte compare solo se il valore c'è (es. un social impostato)
    do {   // dall'interno verso l'esterno: le condizioni possono essere annidate
        $html = preg_replace_callback('/\{\{se:([^}]+)\}\}((?:(?!\{\{se:).)*?)\{\{\/se\}\}/s', function ($m) use ($post) {
            $v = trim(mcdx_valore($m[1], $post));
            return ($v === '' || $v === '#') ? '' : $m[2];
        }, $html, -1, $n);
    } while ($n);
    return preg_replace_callback('/\{\{([^}]+)\}\}/', function ($m) use ($post) { return mcdx_valore($m[1], $post); }, $html);
}

// opzioni della voce in Aspetto → Menu: "Apri il link in una nuova scheda", relazione (XFN), attributo title
function mcdx_menu_link($v) {
    $rel = trim((string) ($v->xfn ?? ''));
    $h = '';
    if (($v->target ?? '') === '_blank') { $h .= ' target="_blank"'; $rel = trim($rel . ' noopener'); }
    if ($rel !== '') $h .= ' rel="' . esc_attr($rel) . '"';
    if (trim((string) ($v->attr_title ?? '')) !== '') $h .= ' title="' . esc_attr($v->attr_title) . '"';
    return $h;
}

function mcdx_menu($attrs) {
    $luogo = isset($attrs['luogo']) ? $attrs['luogo'] : 'principale';
    $loc = get_nav_menu_locations();
    $voci = !empty($loc[$luogo]) ? wp_get_nav_menu_items($loc[$luogo]) : [];
    $qui = trailingslashit(home_url(add_query_arg([], $GLOBALS['wp']->request ?? '')));
    $c = function ($v) { $v = trim((string) $v); return $v === '' ? '' : ' class="' . esc_attr($v) . '"'; };
    // voci con sottomenu (Aspetto → Menu, voci spostate a destra): un <ul class="mcdx-sottomenu"> dentro la voce
    $figli = [];
    foreach ($voci ?: [] as $v) $figli[(int) $v->menu_item_parent][] = $v;
    $voce = function ($v, $liv) use (&$voce, $figli, $qui, $c, $attrs) {
        $sotto = $liv < 3 ? ($figli[(int) $v->ID] ?? []) : [];
        $att = trailingslashit($v->url) === $qui;
        $h = '';
        foreach ($sotto as $f) { list($hf, $af) = $voce($f, $liv + 1); $h .= $hf; $att = $att || $af; }
        $li = trim(($liv === 0 ? ($attrs['li'] ?? '') : '') . ($sotto ? ' mcdx-ha-sottomenu' : ''));
        $a = $liv === 0 ? ($attrs['a'] ?? '') : '';
        $qui_v = trailingslashit($v->url) === $qui;
        $out = '<li' . $c($li) . '><a' . $c($a . ($att && $liv === 0 ? ' active' : '')) . ($qui_v ? ' aria-current="page"' : '')
             . ($sotto ? ' aria-haspopup="true"' : '') . ' href="' . esc_url($v->url) . '"' . mcdx_menu_link($v) . '>' . esc_html($v->title) . '</a>'
             // sul telefono il sottomenu è chiuso: si apre con il pulsante accanto alla voce (la voce resta un link)
             . ($sotto ? '<button type="button" class="mcdx-sotto-apri" aria-expanded="false" aria-label="' . esc_attr(__('Sottomenu', 'mcdx') . ': ' . $v->title) . '"></button>'
                       . '<ul class="mcdx-sottomenu">' . $h . '</ul>' : '') . '</li>';
        return [$out, $att];
    };
    $out = '<ul' . $c($attrs['ul'] ?? '') . '>';
    foreach ($figli[0] ?? [] as $v) $out .= $voce($v, 0)[0];
    // sito multilingue (Polylang, mcdx wp-lang): le altre lingue in fondo al menu principale
    if ($luogo === 'principale' && function_exists('pll_the_languages')) {
        foreach ((array) pll_the_languages(['raw' => 1, 'hide_if_empty' => 0, 'hide_if_no_translation' => 0]) as $l) {
            if (!empty($l['current_lang'])) continue;
            $out .= '<li' . $c(trim(($attrs['li'] ?? '') . ' mcdx-lingua')) . '><a' . $c($attrs['a'] ?? '') . ' href="' . esc_url($l['url'])
                  . '" hreflang="' . esc_attr($l['locale'] ?? $l['slug']) . '" lang="' . esc_attr($l['slug']) . '">' . esc_html(strtoupper($l['slug'])) . '</a></li>';
        }
    }
    return $out . '</ul>';
}

function mcdx_contenitore($attrs, $content) {
    $tag = preg_match('/^[a-z][a-z0-9]*$/', $attrs['tag'] ?? '') ? $attrs['tag'] : 'div';
    $a = '';
    foreach (($attrs['attrs'] ?? []) as $k => $v) {
        if (!preg_match('/^[a-zA-Z_:][-a-zA-Z0-9_:.]*$/', $k) || stripos($k, 'on') === 0) continue;
        $a .= ' ' . $k . '="' . esc_attr(mcdx_sostituisci((string) $v, is_singular() ? get_post() : null)) . '"';
    }
    return '<' . $tag . $a . '>' . $content . '</' . $tag . '>';
}

function mcdx_testo($attrs) {
    $tag = preg_match('/^(div|span|small|p)$/', $attrs['tag'] ?? '') ? $attrs['tag'] : 'div';
    $c = !empty($attrs['className']) ? ' class="' . esc_attr($attrs['className']) . '"' : '';
    $id = !empty($attrs['anchor']) ? ' id="' . esc_attr($attrs['anchor']) . '"' : '';
    return '<' . $tag . $id . $c . '>' . wp_kses_post($attrs['testo'] ?? '') . '</' . $tag . '>';
}

add_action('init', function () {
    wp_register_script('mcdx-blocchi', get_theme_file_uri('assets/mcdx-blocchi.js'),
        ['wp-blocks', 'wp-element', 'wp-server-side-render', 'wp-block-editor'], null, true);
    wp_add_inline_script('mcdx-blocchi', 'window.mcdxTema = ' . wp_json_encode(get_theme_file_uri()) . ';', 'before');
    register_block_type('mcdx/parte', ['api_version' => 3, 'editor_script' => 'mcdx-blocchi', 'render_callback' => 'mcdx_parte',
        'uses_context' => ['postId', 'postType'],
        'attributes' => ['html' => ['type' => 'string', 'default' => ''], 'nome' => ['type' => 'string', 'default' => '']]]);
    register_block_type('mcdx/menu', ['api_version' => 3, 'editor_script' => 'mcdx-blocchi', 'render_callback' => 'mcdx_menu',
        'attributes' => ['luogo' => ['type' => 'string', 'default' => 'principale'], 'ul' => ['type' => 'string', 'default' => ''],
                         'li' => ['type' => 'string', 'default' => ''], 'a' => ['type' => 'string', 'default' => '']]]);
    register_block_type('mcdx/contenitore', ['api_version' => 3, 'editor_script' => 'mcdx-blocchi', 'render_callback' => 'mcdx_contenitore',
        'attributes' => ['tag' => ['type' => 'string', 'default' => 'div'], 'attrs' => ['type' => 'object', 'default' => []]]]);
    register_block_type('mcdx/testo', ['api_version' => 3, 'editor_script' => 'mcdx-blocchi', 'render_callback' => 'mcdx_testo',
        'attributes' => ['tag' => ['type' => 'string', 'default' => 'div'], 'testo' => ['type' => 'string', 'default' => ''],
                         'className' => ['type' => 'string', 'default' => ''], 'anchor' => ['type' => 'string', 'default' => '']]]);
});

// blocchi di WordPress messi tra le sezioni (titoli, paragrafi, immagini, colonne…) nella home e nelle pagine a sezioni:
// entrano nel contenitore delle sezioni del template, così stanno negli stessi margini. "Larghezza piena" resta da bordo a bordo.
define('MCDX_CONTENITORE', %(contenitore)s);
$GLOBALS['mcdx_tra_sezioni'] = 0;
add_filter('pre_render_block', function ($pre, $b) {
    if ($b['blockName'] === 'core/post-content' && preg_match('/\bmcdx-(home|pagina-composta)\b/', $b['attrs']['className'] ?? '')) $GLOBALS['mcdx_tra_sezioni']++;
    return $pre;
}, 10, 2);
add_filter('render_block_data', function ($b, $sorgente, $padre = null) {   // solo i blocchi al primo livello del contenuto
    // anche l'HTML senza blocco (un <p> scritto nell'editor di codice, un blocco classico): WordPress lo passa senza nome
    if ($GLOBALS['mcdx_tra_sezioni'] > 0 && $padre === null && ($b['blockName'] ?? '') !== 'core/post-content'
        && (!empty($b['blockName']) || trim((string) ($b['innerHTML'] ?? '')) !== '')) $b['attrs']['mcdxTraSezioni'] = 1;
    return $b;
}, 10, 3);
add_filter('render_block', function ($html, $b) {
    if (($b['blockName'] ?? '') === 'core/post-content') { if ($GLOBALS['mcdx_tra_sezioni'] > 0 && preg_match('/\bmcdx-(home|pagina-composta)\b/', $b['attrs']['className'] ?? '')) $GLOBALS['mcdx_tra_sezioni']--; return $html; }
    if (empty($b['attrs']['mcdxTraSezioni']) || trim($html) === '') return $html;
    $nome = (string) ($b['blockName'] ?? '');
    if (strpos($nome, 'mcdx-') === 0 || in_array($nome, ['core/query', 'core/template-part'], true)) return $html;
    if (trim(wp_strip_all_tags($html)) === '' && !preg_match('/<(img|svg|iframe|video|audio|hr|picture|canvas|input|button)\b/i', $html)) return $html;   // blocco vuoto
    if (($b['attrs']['align'] ?? '') === 'full') return $html;
    return MCDX_CONTENITORE !== '' ? '<div class="' . esc_attr(MCDX_CONTENITORE) . ' mcdx-tra-sezioni">' . $html . '</div>'
                                   : '<div class="mcdx-tra-sezioni">' . $html . '</div>';
}, 5, 2);

// indirizzi del tema, anno, nome del sito e impostazioni del tema anche nei blocchi normali (paragrafi, immagini…)
add_filter('render_block', function ($html) {
    if (strpos($html, '{{') === false) return $html;
    return preg_replace_callback('/\{\{(tema|anno|sito|home|opzione:[a-z0-9_]+)\}\}/', function ($m) { return mcdx_valore($m[1], null); }, $html);
});

// ---- cicli in fila (scheda in evidenza + griglia): si spostano insieme sulle pagine successive e seguono archivi e ricerca
add_filter('query_loop_block_query_vars', function ($q, $block) {
    $c = $block->context['query'] ?? [];
    if (empty($c['mcdxTotale']) || !empty($c['inherit'])) return $q;
    global $wp_query;
    $q['orderby'] = ['date' => 'DESC', 'ID' => 'DESC'];   // ordine stabile tra un ciclo e l'altro
    $q['offset'] = (int) ($c['offset'] ?? 0) + (max(1, (int) get_query_var('paged')) - 1) * (int) $c['mcdxTotale'];
    if (!is_home() && !is_front_page()) {
        foreach (['cat', 'category_name', 'tag', 'tag_id', 'author', 'author_name', 's', 'year', 'monthnum', 'day'] as $k) {
            $v = $wp_query->get($k);
            if ($v !== '' && $v !== 0 && $v !== null) $q[$k] = $v;
        }
    }
    return $q;
}, 10, 2);
add_action('pre_get_posts', function ($q) {
    if (!is_admin() && $q->is_main_query() && MCDX_PER_PAGINA && ($q->is_home() || $q->is_archive() || $q->is_search())) {
        $q->set('posts_per_page', MCDX_PER_PAGINA);
        $q->set('orderby', ['date' => 'DESC', 'ID' => 'DESC']);
    }
});

// ---- impostazioni del tema: logo, social, contatti, copyright (Aspetto → Impostazioni del tema)
function mcdx_opzioni_tema() {
    return %(opzioni)s;
}

function mcdx_opzione($k) {
    $salvate = get_option('mcdx_tema', []);
    if (is_array($salvate) && array_key_exists($k, $salvate)) return $salvate[$k];
    $def = mcdx_opzioni_tema();
    return isset($def[$k]) ? $def[$k]['valore'] : '';
}

function mcdx_logo_id() {
    return (int) (get_option('site_logo') ?: get_theme_mod('custom_logo'));
}

add_action('admin_menu', function () {
    add_theme_page('Impostazioni del tema', 'Impostazioni del tema', 'edit_theme_options', 'mcdx-tema', 'mcdx_pagina_impostazioni');
});

add_action('admin_init', function () {
    register_setting('mcdx_tema', 'mcdx_tema', ['type' => 'array', 'sanitize_callback' => function ($in) {
        $out = [];
        foreach (mcdx_opzioni_tema() as $k => $d) {
            $v = isset($in[$k]) ? wp_unslash($in[$k]) : '';
            $out[$k] = $d['tipo'] === 'url' ? esc_url_raw(trim($v)) : ($d['tipo'] === 'html' ? wp_kses_post($v) : sanitize_text_field($v));
        }
        foreach (mcdx_regolazioni() as $k => $r) {
            if (isset($in['_r_' . $k]) && $in['_r_' . $k] !== '') $out['_r_' . $k] = max((float) $r['min'], min((float) $r['max'], (float) $in['_r_' . $k]));
        }
        if (isset($in['_logo'])) update_option('site_logo', absint($in['_logo']));
        return $out;
    }]);
});

function mcdx_pagina_impostazioni() {
    wp_enqueue_media();
    $logo = mcdx_logo_id();
    echo '<div class="wrap"><h1>Impostazioni del tema</h1>';
    echo '<p>Nome e motto del sito: <a href="' . esc_url(admin_url('options-general.php')) . '">Impostazioni → Generali</a>. '
       . 'Colori, font e forme: <a href="' . esc_url(admin_url('themes.php?page=mcdx-aspetto')) . '">Aspetto → Aspetto MCDX</a>. '
       . 'Menu: <a href="' . esc_url(admin_url('nav-menus.php')) . '">Aspetto → Menu</a>. '
       . 'Icona del sito (favicon): <a href="' . esc_url(admin_url('options-general.php')) . '">Impostazioni → Generali</a>.</p>';
    echo '<form method="post" action="options.php">';
    settings_fields('mcdx_tema');
    echo '<table class="form-table" role="presentation">';
    echo '<tr><th scope="row">Logo</th><td><div id="mcdx-logo-anteprima">' . ($logo ? wp_get_attachment_image($logo, 'medium', false, ['style' => 'max-height:80px;width:auto']) : '') . '</div>'
       . '<input type="hidden" name="mcdx_tema[_logo]" id="mcdx-logo" value="' . esc_attr($logo) . '"> '
       . '<button type="button" class="button" id="mcdx-logo-scegli">Scegli il logo</button> '
       . '<button type="button" class="button-link" id="mcdx-logo-togli">Togli</button>'
       . '<p class="description">Senza logo si vede il nome del sito, come nel template.</p></td></tr>';
    foreach (mcdx_opzioni_tema() as $k => $d) {
        $v = mcdx_opzione($k);
        echo '<tr><th scope="row"><label for="mcdx-' . esc_attr($k) . '">' . esc_html($d['etichetta']) . '</label></th><td>';
        if ($d['tipo'] === 'html') echo '<textarea class="large-text" rows="2" id="mcdx-' . esc_attr($k) . '" name="mcdx_tema[' . esc_attr($k) . ']">' . esc_textarea($v) . '</textarea>';
        else echo '<input class="regular-text" type="text" id="mcdx-' . esc_attr($k) . '" name="mcdx_tema[' . esc_attr($k) . ']" value="' . esc_attr($v) . '">';
        if (strpos($k, 'social_') === 0) echo '<p class="description">Vuoto: l\'icona non compare.</p>';
        echo '</td></tr>';
    }
    echo '</table>';
    $reg = mcdx_regolazioni();
    if ($reg) {
        $salvate = get_option('mcdx_tema', []);
        echo '<h2>Regolazioni di MCDX Mood</h2><table class="form-table" role="presentation">';
        foreach ($reg as $k => $r) {
            $v = (is_array($salvate) && isset($salvate['_r_' . $k])) ? $salvate['_r_' . $k] : $r['valore'];
            echo '<tr><th scope="row"><label for="mcdx-r-' . esc_attr($k) . '">' . esc_html($r['etichetta']) . '</label></th><td>'
               . '<input type="range" id="mcdx-r-' . esc_attr($k) . '" name="mcdx_tema[_r_' . esc_attr($k) . ']" min="' . esc_attr($r['min']) . '" max="' . esc_attr($r['max'])
               . '" step="' . esc_attr($r['passo']) . '" value="' . esc_attr($v) . '" oninput="this.nextElementSibling.value=this.value" style="width:260px;vertical-align:middle"> '
               . '<output>' . esc_html($v) . '</output> ' . esc_html($r['unita'])
               . '<p class="description">' . esc_html($r['descrizione']) . '. Del template: ' . esc_html($r['valore'] . $r['unita']) . '.</p></td></tr>';
        }
        echo '</table>';
    }
    submit_button();
    echo '</form></div>';
    ?>
<script>
jQuery(function ($) {
  var f;
  $('#mcdx-logo-scegli').on('click', function () {
    f = f || wp.media({ title: 'Logo', library: { type: 'image' }, multiple: false });
    f.off('select').on('select', function () {
      var a = f.state().get('selection').first().toJSON();
      $('#mcdx-logo').val(a.id);
      $('#mcdx-logo-anteprima').html('<img src="' + (a.sizes && a.sizes.medium ? a.sizes.medium.url : a.url) + '" style="max-height:80px;width:auto">');
    });
    f.open();
  });
  $('#mcdx-logo-togli').on('click', function () { $('#mcdx-logo').val(''); $('#mcdx-logo-anteprima').empty(); });
});
</script>
<?php
}

// ---- colori e font scelti in Aspetto → Editor → Stili: variabili lette dal CSS del template
function mcdx_css_stili() {
    $css = '';
    $pal = wp_get_global_settings(['color', 'palette']);
    $colori = isset($pal['theme']) ? $pal['theme'] : (isset($pal[0]) ? $pal : []);
    foreach ($colori as $c) if (!empty($c['slug']) && !empty($c['color'])) $css .= '--mcdx-c-' . sanitize_key($c['slug']) . ':' . $c['color'] . ';';
    $fam = wp_get_global_settings(['typography', 'fontFamilies']);
    $tutte = [];
    foreach ((array) $fam as $gruppo) foreach ((array) $gruppo as $f) if (!empty($f['slug'])) $tutte[$f['slug']] = $f['fontFamily'];
    $risolvi = function ($v) use ($tutte) {
        if (!is_string($v) || $v === '') return '';
        if (preg_match('/^var:preset\|font-family\|(.+)$/', $v, $m)) return isset($tutte[$m[1]]) ? $tutte[$m[1]] : '';
        if (preg_match('/^var\(--wp--preset--font-family--([^)]+)\)$/', $v, $m)) return isset($tutte[$m[1]]) ? $tutte[$m[1]] : '';
        return $v;
    };
    $testo = $risolvi(wp_get_global_styles(['typography', 'fontFamily']));
    $titoli = $risolvi(wp_get_global_styles(['elements', 'heading', 'typography', 'fontFamily']));
    if (isset($tutte['testo'])) $css .= '--mcdx-f-testo:' . ($testo ?: $tutte['testo']) . ';';
    if (isset($tutte['titoli'])) $css .= '--mcdx-f-titoli:' . ($titoli ?: $tutte['titoli']) . ';';
    elseif ($titoli) $css .= '--mcdx-f-titoli:' . $titoli . ';';
    $salvate = get_option('mcdx_tema', []);
    foreach (mcdx_regolazioni() as $k => $r) {   // regolazioni di MCDX Mood
        if (is_array($salvate) && isset($salvate['_r_' . $k]) && (float) $salvate['_r_' . $k] != (float) $r['valore'])
            $css .= $r['var'] . ':' . (float) $salvate['_r_' . $k] . $r['unita'] . ';';
    }
    return $css ? ':root:root{' . wp_strip_all_tags($css) . '}' : '';
}

// ---- regolazioni di MCDX Mood (Aspetto → Impostazioni del tema): arrotondamento, ombre, larghezza
function mcdx_regolazioni() {
    return %(regolazioni)s;
}

// ---- icone del template, finché in Impostazioni → Generali non c'è l'icona del sito
function mcdx_icone() {
    return %(icone)s;
}
add_action('wp_head', function () {
    if (has_site_icon()) return;
    foreach (mcdx_icone() as $i) {
        $h = strpos($i['href'], '{{tema}}/') === 0 ? get_theme_file_uri(substr($i['href'], 9)) : $i['href'];
        echo '<link rel="' . esc_attr($i['rel']) . '" href="' . esc_url($h) . '"' . ($i['type'] ? ' type="' . esc_attr($i['type']) . '"' : '')
           . ($i['sizes'] ? ' sizes="' . esc_attr($i['sizes']) . '"' : '') . ">\n";
    }
}, 5);
// sottomenu a tendina sul telefono: la classe mcdx-js chiude i sottomenu solo se lo script c'è (senza, restano aperti)
add_action('wp_head', function () { echo '<script>document.documentElement.classList.add("mcdx-js")</script>'; }, 1);
add_action('wp_footer', function () {
    echo '<script>document.addEventListener("click",function(e){var b=e.target.closest(".mcdx-sotto-apri");if(!b)return;'
       . 'var li=b.parentNode,a=li.classList.toggle("sotto-aperto");b.setAttribute("aria-expanded",a?"true":"false")});</script>';
});
add_action('wp_head', function () { $c = mcdx_css_stili(); if ($c) echo '<style id="mcdx-stili">' . $c . '</style>'; }, 99);
add_filter('block_editor_settings_all', function ($s) {
    $c = mcdx_css_stili();
    if ($c) $s['styles'][] = ['css' => $c];
    return $s;
});
"""

BLOCCHI_JS = r"""// MCDX Sites – blocchi del tema nell'editor (nessuna compilazione)
(function (blocks, element, be, SSR) {
  var el = element.createElement;
  var TEMA = window.mcdxTema || '';
  // parti con i dati di WordPress: anteprima generata dal server
  function tipo(nome, titolo, icona) {
    blocks.registerBlockType(nome, {
      apiVersion: 3, title: titolo, category: 'theme', icon: icona,
      edit: function (p) {
        return el('div', be.useBlockProps({ className: 'mcdx-parte' }), el(SSR, { block: nome, attributes: p.attributes, urlQueryArgs: p.context && p.context.postId ? { post_id: p.context.postId } : {} }));
      },
      save: function () { return null; }
    });
  }
  tipo('mcdx/parte', 'Parte del template (MCDX)', 'layout');
  tipo('mcdx/menu', 'Menu del template (MCDX)', 'menu');

  // segnaposto negli attributi: indirizzo del tema e immagine di riserva
  function valore(v) {
    return String(v || '').replace(/\{\{immagine\|([^}]*)\}\}/g, function (_, f) { return /^(https?:)?\/\//.test(f) ? f : TEMA + '/' + f; })
      .replace(/\{\{tema\}\}/g, TEMA).replace(/\{\{[^}]*\}\}/g, '');
  }
  function stile(s) {
    var o = {};
    String(s || '').split(';').forEach(function (d) {
      var i = d.indexOf(':'); if (i < 0) return;
      var k = d.slice(0, i).trim(), v = valore(d.slice(i + 1).trim());
      if (!k) return;
      o[k.indexOf('--') === 0 ? k : k.replace(/-([a-z])/g, function (_, c) { return c.toUpperCase(); })] = v;
    });
    return o;
  }
  // contenitore con tutti gli attributi del template (style, data-*, aria-*), con i blocchi dentro
  blocks.registerBlockType('mcdx/contenitore', {
    apiVersion: 3, title: 'Contenitore del template (MCDX)', category: 'theme', icon: 'editor-code',
    attributes: { tag: { type: 'string', default: 'div' }, attrs: { type: 'object', default: {} } },
    edit: function (p) {
      var a = p.attributes.attrs || {}, extra = {};
      Object.keys(a).forEach(function (k) {
        if (k === 'class' || k === 'style' || /^on/i.test(k)) return;
        extra[k === 'for' ? 'htmlFor' : k] = valore(a[k]);
      });
      extra.className = a['class'] || '';
      if (a.style) extra.style = stile(a.style);
      return el(p.attributes.tag || 'div', be.useInnerBlocksProps(be.useBlockProps(extra)));
    },
    save: function () { return el(be.InnerBlocks.Content); }
  });
  // testo del template (div, span…) modificabile, con il suo tag e le sue classi
  blocks.registerBlockType('mcdx/testo', {
    apiVersion: 3, title: 'Testo del template (MCDX)', category: 'theme', icon: 'editor-paragraph',
    attributes: { tag: { type: 'string', default: 'div' }, testo: { type: 'string', default: '' }, className: { type: 'string', default: '' }, anchor: { type: 'string', default: '' } },
    edit: function (p) {
      var bp = be.useBlockProps({ className: p.attributes.className, id: p.attributes.anchor || undefined });
      return el(be.RichText, Object.assign({}, bp, { tagName: p.attributes.tag || 'div', value: p.attributes.testo,
        onChange: function (v) { p.setAttributes({ testo: v }); } }));
    },
    save: function () { return null; }
  });
})(window.wp.blocks, window.wp.element, window.wp.blockEditor, window.wp.serverSideRender);
"""

INSTALLA = r"""<?php
// MCDX Sites: installa il tema e i contenuti d'esempio. Uso: wp eval-file installa-wp.php
$dir = __DIR__;
$c = json_decode(file_get_contents($dir . '/contenuti-wp.json'), true);
switch_theme('%(slug)s');
// il cambio di tema lascia in sospeso la copia delle posizioni dei menu dal tema precedente (alla prossima pagina):
// la si fa adesso, così non rimette un menu vecchio (o cancellato) sopra quello creato qui sotto
if (function_exists('check_theme_switched')) check_theme_switched();
update_option('permalink_structure', '/%%postname%%/');
// le immagini del contenuto vanno nella Libreria media (il testo non deve dipendere dal tema)
require_once ABSPATH . 'wp-admin/includes/media.php'; require_once ABSPATH . 'wp-admin/includes/file.php'; require_once ABSPATH . 'wp-admin/includes/image.php';
function mcdx_media($html) {
    static $fatte = [];
    return preg_replace_callback('#\{\{tema\}\}/([^"\'\\\\)\s]+)#', function ($m) use (&$fatte) {
        $f = get_theme_file_path($m[1]);
        if (isset($fatte[$f])) return $fatte[$f];
        if (!is_file($f)) return get_theme_file_uri($m[1]);
        $tmp = wp_tempnam($f); copy($f, $tmp);
        $id = media_handle_sideload(['name' => basename($f), 'tmp_name' => $tmp], 0);
        return $fatte[$f] = is_wp_error($id) ? get_theme_file_uri($m[1]) : wp_get_attachment_url($id);
    }, $html);
}
function mcdx_media_id($percorso) {   // un file del tema nella Libreria media (immagine in evidenza degli esempi)
    $f = get_theme_file_path($percorso);
    if (!$percorso || !is_file($f)) return 0;
    $tmp = wp_tempnam($f); copy($f, $tmp);
    $svg = strtolower(pathinfo($f, PATHINFO_EXTENSION)) === 'svg';   // le immagini d'esempio del tema (file nostri): SVG ammesso solo qui
    $m = function ($x) { $x['svg'] = 'image/svg+xml'; return $x; };
    $c = function ($d, $file, $name) { return ['ext' => 'svg', 'type' => 'image/svg+xml', 'proper_filename' => $name]; };
    if ($svg) { add_filter('upload_mimes', $m); add_filter('wp_check_filetype_and_ext', $c, 10, 3); }
    $id = media_handle_sideload(['name' => basename($f), 'tmp_name' => $tmp], 0);
    if ($svg) { remove_filter('upload_mimes', $m); remove_filter('wp_check_filetype_and_ext', $c, 10); }
    return is_wp_error($id) ? 0 : $id;
}
// contenuti predefiniti di WordPress (inglese e italiano)
foreach (['hello-world' => 'post', 'ciao-mondo' => 'post', 'sample-page' => 'page', 'pagina-di-esempio' => 'page'] as $s => $t) { $x = get_page_by_path($s, OBJECT, $t); if ($x) wp_delete_post($x->ID, true); }
$cat_ids = [];
foreach ($c['categorie'] as $nome) {
    $t = term_exists($nome, 'category') ?: wp_insert_term($nome, 'category');
    if (!is_wp_error($t)) $cat_ids[] = (int) $t['term_id'];
}
$pt = (!empty($c['tipo']) && post_type_exists($c['tipo'])) ? $c['tipo'] : 'post';
if ($pt !== 'post' && get_option('mcdx_tipo_voci') !== $pt) {
    // il template ora dichiara un tipo di contenuto: gli articoli che c'erano diventano voci di quel tipo (una volta sola)
    $vecchi = get_posts(['post_type' => 'post', 'post_status' => 'any', 'numberposts' => -1, 'fields' => 'ids']);
    foreach ($vecchi as $v) set_post_type($v, $pt);
    if ($vecchi) echo 'Articoli spostati nel tipo ' . $pt . ': ' . count($vecchi) . "\n";
    update_option('mcdx_tipo_voci', $pt);
}
// esempi, pagine e menu si creano una volta sola: a ogni pubblicazione del tema non tornano quelli cancellati
// e il menu resta quello sistemato in Aspetto → Menu. Siti già installati prima di questo registro: tutto già fatto.
$gia_installato = (bool) array_filter(array_keys($c['menu']), function ($l) { return (bool) wp_get_nav_menu_object('Menu ' . $l); });
$fatti = get_option('mcdx_installati');
if (!is_array($fatti)) $fatti = $gia_installato ? ['articoli' => array_keys($c['articoli']), 'pagine' => array_column($c['pagine'], 'slug'), 'menu' => array_keys($c['menu'])]
                                                : ['articoli' => [], 'pagine' => [], 'menu' => []];
foreach ($c['articoli'] as $i => $a) {
    $tolto = in_array($i, $fatti['articoli'], true);
    if ($gia = get_posts(['post_type' => $pt, 'post_status' => 'any', 'meta_key' => '_mcdx_esempio', 'meta_value' => $i, 'fields' => 'ids'])) {
        // esempio già presente (tema reinstallato): completa campi e tassonomie mancanti, senza toccare il resto
        foreach ($a['campi'] ?? [] as $k => $v) if (get_post_meta($gia[0], $k, true) === '') { update_post_meta($gia[0], $k, $v); update_post_meta($gia[0], '_' . $k, 'field_mcdx_post_' . $k); }
        foreach ($a['termini'] ?? [] as $t => $nomi) if (taxonomy_exists($t) && !wp_get_object_terms($gia[0], $t, ['fields' => 'ids'])) wp_set_object_terms($gia[0], $nomi, $t);
        continue;
    }
    if ($tolto) continue;   // installato una volta e poi cancellato: resta cancellato
    $fatti['articoli'][] = $i;
    $uid = 1;
    if (!empty($a['autore'])) {
        $login = sanitize_user(sanitize_title($a['autore']), true);
        $uid = username_exists($login) ?: wp_insert_user(['user_login' => $login, 'user_pass' => wp_generate_password(), 'display_name' => $a['autore'], 'role' => 'author']);
        if (is_wp_error($uid)) $uid = 1;
    }
    $id = wp_insert_post(['post_type' => $pt, 'post_title' => $a['titolo'], 'post_status' => 'publish', 'post_author' => $uid, 'post_content' => wp_slash(mcdx_media($a['contenuto'])),
        'post_date' => preg_match('/^\d{4}-\d\d-\d\d$/', $a['data']) ? $a['data'] . ' 10:00:00' : current_time('mysql'), 'post_excerpt' => $a['sottotitolo'] ?: ($a['riassunto'] ?? '')]);
    update_post_meta($id, '_mcdx_esempio', $i);
    if (!empty($a['immagine']) && !preg_match('#^(https?:)?//#', $a['immagine']) && ($img = mcdx_media_id($a['immagine']))) set_post_thumbnail($id, $img);
    if ($cat_ids) {   // ogni categoria d'esempio ad almeno un articolo
        $mie = [];
        foreach ($cat_ids as $j => $t) if ($j %% count($c['articoli']) === $i %% count($cat_ids) || $j %% count($c['articoli']) === $i) $mie[] = $t;
        wp_set_post_categories($id, $mie ?: [$cat_ids[$i %% count($cat_ids)]]);
    }
    foreach ($a['campi'] ?? [] as $k => $v) { update_post_meta($id, $k, $v); update_post_meta($id, '_' . $k, 'field_mcdx_post_' . $k); }
    foreach ($a['termini'] ?? [] as $t => $nomi) if (taxonomy_exists($t)) wp_set_object_terms($id, $nomi, $t);
    if (!empty($a['evidenza'])) stick_post($id);
    if ($a['sottotitolo']) update_post_meta($id, 'sottotitolo', $a['sottotitolo']);
    if ($a['sottotitolo']) update_post_meta($id, '_sottotitolo', 'field_mcdx_post_sottotitolo');
}
$ids = [];
if (!empty($c['icona']) && !get_option('site_icon')) {   // favicon del template → icona del sito
    $icona = mcdx_media_id($c['icona']);
    if ($icona) update_option('site_icon', $icona);
}
// una pagina fatta solo di sezioni che il tema non registra più (il template è cambiato): non c'è niente da salvare
function mcdx_pagina_superata($html) {
    if (!function_exists('parse_blocks')) return false;
    $vecchie = 0;
    foreach (parse_blocks($html) as $b) {
        if (empty($b['blockName'])) { if (trim($b['innerHTML']) !== '') return false; continue; }
        if (strpos($b['blockName'], 'mcdx-sezione/') !== 0 || WP_Block_Type_Registry::get_instance()->is_registered($b['blockName'])) return false;
        $vecchie++;
    }
    return $vecchie > 0;
}
kses_remove_filters();   // la home contiene i blocchi del tema (sezioni, cicli): va salvata così com'è
update_option('show_on_front', 'posts'); update_option('page_on_front', 0); update_option('page_for_posts', 0);
foreach ($c['pagine'] as $p) {
    // un'immagine della libreria con lo stesso nome (es. jamstack.svg → «jamstack») si prenderebbe l'indirizzo della pagina,
    // e la pagina finirebbe su «jamstack-2»: l'immagine cambia nome, la pagina torna al suo indirizzo
    foreach (get_posts(['post_type' => 'attachment', 'name' => $p['slug'], 'post_status' => 'inherit', 'numberposts' => 1]) as $att)
        wp_update_post(['ID' => $att->ID, 'post_name' => $p['slug'] . '-immagine']);
    $old = get_page_by_path($p['slug'], OBJECT, 'page');
    if (!$old && ($x = get_page_by_path($p['slug'] . '-2', OBJECT, 'page')) && $x->post_title === $p['titolo']) {
        wp_update_post(['ID' => $x->ID, 'post_name' => $p['slug']]);
        $old = get_post($x->ID);
    }
    if (!$old && in_array($p['slug'], $fatti['pagine'], true)) continue;   // cancellata dopo l'installazione: resta cancellata
    if (!$old) $fatti['pagine'][] = $p['slug'];
    $id = $old ? $old->ID : wp_insert_post(['post_type' => 'page', 'post_name' => $p['slug'], 'post_title' => $p['titolo'], 'post_status' => 'publish', 'post_content' => wp_slash(mcdx_media($p['contenuto']))]);
    if ($p['modello']) update_post_meta($id, '_wp_page_template', $p['modello']); else delete_post_meta($id, '_wp_page_template');
    // pagina composta dai mattoni: blocchi «Sezioni del sito» di Gutenberg (solo per le pagine nuove: quelle esistenti
    // le modifica chi gestisce il sito). Le pagine nel vecchio formato delle sezioni diventano blocchi qui sotto.
    // pagina già installata e mai modificata (impronta uguale, o salvata solo al momento dell'installazione): prende le
    // sezioni nuove del template. Quelle modificate da chi gestisce il sito non si toccano.
    $intatta = false;
    if ($old && !empty($p['builder'])) {
        $imp = get_post_meta($id, '_mcdx_impronta', true);
        $intatta = $imp !== '' ? $imp === md5($old->post_content)
                               : abs(strtotime($old->post_modified_gmt) - strtotime($old->post_date_gmt)) < 300;
        // fatta solo di sezioni che il tema non ha più (template cambiato): non c'è niente da salvare, prende quelle nuove
        if (!$intatta && mcdx_pagina_superata($old->post_content)) { $intatta = true; echo 'Pagina rifatta dal template (le sue sezioni non sono più nel tema): ' . $p['slug'] . "\n"; }
        if ($intatta) echo 'Pagina aggiornata dal template: ' . $p['slug'] . "\n";
    }
    if (!empty($p['builder']) && (!$old || $intatta)) update_post_meta($id, '_mcdx_builder', wp_slash(wp_json_encode($p['builder'])));
    if (function_exists('mcdx_converti_sezioni') && get_post_meta($id, '_mcdx_builder', true) !== '') mcdx_converti_sezioni($id);
    if (!$old || $intatta) { clean_post_cache($id); update_post_meta($id, '_mcdx_impronta', md5((string) get_post_field('post_content', $id, 'raw'))); }
    // copie nelle altre lingue (Polylang): se sono ancora come le ha create la copia, o fatte solo di sezioni superate,
    // prendono le sezioni nuove, con i testi nella lingua del template: vanno tradotte (lo dice l'uscita del push)
    if ($old && $intatta && function_exists('pll_get_post_translations')) {
        $nuovo = (string) get_post_field('post_content', $id, 'raw');
        foreach (pll_get_post_translations($id) as $lg => $tid) {
            if ((int) $tid === (int) $id || !($t = get_post($tid))) continue;
            $timp = get_post_meta($tid, '_mcdx_impronta', true);
            if (!mcdx_pagina_superata($t->post_content) && !($timp !== '' && $timp === md5($t->post_content))) continue;
            wp_update_post(['ID' => $tid, 'post_content' => wp_slash($nuovo)]);
            clean_post_cache($tid);
            update_post_meta($tid, '_mcdx_impronta', md5((string) get_post_field('post_content', $tid, 'raw')));
            echo 'Copia in ' . $lg . ' aggiornata dal template, da tradurre: ' . get_post_field('post_name', $tid) . "\n";
        }
    }
    foreach ($p['campi'] as $k => $v) { update_post_meta($id, $k, $v); update_post_meta($id, '_' . $k, 'field_mcdx_page_' . $k); }
    $ids[$p['slug']] = $id;
    $ruolo = $p['ruolo'] ?? 'pagina';
    if ($ruolo === 'home') { update_option('show_on_front', 'page'); update_option('page_on_front', $id); $ids[''] = $id; }
    if ($ruolo === 'blog') update_option('page_for_posts', $id);
}
// tutte le pagine rimaste nel vecchio formato delle sezioni, anche quelle create a mano: blocchi di Gutenberg
if (function_exists('mcdx_converti_sezioni')) {
    $conv = 0;
    foreach (get_posts(['post_type' => 'any', 'post_status' => 'any', 'numberposts' => -1, 'fields' => 'ids', 'meta_key' => '_mcdx_builder']) as $x) $conv += mcdx_converti_sezioni($x) ? 1 : 0;
    if ($conv) echo 'Pagine nel vecchio formato passate a Gutenberg: ' . $conv . "\n";
}
foreach ($c['menu'] as $luogo => $voci) {
    $m = wp_get_nav_menu_object('Menu ' . $luogo);
    if ($m || in_array($luogo, $fatti['menu'], true)) {   // il menu c'è già (o è stato tolto): non si tocca
        $loc = get_theme_mod('nav_menu_locations') ?: [];
        if ($m && empty($loc[$luogo])) { $loc[$luogo] = $m->term_id; set_theme_mod('nav_menu_locations', $loc); }
        continue;
    }
    $fatti['menu'][] = $luogo;
    $m = wp_get_nav_menu_object(wp_create_nav_menu('Menu ' . $luogo));
    foreach ($voci as $v) {
        $slug = trim($v['url'], '/');
        $args = ['menu-item-title' => $v['titolo'], 'menu-item-status' => 'publish'];
        if ($slug && isset($ids[$slug])) $args += ['menu-item-object' => 'page', 'menu-item-object-id' => $ids[$slug], 'menu-item-type' => 'post_type'];
        else $args += ['menu-item-url' => ($v['url'] !== '' && $v['url'][0] === '#') || preg_match('#^https?://#', $v['url']) ? $v['url'] : home_url($v['url'] ?: '/'), 'menu-item-type' => 'custom'];
        wp_update_nav_menu_item($m->term_id, 0, $args);
    }
    $loc = get_theme_mod('nav_menu_locations') ?: [];
    $loc[$luogo] = $m->term_id;
    set_theme_mod('nav_menu_locations', $loc);
}
update_option('mcdx_installati', $fatti, false);
if (!empty($c['sito']) && !$gia_installato) update_option('blogname', $c['sito']);
flush_rewrite_rules();
echo "Tema %(slug)s attivo: " . count($c['articoli']) . " articoli, " . count($c['pagine']) . " pagine, menu\n";
"""


def main(src, out, nome=None):
    if os.path.exists(out) and os.listdir(out):
        sys.exit("La cartella %s non è vuota." % out)
    inner = None
    if not any(f.endswith(".html") for f in os.listdir(src)):
        for d, _dirs, fs in os.walk(src):
            if "index.html" in fs:
                inner = d
                break
    src = inner or src
    if not nome and os.path.abspath(src).rstrip("/").endswith(os.path.join("css", "template")):
        nome = "MCDX Mood"   # sito di partenza di MCDX Mood (mcdx sites template --mcdx-mood)
    nome = nome or os.path.basename(os.path.abspath(src).rstrip("/")).replace("-", " ").title()
    tema_dir = os.path.join(out, ph.slugify(nome) or "tema-mcdx")
    os.makedirs(tema_dir, exist_ok=True)
    T = Tema(src, tema_dir, nome)
    T.genera()
    z = os.path.join(out, T.slug + ".zip")
    print("Tema WordPress «%s» in %s" % (nome, tema_dir))
    print("  anteprima: %s" % T.anteprima)
    print("  modelli: %s" % ", ".join(sorted(f[:-5] for f in os.listdir(os.path.join(tema_dir, "templates")))))
    print("  esempi:  %d articoli, %d pagine, menu con %d voci" % (len(T.contenuti["articoli"]), len(T.contenuti["pagine"]),
                                                                 len(T.contenuti["menu"].get("principale", []))))
    print("  pacchetto: %s (Aspetto → Temi → Aggiungi → Carica)" % z)
    print("  contenuti d'esempio: wp eval-file %s" % os.path.join(out, "installa-wp.php"))
    if getattr(T, "mattoni", None):
        print("  MCDX Pages: %d mattoni (%s)" % (len(T.mattoni), ", ".join(m["nome"] for m in T.mattoni)))
    if T.tipo:
        print("  tipo di contenuto: %s (%s, indirizzi /%s/…) al posto degli articoli" % (T.tipo["plurale"], T.tipo["slug"], T.tipo["indirizzo"]))
    if T.tassonomie:
        print("  tassonomie: %s" % ", ".join(v[0] for v in T.tassonomie.values()))
    if T.acf:
        print("  campi ACF: %s (serve il plugin Advanced Custom Fields)" % ", ".join("%s.%s" % (t, k) for t, c in T.acf.items() for k in c))


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    nome = None
    if "--nome" in a:
        i = a.index("--nome"); nome = a[i + 1]; del a[i:i + 2]
    if len(a) != 2:
        sys.exit(__doc__)
    main(a[0], a[1], nome)
