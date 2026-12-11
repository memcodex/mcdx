#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites import-wp — da WordPress ai contenuti di un progetto Astro + Keystatic (fatto con mcdx sites template).

Uso:  mcdx_wp.py <cartella-progetto> <fonte> [opzioni]
      <fonte>: il file di esportazione (Strumenti → Esporta, oppure wp export) o la cartella di WordPress (usa wp-cli)

Opzioni:
  --sito https://vecchio.it   indirizzo da cui scaricare immagini e pagine (se diverso da quello dell'esportazione)
  --solo articoli,pagine,prodotti
  --sostituisci               toglie prima le voci già presenti nelle collezioni importate (es. quelle d'esempio)
  --dal-sito                  per le pagine fatte con un builder usa sempre la pagina pubblicata
  --prova                     mostra cosa farebbe, senza scrivere

Importa articoli, pagine, prodotti WooCommerce (prezzi, varianti, attributi, magazzino), categorie, tag, autori,
immagini (con il testo alternativo), titolo e descrizione per Google (Yoast, Rank Math). Il testo diventa Markdoc;
Elementor e WPBakery si leggono dai loro dati, gli altri builder dalla pagina pubblicata. I vecchi indirizzi
diventano redirect 301 in mcdx-redirect.csv. Le cose da rifare (moduli, mappe, elenchi dinamici) finiscono in
importazione-wp.md.
"""
import base64, html, json, os, re, shutil, subprocess, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcdx_placeholders as ph
import mcdx_schema
import mcdx_template as tpl

NS = {"wp": "http://wordpress.org/export/1.2/", "content": "http://purl.org/rss/1.0/modules/content/",
      "excerpt": "http://wordpress.org/export/1.2/excerpt/", "dc": "http://purl.org/dc/elements/1.1/"}
SALTA_TIPI = {"attachment", "nav_menu_item", "revision", "custom_css", "customize_changeset", "oembed_cache", "user_request",
              "wp_block", "wp_template", "wp_template_part", "wp_global_styles", "wp_navigation", "wp_font_family", "wp_font_face",
              "product_variation", "shop_order", "shop_order_refund", "shop_coupon", "elementor_library", "wpcf7_contact_form",
              "acf-field", "acf-field-group", "vc_grid_item"}
DINAMICI = {"form": "modulo", "login": "accesso", "search-form": "ricerca", "posts": "elenco articoli", "portfolio": "portfolio",
            "loop-grid": "elenco dinamico", "loop-carousel": "elenco dinamico", "google_maps": "mappa", "slides": "slider",
            "nav-menu": "menu", "sitemap": "mappa del sito", "wp-widget-": "widget di WordPress", "woocommerce-": "WooCommerce",
            "wc-": "WooCommerce", "archive-posts": "elenco articoli", "media-carousel": "carosello", "facebook": "Facebook",
            "vc_gmaps": "mappa", "vc_basic_grid": "elenco dinamico", "vc_masonry_grid": "elenco dinamico", "vc_posts_slider": "slider",
            "vc_media_grid": "galleria dinamica", "rev_slider": "slider", "contact-form-7": "modulo", "wpforms": "modulo",
            "gravityform": "modulo", "mc4wp_form": "iscrizione newsletter", "products": "elenco prodotti", "recent_products": "elenco prodotti"}


def t(e, path):
    x = e.find(path, NS)
    return (x.text or "") if x is not None else ""


# ----------------------------------------------------------------------------- 1. lettura
def leggi_wxr(path):
    ch = ET.parse(path).getroot().find("channel")
    W = {"sito": t(ch, "wp:base_blog_url") or t(ch, "link"), "nome": t(ch, "title"), "autori": {}, "termini": {}, "voci": []}
    for a in ch.findall("wp:author", NS):
        W["autori"][t(a, "wp:author_login")] = t(a, "wp:author_display_name") or t(a, "wp:author_login")
    for tag, tax, kslug, kname, kdesc, kpar in (("wp:category", "category", "wp:category_nicename", "wp:cat_name", "wp:category_description", "wp:category_parent"),
                                                ("wp:tag", "post_tag", "wp:tag_slug", "wp:tag_name", "wp:tag_description", None)):
        for c in ch.findall(tag, NS):
            W["termini"][(tax, t(c, kslug))] = {"nome": t(c, kname), "descrizione": t(c, kdesc), "genitore": t(c, kpar) if kpar else "",
                                                 "id": t(c, "wp:term_id")}
    for c in ch.findall("wp:term", NS):
        W["termini"][(t(c, "wp:term_taxonomy"), t(c, "wp:term_slug"))] = {"nome": t(c, "wp:term_name"), "descrizione": t(c, "wp:term_description"),
                                                                         "genitore": t(c, "wp:term_parent"), "id": t(c, "wp:term_id")}
    for it in ch.findall("item"):
        meta = {}
        for m in it.findall("wp:postmeta", NS):
            meta[t(m, "wp:meta_key")] = t(m, "wp:meta_value")
        W["voci"].append({"id": t(it, "wp:post_id"), "tipo": t(it, "wp:post_type"), "stato": t(it, "wp:status"),
                          "titolo": html.unescape(t(it, "title")), "slug": urllib.parse.unquote(t(it, "wp:post_name")),
                          "link": t(it, "link"), "data": t(it, "wp:post_date")[:10], "autore": t(it, "dc:creator"),
                          "testo": t(it, "content:encoded"), "estratto": t(it, "excerpt:encoded"), "genitore": t(it, "wp:post_parent"),
                          "password": t(it, "wp:post_password"), "url": t(it, "wp:attachment_url"),
                          "commenti": len(it.findall("wp:comment", NS)),
                          "termini": [(c.get("domain"), urllib.parse.unquote(c.get("nicename") or ""), c.text or "") for c in it.findall("category")],
                          "meta": meta})
    return W


def da_cartella(wpdir):
    """WordPress sul server: esportazione con wp-cli, più gli indirizzi veri di categorie e autori"""
    pre = __import__("shlex").split(os.environ.get("MCDX_WP_CMD") or "") or ["wp"]   # mcdx: wp-cli come utente del sito
    wp = pre + ["--path=" + wpdir, "--skip-plugins", "--skip-themes"] + (["--allow-root"] if os.geteuid() == 0 and pre == ["wp"] else [])
    out = os.path.join(os.environ.get("TMPDIR", "/tmp"), "mcdx-wp-export-%d.xml" % os.getpid())
    try:
        with open(out, "wb") as fo:
            subprocess.run(wp + ["export", "--stdout"], stdout=fo, stderr=subprocess.PIPE, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        sys.exit("wp export non riuscito in %s: %s" % (wpdir, getattr(e, "stderr", b"").decode()[-300:] or e))
    W = leggi_wxr(out)
    os.unlink(out)
    W["uploads"] = os.path.join(wpdir, "wp-content", "uploads")
    W["link_termini"] = {}
    for tax in ("category", "post_tag", "product_cat", "product_tag"):
        r = subprocess.run(wp[:len(pre) + 1] + wp[len(pre) + 3:] + ["term", "list", tax, "--fields=slug,url", "--format=json"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            for x in json.loads(r.stdout):
                W["link_termini"][(tax, x["slug"])] = x["url"]
    r = subprocess.run(wp[:len(pre) + 1] + wp[len(pre) + 3:] + ["eval", "global $wpdb; $t = $wpdb->prefix . 'icl_translations'; "
                        "if ($wpdb->get_var(\"SHOW TABLES LIKE '$t'\") === $t) echo json_encode($wpdb->get_results(\"SELECT element_id, language_code, trid, element_type FROM $t\"));"],
                       capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip().startswith("["):   # WPML: lingua e gruppo di traduzione di articoli, pagine, termini
        W["wpml"] = {}
        for x in json.loads(r.stdout):
            W["wpml"][("t" if str(x["element_type"]).startswith("tax_") else "p") + str(x["element_id"])] = (x["language_code"], str(x["trid"]))
    for k, opz in (("home_id", "page_on_front"), ("blog_id", "page_for_posts")):   # home e pagina del blog impostate in Impostazioni → Lettura
        r = subprocess.run(wp[:len(pre) + 1] + wp[len(pre) + 3:] + ["option", "get", opz], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip() not in ("", "0"):
            W[k] = r.stdout.strip()
    r = subprocess.run(wp[:len(pre) + 1] + wp[len(pre) + 3:] + ["user", "list", "--fields=user_login,user_nicename,description", "--format=json"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        W["utenti"] = {x["user_login"]: x for x in json.loads(r.stdout)}
    return W


# ----------------------------------------------------------------------------- 2. schema del progetto
def trova(campi, nomi, tipi=None):
    for n in nomi:
        if n in campi and (not tipi or campi[n]["tipo"] in tipi or any(campi[n]["tipo"].startswith(x) for x in tipi if x.endswith(":"))):
            return n
    return None


def primo_tipo(campi, tipo, escludi=()):
    return next((f for f, v in campi.items() if v["tipo"] == tipo and f not in escludi), None)


def ruolo(schema, nomi, serve):
    for n in nomi:
        if n in schema:
            return n
    return next((c for c, d in schema.items() if serve(d["campi"])), None)


class Progetto:
    def __init__(self, proj):
        self.proj = proj
        self.yaml_path = os.path.join(proj, "mcdx-schema.yaml")
        if not os.path.isfile(self.yaml_path):
            sys.exit("Manca %s: il progetto si crea con mcdx sites template." % self.yaml_path)
        self.testo = open(self.yaml_path, encoding="utf-8").read()
        self.schema = mcdx_schema.load(self.testo)
        self.aggiunte = []
        s = self.schema
        self.art = ruolo(s, ("articolo", "post", "articoli", "notizia", "news", "blog"),
                         lambda c: primo_tipo(c, "date") and primo_tipo(c, "rich") and not primo_tipo(c, "price"))
        self.prod = ruolo(s, ("prodotto", "prodotti", "product"), lambda c: primo_tipo(c, "price"))
        self.pag = ruolo(s, ("pagina", "pagine", "page"), lambda c: False)

    def campi(self, coll):
        return self.schema[coll]["campi"]

    def ref(self, coll, nomi):
        """campo di collegamento (es. categoria → collezione categoria): (campo, collezione, molti)"""
        if not coll:
            return None
        c = self.campi(coll)
        for f in nomi:
            if f in c and c[f]["tipo"].startswith("ref:"):
                return f, c[f]["tipo"][4:], bool(c[f].get("molti"))
        for f, v in c.items():
            if v["tipo"].startswith("ref:") and v["tipo"][4:] in nomi:
                return f, v["tipo"][4:], bool(v.get("molti"))
        return None

    def aggiungi_campo(self, coll, f, riga):
        if f in self.campi(coll):
            return
        lines = self.testo.split("\n")
        i = next(k for k, l in enumerate(lines) if l.rstrip() == coll + ":")
        j = next(k for k in range(i + 1, len(lines)) if lines[k].strip() == "campi:") + 1
        while j < len(lines) and (lines[j].startswith("    ") or not lines[j].strip()) and not (not lines[j].strip() and (j + 1 >= len(lines) or not lines[j + 1].startswith("    "))):
            j += 1
        lines.insert(j, "    %s: %s" % (f, riga))
        self.testo = "\n".join(lines)
        self.schema = mcdx_schema.load(self.testo)
        self.aggiunte.append("%s.%s (%s)" % (coll, f, riga))

    def aggiungi_collezione(self, coll, blocco):
        self.testo = self.testo.rstrip("\n") + "\n\n" + blocco.strip("\n") + "\n"
        self.schema = mcdx_schema.load(self.testo)
        self.aggiunte.append("collezione %s" % coll)

    def rotta(self, coll):
        """indirizzo della pagina di dettaglio di una collezione: /articolo/{slug}/"""
        pages = os.path.join(self.proj, "src", "pagine")   # sito in più lingue: le pagine modello
        if not os.path.isdir(pages):
            pages = os.path.join(self.proj, "src", "pages")
        for d, _dirs, files in os.walk(pages):
            for f in files:
                if f.endswith(".astro") and f.startswith("["):
                    src = open(os.path.join(d, f), encoding="utf-8").read()
                    if re.search(r'getStaticPaths\(\)\s*\{[^}]*?leggi\("%s"\)' % re.escape(coll), src):
                        rel = os.path.relpath(d, pages).replace(os.sep, "/")
                        return "/" + ("" if rel == "." else rel + "/") + "{slug}/"
        return None


# ----------------------------------------------------------------------------- 3. testo: HTML → Markdoc
class Note:
    def __init__(self):
        self.per_voce = defaultdict(list)
        self.contatori = Counter()

    def add(self, voce, msg):
        if msg not in self.per_voce[voce]:
            self.per_voce[voce].append(msg)


def autop(s):
    """come wpautop: righe vuote → paragrafi, a capo singolo → <br> (solo testo dell'editor classico)"""
    blocchi = re.split(r"\n\s*\n", s.replace("\r\n", "\n").strip())
    out = []
    for b in blocchi:
        if re.match(r"\s*<(p|div|h\d|ul|ol|table|blockquote|figure|pre|hr|iframe)\b", b, re.I):
            out.append(b)
        else:
            out.append("<p>" + b.strip().replace("\n", "<br>\n") + "</p>")
    return "\n".join(out)


SC_RX = re.compile(r"\[(/?)([\w-]+)((?:\s[^\]]*)?)\]")


def sc_attrs(s):
    return {m.group(1).lower(): html.unescape(m.group(2) if m.group(2) is not None else m.group(3) or m.group(4) or "")
            for m in re.finditer(r'([\w-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s\]]+))', s)}


class Conversione:
    def __init__(self, W, img, note):
        self.W, self.img, self.note = W, img, note
        self.allegati = {v["id"]: v for v in W["voci"] if v["tipo"] == "attachment"}

    def url_allegato(self, aid):
        a = self.allegati.get(str(aid).strip())
        return (a["url"], a["meta"].get("_wp_attachment_image_alt", "")) if a else ("", "")

    def img_tag(self, aid, caption=""):
        u, alt = self.url_allegato(aid)
        if not u:
            return ""
        fig = '<img src="%s" alt="%s">' % (html.escape(u), html.escape(alt))
        return "<figure>%s<figcaption>%s</figcaption></figure>" % (fig, html.escape(caption)) if caption else fig

    # --- shortcode (classico e WPBakery)
    def shortcode(self, s, voce):
        def caption(m):
            inner = m.group(2)
            mi = re.search(r"<img[^>]*>", inner)
            text = re.sub(r"<[^>]+>", "", inner.replace(mi.group(0), "") if mi else inner).strip()
            return "<figure>%s<figcaption>%s</figcaption></figure>" % (mi.group(0) if mi else "", html.escape(text))
        s = re.sub(r"\[caption([^\]]*)\]([\s\S]*?)\[/caption\]", caption, s)
        s = re.sub(r"\[embed[^\]]*\]([\s\S]*?)\[/embed\]", lambda m: '<p><a href="%s">%s</a></p>' % (m.group(1).strip(), m.group(1).strip()), s)
        s = re.sub(r"\[vc_column_text[^\]]*\]([\s\S]*?)\[/vc_column_text\]", r"<div>\1</div>", s)
        s = re.sub(r"\[vc_raw_html[^\]]*\]([\s\S]*?)\[/vc_raw_html\]",
                   lambda m: urllib.parse.unquote(base64.b64decode(m.group(1).strip() + "==").decode("utf-8", "replace")), s)

        def one(m):
            close, name, a = m.group(1), m.group(2).lower(), sc_attrs(m.group(3) or "")
            if close:
                return ""
            if name in ("gallery", "vc_gallery", "vc_images_carousel"):
                ids = (a.get("ids") or a.get("images") or "").split(",")
                return "".join(self.img_tag(i) for i in ids if i.strip())
            if name == "vc_single_image":
                return self.img_tag(a.get("image", ""))
            if name == "vc_custom_heading":
                tag = re.search(r"tag:(h\d|p)", a.get("font_container", ""))
                return "<{0}>{1}</{0}>".format(tag.group(1) if tag else "h2", html.escape(a.get("text", "")))
            if name in ("vc_btn", "vc_button", "vc_button2", "vc_cta"):
                link = dict(x.split(":", 1) for x in urllib.parse.unquote(a.get("link", "")).split("|") if ":" in x)
                testo = a.get("title") or a.get("h2") or ""
                return '<p><a href="%s">%s</a></p>' % (html.escape(link.get("url", "")), html.escape(testo)) if testo else ""
            if name in ("vc_separator", "vc_text_separator"):
                return "<hr>"
            if name in ("vc_video", "video", "audio"):
                u = a.get("link") or a.get("src") or a.get("mp4") or a.get("mp3") or ""
                self.note.add(voce, "video/audio lasciato come link: %s" % u)
                return '<p><a href="%s">%s</a></p>' % (u, u) if u else ""
            for k, what in DINAMICI.items():
                if name == k or (k.endswith("_") and name.startswith(k)):
                    self.note.add(voce, "%s da rifare (shortcode [%s])" % (what, name))
                    return ""
            if not name.startswith(("vc_", "et_pb_", "fusion_", "av_", "cs_")):
                self.note.add(voce, "shortcode [%s] tolto" % name)
            return ""
        return SC_RX.sub(one, s)

    # --- Elementor: dai dati del builder
    def elementor(self, data, voce):
        out = []

        def walk(els):
            for e in els or []:
                if e.get("elType") == "widget":
                    out.append(self.el_widget(e.get("widgetType", ""), e.get("settings") or {}, voce))
                walk(e.get("elements"))
        walk(data)
        return "\n".join(x for x in out if x)

    def el_widget(self, w, s, voce):
        esc = html.escape
        link = lambda x: (x or {}).get("url", "") if isinstance(x, dict) else ""
        if w == "heading":
            tag = s.get("header_size", "h2")
            return "<{0}>{1}</{0}>".format(tag if re.match(r"h[1-6]$", tag) else "h2", s.get("title", ""))
        if w in ("text-editor", "theme-post-content"):
            return s.get("editor", "")
        if w == "html":
            return s.get("html", "")
        if w == "image":
            im = s.get("image") or {}
            alt = self.url_allegato(im.get("id"))[1] if im.get("id") else ""
            tag = '<img src="%s" alt="%s">' % (esc(im.get("url", "")), esc(alt))
            cap = s.get("caption", "")
            return "<figure>%s<figcaption>%s</figcaption></figure>" % (tag, esc(cap)) if cap else tag
        if w in ("image-gallery", "gallery", "image-carousel"):
            ims = s.get("wp_gallery") or s.get("carousel") or s.get("gallery") or []
            return "".join('<img src="%s" alt="%s">' % (esc(i.get("url", "")), esc(self.url_allegato(i.get("id"))[1])) for i in ims if i.get("url"))
        if w == "button":
            return '<p><a href="%s">%s</a></p>' % (esc(link(s.get("link"))), esc(s.get("text", ""))) if s.get("text") else ""
        if w == "icon-list":
            return "<ul>%s</ul>" % "".join("<li>%s</li>" % esc(i.get("text", "")) for i in s.get("icon_list", []))
        if w in ("icon-box", "image-box", "call-to-action", "flip-box"):
            parts = []
            if w == "image-box" and (s.get("image") or {}).get("url"):
                parts.append('<img src="%s" alt="">' % esc(s["image"]["url"]))
            if s.get("title_text") or s.get("title"):
                parts.append("<h3>%s</h3>" % (s.get("title_text") or s.get("title")))
            if s.get("description_text") or s.get("description"):
                parts.append("<p>%s</p>" % (s.get("description_text") or s.get("description")))
            return "".join(parts)
        if w in ("testimonial",):
            return "<blockquote><p>%s</p><p>%s</p></blockquote>" % (s.get("testimonial_content", ""), esc(s.get("testimonial_name", "")))
        if w in ("accordion", "toggle", "tabs", "nested-accordion"):
            return "".join("<h3>%s</h3>%s" % (esc(i.get("tab_title", "")), i.get("tab_content", "")) for i in s.get("tabs", []))
        if w == "video":
            u = s.get("youtube_url") or s.get("vimeo_url") or ""
            self.note.add(voce, "video lasciato come link: %s" % u)
            return '<p><a href="%s">%s</a></p>' % (u, u) if u else ""
        if w == "divider":
            return "<hr>"
        if w in ("spacer", "menu-anchor", "social-icons", "share-buttons", "icon", "star-rating", "counter", "progress"):
            return ""
        for k, what in DINAMICI.items():
            if w == k or (k.endswith(("-", "_")) and w.startswith(k)):
                self.note.add(voce, "%s da rifare (Elementor: %s)" % (what, w))
                return ""
        self.note.add(voce, "widget Elementor non convertito: %s" % w)
        return ""

    # --- pagina pubblicata (Divi, Avada, Beaver, Oxygen, Bricks… o --dal-sito)
    def dal_sito(self, url, voce):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mcdx-import-wp"})
            page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            self.note.add(voce, "pagina pubblicata non raggiungibile (%s): testo preso dall'esportazione" % e)
            return None
        s = BeautifulSoup(page, "html.parser")
        for sel in ("[data-elementor-type=wp-page]", "[data-elementor-type=wp-post]", ".entry-content", "#et-boc", ".fl-builder-content",
                    ".fusion-content-tb", "article", "main", "#content"):
            box = s.select_one(sel)
            if box:
                break
        else:
            box = s.body or s
        for x in box.select("script, style, noscript, nav, header, footer, form, .sharedaddy, .comments-area, #comments, .elementor-location-header, .elementor-location-footer"):
            x.extract()
        for x in box.find_all(class_=True):
            if x.parent is None:
                continue
            cl = " ".join(x.get("class", []))
            m = re.search(r"elementor-widget-([\w-]+)|(et_pb_(?:contact_form|map|blog|portfolio|slider|signup|search))|(wpb_gmaps_widget|vc_grid)", cl)
            if m:
                w = m.group(1) or m.group(2) or m.group(3)
                for k, what in DINAMICI.items():
                    if (w or "").startswith(k.rstrip("-_")) or (m.group(2) and k in ("form",) and "contact" in w):
                        self.note.add(voce, "%s da rifare (dalla pagina: %s)" % (what, w))
                        x.extract()
                        break
                else:
                    if m.group(2) or m.group(3):
                        self.note.add(voce, "elemento dinamico da rifare (dalla pagina: %s)" % w)
                        x.extract()
        return str(box)

    # --- HTML → Markdoc
    def markdoc(self, h, voce):
        s = BeautifulSoup(h, "html.parser")
        for c in s.find_all(string=lambda x: isinstance(x, Comment)):
            c.extract()
        for x in s.select("script, style, form, noscript"):
            if x.name == "form":
                self.note.add(voce, "modulo da rifare (mcdx sites forms)")
            x.extract()
        for x in s.select(".wp-block-embed, figure.wp-block-video, figure.wp-block-audio"):
            u = (x.find("iframe") or {}).get("src") if x.find("iframe") else re.sub(r"\s+", "", x.get_text())
            if x.find("video") or x.find("audio"):
                m = x.find(["video", "audio"])
                u = m.get("src") or (m.find("source") or {}).get("src", "")
            self.note.add(voce, "contenuto incorporato lasciato come link: %s" % u)
            x.replace_with(BeautifulSoup('<p><a href="%s">%s</a></p>' % (u, u), "html.parser"))
        for x in s.find_all("iframe"):
            src = x.get("src", "")
            if re.search(r"google\.\w+/maps|maps\.google|openstreetmap", src):
                self.note.add(voce, "mappa da rifare: %s" % src)
                x.extract()
                continue
            self.note.add(voce, "contenuto incorporato lasciato come link: %s" % src)
            x.replace_with(BeautifulSoup('<p><a href="%s">%s</a></p>' % (src, src), "html.parser"))
        blocchi = []
        self.blocchi(s, blocchi, voce)
        out = "\n\n".join(b for b in blocchi if b.strip())
        return re.sub(r"\n{3,}", "\n\n", out).strip() + "\n"

    def inline(self, n, voce):
        out = []
        for c in n.children:
            if isinstance(c, NavigableString):
                out.append(re.sub(r"\s+", " ", str(c)).replace("{%", "{\\%"))
            elif not isinstance(c, Tag):
                continue
            elif c.name in ("strong", "b"):
                x = self.inline(c, voce).strip()
                out.append("**%s**" % x if x else "")
            elif c.name in ("em", "i"):
                x = self.inline(c, voce).strip()
                out.append("_%s_" % x if x else "")
            elif c.name in ("s", "del", "strike"):
                x = self.inline(c, voce).strip()
                out.append("~~%s~~" % x if x else "")
            elif c.name == "code":
                out.append("`%s`" % c.get_text())
            elif c.name == "a":
                x = self.inline(c, voce).strip()
                href = c.get("href", "")
                out.append("[%s](%s)" % (x or href, self.img.link(href)) if href else x)
            elif c.name == "br":
                out.append("\n")
            elif c.name == "img":
                out.append(self.immagine(c, voce))
            else:
                out.append(self.inline(c, voce))
        return "".join(out)

    def immagine(self, el, voce):
        src = el.get("src") or el.get("data-src") or el.get("data-lazy-src") or ""
        if not src or src.startswith("data:"):
            return ""
        alt = el.get("alt", "")
        m = re.search(r"wp-image-(\d+)", " ".join(el.get("class", [])))
        if not alt and m:
            alt = self.url_allegato(m.group(1))[1]
        return "![%s](%s)" % (alt.replace("]", ""), self.img.scarica(src, voce))

    def blocchi(self, el, out, voce, depth=0):
        buf = []

        def flush():
            x = "".join(buf).strip()
            if x:
                out.append(re.sub(r"[ \t]*\n[ \t]*", "\n", x))
            buf.clear()
        for c in el.children:
            if isinstance(c, NavigableString):
                if not isinstance(c, Comment):
                    buf.append(re.sub(r"\s+", " ", str(c)))
                continue
            if not isinstance(c, Tag):
                continue
            n = c.name
            if n in ("p",):
                flush()
                x = self.inline(c, voce).strip()
                if x:
                    out.append(x)
            elif re.match(r"h[1-6]$", n):
                flush()
                lv = max(2, int(n[1]))
                x = self.inline(c, voce).strip().replace("\n", " ")
                if x:
                    out.append("#" * lv + " " + x)
            elif n in ("ul", "ol"):
                flush()
                out.append(self.lista(c, voce, 0))
            elif n == "blockquote":
                flush()
                inner = []
                self.blocchi(c, inner, voce)
                cite = c.find("cite")
                out.append("\n>\n".join("> " + b.replace("\n", "\n> ") for b in inner))
            elif n == "figure":
                flush()
                ims = c.find_all("img")
                tab = c.find("table")
                if tab:
                    out.append(self.tabella(tab, voce))
                for im in ims:
                    x = self.immagine(im, voce)
                    if x:
                        out.append(x)
                cap = c.find("figcaption")
                if cap and cap.get_text(strip=True):
                    out.append("_%s_" % self.inline(cap, voce).strip())
                if not ims and not tab:
                    self.blocchi(c, out, voce, depth + 1)
            elif n == "img":
                flush()
                x = self.immagine(c, voce)
                if x:
                    out.append(x)
            elif n == "table":
                flush()
                out.append(self.tabella(c, voce))
            elif n == "pre":
                flush()
                out.append("```\n%s\n```" % c.get_text().rstrip("\n"))
            elif n == "hr":
                flush()
                out.append("---")
            elif n in ("br",):
                buf.append("\n")
            elif n in ("figcaption", "cite") and el.name in ("blockquote",):
                flush()
                out.append("— " + c.get_text(" ", strip=True))
            elif n in ("div", "section", "article", "main", "aside", "span", "center", "dl", "dd", "dt", "font", "header", "footer") and \
                    c.find(["p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "img", "table", "blockquote", "figure", "div", "hr", "pre"]):
                flush()
                self.blocchi(c, out, voce, depth + 1)
            elif n in ("button", "input", "select", "textarea", "svg"):
                continue
            else:
                buf.append(self.inline(c, voce) if n not in ("div", "section") else self.inline(c, voce) + "\n\n")
        flush()

    def lista(self, el, voce, lv):
        righe = []
        for i, li in enumerate(el.find_all("li", recursive=False), 1):
            sub = [x for x in li.find_all(["ul", "ol"], recursive=False)]
            for x in sub:
                x.extract()
            pre = "- " if el.name == "ul" else "%d. " % i
            righe.append("  " * lv + pre + self.inline(li, voce).strip().replace("\n", " "))
            for x in sub:
                righe.append(self.lista(x, voce, lv + 1))
        return "\n".join(righe)

    def tabella(self, t, voce):
        rows = t.find_all("tr")
        if not rows:
            return ""
        out = ["{% table %}"]   # la prima riga è l'intestazione; le righe si separano con ---
        for k, r in enumerate(rows):
            if k:
                out.append("---")
            for c in r.find_all(["td", "th"]):
                out.append("* " + (self.inline(c, voce).strip().replace("\n", " ") or " "))
        out.append("{% /table %}")
        return "\n".join(out)


# ----------------------------------------------------------------------------- 4. immagini e link
class Immagini:
    def __init__(self, proj, W, base, prova):
        self.proj, self.W, self.prova = proj, W, prova
        self.old = W["sito"].rstrip("/")
        self.base = (base or self.old).rstrip("/")
        self.cache, self.nomi, self.mappa = {}, set(), {}
        self.coll = "articolo"
        self.errori = []
        self.contate = 0
        self.redirect_link = {}   # vecchio percorso → nuovo (riempito dopo)

    def host(self, u):
        return urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.")

    def interno(self, u):
        return u.startswith("/") and not u.startswith("//") or self.host(u) in (self.host(self.old), self.host(self.base))

    def scarica(self, url, voce=None, sottocartella=None):
        if not url:
            return ""
        url = html.unescape(url.strip())
        if url.startswith("//"):
            url = "https:" + url
        if not self.interno(url):
            return url                       # immagine esterna: resta com'è
        path = urllib.parse.urlsplit(url).path
        if path.startswith("/") and not url.startswith("http"):
            url = self.old + path
        key = path
        if key in self.cache:
            return self.cache[key]
        d = sottocartella or self.coll
        orig = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", path)   # la miniatura → l'originale, se c'è
        nome = os.path.basename(urllib.parse.unquote(orig)) or "immagine"
        stem, ext = os.path.splitext(ph.slugify(os.path.splitext(nome)[0]) or "immagine")[0], os.path.splitext(nome)[1].lower()
        nome = stem + ext
        k = 2
        while (d, nome) in self.nomi:
            nome = "%s-%d%s" % (stem, k, ext); k += 1
        dest = os.path.join(self.proj, "public", "immagini", d, nome)
        ok = self.prova or self.copia(orig, dest) or (orig != path and self.copia(path, dest))
        if not ok:
            self.errori.append(url)
            self.cache[key] = url
            return url
        self.nomi.add((d, nome))
        nuovo = "/immagini/%s/%s" % (d, nome)
        self.cache[key] = nuovo
        if path != orig:
            self.cache.setdefault(orig, nuovo)
        self.mappa[orig] = nuovo
        self.contate += 1
        return nuovo

    def copia(self, path, dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        up = self.W.get("uploads")
        m = re.search(r"/wp-content/uploads/(.+)$", path)
        if up and m:
            p = os.path.join(up, urllib.parse.unquote(m.group(1)))
            if os.path.isfile(p):
                shutil.copyfile(p, dest)
                return True
        try:
            req = urllib.request.Request(self.base + urllib.parse.quote(urllib.parse.unquote(path)), headers={"User-Agent": "mcdx-import-wp"})
            with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as fo:
                shutil.copyfileobj(r, fo)
            return True
        except Exception:  # noqa: BLE001
            if os.path.isfile(dest) and not os.path.getsize(dest):
                os.unlink(dest)
            return False

    def link(self, href):
        """link interni al vecchio sito: diventano i nuovi indirizzi (i file caricati si scaricano)"""
        if not href or not self.interno(href) or href.startswith("#"):
            return href
        sp = urllib.parse.urlsplit(href)
        if "/wp-content/uploads/" in sp.path:
            return self.scarica(href, sottocartella="file") if not re.search(r"\.(jpe?g|png|gif|webp|svg|avif)$", sp.path, re.I) else self.scarica(href)
        p = sp.path if sp.path.endswith("/") or "." in os.path.basename(sp.path) else sp.path + "/"
        nuovo = self.redirect_link.get(p) or self.redirect_link.get(sp.path)
        if nuovo:
            return nuovo + ("#" + sp.fragment if sp.fragment else "")
        return (sp.path or "/") + ("?" + sp.query if sp.query else "") + ("#" + sp.fragment if sp.fragment else "")


# ----------------------------------------------------------------------------- 5. importazione
def prezzo(v):
    try:
        return ("%.2f" % float(str(v).replace(",", "."))).replace(".", ",")
    except ValueError:
        return ""


def seo_wp(v, nome_sito, *nomi_sito):
    m = v["meta"]
    tit = m.get("_yoast_wpseo_title") or m.get("rank_math_title") or ""
    desc = m.get("_yoast_wpseo_metadesc") or m.get("rank_math_description") or ""
    rep = {"title": v["titolo"], "sitename": nome_sito, "sep": "–", "page": "", "excerpt": "", "currentyear": __import__("datetime").date.today().strftime("%Y")}

    def sub(s):
        s = re.sub(r"%%(\w+)%%", lambda x: rep.get(x.group(1), ""), s)
        s = re.sub(r"%(\w+)%", lambda x: rep.get(x.group(1), ""), s)   # Rank Math
        return re.sub(r"\s{2,}", " ", s).strip(" –|-")
    tit, desc = sub(tit), sub(desc)
    for nome in nomi_sito:   # il nome del sito lo aggiunge già Seo.astro
        if nome and tit.endswith(nome) and tit != nome:
            tit = tit[: -len(nome)].rstrip(" –|-")
    if tit == v["titolo"]:
        tit = ""
    return tit, desc


def estratto(md, n=155):
    par = [b for b in re.split(r"\n\s*\n", md) if b.strip() and not re.match(r"\s*(#|- |\d+\. |!\[|\{%|>|---|```|_|\[https?://)", b)]
    md = "\n\n".join(par) or md
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)|\{%[^%]*%\}|[#>*_`~]|\[([^\]]*)\]\([^)]*\)", r"\1", md)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt if len(txt) <= n else txt[:n - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


PAGINA = """pagina:
  etichetta: Pagine
  campi:
    titolo: testo | obbligatorio
    immagine: immagine
    riassunto: lungo
    testo: ricco
"""


def main(proj, fonte, base=None, solo=None, sostituisci=False, dal_sito=False, prova=False):
    W = da_cartella(fonte) if os.path.isdir(fonte) else leggi_wxr(fonte)
    P = Progetto(proj)
    note = Note()
    img = Immagini(proj, W, base, prova)
    conv = Conversione(W, img, note)
    solo = set(solo or ("articoli", "pagine", "prodotti"))
    pubblicati = [v for v in W["voci"] if v["stato"] == "publish" and v["tipo"] not in SALTA_TIPI]
    altri = Counter(v["tipo"] for v in pubblicati if v["tipo"] not in ("post", "page", "product"))
    protetti = [v for v in pubblicati if v["password"]]
    pubblicati = [v for v in pubblicati if not v["password"]]
    per = {k: [v for v in pubblicati if v["tipo"] == k] for k in ("post", "page", "product")}
    # ruoli delle pagine di WordPress: la home e la pagina del blog non sono pagine interne (il sito ha le sue)
    if "home_id" not in W:   # dall'esportazione non si legge l'impostazione: la pagina «home»
        W["home_id"] = next((v["id"] for v in per["page"] if v["slug"] in ("home", "homepage", "home-page")), None)
    if "blog_id" not in W:
        W["blog_id"] = next((v["id"] for v in per["page"] if v["slug"] in ("blog", "news", "notizie", "articoli") and not v["testo"].strip()), None)
    speciali_wp = {v["id"]: ("home" if v["id"] == W.get("home_id") else "blog") for v in per["page"] if v["id"] in (W.get("home_id"), W.get("blog_id"))}
    per["page"] = [v for v in per["page"] if v["id"] not in speciali_wp]
    W["nome_sito"] = W.get("nome") or ""
    seo_cfg = os.path.join(proj, "src", "content", "impostazioni", "seo.yaml")
    if os.path.isfile(seo_cfg):
        m = re.search(r'^sito:\s*"?(.*?)"?\s*$', open(seo_cfg, encoding="utf-8").read(), re.M)
        if m and m.group(1):
            W["nome_sito"] = m.group(1)
    avvisi = []

    # schema: cosa serve e manca
    if per["page"] and "pagine" in solo and not P.pag:
        P.aggiungi_collezione("pagina", PAGINA)
        P.pag = "pagina"
    if not P.art and per["post"] and "articoli" in solo:
        avvisi.append("%d articoli non importati: il progetto non ha una collezione per gli articoli" % len(per["post"]))
    if not P.prod and per["product"] and "prodotti" in solo:
        avvisi.append("%d prodotti non importati: il progetto non ha una collezione con il prezzo" % len(per["product"]))
    usa_tag = any(x[0] == "post_tag" for v in per["post"] for x in v["termini"])
    if P.art and usa_tag and "articoli" in solo and not trova(P.campi(P.art), ("tag", "tags", "etichette", "parole_chiave")):
        P.aggiungi_campo(P.art, "tag", "elenco")
    variazioni = defaultdict(list)
    for v in W["voci"]:
        if v["tipo"] == "product_variation" and v["stato"] in ("publish", "private"):
            variazioni[v["genitore"]].append(v)
    if P.prod and per["product"] and "prodotti" in solo:
        pm = [v["meta"] for v in per["product"]]
        if any(m.get("_sale_price") and m.get("_regular_price") and m.get("_sale_price") != m.get("_regular_price") for m in pm):
            P.aggiungi_campo(P.prod, "prezzo_pieno", "{ tipo: prezzo, aiuto: \"Prezzo barrato, se c'è lo sconto\" }")
        if any(m.get("_sku") for m in pm) or any(x["meta"].get("_sku") for vs in variazioni.values() for x in vs):
            P.aggiungi_campo(P.prod, "codice", "testo")
        if not trova(P.campi(P.prod), ("disponibile", "disponibilita")):
            P.aggiungi_campo(P.prod, "disponibile", "sino")
        if any(m.get("_manage_stock") == "yes" for m in pm):
            P.aggiungi_campo(P.prod, "quantita", "numero")
        if any(m.get("_product_image_gallery") for m in pm) and not primo_tipo(P.campi(P.prod), "gallery"):
            P.aggiungi_campo(P.prod, "galleria", "galleria")
        if variazioni:
            P.aggiungi_campo(P.prod, "varianti", "{ tipo: elenco, aiuto: \"Una riga per variante: Formato: 1,5 l · 22,00 · codice\" }")
        attr_liberi = False
        for m in pm:
            a = php_unserialize(m.get("_product_attributes", ""))
            for k, x in (a or {}).items():
                if str(x.get("is_variation")) != "1" and ph.slugify(str(x.get("name", k))).replace("-", "_") not in P.campi(P.prod):
                    attr_liberi = True
        if attr_liberi:
            P.aggiungi_campo(P.prod, "caratteristiche", "{ tipo: elenco, aiuto: \"Una riga per caratteristica: Vitigno: Barbera\" }")

    # categorie, autori (collezioni collegate)
    voci = defaultdict(dict)    # collezione → slug → dati (campo → valore), "_testo" per il ricco
    redirect = []
    nuove_rotte = {}

    def rotta(coll, slug):
        r = nuove_rotte.get(coll) or P.rotta(coll)
        return r.replace("{slug}", slug) if r else None

    def termine(coll, tax, slug):
        d = W["termini"].get((tax, slug)) or {}
        campi = P.campi(coll)
        nome_f = tpl.slug_field_of(campi)
        e = voci[coll].setdefault(slug, {nome_f: d.get("nome") or slug})
        df = trova(campi, ("descrizione", "testo", "riassunto"), ("multiline", "text", "rich"))
        if df and d.get("descrizione") and df not in e:
            e[df] = d["descrizione"]
        old = (W.get("link_termini") or {}).get((tax, slug)) or "%s/%s/%s/" % (img.old, {"category": "category", "post_tag": "tag", "product_cat": "product-category",
                                                                                   "product_tag": "product-tag"}.get(tax, tax), slug)
        nuovo = rotta(coll, slug)
        if nuovo:
            redirect.append((old, nuovo))
        return slug

    utenti = W.get("utenti") or {}

    def autore(coll, login):
        nome = W["autori"].get(login, login)
        slug = ph.slugify(nome) or ph.slugify(login)
        campi = P.campi(coll)
        e = voci[coll].setdefault(slug, {tpl.slug_field_of(campi): nome})
        bio = trova(campi, ("bio", "biografia", "descrizione", "presentazione"), ("multiline", "text", "rich"))
        if bio and (utenti.get(login) or {}).get("description"):
            e[bio] = utenti[login]["description"]
        nn = (utenti.get(login) or {}).get("user_nicename") or ph.slugify(login)
        if rotta(coll, slug):
            redirect.append(("%s/author/%s/" % (img.old, nn), rotta(coll, slug)))
        return slug

    def collega(coll, v, campo_nomi, taxs, fn):
        r = P.ref(coll, campo_nomi)
        if not r:
            return None
        f, target, molti = r
        vals = []
        l = lingua_di.get(v["id"], base)
        for tax, slug, _n in v["termini"]:
            if tax in taxs and slug:
                if l != base:   # termine tradotto: si collega al termine della lingua principale, il nome tradotto va nella sua copia
                    d = W["termini"].get((tax, slug)) or {}
                    lg = tr_termini.get(d.get("id"))
                    orig = next((tid for tid, (ll, gg) in tr_termini.items() if lg and gg == lg[1] and ll == base), None)
                    ok = termine_per_id.get(orig)
                    if ok:
                        bs = fn(target, ok[0], ok[1])
                        nf = tpl.slug_field_of(P.campi(target))
                        voci["%s@%s" % (target, l)].setdefault(slug, {nf: d.get("nome") or slug, "traduzione": bs})
                        vals.append(bs)
                        continue
                vals.append(fn(target, tax, slug))
        if len(vals) > 1:
            vals = [x for x in vals if x not in ("uncategorized", "senza-categoria")] or vals
        if not vals:
            return None
        return f, (vals if molti else vals[0])

    # lingue (Polylang dall'esportazione, WPML dal database): lingua e gruppo di traduzione di ogni voce
    import mcdx_lingua, mcdx_lingue
    base = mcdx_lingua.del_progetto(proj)
    norm = lambda x: re.sub(r"[_-].*$", "", str(x or "").lower())[:3]
    lingua_di, gruppo_di = {}, {}
    for v in W["voci"]:
        for tax, sl, _n in v["termini"]:
            if tax == "language":
                lingua_di[v["id"]] = norm(sl)
            elif tax == "post_translations":
                gruppo_di[v["id"]] = sl
    tr_termini = {}   # id del termine → (lingua, gruppo)
    for (tax, sl), d in W["termini"].items():
        mappa = php_unserialize(d.get("descrizione") or "") if tax in ("post_translations", "term_translations") else None
        for l, pid in (mappa or {}).items():
            if tax == "post_translations":
                lingua_di.setdefault(str(pid), norm(l)); gruppo_di[str(pid)] = sl
            else:
                tr_termini[str(pid)] = (norm(l), sl)
    for k, (l, trid) in (W.get("wpml") or {}).items():
        if k[0] == "p":
            lingua_di[k[1:]] = norm(l); gruppo_di[k[1:]] = "wpml-" + trid
        else:
            tr_termini[k[1:]] = (norm(l), "wpml-" + trid)
    lingue_wp = Counter(lingua_di[v["id"]] for v in pubblicati if v["id"] in lingua_di)
    conf_l = mcdx_lingue.leggi_conf(proj)
    lingue_nuove = []
    if lingue_wp:
        if base not in lingue_wp:
            sys.exit("Il WordPress è in %s, il progetto in %s: crea il progetto nella lingua principale del sito "
                     "(mcdx sites template … --lang %s), poi rilancia l'importazione." % (", ".join(lingue_wp), base, lingue_wp.most_common(1)[0][0]))
        for l in lingue_wp:
            if l not in conf_l["lingue"]:
                conf_l["lingue"][l] = "/%s/" % l
                lingue_nuove.append(l)
    chiave = lambda coll, v: coll if lingua_di.get(v["id"], base) == base else "%s@%s" % (coll, lingua_di[v["id"]])
    termine_per_id = {d.get("id"): k for k, d in W["termini"].items() if d.get("id")}

    # le voci (articoli, pagine, prodotti)
    slug_usati = defaultdict(set)
    riservati = set()
    pages_dir = os.path.join(proj, "src", "pages")
    if os.path.isdir(pages_dir):
        riservati = {os.path.splitext(x)[0] for x in os.listdir(pages_dir) if not x.startswith("[")}
    lavori = []
    if P.art and "articoli" in solo:
        lavori += [(P.art, v) for v in per["post"]]
    if P.pag and "pagine" in solo:
        lavori += [(P.pag, v) for v in per["page"]]
    if P.prod and "prodotti" in solo:
        lavori += [(P.prod, v) for v in per["product"]]
    # prima gli indirizzi (servono per riscrivere i link interni nei testi)
    slug_di = {}
    if P.pag and "pagine" in solo and not P.rotta(P.pag):
        nuove_rotte[P.pag] = "/{slug}/"
    for coll, v in lavori:
        s = ph.slugify(v["slug"] or v["titolo"]) or "voce-" + v["id"]
        if coll == P.pag and s in riservati | {"index", "404"}:
            s += "-wp"
        base_s, k = s, 2
        kk = chiave(coll, v)
        while s in slug_usati[kk]:
            s = "%s-%d" % (base_s, k); k += 1
        slug_usati[kk].add(s)
        slug_di[v["id"]] = s
        nuovo = rotta(coll, s)
        if nuovo and kk != coll:   # voce in un'altra lingua: il suo indirizzo (prefisso, dominio, sezione tradotta)
            if not prova:
                mcdx_lingue.scrivi_conf(proj, conf_l)
            nuovo = mcdx_lingue.url_lingua(proj, kk.split("@")[1], nuovo, conf_l)
        if nuovo:
            redirect.append((v["link"], nuovo))
            img.redirect_link[urllib.parse.urlsplit(v["link"]).path] = nuovo
    for coll, v in lavori:
        img.coll = coll
        campi = P.campi(coll)
        nome_f = tpl.slug_field_of(campi)
        e = {nome_f: v["titolo"]}
        s = slug_di[v["id"]]
        m = v["meta"]
        # testo
        if m.get("_elementor_edit_mode") == "builder" and m.get("_elementor_data") and not dal_sito:
            try:
                h = conv.elementor(json.loads(m["_elementor_data"]), (coll, s))
            except ValueError:
                h = conv.dal_sito(v["link"].replace(img.old, img.base), (coll, s)) or v["testo"]
        elif dal_sito and (m.get("_elementor_edit_mode") == "builder" or re.search(r"\[(vc_|et_pb_|fusion_)", v["testo"])) or \
                re.search(r"\[(et_pb_|fusion_|av_|cs_)", v["testo"]) or m.get("_fl_builder_enabled") == "1" or m.get("ct_builder_shortcodes") or \
                m.get("_bricks_page_content_2"):
            h = conv.dal_sito(v["link"].replace(img.old, img.base), (coll, s))
            if h is None:
                h = autop(conv.shortcode(v["testo"], (coll, s)))
        else:
            h = conv.shortcode(v["testo"], (coll, s))
            if "<!-- wp:" not in v["testo"]:
                h = autop(h)
        testo = conv.markdoc(h, (coll, s))
        rich = tpl.rich_field_of(campi)
        if rich:
            e["_testo"] = testo
        if v["commenti"]:
            note.add((coll, s), "%d commenti non importati" % v["commenti"])
        # campi comuni
        f = trova(campi, ("data", "pubblicato", "data_pubblicazione"), ("date",))
        if f and v["data"]:
            e[f] = v["data"]
        thumb = m.get("_thumbnail_id")
        f = trova(campi, ("immagine", "foto", "copertina", "immagine_principale")) or primo_tipo(campi, "image")
        if f and thumb:
            u, _alt = conv.url_allegato(thumb)
            if u:
                e[f] = img.scarica(u, (coll, s))
        breve = trova(campi, ("riassunto", "descrizione_breve", "estratto", "sottotitolo", "sommario"), ("multiline", "text"))
        if breve:
            ex = conv.markdoc(v["estratto"], (coll, s)) if v["estratto"].strip() else ""
            ex = estratto(ex, int(campi[breve].get("max") or 300)) if ex else ""
            if ex or coll != P.pag:
                e[breve] = ex or estratto(testo, int(campi[breve].get("max") or 155))
        tit, desc = seo_wp(v, W["nome"] or W["nome_sito"], W["nome_sito"], W["nome"])
        if tit:
            e["seo_titolo"] = tit
        if desc:
            e["seo_descrizione"] = desc[:160]
        elif coll == P.pag and not e.get(breve or "-"):
            e["seo_descrizione"] = estratto(testo, 155)
        # collegamenti
        if coll == P.prod:
            r = collega(coll, v, ("categoria", "categorie", "category"), ("product_cat",), termine)
        else:
            r = collega(coll, v, ("categoria", "categorie", "category"), ("category",), termine)
        if r:
            e[r[0]] = r[1]
        if coll != P.pag:
            r = P.ref(coll, ("autore", "autori", "author"))
            if r and v["autore"]:
                a = autore(r[1], v["autore"])
                e[r[0]] = [a] if r[2] else a
        tf = trova(campi, ("tag", "tags", "etichette", "parole_chiave"))
        if tf:
            tags = [n for tax, _s, n in v["termini"] if tax in ("post_tag", "product_tag")]
            if tags:
                if campi[tf]["tipo"].startswith("ref:"):
                    tc = campi[tf]["tipo"][4:]
                    vals = [termine(tc, tax, sl) for tax, sl, _n in v["termini"] if tax in ("post_tag", "product_tag")]
                    e[tf] = vals if campi[tf].get("molti") else vals[0]
                else:
                    e[tf] = tags
        if coll == P.prod:
            prodotto(P, conv, img, v, e, variazioni.get(v["id"], []), W, (coll, s))
        # campi personalizzati (ACF e simili) con lo stesso nome di un campo del progetto
        for f2, spec in campi.items():
            if f2 not in e and m.get(f2) and not f2.startswith("_") and spec["tipo"] in ("text", "multiline", "number", "url", "date", "select", "bool"):
                e[f2] = m[f2]
        if chiave(coll, v) != coll:   # traduzione: la voce della lingua principale nello stesso gruppo
            g = gruppo_di.get(v["id"])
            orig = next((pid for pid, gg in gruppo_di.items() if gg == g and lingua_di.get(pid, base) == base and pid in slug_di), None) if g else None
            if orig:
                e["traduzione"] = slug_di[orig]
            else:
                note.add((coll, s), "traduzione senza la voce nella lingua principale: collegala nel pannello (Traduzione di)")
        voci[chiave(coll, v)][s] = e

    for v in [v for v in pubblicati if v["id"] in speciali_wp]:   # home → «/», blog → l'elenco degli articoli
        dove = "/"
        if speciali_wp[v["id"]] == "blog" and P.art and P.rotta(P.art):
            elenco = P.rotta(P.art).split("{slug}")[0]
            if os.path.isfile(os.path.join(proj, "src", "pages", elenco.strip("/") + ".astro")) or os.path.isdir(os.path.join(proj, "src", "pages", elenco.strip("/"))) and \
                    os.path.isfile(os.path.join(proj, "src", "pages", elenco.strip("/"), "index.astro")):
                dove = elenco
            if v["slug"] and os.path.isfile(os.path.join(proj, "src", "pages", v["slug"] + ".astro")):   # stessa pagina nel template
                dove = "/%s/" % v["slug"]
        if v["link"] and urllib.parse.urlsplit(v["link"]).path.rstrip("/") != dove.rstrip("/") and urllib.parse.urlsplit(v["link"]).path not in ("", "/"):
            redirect.append((v["link"], dove))
        note.add(("pagina", v["slug"] or v["id"]), "homepage di WordPress: non è una pagina interna, il sito ha la sua home (i suoi testi si cambiano nel pannello, Testi · index)"
                 if speciali_wp[v["id"]] == "home" else "pagina del blog di WordPress: l'elenco degli articoli del sito prende il suo posto")

    # scrittura
    scritte = Counter()
    if not prova:
        if P.aggiunte:
            open(P.yaml_path, "w", encoding="utf-8").write(P.testo)
        for kk, items in voci.items():
            coll, _sep, lng = kk.partition("@")
            d = os.path.join(proj, "src", "content", *([lng, coll] if lng else [coll]))
            if sostituisci and os.path.isdir(d):
                for x in os.listdir(d):
                    if x.endswith((".mdoc", ".yaml", ".md", ".json")):
                        os.unlink(os.path.join(d, x))
            os.makedirs(d, exist_ok=True)
            for slug, e in items.items():
                scrivi(P, coll, slug, e, d)
                scritte[kk.replace("@", " ")] += 1
        lib = os.path.join(proj, "src", "lib", "contenuti.js")   # progetti fatti prima: immagini del testo nella colonna
        if os.path.isfile(lib):
            js = open(lib, encoding="utf-8").read()
            r = "Markdoc.renderers.html(Markdoc.transform(node));"
            if r in js:
                open(lib, "w", encoding="utf-8").write(js.replace(r, r[:-1] + "\n          .replace(/<img /g, '<img loading=\"lazy\" style=\"max-width:100%;height:auto\" ');"))
        if P.pag and P.pag in nuove_rotte:
            pagina_rotta(P, riservati, avvisi)
        if P.aggiunte:
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                mcdx_schema.main(proj)
        scrivi_redirect(proj, redirect, img)
        if lingue_wp and len(lingue_wp) > 1:   # sito in più lingue: pagine per lingua e pannello
            mcdx_lingue.scrivi_conf(proj, conf_l)
            mcdx_lingue.sync(proj, quiet=True)
    else:
        for coll, items in voci.items():
            scritte[coll] = len(items)

    # resoconto
    print("Da %s (%s)%s" % (W["sito"], fonte, " — prova, nulla di scritto" if prova else ""))
    if lingue_wp and len(lingue_wp) > 1:
        print("  lingue       %s%s" % (", ".join("%s (%d)" % kv for kv in lingue_wp.most_common()),
              ("; aggiunte al sito con prefisso: %s (cambiale con mcdx sites languages)" % ", ".join("/%s/" % x for x in lingue_nuove)) if lingue_nuove else ""))
    for coll, n in scritte.items():
        print("  %-12s %d voci" % (coll, n))
    print("  immagini     %d%s" % (img.contate, (" (%d non scaricate)" % len(img.errori)) if img.errori else ""))
    print("  redirect     %d → mcdx-redirect.csv" % len({a for a, b in redirect if pth(a, img) != b}))
    for a in P.aggiunte:
        print("  schema: + " + a)
    for a in avvisi:
        print("  ! " + a)
    if altri:
        print("  non importati: " + ", ".join("%s (%d)" % kv for kv in altri.most_common()))
    if protetti:
        print("  non importati: %d contenuti protetti da password" % len(protetti))
    n_note = sum(len(x) for x in note.per_voce.values())
    if not prova:
        scrivi_note(proj, W, note, img, altri, protetti, avvisi)
    if n_note:
        print("  %d cose da rivedere in %d voci → importazione-wp.md" % (n_note, len(note.per_voce)))


def pth(u, img):
    return urllib.parse.urlsplit(u).path or "/"


def prodotto(P, conv, img, v, e, variazioni, W, voce):
    campi, m = P.campi(P.prod), v["meta"]
    f = primo_tipo(campi, "price", ("prezzo_pieno",))
    reg, sale = m.get("_regular_price", ""), m.get("_sale_price", "")
    attivo = m.get("_price") or sale or reg
    if not attivo and variazioni:
        attivo = min((x["meta"].get("_price") or x["meta"].get("_regular_price") or "0" for x in variazioni), key=lambda p: float(p or 0))
    if f and attivo:
        e[f] = prezzo(attivo)
    if "prezzo_pieno" in campi and sale and reg and sale != reg:
        e["prezzo_pieno"] = prezzo(reg)
    if "codice" in campi and m.get("_sku"):
        e["codice"] = m["_sku"]
    df = trova(campi, ("disponibile", "disponibilita"), ("bool",))
    if df:
        stati = [m.get("_stock_status", "instock")] + [x["meta"].get("_stock_status", "instock") for x in variazioni]
        e[df] = any(s in ("instock", "onbackorder") for s in stati)
    if "quantita" in campi and m.get("_manage_stock") == "yes" and m.get("_stock", "") != "":
        e["quantita"] = int(float(m["_stock"]))
    g = primo_tipo(campi, "gallery")
    if g and m.get("_product_image_gallery"):
        e[g] = [img.scarica(conv.url_allegato(i)[0], voce) for i in m["_product_image_gallery"].split(",") if conv.url_allegato(i)[0]]
    attrs = php_unserialize(m.get("_product_attributes", "")) or {}
    car = []
    for k, a in attrs.items():
        nome = a.get("name", k)
        if str(a.get("is_taxonomy")) == "1":
            label = W["termini"].get(("pa_" + nome[3:] if nome.startswith("pa_") else nome, ""), {}).get("nome") or ph.label(nome[3:] if nome.startswith("pa_") else nome)
            vals = [n for tax, _s, n in v["termini"] if tax == nome]
        else:
            label = nome
            vals = [x.strip() for x in str(a.get("value", "")).split("|") if x.strip()]
        if str(a.get("is_variation")) == "1":
            continue
        f2 = ph.slugify(label).replace("-", "_")
        if f2 in campi and f2 not in e:
            e[f2] = vals if campi[f2]["tipo"] == "list" else ", ".join(vals)
        elif vals:
            car.append("%s: %s" % (label, ", ".join(vals)))
    if car and "caratteristiche" in campi:
        e["caratteristiche"] = car
    if variazioni and "varianti" in campi:
        righe = []
        for x in sorted(variazioni, key=lambda y: int(y["meta"].get("_menu_order", 0) or 0)):
            xm = x["meta"]
            parti = []
            for k2, val in sorted(xm.items()):
                if k2.startswith("attribute_"):
                    tax = k2[len("attribute_"):]
                    nome = (W["termini"].get((tax, val)) or {}).get("nome") or next((n for t2, s2, n in v["termini"] if t2 == tax and ph.slugify(n) == ph.slugify(val.replace("-", " "))), None) \
                        or next((n for t2, s2, n in v["termini"] if t2 == tax and s2.replace("-", "") == val.replace("-", "")), None) or val
                    parti.append("%s: %s" % (ph.label(tax[3:] if tax.startswith("pa_") else tax), nome or "tutti"))
            r = " / ".join(parti) or x["titolo"]
            r += " · " + prezzo(xm.get("_price") or xm.get("_regular_price") or "0")
            if xm.get("_sku"):
                r += " · " + xm["_sku"]
            if xm.get("_stock_status") == "outofstock":
                r += " · esaurito"
            righe.append(r)
        e["varianti"] = righe


def scrivi(P, coll, slug, e, d):
    campi = P.campi(coll)
    nome_f = tpl.slug_field_of(campi)
    rich = tpl.rich_field_of(campi)
    righe = ["%s: %s" % (nome_f, tpl.yaml_val(e.get(nome_f, slug)))]
    for f, v in list(campi.items()) + [("seo_titolo", {"tipo": "text"}), ("seo_descrizione", {"tipo": "multiline"})]:
        if f in (nome_f, rich) or f not in e or e[f] in ("", None, []):
            continue
        val = e[f]
        if v["tipo"] == "number" and not isinstance(val, int):
            val = tpl.to_number(val)
            if val is None:
                continue
        if v["tipo"] == "bool":
            val = bool(val) if isinstance(val, bool) else str(val).lower() in ("1", "true", "yes", "sì", "si", "on")
        if v["tipo"] == "list" and not isinstance(val, list):
            val = [val]
        if v["tipo"] == "select":
            val = ph.slugify(str(val))
        if v.get("max") and isinstance(val, str) and len(val) > int(v["max"]):
            val = val[: int(v["max"]) - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
        righe.append("%s: %s" % (f, tpl.yaml_val(val)))
    for f in ("traduzione", "revisione"):   # voci di un'altra lingua (mcdx sites languages)
        if e.get(f):
            righe.append("%s: %s" % (f, tpl.yaml_val(e[f])))
    head = "\n".join(righe) + "\n"
    for x in (".mdoc", ".yaml"):
        p = os.path.join(d, slug + x)
        if os.path.exists(p):
            os.unlink(p)
    if rich:
        open(os.path.join(d, slug + ".mdoc"), "w", encoding="utf-8").write("---\n" + head + "---\n" + e.get("_testo", "") + ("" if e.get("_testo", "").endswith("\n") else "\n"))
    else:
        open(os.path.join(d, slug + ".yaml"), "w", encoding="utf-8").write(head)


def scrivi_redirect(proj, redirect, img):
    path = os.path.join(proj, "mcdx-redirect.csv")
    righe, visti = [], set()
    if os.path.isfile(path):
        for l in open(path, encoding="utf-8"):
            if l.strip() and not l.startswith("#"):
                visti.add(re.split(r"[,;\t]", l, maxsplit=1)[0].strip().strip('"'))
                righe.append(l.rstrip("\n"))
    for old, new in redirect + [(img.old + a, b) for a, b in img.mappa.items()]:
        p = urllib.parse.unquote(urllib.parse.urlsplit(old).path) or "/"
        if p == new or p in visti or p == "/":
            continue
        visti.add(p)
        righe.append("%s,%s,301" % (p, new))
    head = "# Indirizzi del vecchio sito WordPress → nuovi (mcdx sites import-wp). Si caricano con mcdx sites promote o mcdx redirect <dominio> import\n"
    open(path, "w", encoding="utf-8").write(head + "\n".join(x for x in righe) + "\n")


def scrivi_note(proj, W, note, img, altri, protetti, avvisi):
    out = ["# Importazione da WordPress", "", "Da %s. Cose da rivedere a mano:" % W["sito"], ""]
    for a in avvisi:
        out.append("- %s" % a)
    for (coll, slug), msgs in sorted(note.per_voce.items()):
        out.append("## %s/%s" % (coll, slug))
        out += ["- " + m for m in msgs]
        out.append("")
    if img.errori:
        out.append("## Immagini non scaricate")
        out += ["- " + u for u in img.errori] + [""]
    if altri:
        out.append("## Tipi di contenuto non importati")
        out += ["- %s: %d" % kv for kv in altri.most_common()] + [""]
    if protetti:
        out.append("## Protetti da password (non importati)")
        out += ["- %s" % v["link"] for v in protetti] + [""]
    menu = sum(1 for v in W["voci"] if v["tipo"] == "nav_menu_item")
    if menu:
        out += ["## Menu", "- %d voci di menu in WordPress: da riportare nel menu del sito" % menu, ""]
    open(os.path.join(proj, "importazione-wp.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")


# --- la pagina del sito per le pagine importate: dal dettaglio dell'articolo, senza i campi che le pagine non hanno
def pagina_rotta(P, riservati, avvisi):
    dest = os.path.join(P.proj, "src", "pages", "[pagina].astro")
    if os.path.exists(dest):
        return
    modello = None
    for coll in (P.art, P.prod):
        r = P.rotta(coll) if coll else None
        if r:
            modello = (coll, os.path.join(P.proj, "src", "pages", *r.strip("/").split("/")[:-1], "[slug].astro"))
            break
    if not modello or not os.path.isfile(modello[1]):
        avvisi.append("pagine importate senza pagina del sito: crea src/pages/[pagina].astro (nessun dettaglio da copiare)")
        return
    coll, path = modello
    tpl.rotta_pagine(P.proj, path, P.campi(coll), P.campi(P.pag), P.pag, riservati, "Pagine importate da WordPress (mcdx sites import-wp)")


# --- valori PHP serializzati (attributi dei prodotti WooCommerce)
def php_unserialize(s):
    if not s or not isinstance(s, str) or not re.match(r"^[aOsibdN]:", s):
        return None
    b = s.encode("utf-8")
    i = 0

    def val():
        nonlocal i
        t0 = chr(b[i])
        if t0 == "N":
            i += 2
            return None
        if t0 in "ibd":
            j = b.index(b";", i)
            raw = b[i + 2:j].decode()
            i = j + 1
            return int(raw) if t0 == "i" else (raw == "1" if t0 == "b" else float(raw))
        if t0 == "s":
            j = b.index(b":", i + 2)
            n = int(b[i + 2:j])
            out = b[j + 2:j + 2 + n].decode("utf-8", "replace")
            i = j + 2 + n + 2
            return out
        if t0 == "a":
            j = b.index(b":", i + 2)
            n = int(b[i + 2:j])
            i = j + 2
            d = {}
            for _ in range(n):
                k = val()
                d[k] = val()
            i += 1
            return d
        raise ValueError("tipo PHP non gestito: " + t0)
    try:
        return val()
    except (ValueError, IndexError):
        return None


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = sys.argv[1:]
    opt = {"base": None, "solo": None}
    for k, n in (("--sito", "base"), ("--solo", "solo")):
        if k in a:
            i = a.index(k); opt[n] = a[i + 1]; del a[i:i + 2]
    flags = {x for x in a if x.startswith("--")}
    a = [x for x in a if not x.startswith("--")]
    if len(a) != 2 or flags - {"--sostituisci", "--dal-sito", "--prova"}:
        sys.exit(__doc__)
    main(a[0], a[1], opt["base"], opt["solo"].split(",") if opt["solo"] else None,
         "--sostituisci" in flags, "--dal-sito" in flags, "--prova" in flags)
