#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites translate — bozze di traduzione automatica, da far rivedere a chi conosce la lingua.

Uso:  mcdx_traduci.py <progetto> <lingua> --connector deepl|libretranslate [--collection nome] [--item slug] [--dry-run]

Il traduttore lo sceglie il cliente: nessuno è attivo da solo. Ogni voce tradotta nasce con «Revisione: da rivedere»
e NON viene pubblicata finché qualcuno non la segna «Rivista» nel pannello (nell'anteprima del pannello si vede).
Si traducono solo le voci che nella lingua non hanno ancora una traduzione.

Connettori (le chiavi restano fuori dal progetto: variabili d'ambiente, o /etc/mcdx/traduzione.conf sul server):
  deepl            DEEPL_API_KEY (chiave «:fx» = DeepL API Free)                     DeepL SE, Germania
  libretranslate   LIBRETRANSLATE_URL (anche sul proprio server), LIBRETRANSLATE_KEY   software libero
"""
import json, os, re, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph
import mcdx_lingua, mcdx_lingue, mcdx_schema
import mcdx_template as tpl

LOTTO = 40
DEEPL_LINGUE = {"en": "EN-GB", "pt": "PT-PT", "zh": "ZH-HANS"}   # varianti predefinite (DEEPL_TARGET per cambiarle)


# ------------------------------------------------------------------ connettori
def post(url, dati, headers, js=False):
    body = json.dumps(dati).encode() if js else urllib.parse.urlencode(dati, doseq=True).encode()
    h = {"Content-Type": "application/json" if js else "application/x-www-form-urlencoded", "User-Agent": "mcdx-traduci", **headers}
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=120) as r:
        return json.loads(r.read().decode())


class DeepL:
    nome = "DeepL"

    def __init__(self):
        self.key = os.environ.get("DEEPL_API_KEY", "")
        if not self.key:
            sys.exit("DeepL: manca la chiave (DEEPL_API_KEY; sul server: mcdx sites translate setup deepl).")
        self.url = os.environ.get("DEEPL_API_URL") or ("https://api-free.deepl.com/v2/translate" if self.key.endswith(":fx") else "https://api.deepl.com/v2/translate")

    def traduci(self, testi, da, a):
        r = post(self.url, {"text": testi, "source_lang": da.upper(), "target_lang": os.environ.get("DEEPL_TARGET") or DEEPL_LINGUE.get(a, a.upper()),
                            "tag_handling": "xml", "ignore_tags": "x", "preserve_formatting": "1"},
                 {"Authorization": "DeepL-Auth-Key " + self.key})
        return [x["text"] for x in r["translations"]]


class LibreTranslate:
    nome = "LibreTranslate"

    def __init__(self):
        self.url = os.environ.get("LIBRETRANSLATE_URL", "").rstrip("/")
        if not self.url:
            sys.exit("LibreTranslate: manca l'indirizzo (LIBRETRANSLATE_URL, es. https://traduci.miodominio.it).")
        self.key = os.environ.get("LIBRETRANSLATE_KEY", "")

    def traduci(self, testi, da, a):
        r = post(self.url + "/translate", {"q": testi, "source": da, "target": a, "format": "html", **({"api_key": self.key} if self.key else {})}, {}, js=True)
        t = r.get("translatedText")
        return t if isinstance(t, list) else [t]


CONNETTORI = {"deepl": DeepL, "libretranslate": LibreTranslate}


class Traduttore:
    """raccoglie i testi, li traduce a lotti, li rimette al loro posto"""
    def __init__(self, conn, da, a):
        self.conn, self.da, self.a = conn, da, a
        self.caratteri = 0

    def tutti(self, testi):
        out = []
        for i in range(0, len(testi), LOTTO):
            pezzo = testi[i:i + LOTTO]
            self.caratteri += sum(len(x) for x in pezzo)
            out += self.conn.traduci(pezzo, self.da, self.a) if pezzo else []
        return out


# ------------------------------------------------------------------ Markdoc ↔ testo con i tag (i segni restano fuori dalla traduzione)
def in_tag(s, conserva):
    def link(m):
        conserva.append(m.group(2))
        return '<a i="%d">%s</a>' % (len(conserva) - 1, m.group(1))

    def img(m):
        conserva.append(m.group(0))
        return '<x i="%d"/>' % (len(conserva) - 1)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", img, s)
    s = re.sub(r"`([^`]+)`", lambda m: (conserva.append(m.group(0)), '<x i="%d"/>' % (len(conserva) - 1))[1], s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])_(.+?)_(?!\w)", r"<i>\1</i>", s)
    return s


def da_tag(s, conserva):
    s = re.sub(r'<x i="(\d+)"\s*/>', lambda m: conserva[int(m.group(1))], s)
    s = re.sub(r'<a i="(\d+)">(.*?)</a>', lambda m: "[%s](%s)" % (m.group(2), conserva[int(m.group(1))]), s)
    s = re.sub(r"</?b>", "**", s)
    s = re.sub(r"</?i>", "_", s)
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def pezzi_markdoc(md):
    """blocchi di testo da tradurre: (prefisso, testo) — i tag {% %}, il codice e le immagini restano"""
    out, in_codice = [], False
    for riga in md.split("\n"):
        if riga.startswith("```"):
            in_codice = not in_codice
            out.append((riga, None))
            continue
        m = re.match(r"^(\s*(?:#{1,6} |[-*] |\d+\. |> )?)(.*)$", riga)
        pre, testo = m.group(1), m.group(2)
        if in_codice or not testo.strip() or testo.startswith(("{%", "---")) or re.fullmatch(r"!\[[^\]]*\]\([^)]*\)", testo.strip()):
            out.append((riga, None))
        else:
            out.append((pre, testo))
    return out


# ------------------------------------------------------------------ voci
def leggi_voce(path):
    import yaml
    t = open(path, encoding="utf-8").read()
    if path.endswith(".mdoc"):
        m = re.match(r"---\n([\s\S]*?)\n---\n?([\s\S]*)$", t)
        return (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, t)
    return yaml.safe_load(t) or {}, ""


def main(proj, lingua, connettore, coll_sola=None, voce_sola=None, prova=False):
    c = mcdx_lingue.leggi_conf(proj)
    base = c["base"]
    if lingua not in c["lingue"] or lingua == base:
        sys.exit("Lingua %s: non è una lingua del sito diversa dalla principale (%s). Prima: mcdx sites languages … add %s"
                 % (lingua, base, lingua))
    if connettore not in CONNETTORI:
        sys.exit("Indica il traduttore scelto dal cliente: --connettore %s" % " | ".join(CONNETTORI))
    conn = CONNETTORI[connettore]()
    tr = Traduttore(conn, base, lingua)
    schema = mcdx_schema.load(open(os.path.join(proj, "mcdx-schema.yaml"), encoding="utf-8").read())
    fatte = []
    for coll, d in schema.items():
        if coll_sola and coll != coll_sola:
            continue
        src = os.path.join(proj, "src", "content", coll)
        dst = os.path.join(proj, "src", "content", lingua, coll)
        if not os.path.isdir(src):
            continue
        gia = set()
        for f in (os.listdir(dst) if os.path.isdir(dst) else []):
            if f.endswith((".mdoc", ".yaml")):
                gia.add(str(leggi_voce(os.path.join(dst, f))[0].get("traduzione") or ""))
        campi = d["campi"]
        nome_f, rich = tpl.slug_field_of(campi), tpl.rich_field_of(campi)
        testuali = [f for f, v in campi.items() if v["tipo"] in ("text", "multiline") and f not in ("link", "url", "lettura")] + ["seo_titolo", "seo_descrizione"]
        liste = [f for f, v in campi.items() if v["tipo"] == "list"]
        for f in sorted(os.listdir(src)):
            if not f.endswith((".mdoc", ".yaml")):
                continue
            slug = f.rsplit(".", 1)[0]
            if (voce_sola and slug != voce_sola) or slug in gia:
                continue
            dati, testo = leggi_voce(os.path.join(src, f))
            # tutti i testi della voce in un lotto
            posti, testi, conserva = [], [], []
            for k in testuali:
                if isinstance(dati.get(k), str) and dati[k].strip():
                    posti.append(("campo", k)); testi.append(in_tag(dati[k], conserva))
            for k in liste:
                for j, x in enumerate(dati.get(k) or []):
                    if isinstance(x, str) and x.strip():
                        posti.append(("lista", (k, j))); testi.append(in_tag(x, conserva))
            pezzi = pezzi_markdoc(testo) if rich and testo.strip() else []
            for j, (pre, t) in enumerate(pezzi):
                if t is not None:
                    posti.append(("testo", j)); testi.append(in_tag(t, conserva))
            fatte.append((coll, slug, sum(len(x) for x in testi)))
            if prova:
                continue
            tradotti = tr.tutti(testi)
            nuova = {k: v for k, v in dati.items() if k not in ("traduzione", "revisione")}
            righe_md = [p if t is None else None for p, t in pezzi]
            for (tipo, dove), x in zip(posti, tradotti):
                x = da_tag(x, conserva)
                if tipo == "campo":
                    nuova[dove] = x
                elif tipo == "lista":
                    nuova[dove[0]] = list(nuova.get(dove[0]) or [])
                    nuova[dove[0]][dove[1]] = x
                else:
                    righe_md[dove] = pezzi[dove][0] + x
            nuova["traduzione"] = slug
            nuova["revisione"] = "da-rivedere"
            nuovo_slug = ph.slugify(str(nuova.get(nome_f) or slug)) or slug
            k2, n = nuovo_slug, 2
            while os.path.exists(os.path.join(dst, k2 + ".mdoc")) or os.path.exists(os.path.join(dst, k2 + ".yaml")):
                k2 = "%s-%d" % (nuovo_slug, n); n += 1
            os.makedirs(dst, exist_ok=True)
            testa = "\n".join("%s: %s" % (k, tpl.yaml_val(v)) for k, v in nuova.items() if v not in (None, "", []))
            if rich:
                open(os.path.join(dst, k2 + ".mdoc"), "w", encoding="utf-8").write("---\n%s\n---\n%s\n" % (testa, "\n".join(righe_md).rstrip("\n")))
            else:
                open(os.path.join(dst, k2 + ".yaml"), "w", encoding="utf-8").write(testa + "\n")
    print("Traduzione automatica %s → %s con %s%s" % (base, lingua, conn.nome, " — prova, nulla di scritto" if prova else ""))
    for coll, slug, n in fatte:
        print("  %-12s %s (%d caratteri)" % (coll, slug, n))
    if not fatte:
        print("  niente da tradurre: ogni voce ha già la sua traduzione")
    else:
        print("  %d bozze «da rivedere»: non si pubblicano finché qualcuno che conosce la lingua non le segna «Rivista» nel pannello"
              % len(fatte) if not prova else "  %d voci, circa %d caratteri" % (len(fatte), sum(n for *_x, n in fatte)))


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    opt = {}
    for k in ("--connettore", "--collezione", "--voce"):
        if k in a:
            i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    prova = "--prova" in a
    a = [x for x in a if x != "--prova"]
    if len(a) != 2 or not os.path.isdir(a[0]):
        sys.exit(__doc__)
    main(a[0], a[1].lower(), opt.get("--connettore", ""), opt.get("--collezione"), opt.get("--voce"), prova)
