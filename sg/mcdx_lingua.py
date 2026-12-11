# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Lingua dei testi che vede il cliente (pannello Keystatic, anteprima modificabile, date del sito).

I testi nascono in italiano nel codice; lingue/<codice>.json li traduce (en.json è il riferimento per le altre:
si copia come de.json, fr.json… e si traducono i valori). La lingua del progetto sta in .mcdx/lingua.
"""
import json, os, re

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lingue")


def disponibili():
    return sorted(f[:-5] for f in os.listdir(DIR) if f.endswith(".json")) if os.path.isdir(DIR) else ["it"]


def catalogo(lingua):
    p = os.path.join(DIR, "%s.json" % lingua)
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def scegli(richiesta=None, lang_template=None):
    """--lingua, altrimenti il lang del template se c'è il suo file, altrimenti inglese"""
    if richiesta and catalogo(richiesta) is not None:
        return richiesta
    if not richiesta and catalogo((lang_template or "")[:2].lower()) is not None:
        return (lang_template or "")[:2].lower()
    if richiesta:
        raise SystemExit("Lingua %s: manca sg/lingue/%s.json (copia en.json e traducilo). Disponibili: %s"
                         % (richiesta, richiesta, ", ".join(disponibili())))
    return "en"


def del_progetto(proj):
    try:
        return open(os.path.join(proj, ".mcdx", "lingua"), encoding="utf-8").read().strip() or "it"
    except OSError:
        return "it"   # progetti fatti prima: italiano


def _regole(cat):
    esatte, schemi = {}, []
    for k, v in (cat.get("testi") or {}).items():
        if "{}" in k:
            schemi.append((re.compile("^" + re.escape(k).replace(r"\{\}", "(.*)") + "$", re.S), v))
        else:
            esatte[k] = v
    return esatte, schemi


def traduci(s, cat):
    m = re.match(r"^(.*\S) \(([A-Z]{2,3})\)$", s)   # etichette delle copie per lingua: "Articoli (EN)"
    if m:
        return "%s (%s)" % (traduci(m.group(1), cat), m.group(2))
    esatte, schemi = _regole(cat)
    if s in esatte:
        return esatte[s]
    for rx, v in schemi:
        m = rx.match(s)
        if m:
            x = m.group(1)
            if x in esatte:
                x = esatte[x]
            elif x[:1].islower() and x.capitalize() in esatte:   # "il titolo" → "the title"
                x = esatte[x.capitalize()].lower()
            return v.replace("{}", x, 1)
    return s


def localizza_testo(t, cat):
    """stringhe tra apici ('…', "…") e testi fra tag (>…<) che il catalogo conosce"""
    def q(m):
        apice, dentro = m.group(1), m.group(2)
        crudo = dentro.replace("\\'", "'") if apice == "'" else dentro.replace('\\"', '"')
        nuovo = traduci(crudo, cat)
        if nuovo == crudo:
            return m.group(0)
        return apice + (nuovo.replace("'", "\\'") if apice == "'" else nuovo.replace('"', '\\"')) + apice
    t = re.sub(r"""(['"])((?:\\.|(?!\1).){1,200}?)\1""", q, t)
    t = re.sub(r">([^<>{}\n]{2,120})<", lambda m: ">" + traduci(m.group(1), cat) + "<", t)
    return t


def localizza_progetto(proj, lingua=None):
    lingua = lingua or del_progetto(proj)
    os.makedirs(os.path.join(proj, ".mcdx"), exist_ok=True)
    open(os.path.join(proj, ".mcdx", "lingua"), "w", encoding="utf-8").write(lingua + "\n")
    cat = catalogo(lingua) or catalogo("it")
    if lingua == "it" or not cat:
        return 0
    files = [os.path.join(proj, "keystatic.config.ts"), os.path.join(proj, "src", "lib", "contenuti.js"),
             os.path.join(proj, "src", "components", "Modifica.astro")]
    for d, _dirs, fs in os.walk(os.path.join(proj, "src", "pages")):
        files += [os.path.join(d, f) for f in fs if f.endswith(".astro")]
    n = 0
    for p in files:
        if not os.path.isfile(p):
            continue
        t = open(p, encoding="utf-8").read()
        if p.endswith(".astro") and not p.endswith("Modifica.astro"):   # nelle pagine solo i testi generati da MCDX
            nuovo = t.replace('class="mcdx-vuoto">Ancora nessun contenuto.<', 'class="mcdx-vuoto">%s<' % traduci("Ancora nessun contenuto.", cat))
        else:
            nuovo = localizza_testo(t, cat)
        if p.endswith("contenuti.js"):
            nuovo = re.sub(r"const MESI = \[[^\]]*\];", "const MESI = %s;" % json.dumps(cat.get("_mesi"), ensure_ascii=False), nuovo)
            fmt = cat.get("_data", "{g} {mese} {a}").replace("{g}", "${g}").replace("{mese}", "${MESI[m - 1]}").replace("{a}", "${a}")
            nuovo = re.sub(r"return `\$\{g\} \$\{MESI\[m - 1\]\} \$\{a\}`;", "return `%s`;" % fmt, nuovo)
        if nuovo != t:
            open(p, "w", encoding="utf-8").write(nuovo)
            n += 1
    return n
