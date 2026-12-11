#!/usr/bin/env python3
# Parte di MCDX Sites – https://mcdx.dev · Licenza MIT
"""mcdx sites assets — porta nel sito le risorse esterne del template: Google Fonts, Font Awesome, Bootstrap, jQuery,
librerie da jsDelivr, unpkg, cdnjs… Nessuna richiesta a server di altri a ogni visita: privacy dei visitatori, velocità, nessuna dipendenza dai CDN.

Uso:  mcdx_risorse.py <cartella-progetto> [--dry-run]

Ogni file va in public/vendor/ (i font in public/vendor/fonts/) e i link delle pagine (.astro, .html) e dei CSS
vengono riscritti. Si scarica dall'indirizzo originale; se non risponde, dallo stesso pacchetto sul registro npm
(Google Fonts → Fontsource, Font Awesome → @fortawesome/fontawesome-free, jsDelivr e unpkg → il pacchetto npm).
Si tengono solo i caratteri latini (latin, latin-ext). Resta esterno solo ciò che non si può copiare (kit di Font
Awesome, Typekit, mappe, video): è nel resoconto.
"""
import hashlib, io, json, os, re, sys, tarfile, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
REGISTRY = os.environ.get("MCDX_NPM_REGISTRY", "https://registry.npmjs.org").rstrip("/")
SUBSET = ("latin", "latin-ext")
NON_COPIABILI = ("kit.fontawesome.com", "use.typekit.net", "p.typekit.net", "maps.googleapis.com", "www.google.com",
                 "www.youtube.com", "player.vimeo.com", "www.googletagmanager.com", "www.google-analytics.com",
                 "connect.facebook.net", "platform.twitter.com", "challenges.cloudflare.com", "js.stripe.com",
                 "www.paypal.com", "cdn.tailwindcss.com")
RX_LINK = re.compile(r'''(\s(?:href|src)=)(["'])(https?:)?(//[^"'\s]+)\2''', re.I)
RX_URL = re.compile(r'''url\(\s*(["']?)([^)"']+)\1\s*\)''', re.I)
RX_IMPORT = re.compile(r'''@import\s+(["'])([^"']+)\1''', re.I)


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


class Npm:
    """file di un pacchetto npm (tarball scaricato una volta)"""
    def __init__(self):
        self.tar = {}

    def versione(self, pkg, ver):
        if ver and re.match(r"^\d+\.\d+\.\d+", ver):
            return ver
        meta = json.loads(get("%s/%s" % (REGISTRY, pkg.replace("/", "%2F"))))
        tags = meta.get("dist-tags", {})
        if not ver or ver == "latest":
            return tags.get("latest")
        cand = sorted((v for v in meta.get("versions", {}) if v == ver or v.startswith(ver + ".")),
                      key=lambda v: [int(x) if x.isdigit() else 0 for x in re.split(r"[.-]", v)])
        return cand[-1] if cand else tags.get("latest")

    def file(self, pkg, ver, path):
        ver = self.versione(pkg, ver)
        k = (pkg, ver)
        if k not in self.tar:
            name = pkg.split("/")[-1]
            raw = get("%s/%s/-/%s-%s.tgz" % (REGISTRY, pkg, name, ver), 120)
            t = tarfile.open(fileobj=io.BytesIO(raw))
            self.tar[k] = {m.name.split("/", 1)[1]: t.extractfile(m).read() for m in t.getmembers() if m.isfile() and "/" in m.name}
        files = self.tar[k]
        path = path.lstrip("/")
        if path in files:
            return files[path], ver
        if not path:   # jsdelivr/unpkg senza percorso: il file principale del pacchetto
            pj = json.loads(files.get("package.json", b"{}"))
            main = (pj.get("jsdelivr") or pj.get("unpkg") or pj.get("browser") if isinstance(pj.get("browser"), str) else None) or pj.get("main") or "index.js"
            main = main.lstrip("./")
            return files.get(main) or files.get(main + ".js"), ver
        return None, ver


