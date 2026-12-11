# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Riconoscitore generico della pagina prodotto (template HTML Bootstrap/Tailwind, non WooCommerce):
campi del tipo standard 'prodotto', varianti, specifiche, recensioni e collegamenti al carrello (mcdx shop).

Uso:  mcdx_product.py pagina-prodotto.html cartella-uscita
"""
import json, os, re, sys
from bs4 import BeautifulSoup, Tag

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph

CUR = r"(?:[$€£]\s?\d[\d.,]*|\d[\d.,]*\s?(?:€|EUR|USD))"
LOREM = re.compile(r"lorem|ipsum|dolor sit|quis autem|temporibus|vivamus|consectetur|nemo enim|sed ut perspiciatis|at vero eos", re.I)


def cls(e):
    return " ".join(e.get("class", [])) if isinstance(e, Tag) else ""


def txt(e):
    return re.sub(r"\s+", " ", e.get_text(" ", strip=True)).strip() if isinstance(e, Tag) else ""


def find(root, rx, names=None):
    for e in root.find_all(names or True):
        if re.search(rx, cls(e), re.I):
            return e
    return None


def analyze(html):
    s = BeautifulSoup(html, "html.parser")
    rep, campi, voce, shop, elenchi, avvisi = [], {}, {}, [], [], []

    def mark(e, value):
        if isinstance(e, Tag) and not e.get("data-mcdx"):
            e["data-mcdx"] = value

    def add(f, tipo, e, valore=None, nota="", **kw):
        campi.setdefault(f, {"tipo": tipo, "etichetta": ph.label(f), "tipo_esplicito": True, **kw})
        if valore not in (None, "", []):
            voce[f] = valore
        if e is not None:
            mark(e, f if not tipo.startswith("ref") else f)
        where = (e.name + ("." + cls(e).split()[0] if cls(e) else "")) if isinstance(e, Tag) else "-"
        v = ", ".join(map(str, valore)) if isinstance(valore, list) else valore
        rep.append((f, tipo, where, v if v is not None else "", nota))

    # 1. la sezione prodotto: contiene un h1, un prezzo e un pulsante "aggiungi al carrello"
    btn_rx = re.compile(r"add to cart|aggiungi al carrello|add to bag|acquista|buy", re.I)
    def ok(sec):
        return sec.find("h1") and re.search(CUR, txt(sec)) and any(btn_rx.search(txt(b)) for b in sec.find_all(["button", "a"]))
    # prima le sezioni (comprendono galleria e schede), poi i div; vince la più interna
    root = None
    for names in (["section", "article"], ["main"], ["div"]):
        for sec in s.find_all(names):
            if ok(sec):
                root = sec
        if root is not None:
            break
    if root is None:
        return None
    title = next((h for h in root.find_all("h1") if re.search(r"title|name|product", cls(h), re.I)), root.find("h1"))
    add("nome", "text", title, txt(title), obbligatorio=True)

    # 2. prezzi: attuale e di listino (barrato); lo sconto in % si calcola, non si scrive
    cur = find(root, r"current-price|sale-price|new-price|price-now|\bprice\b(?!-block)")
    old = find(root, r"original-price|old-price|regular-price|price-old|compare") or root.find("del")
    if old is not None and cur is not None:
        add("prezzo", "price", old, txt(old), "prezzo di listino (barrato)", obbligatorio=True)
        add("prezzo_scontato", "price", cur, txt(cur), "prezzo attuale")
    elif cur is not None:
        add("prezzo", "price", cur, txt(cur), obbligatorio=True)
    for e in root.find_all(True):
        if re.search(r"sale-tag|badge-sale|savings|discount|save", cls(e), re.I) and re.search(r"%|save|risparmi", txt(e), re.I):
            mark(e, "calcolato:sconto")
            rep.append(("sconto", "calcolato", e.name + "." + cls(e).split()[0], txt(e), "dai due prezzi, non è un campo"))

    cat = find(root, r"categor")
    if cat is not None:
        add("categoria", "ref:categoria", cat, txt(cat))

    rat = find(root, r"rating")
    if rat is not None:
        mark(rat, "calcolato:valutazione")
        rep.append(("valutazione", "calcolato", "div." + cls(rat).split()[0], txt(rat), "media delle recensioni approvate"))

    d = find(root, r"description-text|short-desc|excerpt|summary|product-desc", ["div", "p"])
    if d is not None:
        add("descrizione_breve", "multiline", d, txt(d)[:80] + "…")

    # 3. disponibilità e quantità
    st = find(root, r"in-stock|out-of-stock|stock|availability")
    if st is not None:
        add("disponibile", "bool", st, bool(re.search(r"in stock|disponibil", txt(st), re.I)))
    rem = next((e for e in root.find_all(True) if re.search(r"remaining|rimast|disponibili|left", txt(e), re.I)
                and re.search(r"\d+", txt(e)) and not e.find(True, recursive=False)), None)
    if rem is not None:
        add("quantita", "number", rem, int(re.search(r"\d+", txt(rem)).group()), "aggiornata dagli ordini (mcdx shop)")

    # 4. varianti: campioni colore / taglia con data-color, data-size o classi swatch
    for kind, rx in (("colore", r"color|colour|swatch"), ("taglia", r"size|taglia")):
        opts = [e for e in root.find_all(True) if e.get(f"data-{'color' if kind == 'colore' else 'size'}")
                or (re.search(rx, cls(e), re.I) and e.name in ("button", "label", "div", "span") and re.search(r"swatch|option-item|size-btn", cls(e), re.I))]
        vals = [o.get("data-color") or o.get("data-size") or txt(o) for o in opts]
        vals = [v for v in dict.fromkeys(vals) if v]
        if vals:
            box = opts[0].parent
            mark(box, f"variante:{kind}")
            mark(opts[0], "modello:opzione")
            add(f"varianti_{kind}", "list", None, vals, "attributo delle varianti: ogni valore può avere prezzo, disponibilità e immagine")

    # 5. galleria: miniature con data-image o immagini nella colonna galleria
    thumbs = [e.get("data-image") for e in root.find_all(attrs={"data-image": True})]
    main_img = next((i for i in root.find_all("img") if re.search(r"main|zoom|product", (i.get("id") or "") + cls(i), re.I)), None)
    if main_img is not None:
        add("immagine", "image", main_img, main_img.get("src"), obbligatorio=True)
    if thumbs:
        g = root.find(attrs={"data-image": True}).parent
        mark(g, "galleria")
        add("galleria", "gallery", None, thumbs, f"{len(thumbs)} immagini dalle miniature")

    # 6. schede: descrizione, specifiche (tabelle chiave/valore raggruppate), recensioni
    for pane in root.find_all(True, id=True):
        pid = pane["id"].lower()
        if re.search(r"desc", pid) and "descrizione" not in campi:
            add("descrizione", "rich", pane, f"{len(txt(pane))} caratteri", "testo formattato con titoli, elenchi, riquadri")
        elif re.search(r"spec|tecnic|scheda", pid):
            gruppi = {}
            for grp in pane.find_all(True):
                h = grp.find(["h3", "h4", "h5"], recursive=False)
                t = grp.find("table", recursive=False)
                if h is not None and t is not None:
                    gruppi[txt(h)] = {txt(r.find_all("td")[0]): txt(r.find_all("td")[1]) for r in t.find_all("tr") if len(r.find_all("td")) == 2}
            if gruppi:
                mark(pane, "specifiche")
                add("specifiche", "groups", None, [f"{g} ({len(v)})" for g, v in gruppi.items()],
                    "gruppi di righe nome/valore: un elenco ripetibile nel data entry")
                voce["specifiche"] = gruppi
        elif re.search(r"review|feedback|recension", pid):
            mark(pane, "recensioni")
            rep.append(("recensioni", "dinamico", "#" + pane["id"], f"{len(pane.find_all('article'))} recensioni d'esempio",
                        "si gestiscono come i commenti: invio, approvazione via email, pubblicazione"))

    # 7. pulsanti di vendita e carrello: collegamenti a mcdx shop (data-mcdx-carrello)
    for b in s.find_all(["button", "a", "input"]):
        t, c = txt(b) + " " + (b.get("title") or ""), cls(b)
        if re.search(r"add to cart|aggiungi al carrello|add-cart", t + c, re.I):
            b["data-mcdx-carrello"] = "aggiungi"; shop.append(("aggiungi al carrello", c))
        elif re.search(r"instant|buy now|acquista subito|purchase", t + c, re.I):
            b["data-mcdx-carrello"] = "acquista"; shop.append(("acquista subito → checkout", c))
        elif re.search(r"wishlist|fav|preferit", t + c, re.I):
            b["data-mcdx-carrello"] = "preferiti"; shop.append(("preferiti (salvati nel browser)", c))
        elif b.name == "input" and re.search(r"quantity|qty", c, re.I):
            b["data-mcdx-carrello"] = "quantita"; shop.append(("quantità", c))
    cart_items = s.select("[class*=cart-item]:not([class*=cart-item-])")
    if cart_items:
        cart_items[0]["data-mcdx-carrello"] = "modello-riga"
        for x in cart_items[1:]:
            x["data-mcdx"] = "esempio"
        shop.append(("riga del carrello (modello)", cls(cart_items[0])))
    for sel, role in (("[class*=count-dot],[class*=cart-count],[class*=badge-count]", "numero-articoli"),
                      ("[class*=subtotal-price],[class*=cart-total]", "totale")):
        e = s.select_one(sel)
        if e is not None:
            e["data-mcdx-carrello"] = role
            shop.append((role.replace("-", " "), cls(e)))

    # 8. elenchi filtrati nel menu (In evidenza / Novità / Saldi): stessa scheda prodotto, filtri diversi
    for pane in s.select(".tab-pane"):
        cards = pane.select("[class*=product-card]")
        if len(cards) >= 2:
            label = (pane.get("id") or "").split("-")[0]
            filtro = {"featured": "in_evidenza", "new": "-data (novità)", "sale": "prezzo_scontato (in offerta)"}.get(label, label)
            mark(pane.select_one("[class*=product-grid]") or pane, f"elenco:prodotto")
            mark(cards[0], "modello:prodotto")
            for c in cards[1:]:
                mark(c, "esempio")
            elenchi.append((label, len(cards), filtro))

    # 9. parti uguali per tutti i prodotti e contenuto d'esempio
    perks = find(root, r"perk|benefit|feature-badges|trust")
    if perks is not None:
        mark(perks, "fisso:impostazioni-negozio")
        avvisi.append("Vantaggi (spedizione gratuita, resi, garanzia): uguali per tutti i prodotti → Impostazioni del negozio, non campi del prodotto.")
    if LOREM.search(txt(root)):
        avvisi.append("Testi d'esempio in latino (lorem ipsum): il prodotto della pagina non viene importato come prima voce.")
        voce = {}
    if s.select_one("[class*=breadcrumb]") is not None:
        avvisi.append("Briciole di pane presenti: verranno generate dalla gerarchia delle categorie.")
    return {"campi": campi, "voce": voce, "carrello": shop, "elenchi": elenchi, "avvisi": avvisi, "resoconto": rep, "html": str(s)}


def main(src, out):
    r = analyze(open(src, encoding="utf-8", errors="replace").read())
    if r is None:
        print("Non sembra una pagina prodotto (manca h1 + prezzo + pulsante d'acquisto).")
        return 1
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "pagina-marcata.html"), "w", encoding="utf-8").write(r["html"])
    schema = {"prodotto": {"campi": dict(r["campi"]), "elenchi": [], "dettaglio": "product-details.html", "standard": True},
              "categoria": {"campi": {"nome": {"tipo": "text", "etichetta": "Nome", "obbligatorio": True, "tipo_esplicito": True},
                                      "descrizione": {"tipo": "multiline", "etichetta": "Descrizione", "tipo_esplicito": True}},
                            "elenchi": [], "dettaglio": None}}
    for f, v in schema["prodotto"]["campi"].items():          # tipi senza equivalente diretto in Keystatic
        if v["tipo"] == "groups":
            v["tipo"] = "list"; v["etichetta"] = "Specifiche (gruppo: nome = valore)"
    open(os.path.join(out, "keystatic-collezioni.ts"), "w", encoding="utf-8").write(ph.keystatic(schema) + "\n")
    print("| Campo | Tipo | Elemento | Valore | Nota |\n|---|---|---|---|---|")
    for f, t, w, v, n in r["resoconto"]:
        print(f"| {f} | {t} | `{w}` | {str(v)[:60]} | {n} |")
    print("\nCollegamenti al carrello (mcdx shop):")
    for a, c in r["carrello"]:
        print(f"  {a}  ← .{c.split()[0] if c else ''}")
    print("\nElenchi nel menu:")
    for l, n, fl in r["elenchi"]:
        print(f"  {l}: {n} schede → filtro {fl}")
    print("\nAvvisi:")
    for a in r["avvisi"]:
        print("  - " + a)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
