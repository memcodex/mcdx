#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites import-csv — da un foglio (CSV o Excel) alle voci di una collezione del progetto Astro + Keystatic.

Uso:  mcdx_csv.py <cartella-progetto> <file.csv|file.xlsx> [opzioni]
      mcdx_csv.py <cartella-progetto> --modello <collezione>     intestazione CSV d'esempio, da riempire

Opzioni:
  --collezione nome          dove importare (se manca: quella con più colonne in comune)
  --mappa "Colonna=campo,…"  colonne con nomi diversi dai campi
  --aggiungi-campi           le colonne sconosciute diventano campi nuovi (testo) in mcdx-schema.yaml
  --sostituisci              toglie prima tutte le voci della collezione
  --prova                    mostra cosa farebbe, senza scrivere

Ogni riga è una voce: si aggiorna quella con lo stesso indirizzo (colonna slug, o il nome), le altre restano.
Valori: prezzi 14,50 / 14.5 / € 14,50; date 31/12/2025 o 2025-12-31; sì/no, x, 1/0; più valori separati da | ;
immagini come indirizzo web o file accanto al foglio; collegamenti (categoria…) per nome, creati se mancano.
"""
import csv, io, json, os, re, shutil, sys, urllib.parse, urllib.request
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph
import mcdx_schema
import mcdx_template as tpl
import mcdx_wp

SINONIMI = {"title": "titolo", "name": "nome", "nome_prodotto": "nome", "price": "prezzo", "regular_price": "prezzo",
            "sale_price": "prezzo_scontato", "description": "descrizione", "short_description": "descrizione_breve",
            "excerpt": "riassunto", "summary": "riassunto", "content": "testo", "body": "testo", "image": "immagine",
            "images": "galleria", "foto": "immagine", "category": "categoria", "categories": "categoria",
            "categorie": "categoria", "date": "data", "published": "data", "author": "autore", "tags": "tag",
            "sku": "codice", "stock": "quantita", "quantity": "quantita", "qta": "quantita", "in_stock": "disponibile",
            "url": "link", "slug": "slug"}
SI = {"si", "sì", "s", "yes", "y", "true", "vero", "1", "x", "on", "disponibile", "instock", "in stock"}
NO = {"no", "n", "false", "falso", "0", "off", "", "esaurito", "outofstock"}


def norm(h):
    return re.sub(r"_+", "_", ph.slugify(str(h or "")).replace("-", "_")).strip("_")


def leggi(path):
    """righe del foglio come dizionari (intestazione = prima riga)"""
    if path.lower().endswith((".xlsx", ".xlsm")):
        try:
            import openpyxl
        except ImportError:
            sys.exit("Per i file Excel serve openpyxl (pip install openpyxl), oppure salva il foglio come CSV.")
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
        righe = [[("" if c is None else (c.strftime("%Y-%m-%d") if hasattr(c, "strftime") else str(c))) for c in r] for r in ws.iter_rows(values_only=True)]
        righe = [r for r in righe if any(x.strip() for x in r)]
        if not righe:
            return [], []
        head = [h.strip() for h in righe[0]]
        return head, [dict(zip(head, r)) for r in righe[1:]]
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    prima = txt.split("\n", 1)[0]
    sep = max((";", ",", "\t", "|"), key=prima.count)
    r = csv.DictReader(io.StringIO(txt), delimiter=sep)
    head = [h.strip() for h in (r.fieldnames or [])]
    r.fieldnames = head
    return head, [{k: (v or "").strip() if isinstance(v, str) else "" for k, v in row.items() if k} for row in r]


def prezzo(v):
    s = re.sub(r"[^\d,.\-]", "", str(v))
    if not s:
        return None
    if "," in s and "." in s:   # 1.234,50 oppure 1,234.50
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return ("%.2f" % float(s)).replace(".", ",")
    except ValueError:
        return None


def piu(v):
    return [x.strip() for x in re.split(r"\s*[|;]\s*", str(v)) if x.strip()]


class Immagini:
    def __init__(self, proj, base, prova):
        self.proj, self.base, self.prova = proj, base, prova
        self.cache, self.errori, self.n = {}, [], 0

    def scarica(self, src, voce=None, coll="voci"):
        src = str(src).strip()
        if not src or (src.startswith("/") and (os.path.exists(os.path.join(self.proj, "public", src.lstrip("/"))) or not os.path.isfile(src))):
            return src   # già un indirizzo del sito (/immagini/…)
        if src in self.cache:
            return self.cache[src]
        nome = os.path.basename(urllib.parse.unquote(urllib.parse.urlsplit(src).path)) or "immagine.jpg"
        stem, ext = os.path.splitext(nome)
        nome = (ph.slugify(stem) or "immagine") + (ext.lower() or ".jpg")
        dest = os.path.join(self.proj, "public", "immagini", coll, nome)
        k = 2
        while os.path.exists(dest) and src not in self.cache:
            dest = os.path.join(self.proj, "public", "immagini", coll, "%s-%d%s" % (ph.slugify(stem) or "immagine", k, ext.lower())); k += 1
        out = "/immagini/%s/%s" % (coll, os.path.basename(dest))
        if not self.prova:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            try:
                if re.match(r"^https?://", src):
                    req = urllib.request.Request(src, headers={"User-Agent": "mcdx-import-csv"})
                    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as fo:
                        shutil.copyfileobj(r, fo)
                else:
                    p = src if os.path.isabs(src) else os.path.join(self.base, src)
                    shutil.copyfile(p, dest)
            except Exception:  # noqa: BLE001
                self.errori.append(src)
                self.cache[src] = src if re.match(r"^https?://", src) else ""
                return self.cache[src]
        self.n += 1
        self.cache[src] = out
        return out

    def link(self, href):
        return href


def esistente(path):
    """voce già scritta: (dati della testata, testo ricco)"""
    import yaml
    t = open(path, encoding="utf-8").read()
    if path.endswith(".mdoc"):
        m = re.match(r"---\n([\s\S]*?)\n---\n?([\s\S]*)$", t)
        return (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, t)
    return yaml.safe_load(t) or {}, ""


def modello(P, coll):
    campi = P.campi(coll)
    w = csv.writer(sys.stdout, delimiter=";")
    cols = [f for f in campi if f not in ("link", "url", "lettura")] + ["seo_titolo", "seo_descrizione"]
    w.writerow(cols)
    es = {"text": "Esempio", "multiline": "Una frase", "rich": "Testo con **grassetto**", "number": "3", "price": "24,90",
          "date": "31/12/2025", "image": "https://… oppure foto.jpg", "gallery": "foto1.jpg | foto2.jpg", "url": "https://…",
          "list": "uno | due", "bool": "sì"}

    def esempio(f):
        v = campi.get(f)
        if not v:
            return ""
        if v["tipo"] == "select":
            return (v.get("scelte") or [""])[0]
        if v["tipo"].startswith("ref:"):
            return "nome di un " + v["tipo"][4:] + (" | un altro" if v.get("molti") else "")
        return es.get(v["tipo"], "")
    w.writerow([esempio(f) for f in cols])


def main(proj, fonte, coll=None, mappa=None, aggiungi=False, sostituisci=False, prova=False):
    P = mcdx_wp.Progetto(proj)
    head, righe = leggi(fonte)
    if not head:
        sys.exit("%s: il foglio è vuoto." % fonte)
    mappa = {norm(k): v.strip() for k, v in (mappa or {}).items()}
    # colonna → campo
    def campo_di(h, campi):
        n = norm(h)
        if n in mappa:
            return mappa[n]
        if n in ("lingua", "language", "lang", "idioma", "langue", "sprache"):
            return "@lingua"
        if n in ("traduzione_di", "translation_of", "traduzione", "translation", "traduccion_de", "traduction_de"):
            return "@traduzione"
        if n in campi or n in ("slug", "seo_titolo", "seo_descrizione"):
            return n
        for f, v in campi.items():
            if v.get("etichetta") and norm(v["etichetta"]) == n:
                return f
        s = SINONIMI.get(n) or n
        if s and (s in campi or s == "slug"):
            return s
        if s == "nome" and "titolo" in campi:
            return "titolo"
        if s == "titolo" and "nome" in campi:
            return "nome"
        return None
    if not coll:
        punteggi = {c: sum(1 for h in head if campo_di(h, P.campi(c))) for c in P.schema}
        coll = max(punteggi, key=punteggi.get) if punteggi else None
        if not coll or not punteggi[coll]:
            sys.exit("Nessuna colonna corrisponde ai campi del progetto: indica la collezione con --collezione e le colonne con --mappa.")
    if coll not in P.schema:
        sys.exit("Collezione %s non trovata in mcdx-schema.yaml (ci sono: %s)." % (coll, ", ".join(P.schema)))
    colonne = {h: campo_di(h, P.campi(coll)) for h in head}
    for h, f in list(colonne.items()):   # --mappa verso un campo che non c'è
        if f and f not in P.campi(coll) and f not in ("slug", "seo_titolo", "seo_descrizione", "@lingua", "@traduzione"):
            if aggiungi:
                P.aggiungi_campo(coll, f, "testo")
            else:
                print("  ! %s → %s: il campo non c'è in %s (aggiungilo a mcdx-schema.yaml o usa --aggiungi-campi)" % (h, f, coll))
                colonne[h] = None
    ignote = [h for h, f in colonne.items() if not f and h]
    if aggiungi:
        for h in ignote:
            f = norm(h)
            if f and f not in P.campi(coll):
                P.aggiungi_campo(coll, f, "testo")
                colonne[h] = f
        ignote = [h for h, f in colonne.items() if not f and h]
    campi = P.campi(coll)
    nome_f, rich = tpl.slug_field_of(campi), tpl.rich_field_of(campi)
    img = Immagini(proj, os.path.dirname(os.path.abspath(fonte)), prova)
    note = mcdx_wp.Note()
    conv = mcdx_wp.Conversione({"voci": []}, img, note)
    import mcdx_lingua, mcdx_lingue   # righe in altre lingue (colonna lingua): nella copia della collezione per quella lingua
    base = mcdx_lingua.del_progetto(proj)
    conf_l = mcdx_lingue.leggi_conf(proj)
    lingue_nuove = []
    dir_di = lambda l: os.path.join(proj, "src", "content", *([coll] if l == base else [l, coll]))
    d = dir_di(base)
    nuove, aggiornate, saltate, avvisi = 0, 0, 0, []
    collegati = {}
    voci = {}
    for i, row in enumerate(righe, 2):
        e = {}
        nuovi_coll = {}   # voci collegate da creare, solo se la riga entra
        for h, f in colonne.items():
            if not f:
                continue
            v = str(row.get(h, "") or "").strip()
            if f in ("@lingua", "@traduzione"):
                if v:
                    e[f] = v
                continue
            if f == "slug" or f in ("seo_titolo", "seo_descrizione"):
                if v:
                    e[f] = v
                continue
            spec = campi.get(f)
            if spec is None or v == "":
                continue
            tp = spec["tipo"]
            if tp == "price":
                x = prezzo(v)
                if x is None:
                    avvisi.append("riga %d, %s: prezzo non valido «%s»" % (i, h, v)); continue
                e[f] = x
            elif tp == "number":
                x = re.sub(r"[^\d\-]", "", v.split(",")[0].split(".")[0]) if re.match(r"^-?[\d.,\s]+$", v) else ""
                if not x:
                    avvisi.append("riga %d, %s: numero non valido «%s»" % (i, h, v)); continue
                e[f] = int(x)
            elif tp == "date":
                x = tpl.iso_date(v)
                if not x:
                    avvisi.append("riga %d, %s: data non valida «%s»" % (i, h, v)); continue
                e[f] = x
            elif tp == "bool":
                if v.lower() not in SI | NO:
                    avvisi.append("riga %d, %s: sì/no non chiaro «%s» (preso come no)" % (i, h, v))
                e[f] = v.lower() in SI
            elif tp == "list":
                e[f] = piu(v)
            elif tp == "image":
                e[f] = img.scarica(v, coll=coll)
            elif tp == "gallery":
                e[f] = [x for x in (img.scarica(s, coll=coll) for s in piu(v.replace(",", "|") if "://" not in v else v)) if x]
            elif tp == "select":
                scelte = {ph.slugify(s): s for s in spec.get("scelte") or []}
                if scelte and ph.slugify(v) not in scelte:
                    avvisi.append("riga %d, %s: «%s» non è fra le scelte (%s)" % (i, h, v, ", ".join(scelte.values())))
                e[f] = v
            elif tp.startswith("ref:"):
                target = tp[4:]
                nomi = piu(v) if spec.get("molti") else [v]
                slugs = []
                for nm in nomi:
                    sl = ph.slugify(nm)
                    tf = os.path.join(proj, "src", "content", target)
                    if target in P.schema and not any(os.path.exists(os.path.join(tf, sl + x)) for x in (".yaml", ".mdoc")) \
                            and (target, sl) not in collegati:
                        nuovi_coll[(target, sl)] = nm
                    slugs.append(sl)
                e[f] = slugs if spec.get("molti") else slugs[0]
            elif tp == "rich":
                e["_testo"] = conv.markdoc(v, (coll, i)) if re.search(r"<(p|br|ul|ol|h\d|strong|em|a|img|table|div)\b", v, re.I) else v.replace("\r\n", "\n") + "\n"
            else:
                e[f] = v
        nome = e.get(nome_f) or e.get("slug")
        if not nome:
            saltate += 1
            avvisi.append("riga %d: senza %s, saltata" % (i, nome_f)); continue
        e.setdefault(nome_f, nome)
        slug = ph.slugify(e.pop("slug", "") or nome)
        lng = re.sub(r"[_-].*$", "", e.pop("@lingua", base).lower())[:3] or base
        tr = e.pop("@traduzione", "")
        if lng != base:
            if lng not in conf_l["lingue"]:
                conf_l["lingue"][lng] = "/%s/" % lng
                lingue_nuove.append(lng)
            if tr:   # la voce nella lingua principale: per indirizzo o per nome
                bs = ph.slugify(tr)
                if not any(os.path.exists(os.path.join(d, bs + x)) for x in (".mdoc", ".yaml")) and (base, bs) not in voci:
                    trovata = next(((ll, sl) for (ll, sl), x in voci.items() if ll == base and x.get(nome_f) == tr), None)
                    if trovata:
                        bs = trovata[1]
                    else:
                        avvisi.append("riga %d (%s): «%s» non c'è nella lingua principale: collegala nel pannello" % (i, nome, tr))
                        bs = ""
                if bs:
                    e["traduzione"] = bs
        slug = (lng, slug)
        if slug in voci:
            avvisi.append("riga %d: «%s» ripetuto, vale l'ultima riga" % (i, nome))
        mancano = []
        for f, spec in campi.items():
            if spec.get("obbligatorio") and f not in e and f != rich and f not in ("link", "url", "lettura"):
                if spec["tipo"] == "date":
                    e[f] = tpl.OGGI
                else:
                    mancano.append(f)
        if mancano:   # il sito non si compilerebbe: la riga resta fuori finché non si completa
            vecchia = any(os.path.exists(os.path.join(dir_di(slug[0]), slug[1] + x)) for x in (".mdoc", ".yaml"))
            if not vecchia:
                saltate += 1
                avvisi.append("riga %d (%s): manca %s (obbligatorio), saltata" % (i, nome, ", ".join(mancano)))
                continue
        for f, spec in campi.items():
            if spec.get("max") and isinstance(e.get(f), str) and len(e[f]) > int(spec["max"]):
                avvisi.append("riga %d (%s): %s oltre %s caratteri, accorciato" % (i, nome, f, spec["max"]))
        voci[slug] = e
        collegati.update(nuovi_coll)
    # scrittura
    if not prova:
        if P.aggiunte:
            open(P.yaml_path, "w", encoding="utf-8").write(P.testo)
        os.makedirs(d, exist_ok=True)
        if sostituisci:
            for l in {l for l, _s in voci} | {base}:
                for x in (os.listdir(dir_di(l)) if os.path.isdir(dir_di(l)) else []):
                    if x.endswith((".mdoc", ".yaml")):
                        os.unlink(os.path.join(dir_di(l), x))
    for (lng, slug), e in voci.items():
        dl = dir_di(lng)
        vecchia = next((os.path.join(dl, slug + x) for x in (".mdoc", ".yaml") if os.path.exists(os.path.join(dl, slug + x))), None)
        if vecchia:
            dati, testo = esistente(vecchia)
            unito = {k: v for k, v in dati.items()}
            unito.update(e)
            if "_testo" not in e and testo:
                unito["_testo"] = testo
            e = unito
            aggiornate += 1
        else:
            nuove += 1
        if not prova:
            os.makedirs(dl, exist_ok=True)
            mcdx_wp.scrivi(P, coll, slug, e, dl)
    for (target, sl), nm in collegati.items():
        if not prova:
            td = os.path.join(proj, "src", "content", target)
            os.makedirs(td, exist_ok=True)
            mcdx_wp.scrivi(P, target, sl, {tpl.slug_field_of(P.campi(target)): nm}, td)
    if not prova and P.aggiunte:
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            mcdx_schema.main(proj)
    if not prova and lingue_nuove:   # lingue nuove: pagine e pannello
        mcdx_lingue.scrivi_conf(proj, conf_l)
        mcdx_lingue.sync(proj, quiet=True)
    print("Da %s → %s%s" % (os.path.basename(fonte), coll, " — prova, nulla di scritto" if prova else ""))
    print("  righe        %d (%d nuove, %d aggiornate%s)" % (len(righe), nuove, aggiornate, ", %d saltate" % saltate if saltate else ""))
    print("  colonne      " + ", ".join("%s → %s" % (h, f.lstrip("@")) for h, f in colonne.items() if f))
    per_l = Counter(l for l, _s in voci)
    if len(per_l) > 1 or base not in per_l:
        print("  lingue       " + ", ".join("%s (%d)" % kv for kv in per_l.most_common())
              + ("; aggiunte al sito con prefisso: %s" % ", ".join("/%s/" % x for x in lingue_nuove) if lingue_nuove else ""))
    if ignote:
        print("  ignorate     " + ", ".join(ignote) + "   (--mappa \"Colonna=campo\" oppure --aggiungi-campi)")
    if img.n or img.errori:
        print("  immagini     %d%s" % (img.n, " (%d non trovate: %s)" % (len(img.errori), ", ".join(img.errori[:3])) if img.errori else ""))
    if collegati:
        print("  create       " + ", ".join("%s «%s»" % (t, n) for (t, _s), n in collegati.items()))
    for a in P.aggiunte:
        print("  schema: + " + a)
    for a in avvisi[:30]:
        print("  ! " + a)
    if len(avvisi) > 30:
        print("  ! … e altri %d avvisi" % (len(avvisi) - 30))
    for (c, k), msgs in note.per_voce.items():
        for m in msgs:
            print("  ! riga %s: %s" % (k, m))


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    opt = {}
    for k in ("--collezione", "--mappa", "--modello"):
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a):
                sys.exit(__doc__)
            opt[k] = a[i + 1]; del a[i:i + 2]
    flags = {x for x in a if x.startswith("--")}
    a = [x for x in a if not x.startswith("--")]
    if flags - {"--aggiungi-campi", "--sostituisci", "--prova"}:
        sys.exit(__doc__)
    if "--modello" in opt and len(a) == 1:
        P = mcdx_wp.Progetto(a[0])
        if opt["--modello"] not in P.schema:
            sys.exit("Collezione %s non trovata (ci sono: %s)." % (opt["--modello"], ", ".join(P.schema)))
        modello(P, opt["--modello"])
        sys.exit(0)
    if len(a) != 2:
        sys.exit(__doc__)
    mp = dict(x.split("=", 1) for x in opt.get("--mappa", "").split(",") if "=" in x)
    main(a[0], a[1], opt.get("--collezione"), mp, "--aggiungi-campi" in flags, "--sostituisci" in flags, "--prova" in flags)