def npm_di(u):
    """indirizzo di un CDN → (pacchetto, versione, percorso) sul registro npm, se si sa"""
    p = urllib.parse.urlsplit(u)
    h, path = p.netloc.lower(), urllib.parse.unquote(p.path)
    m = None
    if h == "cdn.jsdelivr.net":
        m = re.match(r"^/npm/((?:@[^/]+/)?[^@/]+)(?:@([^/]+))?(/.*)?$", path)
    elif h in ("unpkg.com", "www.unpkg.com"):
        m = re.match(r"^/((?:@[^/]+/)?[^@/]+)(?:@([^/]+))?(/.*)?$", path)
    if m:
        return m.group(1), m.group(2), (m.group(3) or "").lstrip("/")
    m = re.match(r"^/releases/v([\d.]+)/(css|js|webfonts|svgs|sprites)/(.+)$", path) if h == "use.fontawesome.com" else None
    if m:
        return "@fortawesome/fontawesome-free", m.group(1), "%s/%s" % (m.group(2), m.group(3))
    m = re.match(r"^/ajax/libs/font-awesome/([\d.]+)/(css|js|webfonts)/(.+)$", path) if h == "cdnjs.cloudflare.com" else None
    if m:
        return "@fortawesome/fontawesome-free", m.group(1), "%s/%s" % (m.group(2), m.group(3))
    m = re.match(r"^/jquery-([\d.]+)((?:\.slim)?(?:\.min)?)\.js$", path) if h == "code.jquery.com" else None
    if m:
        return "jquery", m.group(1), "dist/jquery%s.js" % m.group(2)
    m = re.match(r"^/(bootstrap|twitter-bootstrap)/([\d.]+)/(css|js)/(.+)$", path) if h in ("stackpath.bootstrapcdn.com", "maxcdn.bootstrapcdn.com", "cdnjs.cloudflare.com") else None
    if m:
        return "bootstrap", m.group(2), "dist/%s/%s" % (m.group(3), m.group(4))
    m = re.match(r"^/ajax/libs/([^/]+)/([\d.]+[^/]*)/(.+)$", path) if h == "cdnjs.cloudflare.com" else None
    if m:   # cdnjs: spesso stesso nome su npm; il percorso si cerca anche sotto dist/
        return m.group(1), m.group(2), m.group(3)
    return None


