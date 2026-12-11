#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites schema — lo schema dei contenuti in un file che si scrive a mano: mcdx-schema.yaml.

Uso:  mcdx_schema.py <cartella-progetto> [--check]
      aggiorna keystatic.config.ts (e le cartelle dei contenuti) da mcdx-schema.yaml;
      con --controlla dice solo cosa cambierebbe.

Il formato:

    articolo:
      etichetta: Articoli
      campi:
        titolo: testo | obbligatorio
        data: data | obbligatorio
        categoria: categoria            # nome di un'altra collezione: collegamento
        tag: tag | molti                # più voci collegate
        riassunto:
          tipo: lungo
          max: 160
          aiuto: Compare nelle schede e su Google
        formato:
          tipo: scelta
          scelte: [Brossura, Cartonato, Ebook]
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yaml   # python3-yaml (mcdx la installa al bisogno)

# nome nel file → tipo interno (gli stessi nomi dei segnaposto {{ tipo.campo | prezzo }})
TIPI = {"testo": "text", "breve": "text", "lungo": "multiline", "ricco": "rich", "numero": "number",
        "prezzo": "price", "data": "date", "immagine": "image", "galleria": "gallery", "link": "url",
        "elenco": "list", "sino": "bool", "scelta": "select"}
NOMI = {v: k for k, v in reversed(list(TIPI.items()))}   # tipo interno → nome (il primo della tabella)
INTERNI = ("link", "url", "lettura")                       # campi calcolati: non vanno nel pannello

HEAD = """\
# Schema dei contenuti del sito: le collezioni del pannello Keystatic e i loro campi.
# Si modifica a mano; poi:  mcdx sites schema .   (aggiorna keystatic.config.ts e le cartelle)
#
#   campo: tipo | obbligatorio            forma breve
#   campo: { tipo: lungo, max: 160, aiuto: "Compare su Google", etichetta: "Riassunto" }
#
# Tipi: testo, lungo, ricco (testo formattato), numero, prezzo, data, immagine, galleria, link,
#       elenco (più righe di testo), sino (sì/no), scelta (con scelte: [A, B, C]),
#       oppure il nome di un'altra collezione: collegamento (| molti per più voci).
# Il primo campo tra nome/titolo è il nome della voce e ne fa l'indirizzo (slug).
# Un campo nuovo compare nel pannello; per mostrarlo nel sito va aggiunto anche nella pagina .astro.
"""


class Errore(Exception):
    pass


def dump(schema):
    """dallo schema interno (mcdx sites template) al testo di mcdx-schema.yaml"""
    out = [HEAD]
    for t, d in schema.items():
        campi = {f: v for f, v in d.get("campi", {}).items() if f not in INTERNI}
        if not campi:
            continue
        import mcdx_placeholders as ph   # tipi standard: ordine abituale dei campi, il nome per primo
        order = list(ph.STANDARD.get(t, {}).get("campi", {}))
        campi = dict(sorted(campi.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order)))
        out.append("%s:" % t)
        if d.get("etichetta"):
            out.append("  etichetta: %s" % q(d["etichetta"]))
        out.append("  campi:")
        for f, v in campi.items():
            tp = str(v.get("tipo", "text"))
            nome = tp[4:] if tp.startswith("ref:") else NOMI.get(tp, "testo")
            flags = [x for x in ("obbligatorio", "molti") if v.get(x)]
            extra = {k: v[k] for k in ("max", "aiuto", "etichetta", "scelte") if v.get(k)}
            if extra.get("etichetta") == ph.label(f):   # etichetta uguale a quella automatica: non serve scriverla
                del extra["etichetta"]
            if not extra:
                out.append("    %s: %s" % (f, " | ".join([nome] + flags)))
                continue
            out.append("    %s:" % f)
            out.append("      tipo: %s" % nome)
            for x in flags:
                out.append("      %s: true" % x)
            for k, val in extra.items():
                out.append("      %s: %s" % (k, "[%s]" % ", ".join(q(c) for c in val) if isinstance(val, list) else (str(val) if isinstance(val, int) else q(val))))
        out.append("")
    return "\n".join(out)


