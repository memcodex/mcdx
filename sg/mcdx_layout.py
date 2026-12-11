#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites layout — le parti uguali in tutte le pagine (testata, menu, piè di pagina, script) in un solo file:
src/layouts/Base.astro. Le pagine tengono solo la loro parte centrale.

Uso:  mcdx_layout.py <cartella-progetto> [--dry-run]

Si cambia il menu, un foglio di stile o uno script una volta sola, in Base.astro. Le pagine che non condividono
la stessa struttura (es. una landing senza menu) restano com'erano.
"""
import json, os, re, sys
from collections import Counter
from bs4 import BeautifulSoup, NavigableString, Tag

EXPR = "MCDXEXPR%dX"
RX = re.compile(r"MCDXEXPR(\d+)X")
SICURI = re.compile(r"^\{\s*(?:nav\b|attiva\(|Astro\.|import\.meta\.env|'[^']*'|\"[^\"]*\"|`[^`$]*`|\(nav\b|\(?\s*[\w$.]*\s*&&\s*\(?nav)")


class Pagina:
    def __init__(self, path):
        self.path = path
        src = open(path, encoding="utf-8").read()
        m = re.match(r"---\n([\s\S]*?)\n---\n", src)
        self.fm, body = (m.group(1), src[m.end():]) if m else ("", src)
        self.exprs, self.comp = [], []
        out, i, depth, start = [], 0, 0, 0
        while i < len(body):   # espressioni {…} → segnalini (negli attributi tra virgolette)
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
                    self.exprs.append(body[start:i + 1])
                    k = EXPR % (len(self.exprs) - 1)
                    out.append('"%s"' % k if body[:start].endswith("=") else k)
                    i += 1
                    continue
            if depth == 0:
                out.append(ch)
            i += 1
        body = "".join(out)

        def cmp(mm):
            if mm.group(2) not in self.comp:
                self.comp.append(mm.group(2))
            return "<%smcdxc%d" % (mm.group(1), self.comp.index(mm.group(2)))
        body = re.sub(r"<(/?)([A-Z][\w.]*)", cmp, body)
        self.soup = BeautifulSoup(body, "html.parser")
        self.html = self.soup.find("html")
        self.head = self.soup.find("head")
        self.body = self.soup.find("body")

    def testo(self, el):
        """markup dell'elemento con le espressioni vere (per confrontare pagine diverse)"""
        s = el.decode(formatter="minimal") if isinstance(el, Tag) else str(el)
        s = s.replace('is:inline=""', "is:inline")
        s = re.sub(r"<(/?)mcdxc(\d+)", lambda m: "<%s%s" % (m.group(1), self.comp[int(m.group(2))]), s)
        s = re.sub(r'="MCDXEXPR(\d+)X"', lambda m: "=" + self.exprs[int(m.group(1))], s)
        return RX.sub(lambda m: self.exprs[int(m.group(1))], s)

    def figli(self, el):
        return [c for c in el.children if isinstance(c, Tag) or (isinstance(c, NavigableString) and str(c).strip())]

    def seo(self):
        return next((c for c in self.head.find_all(True) if c.name.startswith("mcdxc") and self.comp[int(c.name[5:])] == "Seo"), None) if self.head else None

    def espressioni(self, el):
        return [self.exprs[int(k)] for k in RX.findall(str(el))]


def comuni_prefisso(liste):
    n = 0
    while all(len(l) > n for l in liste) and len({l[n] for l in liste}) == 1:
        n += 1
    return n


