#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites seo — la tabella SEO di un sito statico: titolo, descrizione, H1, canonico, anteprime, problemi.

Uso:  mcdx_seo.py <cartella> [--csv file.csv] [--problems-only]
      <cartella>: il sito compilato (dist/ di Astro, la copia statica di WordPress) o il progetto Astro

Controlla ogni pagina HTML: titolo (lunghezza, doppioni), descrizione (presente, lunghezza, doppioni),
un solo H1, indirizzo canonico, immagini senza testo alternativo, anteprima social, dati strutturati,
"non indicizzare", e che sitemap.xml e robots.txt ci siano.
"""
import csv, json, os, re, sys
from collections import Counter
from bs4 import BeautifulSoup

T_MIN, T_MAX, D_MIN, D_MAX = 15, 60, 70, 160


def pagine(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("node_modules", "_astro", "pagefind", ".git")]
        for f in sorted(files):
            if f.endswith(".html") and f != "404.html":
                p = os.path.join(d, f)
                rel = "/" + os.path.relpath(p, root).replace(os.sep, "/")
                yield p, re.sub(r"index\.html$", "", rel)


def analizza(path):
    soup = BeautifulSoup(open(path, encoding="utf-8", errors="replace").read(), "html.parser")
    head = soup.head or soup
    meta = lambda **kw: (head.find("meta", attrs=kw) or {}).get("content", "") if head.find("meta", attrs=kw) else ""
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    desc = meta(name="description").strip()
    canon = head.find("link", rel=lambda r: r and "canonical" in r)
    robots = meta(name="robots").lower()
    ld = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(s.string or "")
            ld += [x.get("@type", "?") for x in (d if isinstance(d, list) else d.get("@graph", [d]))]
        except (ValueError, AttributeError):
            ld.append("errore")
    imgs = [i for i in soup.find_all("img") if not (i.get("alt") or "").strip() and i.get("role") != "presentation"]
    return {"titolo": title, "descrizione": desc, "h1": len(soup.find_all("h1")),
            "canonico": canon.get("href", "") if canon else "", "noindex": "noindex" in robots,
            "og_image": bool(meta(property="og:image")), "dati": ", ".join(sorted(set(map(str, ld)))),
            "img_senza_alt": len(imgs), "lang": (soup.html or {}).get("lang", "") if soup.html else ""}


def main(root, csv_out=None, solo=False):
    if os.path.isdir(os.path.join(root, "dist")) and not os.path.isfile(os.path.join(root, "index.html")):
        root = os.path.join(root, "dist")
    rows = sorted(((u, analizza(p)) for p, u in pagine(root)), key=lambda x: (x[0].count("/"), x[0]))
    if not rows:
        sys.exit("Nessuna pagina HTML in %s (per un progetto Astro: prima npm run build)." % root)
    dup_t = Counter(r["titolo"] for _u, r in rows if r["titolo"] and not r["noindex"])
    dup_d = Counter(r["descrizione"] for _u, r in rows if r["descrizione"] and not r["noindex"])
    for u, r in rows:
        p = []
        t, d = r["titolo"], r["descrizione"]
        if not t:
            p.append("senza titolo")
        elif len(t) > T_MAX:
            p.append("titolo lungo")
        elif len(t) < T_MIN:
            p.append("titolo corto")
        if t and dup_t[t] > 1:
            p.append("titolo uguale ad altre %d" % (dup_t[t] - 1))
        if not d:
            p.append("senza descrizione")
        elif len(d) > D_MAX:
            p.append("descrizione lunga")
        elif len(d) < D_MIN:
            p.append("descrizione corta")
        if d and dup_d[d] > 1:
            p.append("descrizione uguale ad altre %d" % (dup_d[d] - 1))
        if r["h1"] == 0:
            p.append("senza H1")
        elif r["h1"] > 1:
            p.append("più H1")
        if not r["canonico"]:
            p.append("senza canonico")
        if not r["og_image"]:
            p.append("senza immagine social")
        if r["img_senza_alt"]:
            p.append("%d immagini senza alt" % r["img_senza_alt"])
        if "errore" in r["dati"]:
            p.append("dati strutturati non validi")
        r["problemi"] = p
    sito = []
    for f in ("sitemap.xml", "robots.txt"):
        if not os.path.isfile(os.path.join(root, f)):
            sito.append("manca %s" % f)
    rb = os.path.join(root, "robots.txt")
    if os.path.isfile(rb) and re.search(r"(?im)^disallow:\s*/\s*$", open(rb, encoding="utf-8", errors="replace").read()):
        sito.append("robots.txt blocca tutto il sito (Disallow: /)")
    sm = os.path.join(root, "sitemap.xml")
    if os.path.isfile(sm) and "example.com" in open(sm, encoding="utf-8", errors="replace").read():
        sito.append("sitemap.xml con il dominio d'esempio: imposta site in astro.config.mjs")
    langs = Counter(r["lang"] for _u, r in rows)
    if "" in langs:
        sito.append("%d pagine senza lang nell'elemento html" % langs[""])

    print("| Pagina | Titolo | Car. | Descrizione | Car. | Problemi |")
    print("|---|---|---|---|---|---|")
    for u, r in rows:
        if solo and not r["problemi"]:
            continue
        cut = lambda s, n: s if len(s) <= n else s[:n - 1] + "…"
        print("| %s%s | %s | %d | %s | %d | %s |" % (u, " (noindex)" if r["noindex"] else "", cut(r["titolo"], 50).replace("|", "/"),
              len(r["titolo"]), cut(r["descrizione"], 50).replace("|", "/"), len(r["descrizione"]), ", ".join(r["problemi"]) or "ok"))
    ok = sum(1 for _u, r in rows if not r["problemi"])
    print("\n%d pagine, %d senza problemi." % (len(rows), ok))
    tot = Counter(re.sub(r" altre \d+$", " altre pagine", re.sub(r"^\d+ ", "", x)) for _u, r in rows for x in r["problemi"])
    if tot:
        print("Più frequenti: " + ", ".join("%s (%d)" % kv for kv in tot.most_common(5)))
    for x in sito:
        print("Sito: " + x)
    if csv_out:
        with open(csv_out, "w", newline="", encoding="utf-8") as fo:
            w = csv.writer(fo)
            w.writerow(["pagina", "titolo", "car_titolo", "descrizione", "car_descrizione", "h1", "canonico", "noindex",
                        "immagine_social", "dati_strutturati", "immagini_senza_alt", "problemi"])
            for u, r in rows:
                w.writerow([u, r["titolo"], len(r["titolo"]), r["descrizione"], len(r["descrizione"]), r["h1"], r["canonico"],
                            "sì" if r["noindex"] else "", "sì" if r["og_image"] else "", r["dati"], r["img_senza_alt"],
                            "; ".join(r["problemi"])])
        print("Tabella completa: %s" % csv_out)


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    out = None
    if "--csv" in a:
        i = a.index("--csv"); out = a[i + 1]; del a[i:i + 2]
    solo = "--solo-problemi" in a
    a = [x for x in a if x != "--solo-problemi"]
    if len(a) != 1:
        sys.exit(__doc__)
    main(a[0], out, solo)