def q(s):
    s = str(s)
    return s if re.fullmatch(r"[\w àèéìòù.,'()/-]+", s) and not s[:1].isdigit() and s.strip() == s else json.dumps(s, ensure_ascii=False)


def load(text):
    """dal testo di mcdx-schema.yaml allo schema interno; Errore con un messaggio chiaro se qualcosa non va"""
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:
        m = getattr(e, "problem_mark", None)
        raise Errore("YAML non valido%s: %s" % (" alla riga %d" % (m.line + 1) if m else "", getattr(e, "problem", e)))
    if not isinstance(data, dict):
        raise Errore("Il file deve elencare le collezioni (articolo:, prodotto: …).")
    schema = {}
    for t, d in data.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", str(t)):
            raise Errore("Nome di collezione non valido: %s (lettere minuscole, cifre, _)" % t)
        if not isinstance(d, dict) or not isinstance(d.get("campi"), dict) or not d["campi"]:
            raise Errore("%s: manca l'elenco dei campi (campi:)" % t)
        coll = {"campi": {}}
        if d.get("etichetta"):
            coll["etichetta"] = str(d["etichetta"])
        for f, spec in d["campi"].items():
            if not re.fullmatch(r"[a-z][a-z0-9_]*", str(f)):
                raise Errore("%s: nome di campo non valido: %s (lettere minuscole, cifre, _)" % (t, f))
            coll["campi"][f] = campo(t, f, spec, data)
        schema[t] = coll
    for t, d in schema.items():   # collezioni collegate: si sa a chi
        for f, v in d["campi"].items():
            if v["tipo"].startswith("ref:"):
                schema[v["tipo"][4:]].setdefault("collegato_a", t)
    return schema


def campo(t, f, spec, data):
    where = "%s.%s" % (t, f)
    if spec is None:
        spec = "testo"
    if isinstance(spec, str):
        parts = [p.strip() for p in spec.split("|") if p.strip()]
        spec = {"tipo": parts[0] if parts else "testo"}
        for p in parts[1:]:
            m = re.fullmatch(r"max\s*:?\s*(\d+)", p)
            if m:
                spec["max"] = int(m.group(1))
            elif p in ("obbligatorio", "molti"):
                spec[p] = True
            else:
                raise Errore("%s: regola sconosciuta «%s» (obbligatorio, molti, max 160)" % (where, p))
    if not isinstance(spec, dict):
        raise Errore("%s: scrivi il tipo (es. testo | obbligatorio) oppure tipo:, aiuto: … su più righe" % where)
    unknown = set(spec) - {"tipo", "obbligatorio", "molti", "max", "aiuto", "etichetta", "scelte"}
    if unknown:
        raise Errore("%s: chiave sconosciuta %s" % (where, ", ".join(sorted(unknown))))
    nome = str(spec.get("tipo", "testo")).strip()
    if nome in TIPI:
        v = {"tipo": TIPI[nome]}
    elif nome in data:
        v = {"tipo": "ref:" + nome}
    else:
        raise Errore("%s: tipo sconosciuto «%s» (%s, o il nome di una collezione)" % (where, nome, ", ".join(TIPI)))
    for k in ("obbligatorio", "molti"):
        if spec.get(k):
            v[k] = True
    if spec.get("max") is not None:
        try:
            v["max"] = int(spec["max"])
        except (TypeError, ValueError):
            raise Errore("%s: max deve essere un numero" % where)
    for k in ("aiuto", "etichetta"):
        if spec.get(k):
            v[k] = str(spec[k])
    if v["tipo"] == "select":
        sc = spec.get("scelte")
        if isinstance(sc, str):
            sc = [x.strip() for x in sc.split(",")]
        if not sc:
            raise Errore("%s: una scelta ha bisogno delle scelte: [A, B, C]" % where)
        v["scelte"] = [str(x) for x in sc if str(x).strip()]
    elif spec.get("scelte"):
        raise Errore("%s: scelte vale solo con tipo: scelta" % where)
    if v.get("molti") and not v["tipo"].startswith("ref:"):
        raise Errore("%s: molti vale solo per i collegamenti a un'altra collezione" % where)
    return v


