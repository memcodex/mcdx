# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""Menu e piè di pagina del template → impostazioni "Menu e piè di pagina" nel pannello (mcdx sites template).

Il markup del template resta quello: la prima voce del menu fa da modello e si ripete per le voci scritte
nel pannello (con lo stile della voce attiva sulla pagina corrente). Nel piè di pagina diventano modificabili
il testo (©…), i link e gli indirizzi dei social: un'icona compare solo se il suo indirizzo è compilato.
"""
import json, re
from collections import Counter
from bs4 import NavigableString, Tag

RETI = {"facebook": "Facebook", "instagram": "Instagram", "twitter": "X (Twitter)", "linkedin": "LinkedIn",
        "youtube": "YouTube", "tiktok": "TikTok", "github": "GitHub", "pinterest": "Pinterest", "whatsapp": "WhatsApp",
        "telegram": "Telegram", "threads": "Threads", "mastodon": "Mastodon", "vimeo": "Vimeo", "dribbble": "Dribbble",
        "behance": "Behance", "spotify": "Spotify"}
DOMINI = {"x.com": "twitter", "twitter.com": "twitter", "fb.com": "facebook", "wa.me": "whatsapp", "t.me": "telegram"}

DATI = {"marchio": None, "menu": None, "piede": None, "piede_link": None, "social": {}, "max_menu": 0, "max_piede": 0, "note": set()}


def reset():
    DATI.update({"marchio": None, "menu": None, "piede": None, "piede_link": None, "social": {}, "max_menu": 0, "max_piede": 0, "note": set()})


def cls(e):
    c = e.get("class", []) if isinstance(e, Tag) else []
    return c.split() if isinstance(c, str) else list(c)


def rete(a):
    href = (a.get("href") or "").lower()
    m = re.match(r"^(?:https?:)?//(?:www\.)?([^/]+)", href)
    if m:
        dom = m.group(1)
        if dom in DOMINI:
            return DOMINI[dom]
        for r in RETI:
            if r in dom:
                return r
    segni = " ".join(cls(a) + [c for x in a.find_all(True) for c in cls(x)] + [a.get("aria-label") or "", a.get("title") or "",
                                                                           a.get("data-tippy-content") or ""]).lower()
    for r in RETI:
        if re.search(r"(^|[\s_-])%s(\b|[-_])" % r, segni):
            return r
    if re.search(r"(^|\s)(fa|bi|icon)-x-twitter|(^|\s)bi-twitter-x|@twitter", segni):
        return "twitter"
    return None


def voci_di(box):
    """contenitore di link del menu: ul con li > a semplici, oppure div/nav con soli link come figli"""
    if box.name in ("ul", "ol"):
        items = [li for li in box.find_all("li", recursive=False)]
        if len(items) < 2 or any(li.find(["ul", "ol"]) for li in items):
            return None
        out = []
        for li in items:
            a = li.find_all("a")
            if len(a) != 1:
                return None
            out.append((li, a[0]))
        return out
    kids = [c for c in box.children if isinstance(c, Tag)]
    if len(kids) >= 2 and all(c.name == "a" for c in kids):
        return [(a, a) for a in kids]
    return None


def contenitori(root):
    out = []
    for box in root.find_all(["ul", "ol", "div", "nav"]):
        if any(box in o[0].parents for o in out if isinstance(o[0], Tag)):
            continue
        v = voci_di(box)
        if v and sum(1 for _i, a in v if not rete(a)) >= 2:
            out.append((box, v))
    return out


def testo(a):
    return re.sub(r"\s+", " ", a.get_text(" ", strip=True))


def menu(page, box, voci, chiave, var):
    """sostituisce le voci simili alla prima con il ciclo sulle voci del pannello"""
    simili = [(i, a) for i, a in voci if not rete(a) and "btn" not in " ".join(cls(a) + cls(i)) and testo(a)]
    if len(simili) < 2:
        return None
    firma = lambda i, a: (" ".join(cls(i)), " ".join(cls(a)))
    normale = Counter(firma(i, a) for i, a in simili).most_common(1)[0][0]
    attiva = next((firma(i, a) for i, a in simili if firma(i, a) != normale), None)
    if attiva is None:
        attiva = next((firma(i, a) for i, a in simili if a.get("aria-current") or "active" in cls(a) + cls(i)), None)
    valori = [{"etichetta": testo(a), "link": a.get("href") or "/"} for _i, a in simili]
    model_i, model_a = next(((i, a) for i, a in simili if firma(i, a) == normale), simili[0])
    for i, a in simili:
        if i is not model_i:
            i.extract()
    model_a.clear()
    model_a.append(page.tok("%s.etichetta" % var))
    model_a["href"] = page.tok("%s.link" % var)
    con_aria = any(a.get("aria-current") for _i, a in simili)   # voce attiva segnata solo con aria-current (MCDX Mood)
    model_a.attrs.pop("aria-current", None)
    qui = "attiva(Astro.url.pathname, %s.link)" % var
    if con_aria and not (attiva and attiva != normale):
        model_a["aria-current"] = page.tok('%s ? "page" : undefined' % qui)
    if attiva and attiva != normale:
        for el, k in ((model_i, 0), (model_a, 1)):
            if el is model_a and model_i is model_a and k == 0:
                continue
            if attiva[k] != normale[k]:
                el["class"] = page.tok("%s ? %s : %s" % (qui, json.dumps(attiva[k]), json.dumps(normale[k])))
        model_a["aria-current"] = page.tok('%s ? "page" : undefined' % qui)
    model_i.insert_before(page.tok("@@MAPSTART (nav.%s ?? []).map((%s) => (" % (chiave, var)))
    model_i.insert_after(page.tok("@@MAPEND"))
    return valori


def social(page, root):
    for a in root.find_all("a"):
        r = rete(a)
        if not r or a.parent is None:
            continue
        href = a.get("href") or ""
        DATI["social"].setdefault(r, href if re.match(r"^https?://", href) and "intent/" not in href and "sharer" not in href else "")
        el = a.parent if a.parent.name == "li" and len(a.parent.find_all("a")) == 1 else a
        a["href"] = page.tok("nav.social?.%s" % r)
        a["target"], a["rel"] = "_blank", "noopener"
        el.insert_before(page.tok("@@RAW {nav.social?.%s && (" % r))
        el.insert_after(page.tok("@@RAW )}"))


def blocks(page, soup, depth):
    """menu (nav o header) e piè di pagina; vero se la pagina usa le impostazioni"""
    usata = False
    nav = soup.find("nav") or soup.find("header")
    if nav is not None:
        if any(li.find(["ul", "ol"]) for li in nav.find_all("li")):
            DATI["note"].add("menu con sottomenu: le voci con sottomenu restano come nel template")
        for box, v in contenitori(nav):
            val = menu(page, box, v, "menu", "voce")
            if val:
                usata = True
                if DATI["menu"] is None:
                    DATI["menu"], DATI["max_menu"] = val, len(val)
        zona = nav.find_parent("header") or nav   # il nome del sito può stare nell'header, accanto al <nav>
        brand = zona.find("a", class_=re.compile(r"brand|logo|marchio")) or None
        if brand is not None and not brand.find(["img", "svg"]) and testo(brand) and not str(brand.get_text()).startswith("MCDXTOK"):
            if DATI["marchio"] is None:
                DATI["marchio"] = testo(brand)
            brand.clear()   # il logo scelto in «Aspetto» prende il posto del nome
            brand.append(page.tok('nav.logo ? <img src={nav.logo} alt={nav.marchio} class="mcdx-logo" /> : nav.marchio'))
            usata = True
        elif brand is not None and brand.find("img") is not None and brand.find("img").get("src"):
            img = brand.find("img")   # logo del template: sostituibile dal pannello («Aspetto» → Logo)
            img["src"] = page.tok("nav.logo || %s" % json.dumps(img["src"]))
            usata = True
    foot = soup.find("footer")
    if foot is not None:
        for box, v in contenitori(foot):
            val = menu(page, box, v, "piede_link", "link")
            if val:
                usata = True
                if DATI["piede_link"] is None:
                    DATI["piede_link"], DATI["max_piede"] = val, len(val)
        for el in foot.find_all(["p", "div", "span", "small"]):
            t = el.get_text(" ", strip=True)
            if re.search(r"©|&copy;|copyright|\b(19|20)\d\d\b", t, re.I) and not el.find(["a", "p", "div", "ul"]) and len(t) < 200:
                if DATI["piede"] is None:
                    DATI["piede"] = re.sub(r"\s+", " ", t)
                el.clear()
                el.append(page.tok("nav.piede"))
                usata = True
                break
    for root in (nav, foot):
        if root is not None:
            before = len(page.tokens)
            social(page, root)
            usata = usata or len(page.tokens) > before
    for root in (nav, foot):   # anteprima modificabile: menu e piè di pagina aprono le loro impostazioni
        if usata and root is not None:
            root["data-mcdx-modifica"] = page.tok('import.meta.env.DEV ? "singleton/navigazione" : undefined')
    if usata:
        page.nav_import = ("import { navigazione, attiva } from '%slib/contenuti.js';\nconst nav = await navigazione();\n" % ("../" * depth))
    return usata


def singleton():
    """definizione Keystatic delle impostazioni (vuota se il template non ha né menu né piè di pagina)"""
    d = DATI
    if not any((d["marchio"], d["menu"], d["piede"], d["piede_link"], d["social"])):
        return ""
    voce = ("fields.object({ etichetta: fields.text({ label: 'Testo' }), link: fields.text({ label: 'Indirizzo', "
            "description: '/chi-siamo/ per una pagina del sito, https://… per un altro sito' }) })")
    out = ["    navigazione: singleton({", "      label: 'Menu e piè di pagina',",
           "      path: 'src/content/impostazioni/navigazione',", "      schema: {"]
    if d["marchio"] is not None:
        out.append("        marchio: fields.text({ label: 'Nome nel menu' }),")
    if d["menu"]:
        out.append("        menu: fields.array(%s, { label: 'Menu', itemLabel: (p) => p.fields.etichetta.value, "
                   "validation: { length: { max: %d } } })," % (voce, max(6, d["max_menu"] + 2)))
    if d["piede"] is not None:
        out.append("        piede: fields.text({ label: 'Testo del piè di pagina' }),")
    if d["piede_link"]:
        out.append("        piede_link: fields.array(%s, { label: 'Link del piè di pagina', itemLabel: (p) => p.fields.etichetta.value, "
                   "validation: { length: { max: %d } } })," % (voce, max(6, d["max_piede"] + 2)))
    if d["social"]:
        out.append("        social: fields.object({")
        for r in d["social"]:
            out.append("          %s: fields.url({ label: '%s' })," % (r, RETI[r]))
        out.append("        }, { label: 'Social (l\\'icona compare solo con l\\'indirizzo)' }),")
    out += ["      },", "    }),"]
    return "\n".join(out) + "\n"


def valori_yaml(yv):
    d = DATI
    out = []
    if d["marchio"] is not None:
        out.append("marchio: %s" % yv(d["marchio"]))
    for k in ("menu", "piede_link"):
        if d[k]:
            out.append("%s:" % k)
            for x in d[k]:
                out.append("  - etichetta: %s\n    link: %s" % (yv(x["etichetta"]), yv(x["link"])))
    if d["piede"] is not None:
        out.append("piede: %s" % yv(d["piede"]))
    if d["social"]:
        out.append("social:")
        for r, u in d["social"].items():
            out.append("  %s: %s" % (r, yv(u) if u else "null"))
    return "\n".join(out) + "\n"
