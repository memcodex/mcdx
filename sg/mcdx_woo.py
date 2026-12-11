# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Riconoscitore WooCommerce: dalla pagina prodotto (anche salvata come HTML statico) al tipo standard
'prodotto' o 'libro', con attributi, collezioni collegate, voce e indirizzi da conservare.

Uso:  mcdx_woo.py pagina-prodotto.html cartella-uscita
"""
import json, os, re, sys
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph


def txt(e):
    return re.sub(r"\s+", " ", e.get_text(" ", strip=True)).strip() if e else ""


def isbn13(code):
    c = re.sub(r"[^0-9]", "", code or "")
    if len(c) != 13 or not c.startswith(("978", "979")):
        return False
    s = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(c[:12]))
    return (10 - s % 10) % 10 == int(c[12])


def num(price_text):
    m = re.search(r"(\d+(?:[.,]\d{3})*(?:[.,]\d{2})?)", price_text or "")
    return m.group(1) if m else ""


def field_name(label):
    return ph.slugify(label).replace("-", "_")


def analyze(html):
    s = BeautifulSoup(html, "html.parser")
    rep, campi, voce, collez, urls = [], {}, {}, {}, {}

    def add(f, tipo, fonte, valore=None, etichetta=None, **kw):
        campi.setdefault(f, {"tipo": tipo, "etichetta": etichetta or {"isbn": "ISBN", "quantita": "Quantità"}.get(f, ph.label(f)),
                             "trovato_in": fonte, "tipo_esplicito": True, **kw})
        if valore not in (None, "", []):
            voce[f] = valore
        rep.append((f, tipo, fonte, valore if not isinstance(valore, list) else ", ".join(map(str, valore))))

    if not (s.body and "single-product" in (s.body.get("class") or [])) and not s.select_one(".product_title"):
        return None
    ld = {}
    for j in s.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(j.string or "")
        except ValueError:
            continue
        for g in d.get("@graph", [d]) if isinstance(d, dict) else []:
            if g.get("@type") == "Product":
                ld = g

    add("nome", "text", "h1.product_title / JSON-LD", txt(s.select_one(".product_title")) or ld.get("name"), obbligatorio=True)
    pr = s.select_one("p.price, .summary .price")
    if pr is not None:
        reg, sale = pr.select_one("del"), pr.select_one("ins")
        if sale is not None:
            add("prezzo", "price", "p.price del", num(txt(reg)), obbligatorio=True)
            add("prezzo_scontato", "price", "p.price ins", num(txt(sale)))
        else:
            add("prezzo", "price", "p.price / JSON-LD offers", num(txt(pr)), obbligatorio=True)
    offers = ld.get("offers") or []
    offers = offers if isinstance(offers, list) else [offers]
    valuta = next((o.get("priceCurrency") for o in offers if o.get("priceCurrency")), "")
    imgs = [i.get("data-large_image") or i.get("data-src") or i.get("src") for i in s.select(".woocommerce-product-gallery__image img")]
    imgs = [i for i in imgs if i] or ([ld["image"]] if ld.get("image") else [])
    add("immagine", "image", ".woocommerce-product-gallery / JSON-LD", imgs[0] if imgs else None, obbligatorio=True)
    if len(imgs) > 1:
        add("galleria", "gallery", ".woocommerce-product-gallery", imgs[1:])
    desc = s.select_one("#tab-description")
    if desc is not None:
        h = desc.find(["h2"])
        if h is not None and txt(h).lower() in ("descrizione", "description"):
            h.extract()
        add("descrizione", "rich", "#tab-description", f"{len(txt(desc))} caratteri di testo formattato")

    # descrizione breve: spesso usata per scrivere dati a righe "Etichetta: valore"
    sd = s.select_one(".woocommerce-product-details__short-description")
    righe = {}
    if sd is not None:
        for line in re.split(r"\n|<br\s*/?>", sd.get_text("\n")):
            m = re.match(r"\s*([A-Za-zÀ-ÿ' ]{2,30}):\s*(.+?)\s*$", line)
            if m:
                righe[field_name(m.group(1))] = (m.group(1).strip(), m.group(2).strip())
        resto = [l for l in sd.get_text("\n").split("\n") if l.strip() and not re.match(r"\s*[A-Za-zÀ-ÿ' ]{2,30}:", l)]
        if resto:
            add("descrizione_breve", "multiline", ".short-description", " ".join(x.strip() for x in resto))
        elif righe:
            rep.append(("descrizione_breve", "-", ".short-description",
                        f"usata solo per {len(righe)} righe 'Etichetta: valore': diventano campi; la descrizione breve si potrà generare dai campi"))

    # categorie con gerarchia (briciole di pane / link delle categorie)
    cats = [(txt(a), a.get("href", "")) for a in s.select(".product_meta .posted_in a")]
    if cats:
        add("categoria", "ref:categoria", ".product_meta .posted_in", [ph.slugify(c) for c, _ in cats], molti=len(cats) > 1)
        collez["categoria"] = {"voci": [{"nome": c, "slug": ph.slugify(c), "indirizzo": u} for c, u in cats],
                               "gerarchia": " > ".join(c for c, _ in cats)}
        base = re.sub(r"^https?://[^/]+", "", cats[0][1]).split("/")[1] if cats[0][1] else ""
        urls["categoria"] = f"/{base}/<categoria>/<sottocategoria>/"
    tags = [txt(a) for a in s.select(".product_meta .tagged_as a")]
    sku = txt(s.select_one(".product_meta .sku")) or ld.get("sku", "")

    # attributi: la classe della riga dice il nome; pa_ = attributo globale (con archivio)
    for r in s.select("table.woocommerce-product-attributes tr"):
        cl = " ".join(r.get("class", []))
        m = re.search(r"--attribute_(pa_)?([a-z0-9_-]+)", cl)
        label = txt(r.th)
        vals = [txt(a) for a in r.select("td a")] or [v.strip() for v in txt(r.td).split(",") if v.strip()]
        if "--weight" in cl:
            add("peso", "text", "attributo peso (spedizione)", txt(r.td))
            continue
        if "--dimensions" in cl:
            add("dimensioni", "text", "attributo dimensioni (spedizione)", txt(r.td))
            continue
        if not m:
            continue
        f = field_name(m.group(2))
        links = [a.get("href", "") for a in r.select("td a")]
        if m.group(1) and links:
            add(f, f"ref:{f}", f"attributo globale pa_{m.group(2)}", [ph.slugify(v) for v in vals], etichetta=label, molti=len(vals) > 1)
            collez[f] = {"voci": [{"nome": v, "slug": ph.slugify(v), "indirizzo": u} for v, u in zip(vals, links)]}
            urls[f] = "/" + re.sub(r"^https?://[^/]+", "", links[0]).split("/")[1] + f"/<{f}>/"
        else:
            add(f, "list" if len(vals) > 1 else "text", f"attributo pa_{m.group(2)}" if m.group(1) else "attributo del prodotto",
                vals if len(vals) > 1 else (vals[0] if vals else ""))
        righe.pop(f, None)   # la stessa informazione era anche nella descrizione breve: vale l'attributo

    # righe della descrizione breve non coperte dagli attributi: nuovi campi
    for f, (lab, val) in righe.items():
        if f in ("autore", "autori", "traduttore", "curatore"):
            add(f, "ref:autore", f"riga '{lab}:' della descrizione breve", ph.slugify(val))
            collez.setdefault("autore", {"voci": []})["voci"].append({"nome": val, "slug": ph.slugify(val)})
        elif f in ("genere", "formato", "lingua", "rilegatura"):
            add(f, "select", f"riga '{lab}:' della descrizione breve", val, etichetta=lab, scelte=[val])
        else:
            add(f, "text", f"riga '{lab}:' della descrizione breve", val, etichetta=lab)

    # tag che ripetono un attributo (es. tag = editore)
    doppi = [t for t in tags if any(t == v["nome"] for c in collez.values() for v in c["voci"])]
    if doppi:
        rep.append(("tag", "-", ".tagged_as", f"{', '.join(doppi)}: ripete un attributo, non serve come campo separato"))
    elif tags:
        add("tag", "list", ".tagged_as", tags)

    # codice: un SKU che è un ISBN valido fa del prodotto un libro
    tipo = "prodotto"
    if isbn13(sku):
        add("isbn", "text", "SKU con ISBN-13 valido", sku, aiuto="13 cifre, controllo automatico")
        tipo = "libro"
    elif sku:
        add("codice", "text", ".sku", sku)
    st = txt(s.select_one(".stock"))
    q = re.match(r"(\d+)", st)
    add("disponibile", "bool", ".stock / JSON-LD availability",
        "InStock" in json.dumps(offers) or bool(q and int(q.group(1)) > 0))
    if q:
        add("quantita", "number", ".stock", int(q.group(1)), aiuto="aggiornata dagli ordini (mcdx shop)")

    url = ld.get("url") or (s.select_one("link[rel=canonical]") or {}).get("href", "")
    if url:
        urls[tipo] = re.sub(r"^https?://[^/]+", "", url)
    seo = {"meta_description": bool(s.select_one("meta[name=description]")),
           "open_graph": bool(s.select_one("meta[property='og:title']")),
           "json_ld": ld.get("@type", ""), "valuta": valuta}
    return {"tipo": tipo, "campi": campi, "voce": voce, "collezioni": collez, "indirizzi": urls, "seo": seo, "resoconto": rep}


def to_schema(r):
    schema = {r["tipo"]: {"campi": r["campi"], "elenchi": [], "dettaglio": "pagina prodotto", "standard": True}}
    for c in r["collezioni"]:
        lab = r["campi"].get(c, {}).get("etichetta", ph.label(c))
        schema[c] = {"etichetta": lab, "campi": {
            "nome": {"tipo": "text", "etichetta": "Nome", "obbligatorio": True, "tipo_esplicito": True},
            "descrizione": {"tipo": "multiline", "etichetta": "Descrizione", "tipo_esplicito": True}},
            "elenchi": [], "dettaglio": None}
        if c == "categoria":
            schema[c]["campi"]["padre"] = {"tipo": "ref:categoria", "etichetta": "Categoria padre", "tipo_esplicito": True}
    return schema


def main(src, out):
    r = analyze(open(src, encoding="utf-8", errors="replace").read())
    if r is None:
        print("Non è una pagina prodotto WooCommerce.")
        return 1
    os.makedirs(out, exist_ok=True)
    json.dump({k: v for k, v in r.items() if k != "resoconto"}, open(os.path.join(out, "woo-analisi.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    open(os.path.join(out, "keystatic-collezioni.ts"), "w", encoding="utf-8").write(ph.keystatic(to_schema(r)) + "\n")
    print(f"Tipo: {r['tipo']}\n\n| Campo | Tipo | Da dove | Valore |\n|---|---|---|---|")
    for f, t, fonte, v in r["resoconto"]:
        print(f"| {f} | {t} | {fonte} | {str(v)[:70]} |")
    print("\nCollezioni collegate (pagine riepilogative):")
    for c, d in r["collezioni"].items():
        print(f"  {c}: " + ", ".join(v["nome"] for v in d["voci"]) + (f"  (gerarchia: {d['gerarchia']})" if d.get("gerarchia") else ""))
    print("\nIndirizzi da conservare:")
    for k, v in r["indirizzi"].items():
        print(f"  {k}: {v}")
    print("\nSEO:", r["seo"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
