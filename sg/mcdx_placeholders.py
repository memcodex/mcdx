# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Segnaposto nei template (sintassi Liquid): tipi di contenuto, schede modello, pagine di dettaglio,
regole del data entry, voci d'esempio e schema per Keystatic.

  {{ prodotto.nome | obbligatorio }}
  {{ prodotto.prezzo | prezzo | obbligatorio }}
  {{ prodotto.categoria | scelta: "Rossi, Bianchi, Bollicine" }}
  {{ prodotto.descrizione_breve | max: "160" | aiuto: "Compare nelle schede e su Google" }}
  {{ evento.data | data: "gg/mm/aaaa" }}

Il segnaposto può stare nel testo o negli attributi alt, href, title, content, aria-label.
"""
import re
from bs4 import NavigableString, Tag

PH = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\.([a-z][a-z0-9_]*)(?::([a-z]+))?"
                r"((?:\s*\|\s*[a-z_]+(?:\s*:\s*\"[^\"]*\")?)*)\s*\}\}")
FILT = re.compile(r"\|\s*([a-z_]+)(?:\s*:\s*\"([^\"]*)\")?")
DATE_RX = re.compile(r"\b(?:(?:january|february|march|april|may|june|july|august|september|october|november|december|"
                     r"gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"
                     r"\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
                     r"settembre|ottobre|novembre|dicembre|january|february|march|april|may|june|july|august|september|"
                     r"october|november|december)\s+\d{4}|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})\b", re.I)
ATTRS = ("alt", "href", "title", "content", "aria-label", "src", "data-src")
TYPES = {  # filtro di tipo -> tipo interno
    "testo": "text", "breve": "text", "lungo": "multiline", "ricco": "rich", "numero": "number",
    "prezzo": "price", "data": "date", "immagine": "image", "link": "url", "elenco": "list", "sino": "bool",
    "scelta": "select",
}
RULES = ("obbligatorio", "max", "aiuto", "scelta")

# Tipi standard: campi, tipi e regole già definiti (WordPress, WooCommerce, schema.org).
# "base" = sempre presenti nel data entry, anche se il template non li mostra (servono a
# pagine riepilogative, ordinamento e SEO); gli altri compaiono solo se usati nel template.
STANDARD = {
    "articolo": {"alias": ("post", "news", "notizia", "blog"), "base": ("titolo", "data", "immagine", "riassunto", "testo", "categoria"),
                 "campi": {"titolo": ("text", True), "data": ("date", True), "autore": ("ref:autore", False),
                           "immagine": ("image", False), "riassunto": ("multiline", False), "testo": ("rich", True),
                           "categoria": ("ref:categoria", False), "tag": ("list", False)}},
    "prodotto": {"alias": ("product", "articolo_shop"), "base": ("nome", "prezzo", "immagine", "descrizione_breve", "descrizione", "categoria", "disponibile"),
                 "campi": {"nome": ("text", True), "prezzo": ("price", True), "prezzo_scontato": ("price", False),
                           "immagine": ("image", True), "galleria": ("gallery", False), "descrizione_breve": ("multiline", False),
                           "descrizione": ("rich", False), "categoria": ("ref:categoria", False), "tag": ("list", False),
                           "codice": ("text", False), "disponibile": ("bool", False)}},
    "categoria": {"alias": ("category",), "base": ("nome", "descrizione"),
                  "campi": {"nome": ("text", True), "descrizione": ("multiline", False), "immagine": ("image", False),
                            "padre": ("ref:categoria", False)}},
    "autore": {"alias": ("author",), "base": ("nome",),
               "campi": {"nome": ("text", True), "foto": ("image", False), "biografia": ("multiline", False)}},
}


def infer(field):
    f = field.lower()
    rules = [(r"immagin|foto|img|logo|cover|copertina", "image"), (r"prezzo|price|costo|importo", "price"),
             (r"^data|date|giorno|quando", "date"), (r"link|url|indirizzo_web", "url"),
             (r"descrizione_breve|riassunto|estratto|sottotitolo", "multiline"),
             (r"descrizione|testo|contenuto|corpo|body", "rich"), (r"quantit|numero|posti|durata_min", "number"),
             (r"disponibil|attivo|in_evidenza", "bool")]
    for rx, t in rules:
        if re.search(rx, f):
            return t
    return "text"


def label(field):
    return field.replace("_", " ").capitalize()


def parse(m):
    """dal segnaposto alle sue regole: tipo esplicito, obbligatorio, max, aiuto, scelte, formato"""
    spec = {"tipo": TYPES.get(m.group(3)) if m.group(3) else None}
    for name, arg in FILT.findall(m.group(4) or ""):
        if name in TYPES and name != "scelta":
            spec["tipo"] = TYPES[name]
            if name == "data" and arg:
                spec["formato"] = arg
        elif name == "obbligatorio":
            spec["obbligatorio"] = True
        elif name == "max" and arg.isdigit():
            spec["max"] = int(arg)
        elif name == "aiuto":
            spec["aiuto"] = arg
        elif name == "scelta":
            spec["tipo"] = "select"
            spec["scelte"] = [o.strip() for o in arg.split(",") if o.strip()]
        else:
            spec.setdefault("filtri_sconosciuti", []).append(name)
    return spec


def occurrences(soup):
    """(elemento, tipo, campo, regole, dove, testo_originale) per ogni segnaposto della pagina"""
    out = []
    for s in soup.find_all(string=PH):
        if isinstance(s, NavigableString) and s.parent.name not in ("script", "style"):
            for m in PH.finditer(str(s)):
                out.append((s.parent, m.group(1), m.group(2), parse(m), "testo", str(s)))
    for e in soup.find_all(True):
        for a in ATTRS:
            v = e.get(a)
            if isinstance(v, str):
                for m in PH.finditer(v):
                    out.append((e, m.group(1), m.group(2), parse(m), a, v))
    return out


def fine(e):
    return tuple((d.name, tuple(sorted(d.get("class", [])))) for d in e.find_all(True))


def model_for(elements):
    """il riquadro più ampio che contiene i segnaposto di UNA voce: si sale finché il genitore
    contiene altri riquadri uguali (un elenco) o la pagina finisce"""
    anc = elements[0]
    while anc is not None and not all(any(p is anc for p in e.parents) or e is anc for e in elements):
        anc = anc.parent
    node = anc
    while node is not None and node.parent is not None and node.parent.name != "body":
        sibs = [c for c in node.parent.find_all(recursive=False) if c is not node]
        if any(fine(c) == fine(node) or (c.name == node.name and classi(c) == classi(node)) for c in sibs):
            return node, True                      # trovato l'elenco: node è la voce modello
        node = node.parent
    return anc, False


def path_to(root, el):
    """posizione di el dentro root come elenco di indici fra i figli-tag"""
    path, cur = [], el
    while cur is not root:
        sib = [c for c in cur.parent.children if isinstance(c, Tag)]
        path.append(next(i for i, c in enumerate(sib) if c is cur))
        cur = cur.parent
    return list(reversed(path))


def follow(root, path):
    cur = root
    for i in path:
        kids = [c for c in cur.children if isinstance(c, Tag)]
        if i >= len(kids):
            return None
        cur = kids[i]
    return cur


def capture(template_text, example_text, field):
    """valore del campo nella scheda d'esempio: il testo del modello diventa un'espressione
    (es. '{{ prodotto.prezzo }} €' -> '(.+?) €') applicata al testo dell'esempio"""
    parts, names, pos = [], [], 0
    for m in PH.finditer(template_text):
        parts.append(re.escape(template_text[pos:m.start()]))
        parts.append("(.+?)")
        names.append(m.group(2))
        pos = m.end()
    parts.append(re.escape(template_text[pos:]))
    rx = re.sub(r"(\\\s)+", r"\\s*", "".join(parts))
    mm = re.fullmatch(r"\s*" + rx + r"\s*", example_text, re.S)
    if mm and field in names:
        return mm.group(names.index(field) + 1).strip()
    return None