class Risorse:
    def __init__(self, proj, prova=False):
        self.proj, self.prova = proj, prova
        self.pub = os.path.join(proj, "public")
        self.npm = Npm()
        self.fatti = {}          # indirizzo esterno → percorso nel sito
        self.esterni = set()     # rimasti esterni
        self.errori = {}
        self.fonti = []          # (indirizzo, "originale" | "npm …")

    def salva(self, rel, data):
        if self.prova:
            return
        dest = os.path.join(self.pub, rel.lstrip("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, "wb").write(data)

    def locale_di(self, u):
        p = urllib.parse.urlsplit(u)
        path = urllib.parse.unquote(p.path).lstrip("/") or "index"
        if p.query and not os.path.splitext(path)[1]:
            path += "-" + hashlib.sha1(p.query.encode()).hexdigest()[:8]
        return "/vendor/%s/%s" % (p.netloc.lower().removeprefix("www."), path)

    def scarica(self, u):
        """contenuto di un file esterno: dall'originale, se no dal registro npm"""
        try:
            data = get(u)
            self.fonti.append((u, "originale"))
            return data
        except Exception as e:  # noqa: BLE001
            err = e
        n = npm_di(u)
        if n:
            pkg, ver, path = n
            for pkg_, path_ in ((pkg, path), (pkg, "dist/" + path)):
                try:
                    data, v = self.npm.file(pkg_, ver, path_)
                except Exception as e:  # noqa: BLE001
                    data, err = None, e
                if data is not None:
                    self.fonti.append((u, "npm %s@%s" % (pkg_, v)))
                    return data
        raise RuntimeError(str(err))

    # --- Google Fonts
    def google(self, u):
        """CSS di Google Fonts → @font-face locali (solo latin e latin-ext)"""
        loc = "/vendor/fonts/" + ph_slug(",".join(f for f, _ in famiglie(u))) + ".css"
        if loc in self.fatti.values():
            return loc
        css = None
        try:
            css = get(u.replace("http://", "https://")).decode("utf-8")
            if "@font-face" not in css:
                css = None
        except Exception:  # noqa: BLE001
            pass
        out = []
        if css:   # dall'originale: blocchi con /* latin */ e /* latin-ext */, file da fonts.gstatic.com
            self.fonti.append((u, "originale"))
            for sub, blocco in re.findall(r"/\*\s*([\w-]+)\s*\*/\s*(@font-face\s*\{[^}]*\})", css) or [("latin", b) for b in re.findall(r"@font-face\s*\{[^}]*\}", css)]:
                if sub not in SUBSET:
                    continue
                def fonte(m):
                    f = m.group(2)
                    nome = os.path.basename(urllib.parse.urlsplit(f).path)
                    self.salva("/vendor/fonts/files/" + nome, get(f))
                    return "url(/vendor/fonts/files/%s)" % nome
                out.append(RX_URL.sub(fonte, blocco))
        else:     # da Fontsource sul registro npm
            for fam, pesi in famiglie(u):
                pkg = "@fontsource/" + ph_slug(fam)
                try:
                    ver = self.npm.versione(pkg, None)
                except Exception:  # noqa: BLE001
                    self.errori[u] = "%s: carattere non trovato su Fontsource" % fam
                    continue
                presi = []
                for w, it in pesi:
                    for sub in SUBSET:
                        nome = "%s-%s%s.css" % (sub, w, "-italic" if it else "")
                        data, _v = self.npm.file(pkg, ver, nome)
                        if data is None:
                            continue
                        blocco = data.decode("utf-8")
                        for f in re.findall(r"url\(\./files/([^)]+)\)", blocco):
                            fd, _v = self.npm.file(pkg, ver, "files/" + f)
                            if fd is not None:
                                self.salva("/vendor/fonts/files/" + f, fd)
                        out.append(blocco.replace("url(./files/", "url(/vendor/fonts/files/"))
                        presi.append("%s%s" % (w, "i" if it else ""))
                self.fonti.append((u, "npm %s@%s (%s)" % (pkg, ver, " ".join(dict.fromkeys(presi)))))
        if not out:
            self.errori.setdefault(u, "nessun carattere scaricato")
            return None
        self.salva(loc, ("/* Google Fonts in locale (mcdx sites assets) – da %s */\n" % u + "\n".join(out)).encode())
        return loc

    # --- file qualunque (CSS con i suoi url() relativi, JS, immagini)
    def file(self, u):
        if u in self.fatti:
            return self.fatti[u]
        host = urllib.parse.urlsplit(u).netloc.lower()
        if host in ("fonts.googleapis.com",):
            loc = self.google(u)
        elif host in NON_COPIABILI or host.endswith(".typekit.net"):
            self.esterni.add(u)
            return None
        else:
            try:
                data = self.scarica(u)
            except Exception as e:  # noqa: BLE001
                self.errori[u] = str(e)[:120]
                return None
            loc = self.locale_di(u)
            if not os.path.splitext(loc)[1]:   # unpkg.com/pacchetto@2: estensione dal contenuto (tipo del file per il server)
                testa = data[:3000].lstrip()
                loc += ".css" if re.match(rb"(/\*[\s\S]*?\*/\s*)?(@charset|@import|@font-face|:root|[.#\w-]+\s*\{)", testa) else ".js"
            if loc.endswith(".css") or (not os.path.splitext(loc)[1] and b"{" in data[:2000] and b"function" not in data[:2000]):
                data = self.css(data.decode("utf-8", "replace"), u, loc).encode()
            self.salva(loc, data)
        if loc:
            self.fatti[u] = loc
        return loc

    def css(self, testo, base, loc, solo_assoluti=False):
        """url() e @import di un CSS esterno: anche i file a cui rimanda diventano locali"""
        def u_(m):
            q, ref = m.group(1), m.group(2).strip()
            if ref.startswith(("data:", "#")) or not ref or (solo_assoluti and not re.match(r"^(https?:)?//", ref)):
                return m.group(0)
            full = urllib.parse.urljoin(base, ref)
            if not full.startswith(("http://", "https://")):
                return m.group(0)
            pulito = full.split("#")[0]
            nuovo = self.file(pulito.split("?")[0] if "fonts.googleapis" not in pulito else pulito)
            if not nuovo:
                return m.group(0)
            frag = "#" + full.split("#", 1)[1] if "#" in full else ""
            return "url(%s%s%s%s)" % (q, nuovo, frag, q)
        testo = RX_IMPORT.sub(lambda m: "@import url(%s)" % m.group(2), testo)
        return RX_URL.sub(u_, testo)


def ph_slug(s):
    s = s.lower()
    for a, b in (("àáâä", "a"), ("èéêë", "e"), ("ìíîï", "i"), ("òóôö", "o"), ("ùúûü", "u")):
        s = re.sub("[%s]" % a, b, s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def famiglie(u):
    """famiglie e pesi da un indirizzo di Google Fonts (css e css2)"""
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
    out = []
    for fam in q.get("family", []):
        for parte in fam.split("|"):
            if ":" in parte:
                nome, spec = parte.split(":", 1)
            else:
                nome, spec = parte, ""
            nome = nome.replace("+", " ").strip()
            pesi = []
            if spec.startswith(("wght@", "ital,wght@", "ital@")):     # css2
                assi, valori = spec.split("@", 1)
                assi = assi.split(",")
                for v in valori.split(";"):
                    vals = dict(zip(assi, v.split(",")))
                    w = vals.get("wght", "400")
                    if ".." in w:   # intervallo variabile: i pesi comuni dentro l'intervallo
                        a, b = map(int, w.split(".."))
                        ws = [x for x in (300, 400, 500, 600, 700) if a <= x <= b] or [a]
                    else:
                        ws = [int(float(w))]
                    for x in ws:
                        pesi.append((x, vals.get("ital", "0") == "1"))
            elif spec:   # css: 400,700,400italic,700i
                for v in spec.split(","):
                    m = re.match(r"(\d+)?\s*(i|italic)?$", v.strip())
                    if m:
                        pesi.append((int(m.group(1) or 400), bool(m.group(2))))
            out.append((nome, list(dict.fromkeys(pesi or [(400, False)]))))
    return out


def file_progetto(proj):
    for d, dirs, files in os.walk(proj):
        dirs[:] = [x for x in dirs if x not in ("node_modules", "dist", ".astro", ".git", "vendor")]
        for f in files:
            if f.endswith((".astro", ".html", ".css", ".mdoc", ".md")):
                yield os.path.join(d, f)


def main(proj, prova=False):
    R = Risorse(proj, prova)
    cambiati = 0
    for path in sorted(file_progetto(proj)):
        t = open(path, encoding="utf-8", errors="replace").read()
        nuovo = t
        if path.endswith(".css"):
            nuovo = R.css(t, "https://esempio.invalid/", path, True)   # CSS del template: solo gli url() verso altri siti
        else:
            def link(m):
                u = "https:" + m.group(4) if not m.group(3) else m.group(3) + m.group(4)
                ext = os.path.splitext(urllib.parse.urlsplit(u).path)[1].lower()
                host = urllib.parse.urlsplit(u).netloc.lower()
                tag = t[t.rfind("<", 0, m.start()):m.start()]
                if not (re.match(r"<(link|script)\b", tag, re.I) or host == "fonts.googleapis.com"):
                    return m.group(0)   # link di navigazione, immagini nei contenuti: restano
                if re.match(r"<link\b", tag, re.I) and re.search(r"rel=[\"']?(preconnect|dns-prefetch)", tag + t[m.end():m.end() + 80]):
                    return m.group(0)
                loc = R.file(u)
                return m.group(1) + m.group(2) + loc + m.group(2) if loc else m.group(0)
            nuovo = RX_LINK.sub(link, t)
            # integrity e crossorigin non servono per i file del sito; preconnect ai CDN tolti
            nuovo = re.sub(r'''(<(?:link|script)\b[^>]*?(?:href|src)=["']/vendor/[^>]*?)\s+integrity=(["'])[^"']*\2''', r"\1", nuovo)
            nuovo = re.sub(r'''(<(?:link|script)\b[^>]*?(?:href|src)=["']/vendor/[^>]*?)\s+crossorigin(?:=(["'])[^"']*\2)?''', r"\1", nuovo)
            nuovo = re.sub(r'''(<(?:link|script)\b[^>]*?)\s+integrity=(["'])[^"']*\2([^>]*?(?:href|src)=["']/vendor/)''', r"\1\3", nuovo)
            nuovo = re.sub(r'''(<(?:link|script)\b[^>]*?)\s+crossorigin(?:=(["'])[^"']*\2)?([^>]*?(?:href|src)=["']/vendor/)''', r"\1\3", nuovo)
            if R.fatti:
                nuovo = re.sub(r'''[ \t]*<link\b[^>]*rel=["']?(?:preconnect|dns-prefetch)["']?[^>]*href=["']https?://(?:fonts\.(?:googleapis|gstatic)\.com|cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|use\.fontawesome\.com|code\.jquery\.com)[^>]*>\n?''', "", nuovo)
                nuovo = re.sub(r'''[ \t]*<link\b[^>]*href=["']https?://(?:fonts\.(?:googleapis|gstatic)\.com|cdn\.jsdelivr\.net)["'][^>]*rel=["']?(?:preconnect|dns-prefetch)["']?[^>]*>\n?''', "", nuovo)
        if nuovo != t:
            cambiati += 1
            if not prova:
                open(path, "w", encoding="utf-8").write(nuovo)
    print("Risorse esterne%s:" % (" — prova, nulla di scritto" if prova else ""))
    for u, loc in R.fatti.items():
        fonte = next((f for x, f in R.fonti if x == u), "")
        print("  %s\n    → %s%s" % (u, loc, ("   (" + fonte + ")") if fonte and fonte != "originale" else ""))
    for u in sorted(R.esterni):
        print("  ! resta esterno: %s" % u)
    for u, e in R.errori.items():
        print("  ! non scaricato: %s (%s)" % (u, e))
    if not R.fatti and not R.esterni and not R.errori:
        print("  nessuna: il sito usa già solo file propri.")
    else:
        print("%d file del progetto aggiornati, %d risorse in public/vendor/" % (cambiati, len(R.fatti)))
    return R


if __name__ == "__main__":
    from mcdx_inglese import opzioni
    opzioni()   # opzioni in inglese (quelle italiane restano valide)
    a = [x for x in sys.argv[1:] if x != "--prova"]
    if len(a) != 1 or not os.path.isdir(a[0]):
        sys.exit(__doc__)
    main(a[0], "--prova" in sys.argv)