def main(proj, prova=False, quiet=False):
    pages_dir = os.path.join(proj, "src", "pages")
    dest = os.path.join(proj, "src", "layouts", "Base.astro")
    if os.path.exists(dest):
        if not quiet:
            print("src/layouts/Base.astro c'è già: niente da fare.")
        return None
    pagine = []
    for d, _dirs, files in os.walk(pages_dir):
        for f in sorted(files):
            if f.endswith(".astro"):
                p = Pagina(os.path.join(d, f))
                if p.html is not None and p.head is not None and p.body is not None and p.seo() is not None:
                    pagine.append(p)
    if len(pagine) < 2:
        if not quiet:
            print("Meno di due pagine complete: niente layout comune.")
        return None
    # gruppo: le pagine con la stessa prima parte del corpo (di solito il menu)
    chiave = lambda p: p.testo(p.figli(p.body)[0]) if p.figli(p.body) else ""
    gruppo_k, _n = Counter(chiave(p) for p in pagine).most_common(1)[0]
    gruppo = [p for p in pagine if chiave(p) == gruppo_k]
    if len(gruppo) < 2:
        if not quiet:
            print("Le pagine non hanno una testata comune: niente layout.")
        return None
    corpi = [[p.testo(c) for c in p.figli(p.body)] for p in gruppo]
    teste = [[p.testo(c) for c in p.figli(p.head)] for p in gruppo]
    # script in fondo: quelli di tutte le pagine vanno nel layout, gli altri restano alla pagina (slot "fine")
    def in_fondo(c):
        k = len(c)
        while k and c[k - 1].lstrip().lower().startswith("<script"):
            k -= 1
        return k
    code = [c[in_fondo(c):] for c in corpi]
    script_comuni = [x for x in code[0] if all(x in cc for cc in code[1:])]
    fine = [[x for x in cc if x not in script_comuni] for cc in code]
    corpi = [c[:in_fondo(c)] for c in corpi]
    np_ = comuni_prefisso(corpi)
    ns = comuni_prefisso([list(reversed(c[np_:])) for c in corpi])
    # solo parti che non dipendono dalla pagina (menu, piè di pagina, impostazioni)
    def sicuro(p, el):
        return all(SICURI.match(e) for e in p.espressioni(el))
    p0 = gruppo[0]
    f0 = p0.figli(p0.body)[:len(corpi[0])]
    while np_ and not sicuro(p0, f0[np_ - 1]):
        np_ -= 1
    for k in range(np_):
        if not sicuro(p0, f0[k]):
            np_ = k
            break
    while ns and not all(sicuro(p0, x) for x in f0[len(f0) - ns:]):
        ns -= 1
    if np_ == 0 and ns == 0 and not script_comuni:
        if not quiet:
            print("Nessuna parte comune fra le pagine: niente layout.")
        return None
    # testata: elementi presenti in tutte le pagine (nell'ordine della prima); Seo al suo posto con le proprietà
    seo_txt = lambda p: p.testo(p.seo())
    comuni_head = []
    for el in p0.figli(p0.head):
        t = p0.testo(el)
        if el is p0.seo():
            comuni_head.append("@@SEO")
        elif all(t in th for th in teste[1:]) and sicuro(p0, el):
            comuni_head.append(t)
    lang = Counter((p.html.get("lang") or "") for p in gruppo).most_common(1)[0][0]
    # altri attributi di <html> uguali in tutte le pagine (es. data-bs-theme="dark" di Bootstrap): restano nel layout
    attr_html = ""
    for k, v in gruppo[0].html.attrs.items():
        if k == "lang" or not all(p.html.get(k) == v for p in gruppo[1:]):
            continue
        v = " ".join(v) if isinstance(v, list) else v
        attr_html += " %s=%s" % (k, json.dumps(v))
    usa_nav = any(re.search(r"\bnav\b", x) for x in corpi[0][:np_] + corpi[0][len(corpi[0]) - ns:])
    usa_attiva = any("attiva(" in x for x in corpi[0][:np_] + corpi[0][len(corpi[0]) - ns:])
    # Base.astro
    head_out = []
    for t in comuni_head:
        head_out.append("<Seo titolo={titolo} descrizione={descrizione} immagine={immagine} tipo={tipo} dati={dati} />" if t == "@@SEO" else t)
    fm = ["// Generato da mcdx sites template: le parti uguali in tutte le pagine. Si modifica qui una volta sola.",
          "import Seo from '../components/Seo.astro';"]
    if usa_nav or usa_attiva:
        fm.append("import { %s } from '../lib/contenuti.js';" % ", ".join(x for x, u in (("navigazione", usa_nav), ("attiva", usa_attiva)) if u))
    fm.append("const { titolo, descrizione, immagine, tipo, dati, corpo = {}, lang = %s } = Astro.props;" % json.dumps(lang or "it"))
    if usa_nav:
        fm.append("const nav = await navigazione();")
    base = ("---\n%s\n---\n<!DOCTYPE html>\n<html lang={lang}%s>\n<head>\n%s\n<slot name=\"head\" />\n</head>\n<body {...corpo}>\n%s\n<slot />\n%s\n%s\n<slot name=\"fine\" />\n</body>\n</html>\n"
            % ("\n".join(fm), attr_html, "\n".join(head_out), "\n".join(corpi[0][:np_]), "\n".join(corpi[0][len(corpi[0]) - ns:]), "\n".join(script_comuni)))
    # le pagine del gruppo
    fatte = []
    for p, cb, th, fn in zip(gruppo, corpi, teste, fine):
        s = p.seo()
        props = []
        for a, v in s.attrs.items():
            v = " ".join(v) if isinstance(v, list) else str(v)
            m = RX.fullmatch(v)
            props.append("%s=%s" % (a, p.exprs[int(m.group(1))] if m else json.dumps(v)))
        corpo = []
        for a, v in p.body.attrs.items():
            v = " ".join(v) if isinstance(v, list) else v
            m = RX.fullmatch(str(v))
            corpo.append("%s: %s" % (json.dumps(a), p.exprs[int(m.group(1))][1:-1] if m else json.dumps(v)))
        if corpo:
            props.append("corpo={{ %s }}" % ", ".join(corpo))
        if (p.html.get("lang") or "") != lang:
            props.append("lang=%s" % json.dumps(p.html.get("lang") or ""))
        extra = [t for t, el in zip(th, p.figli(p.head)) if el is not s and t not in comuni_head]
        centro = cb[np_:len(cb) - ns]
        depth = os.path.relpath(p.path, pages_dir).count(os.sep)
        rel = "../" * (depth + 1)
        fm_p = p.fm.rstrip("\n") + "\nimport Base from '%slayouts/Base.astro';" % rel
        out = "---\n%s\n---\n<Base %s>\n%s%s\n%s</Base>\n" % (fm_p, " ".join(props),
                                                         ("<Fragment slot=\"head\">\n%s\n</Fragment>\n" % "\n".join(extra)) if extra else "", "\n".join(centro),
                                                         ("<Fragment slot=\"fine\">\n%s\n</Fragment>\n" % "\n".join(fn)) if fn else "")
        fatte.append((p.path, out))
    if not prova:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, "w", encoding="utf-8").write(base)
        for path, out in fatte:
            open(path, "w", encoding="utf-8").write(out)
    if not quiet:
        print("Layout comune: src/layouts/Base.astro (%d elementi nella testata, %d prima e %d dopo il contenuto)%s"
              % (len(head_out), np_, ns, " — prova" if prova else ""))
        print("  pagine con il layout: " + ", ".join(os.path.relpath(x, pages_dir) for x, _ in fatte))
        fuori = [os.path.relpath(p.path, pages_dir) for p in pagine if p not in gruppo]
        if fuori:
            print("  restano com'erano: " + ", ".join(fuori))
    return {"pagine": len(fatte), "fuori": len(pagine) - len(gruppo), "prima": np_, "dopo": ns}


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = [x for x in sys.argv[1:] if x != "--prova"]
    if len(a) != 1 or not os.path.isdir(a[0]):
        sys.exit(__doc__)
    main(a[0], "--prova" in sys.argv)