def slugify(s):
    s = s.lower()
    for a, b in (("àáâä", "a"), ("èéêë", "e"), ("ìíîï", "i"), ("òóôö", "o"), ("ùúûü", "u")):
        s = re.sub(f"[{a}]", b, s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def merge(fields, f, spec, where, conflicts, t):
    cur = fields.get(f)
    std = STANDARD.get(t, {}).get("campi", {}).get(f)
    if cur is None:
        tipo = spec.get("tipo") or (std[0] if std else infer(f))
        fields[f] = {"tipo": tipo, "etichetta": label(f), "trovato_in": where,
                     "tipo_esplicito": bool(spec.get("tipo")) or bool(std)}
        if std:
            fields[f]["standard"] = True
            if std[1]:
                fields[f]["obbligatorio"] = True
        cur = fields[f]
    elif spec.get("tipo"):
        if cur["tipo_esplicito"] and cur["tipo"] != spec["tipo"]:
            conflicts.append(f"{t}.{f}: tipo {cur['tipo']} e {spec['tipo']} in due punti del template")
        elif not cur["tipo_esplicito"]:
            cur["tipo"], cur["tipo_esplicito"] = spec["tipo"], True
    for k in ("obbligatorio", "max", "aiuto", "formato"):
        if k in spec:
            cur[k] = spec[k]
            cur.setdefault("regole_dal_template", []).append(k)
    if spec.get("scelte"):
        cur["scelte"] = spec["scelte"]
    for x in spec.get("filtri_sconosciuti", []):
        conflicts.append(f"{t}.{f}: filtro sconosciuto '{x}' (ignorato)")


def classi(e):
    """classi della scheda senza quelle proprie di ogni voce (Bootstrap Studio: item-<slug>, item-tag-<slug>)"""
    return {c for c in e.get("class", []) if not c.startswith("item-")}


def apply(soups, report):
    """marca modelli, elenchi e pagine di dettaglio; restituisce schema, voci d'esempio e segnalazioni"""
    schema, entries, conflicts = {}, {}, []
    for page, soup in soups.items():
        occ = occurrences(soup)
        if not occ:
            continue
        by_type = {}
        for el, t, f, spec, where, raw in occ:
            by_type.setdefault(t, []).append((el, f, spec, where, raw))
            fields = schema.setdefault(t, {"campi": {}, "elenchi": [], "dettaglio": None})["campi"]
            merge(fields, f, spec, where, conflicts, t)
        # schede già marcate come modello (es. da mcdx sites mark): ognuna è un elenco a sé
        groups = []
        for m in soup.find_all(attrs={"data-mcdx": re.compile(r"^modello:")}):
            t = m["data-mcdx"].split(":", 1)[1]
            its = [i for i in by_type.get(t, []) if i[0] is m or any(p is m for p in i[0].parents)]
            if its:
                groups.append((t, its, m))
        taken = {id(i[0]) for _t, its, _m in groups for i in its}
        for t, items in by_type.items():
            rest = [i for i in items if id(i[0]) not in taken]
            if rest:
                groups.append((t, rest, None))
        for t, items, premarked in groups:
            seen = set()
            items_unique = [i for i in items if not (i[1] in seen or seen.add(i[1]))]
            node, is_list = (premarked, True) if premarked is not None else model_for([i[0] for i in items])
            if is_list:
                node["data-mcdx"] = f"modello:{t}"
                parent = node.parent
                if not str(parent.get("data-mcdx", "")).startswith("elenco:"):
                    parent["data-mcdx"] = f"elenco:{t}"
                examples = []
                for c in parent.find_all(recursive=False):
                    if c is node or not isinstance(c, Tag) or c.get("data-mcdx") not in (None, "esempio"):
                        continue
                    if c.name != node.name or classi(c) != classi(node):
                        continue      # separatori e altri elementi dell'elenco: non sono schede
                    c["data-mcdx"] = "esempio"
                    examples.append(c)
                schema[t]["elenchi"].append(page)
                schema[t]["campi_scheda"] = sorted(set(schema[t].get("campi_scheda", [])) | set(i[1] for i in items))
                report.append((page, f"elenco:{t}", f"modello con {len(set(i[1] for i in items))} campi, {len(examples)} schede di esempio", "alta"))
                # voci d'esempio: si leggono dalle schede accanto al modello, campo per campo
                for ex in examples:
                    entry = {}
                    for el, f, spec, where, raw in items:
                        if f in ("link", "url"):
                            continue
                        twin = follow(ex, path_to(node, el))
                        if twin is None:
                            if schema[t]["campi"][f]["tipo"] == "date":   # data fuori dal suo elemento
                                mm = DATE_RX.search(ex.get_text(" ", strip=True))
                                if mm: entry[f] = mm.group(0)
                            continue
                        if schema[t]["campi"][f]["tipo"] == "image":
                            val = twin.get("src") if twin.name == "img" else None
                        elif where == "testo":
                            val = capture(raw, twin.get_text(" ", strip=True), f)
                        else:
                            val = capture(raw, twin.get(where, ""), f)
                        if not val and schema[t]["campi"][f]["tipo"] == "date":   # data fuori dal suo elemento
                            mm = DATE_RX.search(ex.get_text(" ", strip=True))
                            val = mm.group(0) if mm else None
                        if val:
                            entry[f] = val
                    if entry:
                        entries.setdefault(t, []).append(entry)
            else:
                schema[t]["dettaglio"] = page
                soup.body["data-mcdx-pagina"] = t
                report.append((page, f"pagina:{t}", f"pagina di dettaglio con {len(set(i[1] for i in items))} campi", "alta"))
            for el, f, spec, where, raw in items_unique:
                kind = "automatico: indirizzo della pagina di dettaglio" if f in ("link", "url") else f"{schema[t]['campi'][f]['tipo']} ({where})"
                report.append((page, f"{t}.{f}", kind, "alta"))
    for t in list(entries):
        canon = next((k for k, v in STANDARD.items() if t in v["alias"]), None)
        if canon:
            entries[canon] = entries.pop(t)
    standardize(schema, report)
    auto_rules(schema, entries, report)
    for c in conflicts:
        report.append(("schema", "attenzione", c, "da controllare"))
    return schema, entries, conflicts


def standardize(schema, report):
    """tipi standard: nome canonico, campi di base sempre presenti, categorie e autori come collezioni"""
    for t in list(schema):
        canon = next((k for k, v in STANDARD.items() if t in v["alias"]), None)
        if canon and canon not in schema:
            schema[canon] = schema.pop(t)
            report.append(("schema", f"tipo:{t}", f"riconosciuto come tipo standard '{canon}'", "alta"))
    for t in list(schema):
        if t not in STANDARD:
            continue
        d = schema[t]
        d["standard"] = True
        for f in STANDARD[t]["base"]:
            if f not in d["campi"]:
                tp, req = STANDARD[t]["campi"][f]
                d["campi"][f] = {"tipo": tp, "etichetta": label(f), "trovato_in": "tipo standard", "standard": True,
                                 "tipo_esplicito": True, **({"obbligatorio": True} if req else {})}
        report.append(("schema", f"tipo:{t}", "tipo standard: " + ", ".join(d["campi"]), "alta"))
        # le categorie (e gli autori) diventano collezioni collegate: servono alle pagine riepilogative
        for f, v in d["campi"].items():
            if v["tipo"].startswith("ref:"):
                ref = v["tipo"][4:]
                if ref not in schema:
                    schema[ref] = {"campi": {}, "elenchi": [], "dettaglio": None, "standard": True, "collegato_a": t}
                    for g in STANDARD[ref]["base"]:
                        tp, req = STANDARD[ref]["campi"][g]
                        schema[ref]["campi"][g] = {"tipo": tp, "etichetta": label(g), "trovato_in": "tipo standard",
                                                   "standard": True, "tipo_esplicito": True, **({"obbligatorio": True} if req else {})}
                    report.append(("schema", f"tipo:{ref}", f"collezione collegata a {t}: genera le pagine riepilogative", "alta"))


def auto_rules(schema, entries, report):
    """regole automatiche per chi non scrive regole: obbligatori, scelte dalle schede d'esempio, slug"""
    for t, d in schema.items():
        campi, scheda = d["campi"], set(d.get("campi_scheda", []))
        for f, v in campi.items():
            # obbligatori: nome, immagine e prezzo quando compaiono nella scheda modello
            if "obbligatorio" not in v and f in scheda and (f in ("nome", "titolo") or v["tipo"] in ("image", "price")):
                v["obbligatorio"] = True
                v["regola_automatica"] = "obbligatorio perché compare nella scheda"
                report.append(("schema", f"{t}.{f}", "obbligatorio (regola automatica)", "alta"))
            # categoria: menu a tendina con i valori delle schede d'esempio
            if f in ("categoria", "tipologia", "genere") and v["tipo"] == "text" and not v.get("scelte"):
                vals = sorted({e[f] for e in entries.get(t, []) if e.get(f)})
                if vals:
                    v["tipo"], v["scelte"] = "select", vals
                    v["regola_automatica"] = "scelte prese dalle schede d'esempio"
                    report.append(("schema", f"{t}.{f}", "scelta fra: " + ", ".join(vals) + " (regola automatica)", "media"))
        # campi collegati (categoria, autore): i valori delle schede d'esempio diventano voci della collezione
        for f, v in campi.items():
            if v["tipo"].startswith("ref:"):
                ref = v["tipo"][4:]
                vals = sorted({e[f] for e in entries.get(t, []) if e.get(f)})
                for val in vals:
                    if not any(x.get("nome") == val for x in entries.get(ref, [])):
                        entries.setdefault(ref, []).append({"nome": val})
                    for e in entries.get(t, []):
                        if e.get(f) == val:
                            e[f] = slugify(val)
                if vals:
                    report.append(("schema", f"voci:{ref}", f"{len(vals)} {ref} dalle schede d'esempio: " + ", ".join(vals), "alta"))
        for e in entries.get(t, []):
            name = e.get("nome") or e.get("titolo")
            if name:
                e["slug"] = slugify(name)
        if entries.get(t):
            report.append(("schema", f"voci:{t}", f"{len(entries[t])} voci importate dalle schede d'esempio", "alta"))
    for t, es in entries.items():
        for e in es:
            if "slug" not in e and (e.get("nome") or e.get("titolo")):
                e["slug"] = slugify(e.get("nome") or e.get("titolo"))


def ks_field(f, v, t):
    """campo Keystatic (bozza: da verificare con la versione di Keystatic in uso)"""
    js = lambda x: re.sub(r"\s+", " ", str(x)).strip().replace("\\", "\\\\").replace("'", "\\'")   # stringa JS su una riga
    l = js(v["etichetta"])
    opts = []
    if v.get("aiuto"):
        opts.append("description: '%s'" % js(v["aiuto"]))
    req, mx = v.get("obbligatorio"), v.get("max")
    tp = v["tipo"]
    if tp in ("text", "multiline", "price"):
        if tp == "multiline":
            opts.append("multiline: true")
        if req or mx:
            lim = ", ".join(x for x in ("min: 1" if req else "", f"max: {mx}" if mx else "") if x)
            opts.append(f"validation: {{ length: {{ {lim} }} }}")
        lab = l + (" (es. 24,90)" if tp == "price" else "")
        return f"fields.text({{ label: '{lab}'" + "".join(", " + o for o in opts) + " })"
    if tp.startswith("ref:"):
        ref = tp[4:]
        if v.get("molti"):
            return f"fields.array(fields.relationship({{ label: '{l}', collection: '{ref}' }}), {{ label: '{l}' }})"
        return f"fields.relationship({{ label: '{l}', collection: '{ref}' }})"
    if tp == "gallery":
        return f"fields.array(fields.image({{ label: 'Immagine', directory: 'src/assets/{t}', publicPath: '@assets/{t}/' }}), {{ label: '{l}' }})"
    if tp == "select":
        ch = ", ".join(f"{{ label: '{c}', value: '{slugify(c)}' }}" for c in v.get("scelte", []))
        first = slugify(v["scelte"][0]) if v.get("scelte") else ""
        return f"fields.select({{ label: '{l}', options: [{ch}], defaultValue: '{first}'" + "".join(", " + o for o in opts) + " })"
    if req:
        opts.append("validation: { isRequired: true }")
    extra = "".join(", " + o for o in opts)
    return {
        "rich": f"fields.markdoc({{ label: '{l}'{extra} }})",
        "number": f"fields.integer({{ label: '{l}'{extra} }})",
        "date": f"fields.date({{ label: '{l}'{extra} }})",
        "image": f"fields.image({{ label: '{l}', directory: 'src/assets/{t}', publicPath: '@assets/{t}/'{extra} }})",
        "url": f"fields.url({{ label: '{l}'{extra} }})",
        "list": f"fields.array(fields.text({{ label: 'Voce' }}), {{ label: '{l}', itemLabel: p => p.value }})",
        "bool": f"fields.checkbox({{ label: '{l}' }})",
    }[tp]


def keystatic(schema):
    """bozza delle collezioni per keystatic.config.ts: è il data entry che vede il cliente"""
    out = ["// Generato da mcdx sites mark: collezioni ricavate dai segnaposto del template",
           "// (bozza: le opzioni dei campi vanno verificate con la versione di Keystatic in uso)", "collections: {"]
    for t, d in schema.items():
        campi = d["campi"]
        slug = next((f for f in campi if f in ("nome", "titolo", "title", "name")), next(iter(campi)))
        rich = next((f for f, v in campi.items() if v["tipo"] == "rich"), None)
        out += [f"  {t}: collection({{", f"    label: '{d.get('etichetta', label(t))}',", f"    slugField: '{slug}',",
                f"    path: 'src/content/{t}/*',",
                f"    format: {{ contentField: '{rich}' }}," if rich else "    format: { data: 'yaml' },", "    schema: {"]
        for f, v in campi.items():
            if f in ("link", "url"):
                continue          # l'indirizzo della scheda lo genera MCDX dalla pagina di dettaglio
            if f == slug:
                out.append(f"      {f}: fields.slug({{ name: {{ label: '{v['etichetta']}' }} }}),")
            else:
                out.append(f"      {f}: {ks_field(f, v, t)},")
        out += ["      // campi SEO aggiunti da MCDX Sites",
                "      seo_titolo: fields.text({ label: 'Titolo SEO' }),",
                "      seo_descrizione: fields.text({ label: 'Descrizione SEO', multiline: true }),",
                "    },", "  }),"]
    out.append("},")
    return "\n".join(out)