def differenze(old, new):
    righe = []
    for t in new:
        if t not in old:
            righe.append("+ collezione %s" % t)
            continue
        for f, v in new[t]["campi"].items():
            ov = old[t]["campi"].get(f)
            if ov is None:
                righe.append("+ %s.%s (%s)" % (t, f, nome_tipo(v)))
            elif ov != v:
                righe.append("~ %s.%s: %s → %s" % (t, f, desc(ov), desc(v)))
        for f in old[t]["campi"]:
            if f not in new[t]["campi"]:
                righe.append("- %s.%s" % (t, f))
    for t in old:
        if t not in new:
            righe.append("- collezione %s" % t)
    return righe


def nome_tipo(v):
    tp = v["tipo"]
    return ("collegamento a " + tp[4:]) if tp.startswith("ref:") else NOMI.get(tp, tp)


def desc(v):
    s = nome_tipo(v)
    for k in ("obbligatorio", "molti"):
        if v.get(k):
            s += " | " + k
    if v.get("max"):
        s += " | max %d" % v["max"]
    return s


def usi_nelle_pagine(proj, t, f):
    """pagine .astro che mostrano il campo (per avvisare prima di toglierlo)"""
    found = []
    for root, _d, files in os.walk(os.path.join(proj, "src")):
        for fn in files:
            if fn.endswith(".astro"):
                p = os.path.join(root, fn)
                if re.search(r"\b(item|entry|x)\.%s\b" % re.escape(f), open(p, encoding="utf-8").read()):
                    found.append(os.path.relpath(p, proj))
    return found


def controlla_voci(proj, schema):
    """voci esistenti che il nuovo schema non accetta: il sito non si compilerebbe finché non si correggono"""
    out = []
    def elenco(xs):
        return "%d voci (%s%s)" % (len(xs), ", ".join(xs[:3]), " …" if len(xs) > 3 else "")
    for t, d in schema.items():
        tutte = voci(proj, t)
        for f, v in d["campi"].items():
            if f == first_name(d["campi"]) or v["tipo"] == "rich":
                continue
            if v.get("obbligatorio"):
                xs = [n for n, data in tutte if data.get(f) in (None, "", [])]
                if xs:
                    out.append("%s.%s è obbligatorio ma manca in %s" % (t, f, elenco(xs)))
            if v.get("max"):
                xs = [n for n, data in tutte if isinstance(data.get(f), str) and len(data[f]) > v["max"]]
                if xs:
                    out.append("%s.%s supera %d caratteri in %s" % (t, f, v["max"], elenco(xs)))
            if v["tipo"] == "select":
                ok = {slug(c) for c in v.get("scelte", [])}
                xs = [n for n, data in tutte if data.get(f) not in (None, "") and str(data[f]) not in ok]
                if xs:
                    out.append("%s.%s ha un valore fuori dalle scelte in %s" % (t, f, elenco(xs)))
            if v["tipo"].startswith("ref:"):
                esistenti = {n for n, _d in voci(proj, v["tipo"][4:])}
                def manca(val):
                    vals = val if isinstance(val, list) else [val]
                    return any(x not in esistenti for x in vals if x)
                xs = [n for n, data in tutte if data.get(f) and manca(data[f])]
                if xs:
                    out.append("%s.%s punta a voci di %s che non esistono in %s" % (t, f, v["tipo"][4:], elenco(xs)))
    if out:
        out.append("il sito non si compila finché queste voci non vengono corrette (pannello o file in src/content)")
    return out


