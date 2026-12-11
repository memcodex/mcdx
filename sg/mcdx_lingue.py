#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites languages — sito in più lingue: ogni lingua alla radice, con un prefisso, su un sottodominio o su un dominio.

Uso:  mcdx_lingue.py <progetto> add <lingua> [/ | /en/ | https://en.example.com/]   aggiunge una lingua
      mcdx_lingue.py <progetto> remove <lingua>
      mcdx_lingue.py <progetto> radice <lingua>|browser                          chi risponde su /
      mcdx_lingue.py <progetto> sync                                             rigenera le pagine delle lingue
      mcdx_lingue.py <progetto> [status]

La lingua principale è quella del progetto (mcdx sites template --lang). Le pagine si modificano in src/pagine/:
quelle in src/pages/ si rigenerano per ogni lingua (sync, anche a ogni mcdx sites publish). Nel pannello ogni
collezione e ogni impostazione (menu, testi, SEO) ha una copia per lingua; una voce tradotta indica di quale voce
della lingua principale è la traduzione («Traduzione di»).
"""
import json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_lingua

GEN = "// Generata da mcdx sites languages da src/pagine/%s: non modificare qui (si rigenera)."
SPIEGA = """# Lingue del sito (mcdx sites languages). Indirizzo di ogni lingua:
#   /                         alla radice (una sola lingua)
#   /en/                      con un prefisso
#   https://en.example.com/   su un sottodominio o su un dominio (es. https://example.de/)
# radice: la lingua che risponde su / quando nessuna è alla radice, oppure "browser" (la lingua del visitatore)
"""


def yaml_mod():
    import yaml
    return yaml


def conf_path(proj):
    return os.path.join(proj, "mcdx-lingue.yaml")


def leggi_conf(proj):
    base = mcdx_lingua.del_progetto(proj)
    p = conf_path(proj)
    if os.path.isfile(p):
        d = yaml_mod().safe_load(open(p, encoding="utf-8")) or {}
    else:
        d = {}
    lingue = d.get("lingue") or {base: "/"}
    if base not in lingue:
        lingue = {base: "/", **lingue}
    return {"base": base, "lingue": {str(k): str(v) for k, v in lingue.items()}, "radice": str(d.get("radice") or base)}


def scrivi_conf(proj, c):
    out = [SPIEGA, "lingue:"]
    for k, v in c["lingue"].items():
        out.append("  %s: %s" % (k, v))
    out.append("radice: %s" % c["radice"])
    open(conf_path(proj), "w", encoding="utf-8").write("\n".join(out) + "\n")


def tipo_indirizzo(v):
    if v == "/":
        return "radice", ""
    if re.match(r"^https?://", v):
        return "host", v.rstrip("/") + "/"
    m = re.match(r"^/([\w-]+)/?$", v)
    if not m:
        raise SystemExit("Indirizzo non valido: %s (/, /en/ oppure https://en.example.com/)" % v)
    return "prefisso", "/" + m.group(1)


# ------------------------------------------------------------------ indirizzi delle sezioni
def voci_base(proj):
    """collezione → indirizzo delle sue pagine nella lingua principale (da src/pagine o src/pages)"""
    src = pagine_dir(proj)
    out = {}
    for d, _dirs, fs in os.walk(src):
        for f in fs:
            if not f.endswith(".astro") or not f.startswith("["):
                continue
            t = open(os.path.join(d, f), encoding="utf-8").read()
            m = re.search(r'getStaticPaths\(\)\s*\{[^}]*?leggi\("(\w+)"', t)
            if not m:
                continue
            rel = os.path.relpath(d, src).replace(os.sep, "/")
            out[m.group(1)] = "/" if rel == "." else "/" + rel + "/"
    return out


def segmenti(proj, lingua, voci):
    """collezione → cartella nella lingua (articolo → blog in inglese), dal file della lingua"""
    cat = mcdx_lingua.catalogo(lingua) or {}
    perc = cat.get("_percorsi") or {}
    out = {}
    for c, v in voci.items():
        if v == "/":
            continue
        if c in perc:
            out[c] = perc[c]
    return out


def pagine_dir(proj):
    p = os.path.join(proj, "src", "pagine")
    return p if os.path.isdir(p) else os.path.join(proj, "src", "pages")


# ------------------------------------------------------------------ file del progetto
def scrivi_lingue_js(proj, c=None, sito=None):
    import mcdx_template as tpl
    c = c or leggi_conf(proj)
    voci = voci_base(proj)
    lingue, host = {}, {}
    for l, v in c["lingue"].items():
        k, x = tipo_indirizzo(v)
        cat = mcdx_lingua.catalogo(l) or {}
        lingue[l] = {"prefisso": x if k == "prefisso" else "", "host": x if k == "host" else "",
                     "nome": cat.get("_nome", l), "seg": segmenti(proj, l, voci) if l != c["base"] else {}}
        if k == "host":
            host[l] = x
    if not sito:
        m = re.search(r"MCDX_SITE \|\| (\"[^\"]*\")", open(os.path.join(proj, "astro.config.mjs"), encoding="utf-8").read()) \
            if os.path.isfile(os.path.join(proj, "astro.config.mjs")) else None
        sito = m.group(1) if m else '"https://example.com"'
    os.makedirs(os.path.join(proj, "src", "lib"), exist_ok=True)
    open(os.path.join(proj, "src", "lib", "lingue.js"), "w", encoding="utf-8").write(tpl.LINGUE_JS % {
        "base": json.dumps(c["base"]), "lingue": json.dumps(lingue, ensure_ascii=False, indent=1),
        "voci": json.dumps(voci, ensure_ascii=False), "sito": sito})
    os.makedirs(os.path.join(proj, ".mcdx"), exist_ok=True)
    json.dump({"base": c["base"], "radice": c["radice"], "host": host, "prefissi": {l: v["prefisso"] for l, v in lingue.items() if v["prefisso"]}},
              open(os.path.join(proj, ".mcdx", "lingue.json"), "w", encoding="utf-8"), indent=1)
    return lingue


def varianti_keystatic(collezioni_ts, singletons_ts, proj):
    """copie per lingua delle collezioni e delle impostazioni (articolo_en, navigazione_en…), per keystatic.config.ts"""
    if not os.path.isfile(conf_path(proj)):
        return "", ""
    c = leggi_conf(proj)
    altre = [l for l in c["lingue"] if l != c["base"]]
    if not altre:
        return "", ""
    col_out, sing_out = [], []
    blocchi = re.findall(r"(    (\w+): collection\(\{[\s\S]*?\n    \}\),\n)", collezioni_ts)
    for l in altre:
        tag = " (%s)" % l.upper()
        for blocco, nome in blocchi:
            b = blocco.replace("    %s: collection({" % nome, "    %s_%s: collection({" % (nome, l), 1)
            b = re.sub(r"(\n      label: ')([^']*)(',)", lambda m: m.group(1) + m.group(2) + tag + m.group(3), b, 1)
            b = b.replace("path: 'src/content/%s/*'" % nome, "path: 'src/content/%s/%s/*'" % (l, nome))
            b = b.replace("      schema: {\n", "      schema: {\n        traduzione: fields.relationship({ label: 'Traduzione di', collection: '%s', "
                          "description: 'La stessa voce nella lingua principale' }),\n"
                          "        revisione: fields.select({ label: 'Revisione', options: [{ label: 'Rivista (si pubblica)', value: 'rivista' }, "
                          "{ label: 'Da rivedere: traduzione automatica (non si pubblica)', value: 'da-rivedere' }], defaultValue: 'rivista' }),\n" % nome, 1)
            col_out.append(b)
        for m in re.finditer(r"(    (\w+): singleton\(\{[\s\S]*?\n    \}\),\n)", singletons_ts):
            blocco, nome = m.group(1), m.group(2)
            if nome == "aspetto":   # l'aspetto è uno per tutte le lingue
                continue
            b = blocco.replace("    %s: singleton({" % nome, "    %s_%s: singleton({" % (nome, l), 1)
            b = re.sub(r"(\n      label: ')([^']*)(',)", lambda mm: mm.group(1) + mm.group(2) + tag + mm.group(3), b, 1)
            b = b.replace("path: 'src/content/impostazioni/", "path: 'src/content/%s/impostazioni/" % l)
            sing_out.append(b)
    return "".join(col_out), "".join(sing_out)


def url_lingua(proj, l, percorso, c=None):
    """come url() di lingue.js: indirizzo di una pagina (scritto nella lingua principale) nella lingua l"""
    c = c or leggi_conf(proj)
    voci = voci_base(proj)
    k, x = tipo_indirizzo(c["lingue"].get(l, "/%s/" % l))
    coll_di = {v.strip("/"): kk for kk, v in voci.items() if v != "/"}
    seg = segmenti(proj, l, voci) if l != c["base"] else {}
    parti = percorso.split("/")
    cc = coll_di.get(parti[1]) if len(parti) > 2 else None
    if cc in seg:
        parti[1] = seg[cc]
    p = "/".join(parti)
    return x.rstrip("/") + p if k == "host" else (x + p if k == "prefisso" else p)


# ------------------------------------------------------------------ pagine per lingua
def scanner_attributi(t, i):
    """fine del tag che comincia in i (le graffe delle espressioni contano)"""
    depth, q = 0, None
    while i < len(t):
        ch = t[i]
        if q:
            if ch == q:
                q = None
        elif ch in "\"'" and depth == 0:
            q = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == ">" and depth == 0:
            return i
        i += 1
    return len(t)


def link_lingua(t, L):
    """href dei link (<a …>) che cominciano con / → url(L, …): prefisso, sezione tradotta, dominio della lingua"""
    out, i = [], 0
    for m in re.finditer(r"<a\b", t):
        if m.start() < i:
            continue
        fine = scanner_attributi(t, m.end())
        tag = t[m.start():fine]
        def h(mm):
            if mm.group(1):   # href="/…"
                v = mm.group(1)
                return 'href={url(%s, %s)}' % (json.dumps(L), json.dumps(v)) if v.startswith("/") and not v.startswith("//") else mm.group(0)
            return mm.group(0)
        nuovo = re.sub(r'href="([^"]*)"', h, tag)
        # href={espressione}
        j = nuovo.find("href={")
        if j >= 0 and "url(" not in nuovo[j:j + 12]:
            k, depth = j + 5, 0
            while k < len(nuovo):
                if nuovo[k] == "{":
                    depth += 1
                elif nuovo[k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            expr = nuovo[j + 6:k]
            nuovo = nuovo[:j] + "href={url(%s, %s)}" % (json.dumps(L), expr) + nuovo[k + 1:]
        out.append(t[i:m.start()])
        out.append(nuovo)
        i = fine
    out.append(t[i:])
    return "".join(out)


def riscrivi(t, L, base, rel_src, profondita, voci, alt, collegate=()):
    """una pagina di src/pagine → la sua copia per la lingua L"""
    m = re.match(r"---\n([\s\S]*?)\n---\n", t)
    fm, corpo = (m.group(1), t[m.end():]) if m else ("", t)
    su = "../" * (profondita + 1)
    fm = re.sub(r"""(from\s+['"])(?:\.\./)+""", lambda mm: mm.group(1) + su, fm)
    fm = re.sub(r"""(import\s+['"])(?:\.\./)+""", lambda mm: mm.group(1) + su, fm)
    q = json.dumps(L)
    fm = re.sub(r'\bleggi\("(\w+)"\)', lambda mm: '%s("%s", %s)' % ("leggiUnite" if mm.group(1) in collegate and L != base else "leggi", mm.group(1), q), fm)
    fm = re.sub(r"\bpreparaNomi\((\[[^\]]*\])\)", lambda mm: "preparaNomi(%s, %s)" % (mm.group(1), q), fm)
    fm = re.sub(r"\bnavigazione\(\)", "navigazione(%s)" % q, fm)
    fm = re.sub(r'\btestiPagina\(("[^"]*")\)', lambda mm: "testiPagina(%s, %s)" % (mm.group(1), q), fm)
    fm = (GEN % rel_src) + "\n" + fm + "\nimport { url, alternativeVoce, alternativePagina, leggiUnite } from '%slib/contenuti.js';" % su
    corpo = link_lingua(corpo, L)
    if L != base:   # anteprima modificabile: le voci e le impostazioni della lingua
        corpo = re.sub(r'"collection/(\w+)/item/"', lambda mm: '"collection/%s_%s/item/"' % (mm.group(1), L), corpo)
        corpo = re.sub(r'"singleton/(\w+)"', lambda mm: '"singleton/%s_%s"' % (mm.group(1), L), corpo)
    attr = 'lingua=%s alternative={%s}' % (q, alt)
    if re.search(r"<Base\b", corpo):
        corpo = re.sub(r"<Base\b", "<Base " + attr, corpo, count=1)
    else:
        corpo = re.sub(r"<Seo\b", "<Seo " + attr, corpo, count=1)
    return "---\n%s\n---\n%s" % (fm, corpo)


def sync(proj, quiet=False):
    c = leggi_conf(proj)
    lib = os.path.join(proj, "src", "lib", "contenuti.js")
    if os.path.isfile(lib) and open(lib, encoding="utf-8").read().startswith("// Generato da mcdx sites template"):   # sempre l'ultima versione
        import mcdx_template as tpl
        open(lib, "w", encoding="utf-8").write(tpl.LIB)
        mcdx_lingua.localizza_progetto(proj, c["base"])
    src = os.path.join(proj, "src", "pagine")
    pages = os.path.join(proj, "src", "pages")
    if not os.path.isdir(src):   # prima volta: le pagine diventano i modelli in src/pagine
        if not os.path.isfile(os.path.join(proj, "src", "layouts", "Base.astro")):   # progetti fatti prima: layout comune
            import mcdx_layout
            mcdx_layout.main(proj, quiet=True)
        shutil.move(pages, src)
        os.makedirs(pages)
        prepara_layout(proj)
    else:   # via le pagine generate la volta scorsa
        for d, _dirs, fs in os.walk(pages, topdown=False):
            for f in fs:
                p = os.path.join(d, f)
                if f.endswith(".astro") and open(p, encoding="utf-8").read().startswith("---\n// Generata da mcdx sites languages"):
                    os.unlink(p)
            if d != pages and not os.listdir(d):
                os.rmdir(d)
    cfg = os.path.join(proj, "astro.config.mjs")   # progetti fatti prima: sitemap per i domini delle lingue
    if os.path.isfile(cfg):
        import mcdx_template as tpl
        t = open(cfg, encoding="utf-8").read()
        nuovo_m = re.search(r"const mappa = \{[\s\S]*?\n\};\n", tpl.ASTRO_CONFIG)
        if "perHost" not in t and nuovo_m and re.search(r"const mappa = \{[\s\S]*?\n\};\n", t):
            t = re.sub(r"const mappa = \{[\s\S]*?\n\};\n", lambda m: nuovo_m.group(0), t, count=1)
            open(cfg, "w", encoding="utf-8").write(t)
    lingue = scrivi_lingue_js(proj, c)
    voci = voci_base(proj)
    coll_di = {v.strip("/"): k for k, v in voci.items() if v != "/"}
    collegate = collegate_di(proj)
    n = 0
    for l, v in c["lingue"].items():
        k, x = tipo_indirizzo(v)
        cart = "" if k == "radice" else (x.strip("/") if k == "prefisso" else l)
        seg = lingue[l]["seg"]
        for d, _dirs, fs in os.walk(src):
            for f in fs:
                if not f.endswith(".astro"):
                    continue
                rel = os.path.relpath(os.path.join(d, f), src).replace(os.sep, "/")
                parti = rel.split("/")
                coll = coll_di.get(parti[0]) if len(parti) > 1 else None
                if coll and coll in seg:
                    parti[0] = seg[coll]
                dest_rel = "/".join(([cart] if cart else []) + parti)
                dest = os.path.join(pages, *dest_rel.split("/"))
                t = open(os.path.join(d, f), encoding="utf-8").read()
                # hreflang e selettore: voci per «traduzione», pagine fisse per indirizzo
                m = re.search(r'getStaticPaths\(\)\s*\{[^}]*?leggi\("(\w+)"', t)
                if m:
                    alt = 'alternativeVoce("%s", entry, %s)' % (m.group(1), json.dumps(l))
                else:
                    percorso = "/" + re.sub(r"(^|/)index\.astro$", "", rel).replace(".astro", "/")
                    alt = "alternativePagina(%s)" % json.dumps(re.sub(r"/+", "/", percorso))
                out = riscrivi(t, l, c["base"], rel, dest_rel.count("/"), voci, alt, collegate)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                open(dest, "w", encoding="utf-8").write(out)
                n += 1
        # impostazioni della lingua: si parte da quelle della lingua principale
        if l != c["base"]:
            imp = os.path.join(proj, "src", "content", "impostazioni")
            dst = os.path.join(proj, "src", "content", l, "impostazioni")
            for f in (os.listdir(imp) if os.path.isdir(imp) else []):
                if not os.path.exists(os.path.join(dst, f)):
                    os.makedirs(dst, exist_ok=True)
                    shutil.copyfile(os.path.join(imp, f), os.path.join(dst, f))
            for cc in voci_collezioni(proj):
                os.makedirs(os.path.join(proj, "src", "content", l, cc), exist_ok=True)
    # nessuna lingua alla radice: / porta alla lingua scelta (o a quella del browser)
    if "/" not in c["lingue"].values():
        open(os.path.join(pages, "index.astro"), "w", encoding="utf-8").write(radice_astro(c, lingue))
        n += 1
    # pannello: collezioni e impostazioni per lingua
    import mcdx_schema, io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        mcdx_schema.main(proj)
    if not quiet and len(c["lingue"]) > 1:
        bt = os.path.join(proj, "src", "layouts", "Base.astro")
        if not (os.path.isfile(bt) and "nav.menu" in open(bt, encoding="utf-8").read().split("// selettore della lingua")[-1]):
            print("  ! selettore della lingua: il menu del template non viene dal pannello; aggiungi i link alle lingue a mano (hreflang e sitemap ci sono)")
    if not quiet:
        print("Lingue: %s (principale %s) — %d pagine generate in src/pages" % (
            ", ".join("%s %s" % (l, v) for l, v in c["lingue"].items()), c["base"], n))
    return n


def collegate_di(proj):
    """collezioni a cui altre si collegano (categoria, autore): nelle altre lingue si traducono i nomi, non gli indirizzi"""
    import mcdx_schema
    try:
        sc = mcdx_schema.load(open(os.path.join(proj, "mcdx-schema.yaml"), encoding="utf-8").read())
    except Exception:  # noqa: BLE001
        return set()
    return {v["tipo"][4:] for d in sc.values() for v in d["campi"].values() if str(v["tipo"]).startswith("ref:")}


def voci_collezioni(proj):
    import mcdx_schema
    try:
        return list(mcdx_schema.load(open(os.path.join(proj, "mcdx-schema.yaml"), encoding="utf-8").read()))
    except Exception:  # noqa: BLE001
        return []


def radice_astro(c, lingue):
    dest = c["radice"] if c["radice"] in c["lingue"] else c["base"]
    return """---
%s
import { url } from '../lib/contenuti.js';
const LINGUE = %s;
const verso = url(%s, '/', null, true);
---
<!DOCTYPE html>
<html lang=%s>
<head>
<meta charset="utf-8"/>
<meta name="robots" content="noindex"/>
<meta http-equiv="refresh" content={`0; url=${verso}`}/>
<link rel="canonical" href={verso}/>
%s
</head>
<body><a href={verso}>{verso}</a></body>
</html>
""" % (GEN % "(radice)", json.dumps({l: None for l in lingue}), json.dumps(dest), json.dumps(dest),
       ("<script is:inline define:vars={{ LINGUE: Object.keys(LINGUE), url: Object.fromEntries(Object.keys(LINGUE).map((l) => [l, url(l, '/', null, true)])) }}>"
        "const p = (navigator.languages || [navigator.language || '']).map((x) => x.slice(0, 2).toLowerCase()).find((x) => LINGUE.includes(x));"
        "if (p) location.replace(url[p]);</script>") if c["radice"] == "browser" else "")


# ------------------------------------------------------------------ layout e SEO
def prepara_layout(proj):
    """Base.astro e Seo.astro: lingua, indirizzi per lingua, selettore nel menu, hreflang"""
    b = os.path.join(proj, "src", "layouts", "Base.astro")
    if os.path.isfile(b):
        t = open(b, encoding="utf-8").read()
        if "alternative" not in t:
            t = t.replace("const { titolo, descrizione, immagine, tipo, dati, corpo = {}, lang = ",
                          "const { titolo, descrizione, immagine, tipo, dati, corpo = {}, lingua = BASE, alternative = [], lang = ")
            t = t.replace("import Seo from '../components/Seo.astro';",
                          "import Seo from '../components/Seo.astro';\nimport { url } from '../lib/contenuti.js';\nimport { BASE, LINGUE } from '../lib/lingue.js';")
            t = re.sub(r"const nav = await navigazione\(\);",
                       "const nav = { ...(await navigazione(lingua)) };\nconst altre = (await alternative).filter((a) => a.lingua !== lingua);\n"
                       "if (altre.length) nav.menu = [...(nav.menu ?? []), ...altre.map((a) => ({ etichetta: a.lingua.toUpperCase(), link: a.url }))];   // selettore della lingua",
                       t)
            t = t.replace("<html lang={lang}>", "<html lang={lingua || lang}>")
            t = t.replace("<Seo titolo={titolo}", "<Seo lingua={lingua} alternative={alternative} titolo={titolo}")
            t = t.replace('"singleton/navigazione"', '"singleton/" + (lingua === BASE ? "navigazione" : "navigazione_" + lingua)')
            m = re.match(r"---\n[\s\S]*?\n---\n", t)
            t = t[:m.end()] + link_lingua(t[m.end():], "__L__").replace('url("__L__", ', "url(lingua, ") if m else t
            open(b, "w", encoding="utf-8").write(t)
    s = os.path.join(proj, "src", "components", "Seo.astro")
    if os.path.isfile(s):
        t = open(s, encoding="utf-8").read()
        if "alternative" not in t:
            t = t.replace("import { seoSito } from '../lib/contenuti.js';",
                          "import { seoSito } from '../lib/contenuti.js';\nimport { BASE, LINGUE } from '../lib/lingue.js';")
            t = t.replace("const { titolo = '', descrizione = '', immagine = '', tipo = 'website', dati = null } = Astro.props;",
                          "const { titolo = '', descrizione = '', immagine = '', tipo = 'website', dati = null, lingua = BASE, alternative = [] } = Astro.props;\n"
                          "const alt = await alternative;")
            t = t.replace("const s = await seoSito();", "const s = await seoSito(lingua);")
            # indirizzo della pagina senza la lingua (tabella SEO) e canonico sul dominio della lingua
            t = t.replace("const qui = norm(Astro.url.pathname);",
                          "const L = LINGUE[lingua] || {};\nconst senza = L.prefisso ? Astro.url.pathname.replace(new RegExp('^' + L.prefisso), '') : "
                          "(L.host ? Astro.url.pathname.replace(new RegExp('^/' + lingua), '') : Astro.url.pathname);\nconst qui = norm(senza);")
            t = t.replace("const canonico = Astro.site ? new URL(Astro.url.pathname, Astro.site).href : undefined;",
                          "const canonico = L.host ? new URL(senza || '/', L.host).href : (Astro.site ? new URL(Astro.url.pathname, Astro.site).href : undefined);")
            t = t.replace("<meta name=\"twitter:card\"",
                          "{alt.length > 1 && alt.map((a) => <link rel=\"alternate\" hreflang={a.lingua} href={a.url} />)}\n"
                          "{alt.length > 1 && alt.find((a) => a.lingua === BASE) && <link rel=\"alternate\" hreflang=\"x-default\" href={alt.find((a) => a.lingua === BASE).url} />}\n"
                          "<meta name=\"twitter:card\"")
            open(s, "w", encoding="utf-8").write(t)


# ------------------------------------------------------------------ comandi
def main(proj, args):
    if not os.path.isfile(os.path.join(proj, "mcdx-schema.yaml")):
        sys.exit("%s: progetto senza mcdx-schema.yaml (si crea con mcdx sites template)." % proj)
    c = leggi_conf(proj)
    cmd = args[0] if args else "status"
    if cmd == "add":
        if len(args) < 2:
            sys.exit(__doc__)
        l = args[1].lower()
        if mcdx_lingua.catalogo(l) is None:
            print("  ! manca sg/lingue/%s.json: date e sezioni restano come nella lingua principale (copia en.json e traducilo)" % l)
        v = args[2] if len(args) > 2 else "/%s/" % l
        tipo_indirizzo(v)
        if v == "/" and "/" in c["lingue"].values():
            sys.exit("C'è già una lingua alla radice: %s." % next(k for k, x in c["lingue"].items() if x == "/"))
        c["lingue"][l] = v
        scrivi_conf(proj, c)
        sync(proj)
    elif cmd == "remove":
        l = args[1].lower()
        if l == c["base"]:
            sys.exit("%s è la lingua principale del progetto." % l)
        c["lingue"].pop(l, None)
        scrivi_conf(proj, c)
        sync(proj)
        print("  i contenuti in src/content/%s restano (cancellali a mano se non servono)" % l)
    elif cmd == "radice":
        c["radice"] = args[1].lower()
        if c["radice"] != "browser" and c["radice"] not in c["lingue"]:
            sys.exit("Lingua %s non presente." % c["radice"])
        if c["radice"] != "browser" and c["lingue"].get(c["radice"]) != "/" and "/" in c["lingue"].values():
            sys.exit("Alla radice c'è già una lingua: radice vale solo quando tutte hanno un prefisso o un dominio.")
        scrivi_conf(proj, c)
        sync(proj)
    elif cmd == "sync":
        sync(proj)
    elif cmd == "status":
        for l, v in c["lingue"].items():
            print("  %-4s %s%s" % (l, v, "   (principale)" if l == c["base"] else ""))
        print("  radice: %s" % c["radice"])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    if len(sys.argv) < 2 or not os.path.isdir(sys.argv[1]):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
