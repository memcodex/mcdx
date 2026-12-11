"""MCDX Sites – immagine d'anteprima del tema (screenshot.png, 1200×900: Aspetto → Temi).

In ordine:
  1. screenshot.png / .jpg / .webp già nella cartella del template: si usa quella
  2. la home del template fotografata con un browser del computer in modalità senza finestra
     (Edge o Chrome su Windows, Chrome/Chromium su Mac e Linux; MCDX_BROWSER per indicarne uno)
  3. se non c'è un browser: uno schema della pagina disegnato con i colori del template (PNG senza librerie)
"""
import glob
import os
import shutil
import struct
import subprocess
import tempfile
import zlib

L, A = 1200, 900


def browser():
    if os.environ.get("MCDX_BROWSER") and os.path.isfile(os.environ["MCDX_BROWSER"]):
        return os.environ["MCDX_BROWSER"]
    pf = [os.environ.get(k, "") for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
    cand = [os.path.join(b, s) for b in pf if b for s in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")]
    cand += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        w = shutil.which(n)
        if w:
            cand.append(w)
    cand += sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))) + sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))
    return next((c for c in cand if os.path.isfile(c)), None)


def fotografa(index_html, dest):
    """la home del template in un PNG 1200×900 con un browser senza finestra; False se non si può"""
    b = browser()
    if not b:
        return False
    url = "file:///" + os.path.abspath(index_html).replace(os.sep, "/").lstrip("/")
    with tempfile.TemporaryDirectory() as prof:
        out = os.path.join(prof, "foto.png")
        cmd = [b, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + prof, "--window-size=%d,%d" % (L, A), "--virtual-time-budget=4000",
               "--screenshot=" + out, url]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return False
        if os.path.isfile(out) and os.path.getsize(out) > 2000:
            shutil.copyfile(out, dest)
            return True
    return False


def _rgb(h, riserva=(20, 20, 20)):
    h = (h or "").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return riserva


def schema(dest, colori):
    """schema della pagina (testata, apertura, tre schede, piede) nei colori del template"""
    def c(*nomi, riserva="#141414"):
        for n in nomi:
            for k, v in colori.items():
                if n in k:
                    return _rgb(v)
        return _rgb(riserva)
    sfondo = (246, 246, 244)
    testo = c("testo", riserva="#141414")
    prim = c("colore-primario", "primario", riserva="#141414")
    sup = c("superficie", "colore-2", riserva="#ececea")
    tenue = tuple(int(a * .45 + b * .55) for a, b in zip(testo, sfondo))
    img = bytearray(bytes(sfondo) * (L * A))

    def r(x, y, w, h, col):
        for yy in range(max(0, y), min(A, y + h)):
            i = (yy * L + max(0, x)) * 3
            img[i:i + 3 * (min(L, x + w) - max(0, x))] = bytes(col) * (min(L, x + w) - max(0, x))

    r(0, 0, L, 72, (255, 255, 255)); r(0, 72, L, 1, (220, 220, 216))
    r(90, 28, 150, 16, testo)
    for i in range(4):
        r(760 + i * 95, 30, 70, 10, tenue)
    r(90, 150, 440, 34, testo); r(90, 196, 380, 34, testo); r(90, 250, 400, 12, tenue); r(90, 272, 340, 12, tenue)
    r(90, 312, 150, 44, prim); r(254, 312, 130, 44, testo); r(256, 314, 126, 40, sfondo)
    r(620, 130, 490, 270, sup); r(800, 190, 130, 130, prim)
    r(0, 460, L, 320, sup)
    for i in range(3):
        x = 90 + i * 345
        r(x, 510, 325, 220, (255, 255, 255)); r(x + 22, 534, 34, 34, testo); r(x + 22, 590, 200, 16, testo)
        r(x + 22, 620, 260, 10, tenue); r(x + 22, 640, 220, 10, tenue)
    r(0, 800, L, 100, testo); r(90, 842, 260, 12, tuple(int(a * .4 + 255 * .6) for a in testo))
    raw = b"".join(b"\x00" + bytes(img[y * L * 3:(y + 1) * L * 3]) for y in range(A))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", L, A, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    open(dest, "wb").write(png)


def crea(src, tema_dir, colori=None):
    """screenshot del tema; ritorna come è stata fatta"""
    for est in ("png", "jpg", "jpeg", "webp"):
        f = os.path.join(src, "screenshot." + est)
        if os.path.isfile(f):
            shutil.copyfile(f, os.path.join(tema_dir, "screenshot." + est))
            return "dal template"
    dest = os.path.join(tema_dir, "screenshot.png")
    idx = os.path.join(src, "index.html")
    if os.path.isfile(idx) and fotografa(idx, dest):
        return "foto della home"
    schema(dest, colori or {})
    return "schema con i colori del template (per la foto vera: Edge/Chrome, o screenshot.png nel template)"