def slug(s):
    import mcdx_placeholders as ph
    return ph.slugify(s)


def first_name(campi):
    return next((f for f in ("nome", "titolo", "title", "name") if f in campi), next(iter(campi)))


def voci(proj, t):
    """(nome del file, dati) delle voci di una collezione: .yaml o .mdoc con frontmatter"""
    d = os.path.join(proj, "src", "content", t)
    if not os.path.isdir(d):
        return []
    out = []
    for fn in sorted(os.listdir(d)):
        p = os.path.join(d, fn)
        try:
            txt = open(p, encoding="utf-8").read()
            if fn.endswith((".mdoc", ".md")):
                m = re.match(r"---\n(.*?)\n---", txt, re.S)
                data = yaml.safe_load(m.group(1)) if m else {}
            elif fn.endswith((".yaml", ".yml")):
                data = yaml.safe_load(txt)
            else:
                continue
        except (OSError, yaml.YAMLError):
            continue
        out.append((os.path.splitext(fn)[0], data or {}))
    return out


def main(proj, only_check=False):
    import mcdx_template as tpl
    path = os.path.join(proj, "mcdx-schema.yaml")
    if not os.path.isfile(path):
        sys.exit("Manca %s: si crea con mcdx sites template, oppure a mano (vedi mcdx sites schema --example)." % path)
    try:
        new = load(open(path, encoding="utf-8").read())
    except Errore as e:
        sys.exit("mcdx-schema.yaml: %s" % e)
    old = {}
    snap = os.path.join(proj, ".mcdx", "schema.json")
    if os.path.isfile(snap):
        old = json.load(open(snap, encoding="utf-8"))
    righe = differenze(old, new) if old else ["(prima applicazione)"]
    if not righe:
        print("  nessuna modifica rispetto all'ultima applicazione")
    for r in righe:
        print("  " + r)
    for r in righe:
        if r.startswith("- ") and "." in r:
            t, f = r[2:].split(".", 1)
            pages = usi_nelle_pagine(proj, t, f)
            if pages:
                print("  ! %s.%s è ancora mostrato in: %s" % (t, f, ", ".join(pages)))
    for msg in controlla_voci(proj, new):
        print("  ! " + msg)
    if only_check:
        return
    open(os.path.join(proj, "keystatic.config.ts"), "w", encoding="utf-8").write(tpl.keystatic_config(new, proj))
    import mcdx_lingua   # etichette del pannello nella lingua del progetto
    cat = mcdx_lingua.catalogo(mcdx_lingua.del_progetto(proj))
    if cat and mcdx_lingua.del_progetto(proj) != "it":
        kp = os.path.join(proj, "keystatic.config.ts")
        testo = open(kp, encoding="utf-8").read()
        open(kp, "w", encoding="utf-8").write(mcdx_lingua.localizza_testo(testo, cat))
    for t in new:
        os.makedirs(os.path.join(proj, "src", "content", t), exist_ok=True)
    os.makedirs(os.path.dirname(snap), exist_ok=True)
    json.dump(new, open(snap, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("keystatic.config.ts aggiornato: %d collezioni" % len(new))


ESEMPIO = """\
articolo:
  etichetta: Articoli
  campi:
    titolo: testo | obbligatorio
    data: data | obbligatorio
    immagine: immagine
    riassunto:
      tipo: lungo
      max: 160
      aiuto: Compare nelle schede e su Google
    testo: ricco
    categoria: categoria

categoria:
  etichetta: Categorie
  campi:
    nome: testo | obbligatorio
    descrizione: lungo
"""

if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    if a and a[0] == "--esempio":
        sys.stdout.write(HEAD + "\n" + ESEMPIO)
    elif a:
        main(a[0], "--controlla" in a)
    else:
        sys.exit(__doc__)
