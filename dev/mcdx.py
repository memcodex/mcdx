#!/usr/bin/env python3
"""mcdx sul computer – MCDX CLI (Mac, Linux).

Il lavoro sui file (marcatura, conversione in Astro o in tema WordPress, mattoni, SEO) avviene qui.
I server sono i tuoi: mcdx li raggiunge solo via SSH, con le tue chiavi. Nessun account e nessun
servizio di Memcodex in mezzo: i dati dei tuoi clienti restano tra il tuo computer e il tuo server.

  mcdx server add <nome> <utente@host> [--port 22] [--default]
                                  registra un server MCDX (serve mcdx installato e sudo senza password per mcdx)
  mcdx server list | remove <nome> | default <nome>
  mcdx server cloud-init --domain server.studio.it [--email …] [--dev anteprime.studio.it] [-o user-data.yaml]
                                  configurazione cloud-init per un nuovo server MCDX, con la tua chiave SSH:
                                  il provider lo installa al primo avvio (opzioni: --utente, --chiave, --profilo prova,
                                  --stack lamp, --marchio, --sudo-completo, --versione, --url per scaricare da un tuo
                                  indirizzo con install-stack.sh, mcdx e SHA256SUMS); poi server add … --wait

  mcdx push [<dominio>|<nome>] [<cartella>] [--server <nome>] [--message "…"] [--name "Tema"] [--force]
                                  pubblica il progetto della cartella (quella corrente se manca):
                                  progetto Astro → git push o cartella compilata (secondo il sito);
                                  template o tema WordPress → tema installato nel WordPress del sito.
                                  La prima volta ricorda dominio e server per la cartella.

  mcdx preview <nome> [<cartella>] [--for cliente.it]   sito d'anteprima sul server e prima pubblicazione

  Sul computer (le stesse opzioni di mcdx sites sul server):
  mcdx mark <template> [<uscita>]           propone la marcatura data-mcdx
  mcdx template <template> [<progetto>] [--wordpress] …   progetto Astro + Keystatic o tema WordPress
  mcdx template --mcdx-mood <uscita> [--wordpress]         sito di partenza con MCDX Mood
  mcdx mood <cartella>                     copia lo starter MCDX Mood in una cartella nuova (poi mcdx push)
  mcdx blocks | ruoli | seo | schema | risorse | layout | optimize | import-csv | import-wp <cartella> …

  Tutto il resto va al server: mcdx sites dev cliente-rossi, mcdx sites promote …, mcdx list, mcdx info …
  (server predefinito, oppure --server <nome>). Con un dominio al posto della cartella, anche mcdx seo.

  mcdx export <dominio> [file.zip] [--version V] [--server <nome>]
                                  scarica qui il sito statico pubblicato, in uno zip (da caricare su qualsiasi hosting)
  mcdx link [<cartella>]  a quale sito e server è collegata la cartella
  mcdx version                    versione qui e sul server
"""
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile

VERSIONE = "0.1.0-dev"
PACCHETTO = ""   # impronta del pacchetto (la imposta build.sh): uguale qui e sul server = stessi strumenti
BASE = os.path.dirname(os.path.realpath(__file__))
SG = os.path.join(BASE, "sg")
WIN = os.name == "nt"
if WIN:
    os.system("")   # colori nel terminale di Windows
    for _f in (sys.stdout, sys.stderr):
        try:
            _f.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
os.environ["PYTHONUTF8"] = "1"   # gli strumenti leggono e scrivono in UTF-8 anche su Windows
CONF_DIR = os.environ.get("MCDX_CONFIG_DIR") or (os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "mcdx") if WIN else
                                                 os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"), "mcdx"))
CONF = os.path.join(CONF_DIR, "config.json")

# comandi che lavorano su una cartella del computer: script in sg/ e uscita predefinita
LOCALI = {"mark": "mcdx_mark.py", "mattoni": "mcdx_mattoni.py", "ruoli": "mcdx_ruoli.py", "seo": "mcdx_seo.py",
          "schema": "mcdx_schema.py", "risorse": "mcdx_risorse.py", "layout": "mcdx_layout.py",
          "optimize": "mcdx_optimize.py", "import-csv": "mcdx_csv.py", "import-wp": "mcdx_wp.py", "template": "mcdx_template.py"}
INGLESE = {"blocks": "mattoni", "roles": "ruoli", "assets": "risorse"}   # nomi documentati → nomi interni (italiani, validi)


# ------------------------------------------------------------------ messaggi
def log(m):
    print("\033[1;32m==>\033[0m " + m, file=sys.stderr)


def avviso(m):
    print("\033[1;33m!!\033[0m " + m, file=sys.stderr)


def muori(m, codice=1):
    print("\033[1;31mErrore:\033[0m " + m, file=sys.stderr)
    sys.exit(codice)


# ------------------------------------------------------------------ configurazione
def leggi_conf():
    try:
        with open(CONF, encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError):
        c = {}
    c.setdefault("server", {})
    c.setdefault("progetti", {})
    return c


def scrivi_conf(c):
    os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, CONF)


def server_scelto(c, nome=None):
    nome = nome or c.get("predefinito") or (next(iter(c["server"])) if len(c["server"]) == 1 else None)
    if not nome:
        muori("Nessun server: mcdx server add <nome> <utente@host>" if not c["server"] else
              "Più server registrati: scegli con --server <nome> o mcdx server default <nome>.")
    if nome not in c["server"]:
        muori("Server sconosciuto: %s (mcdx server list)" % nome)
    s = dict(c["server"][nome])
    s["nome"] = nome
    return s


# ------------------------------------------------------------------ SSH
def opzioni_ssh(s, porta=True, riusa=True):
    o = ["-o", "StrictHostKeyChecking=accept-new"]
    if riusa and not WIN:   # l'SSH di Windows non riusa le connessioni   # una connessione riusata per i comandi vicini (più veloce)
        o += ["-o", "ControlMaster=auto", "-o", "ControlPath=" + os.path.join(CONF_DIR, "ssh-%C"), "-o", "ControlPersist=60"]
    if porta and str(s.get("porta", 22)) != "22":
        o += ["-p", str(s["porta"])]
    return o


def host_di(s):
    return s["destinazione"].split("@", 1)[-1]


def utente_di(s):
    return s["destinazione"].split("@", 1)[0] if "@" in s["destinazione"] else os.environ.get("USER", "")


def comando_mcdx(s, args, interattivo):
    """la riga che il server esegue: mcdx con sudo se non si entra come root"""
    sudo = "" if utente_di(s) == "root" else ("sudo " if interattivo else "sudo -n ")
    return sudo + "mcdx " + " ".join(a if a.startswith('"$HOME') else shlex.quote(a) for a in args)


def remoto(s, args, cattura=False, interattivo=True):
    os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
    cmd = ["ssh"] + (["-t"] if interattivo and not cattura and sys.stdin.isatty() else []) + opzioni_ssh(s) + [s["destinazione"],
                                                                                                           comando_mcdx(s, args, interattivo and not cattura)]
    if cattura:
        return subprocess.run(cmd, capture_output=True, text=True)
    return subprocess.run(cmd).returncode


def dove(s, sito):
    """come si pubblica il sito (mcdx sites where sul server)"""
    r = remoto(s, ["sg", "dove", sito], cattura=True)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        if "a password is required" in msg or "sudo:" in msg:
            muori("Sul server sudo chiede la password. Entra come root oppure aggiungi sul server (visudo -f /etc/sudoers.d/mcdx):\n"
                  "  %s ALL=(root) NOPASSWD: /usr/local/sbin/mcdx" % utente_di(s))
        muori("%s: %s" % (s["nome"], msg or "il server non risponde"))
    try:
        info = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        muori("Risposta inattesa dal server (mcdx sul server è aggiornato?): " + r.stdout.strip()[:200])
    controlla_versione(info.get("versione"), s, info.get("pacchetto"))
    return info


def controlla_versione(v_server, s, p_server=None):
    if not v_server or VERSIONE.startswith("@@"):
        return
    a, b = VERSIONE.split("-")[0].split(".")[:2], v_server.split("-")[0].split(".")[:2]
    if a == b and PACCHETTO and p_server and p_server != PACCHETTO:
        avviso("Pacchetti diversi: qui %s, su %s %s. Temi e strumenti vengono da qui: se il computer è più vecchio, aggiornalo (install-dev); "
               "se lo è il server: mcdx server update %s." % (PACCHETTO, s["nome"], p_server, s["nome"]))
    elif a != b:
        avviso("Versioni diverse: qui %s, su %s %s. Aggiorna quella più vecchia (sul server: install-stack.sh)." % (VERSIONE, s["nome"], v_server))


def chiave_pubblica():
    r = subprocess.run(["ssh-add", "-L"], capture_output=True, text=True)   # prima le chiavi caricate nell'agente
    if r.returncode == 0:
        for riga in r.stdout.splitlines():
            if re.match(r"^(ssh-ed25519|ssh-rsa|ecdsa-sha2-|sk-ssh-ed25519@openssh.com)", riga):
                return riga.strip()
    for n in ("id_ed25519.pub", "id_ecdsa.pub", "id_rsa.pub"):
        p = os.path.join(os.path.expanduser("~"), ".ssh", n)
        if os.path.isfile(p):
            return open(p, encoding="utf-8").read().strip()
    muori("Nessuna chiave SSH: crea la tua con  ssh-keygen -t ed25519")


def accesso_sito(s, info):
    """l'utente del sito accetta la tua chiave per git push o rsync; se no, la aggiunge (mcdx sites key) con l'accesso da amministratore"""
    dest = "%s@%s" % (info["utente"], host_di(s))
    prova = subprocess.run(["ssh", "-o", "BatchMode=yes"] + opzioni_ssh(s, riusa=False) + [dest, "prova"], capture_output=True, text=True)
    if prova.returncode == 255:   # la chiave non entra
        log("%s: aggiungo la tua chiave SSH a chi può pubblicare" % info["dominio"])
        # (con una chiave protetta da passphrase e senza ssh-agent la prova fallisce anche se la chiave c'è già)
        r = remoto(s, ["sg", "key", info["dominio"], "add", chiave_pubblica()], cattura=True)
        if r.returncode != 0 and "già presente" not in (r.stdout + r.stderr):
            muori("Chiave non aggiunta: %s" % (r.stderr or r.stdout).strip()[-300:])
    return dest


# ------------------------------------------------------------------ cloud-init: un server MCDX pronto al primo avvio
CLOUD_INIT = """#cloud-config
# MCDX Server: server pronto al primo avvio (generato da: mcdx server cloud-init)
# Immagine: Debian 12/13 o Ubuntu 22.04/24.04. Si incolla nel campo «cloud-init» / «user data» del provider
# (Scaleway, Hetzner, DigitalOcean, OVHcloud, AWS…). L'installazione dura 5-15 minuti:
# avanzamento in /var/log/mcdx-installazione.log, poi:  mcdx server add <nome> @@UTENTE@@@<ip> --wait
hostname: @@HOST@@
fqdn: @@DOMINIO@@
users:
  - name: @@UTENTE@@
    shell: /bin/bash
    lock_passwd: true
    sudo: @@SUDO@@
    ssh_authorized_keys:
      - @@CHIAVE@@
disable_root: true
ssh_pwauth: false
package_update: true
packages: [curl, ca-certificates]
write_files:
  - path: /root/mcdx-installa.sh
    permissions: "0700"
    content: |
      #!/bin/bash
      # MCDX Server: stack (nginx o Apache, PHP-FPM, MariaDB, firewall, fail2ban) e comando mcdx
      set -euo pipefail
      exec >> /var/log/mcdx-installazione.log 2>&1
      echo "== $(date -Is) inizio"
      echo 'DPkg::Lock::Timeout "900";' > /etc/apt/apt.conf.d/90mcdx-attesa   # al primo avvio apt può essere occupato
      cd "$(mktemp -d)"
      for f in install-stack.sh mcdx SHA256SUMS; do curl -fsSLO --retry 5 @@URL@@/"$f"; done
      sha256sum -c --ignore-missing SHA256SUMS
      STACK=@@STACK@@ DOMAIN=@@DOMINIO_Q@@ EMAIL=@@EMAIL@@ PROFILE=@@PROFILO@@ bash install-stack.sh
      install -m 700 mcdx /usr/local/sbin/mcdx
@@SVILUPPO@@      touch /var/lib/mcdx-pronto
      echo "== $(date -Is) MCDX pronto: $(/usr/local/sbin/mcdx version)"
runcmd:
  - [bash, /root/mcdx-installa.sh]
final_message: "MCDX: primo avvio completato in $UPTIME secondi (installazione: /var/log/mcdx-installazione.log)"
"""


def cmd_cloud_init(a):
    """mcdx server cloud-init --domain server.studio.it [--email …] [--user admin] [--key file.pub]
    [--profilo prova|standard] [--stack lemp|lamp] [--sviluppo anteprime.studio.it] [--marchio "Studio"]
    [--sudo-completo] [--versione X]  →  il file da incollare nel campo cloud-init del provider"""
    o = {"utente": "admin", "stack": "lemp", "profilo": "", "email": "", "dominio": "", "chiave": "", "sviluppo": "", "marchio": "",
         "versione": "" if VERSIONE.startswith("@@") or "-dev" in VERSIONE else VERSIONE, "uscita": "", "url": ""}
    completo = False
    i = 0
    while i < len(a):
        k = a[i].lstrip("-")
        k = {"domain": "dominio", "user": "utente", "key": "chiave", "profile": "profilo", "dev": "sviluppo", "brand": "marchio",
             "version": "versione", "output": "uscita", "o": "uscita"}.get(k, k)
        if k in ("sudo-completo", "full-sudo"):
            completo = True; i += 1
        elif k in o and i + 1 < len(a):
            o[k] = a[i + 1]; i += 2
        else:
            muori("Opzione sconosciuta: %s (mcdx help)" % a[i])
    dom = o["dominio"].lower().strip()
    if not re.fullmatch(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}", dom):
        muori("Uso: mcdx server cloud-init --domain server.studio.it [--email tu@studio.it] [--dev anteprime.studio.it] …\n"
              "  (--dominio: il nome del server, con un record DNS che punterà al suo IP)")
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", o["utente"]) or o["utente"] == "root":
        muori("--utente: un nome utente Linux (non root).")
    o["profilo"] = {"test": "prova"}.get(o["profilo"], o["profilo"])
    if o["stack"] not in ("lemp", "lamp") or o["profilo"] not in ("", "prova", "standard"):
        muori("--stack lemp|lamp, --profilo prova|standard")
    if o["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", o["email"]):
        muori("--email non valida.")
    if o["sviluppo"] and not re.fullmatch(r"([a-z0-9-]+\.)+[a-z]{2,}", o["sviluppo"].lower()):
        muori("--sviluppo: un dominio, es. anteprime.studio.it")
    chiave = open(os.path.expanduser(o["chiave"]), encoding="utf-8").read().strip() if o["chiave"] else chiave_pubblica()
    if not re.match(r"^(ssh-ed25519|ssh-rsa|ecdsa-sha2-\S+|sk-ssh-ed25519@openssh\.com|sk-ecdsa-sha2-\S+) \S+", chiave) or "\n" in chiave:
        muori("Chiave SSH pubblica non valida (una riga: ssh-ed25519 AAAA… commento).")
    if o["url"] and not re.fullmatch(r"https://[^\s'\"]+", o["url"]):
        muori("--url: un indirizzo https:// con install-stack.sh, mcdx e SHA256SUMS")
    url = o["url"].rstrip("/") or (("https://github.com/memcodex/mcdx/releases/download/v%s" % o["versione"]) if o["versione"] else
                                   "https://github.com/memcodex/mcdx/releases/latest/download")
    q = shlex.quote
    sviluppo = ""
    if o["sviluppo"]:
        sviluppo = "      /usr/local/sbin/mcdx sites dev setup --domain %s%s\n" % (q(o["sviluppo"].lower()), " --brand " + q(o["marchio"]) if o["marchio"] else "")
    testo = CLOUD_INIT
    for k, v in (("@@UTENTE@@", o["utente"]), ("@@HOST@@", dom.split(".")[0]), ("@@DOMINIO_Q@@", q(dom)), ("@@DOMINIO@@", dom),
                 ("@@SUDO@@", json.dumps("ALL=(ALL) NOPASSWD:ALL" if completo else "ALL=(root) NOPASSWD: /usr/local/sbin/mcdx")),
                 ("@@CHIAVE@@", json.dumps(chiave)), ("@@URL@@", q(url)), ("@@STACK@@", o["stack"]), ("@@EMAIL@@", q(o["email"])),
                 ("@@PROFILO@@", q(o["profilo"])), ("@@SVILUPPO@@", sviluppo)):
        testo = testo.replace(k, v)
    if o["uscita"]:
        with open(o["uscita"], "w", encoding="utf-8", newline="\n") as f:
            f.write(testo)
        log("Scritto %s: incollalo nel campo cloud-init (user data) del provider, immagine Debian o Ubuntu." % o["uscita"])
        log("DNS: %s → IP del server%s. Poi: mcdx server add <nome> %s@<ip> --wait"
            % (dom, (", *.%s → stesso IP" % o["sviluppo"].lower()) if o["sviluppo"] else "", o["utente"]))
    else:
        sys.stdout.write(testo)
    return 0


# ------------------------------------------------------------------ comandi: server
def cmd_server(a):
    c = leggi_conf()
    sub = a[0] if a else "list"
    if sub == "cloud-init":
        return cmd_cloud_init(a[1:])
    if sub == "add":
        pos, porta, pred, attendi = [], 22, False, False
        i = 1
        while i < len(a):
            if a[i] in ("--porta", "--port", "-p"):
                porta = int(a[i + 1]); i += 2
            elif a[i] in ("--predefinito", "--default"):
                pred = True; i += 1
            elif a[i] in ("--attendi", "--wait"):
                attendi = True; i += 1
            else:
                pos.append(a[i]); i += 1
        if len(pos) != 2:
            muori("Uso: mcdx server add <nome> <utente@host> [--port 22] [--default]")
        nome, dest = pos
        s = {"nome": nome, "destinazione": dest, "porta": porta}
        log("Provo %s (%s)" % (nome, dest))
        r = remoto(s, ["version"], cattura=True)
        if attendi:   # server appena creato con cloud-init: si aspetta la fine dell'installazione (fino a 30 minuti)
            import time
            fine = time.time() + 1800
            while r.returncode != 0 and time.time() < fine:
                print("  … installazione in corso, riprovo tra 30 secondi", file=sys.stderr)
                time.sleep(30)
                r = remoto(s, ["version"], cattura=True)
        if r.returncode != 0:
            msg = (r.stderr or r.stdout).strip()
            if "password is required" in msg or "sudo:" in msg:
                muori("Collegato, ma sudo chiede la password. Sul server (visudo -f /etc/sudoers.d/mcdx):\n"
                      "  %s ALL=(root) NOPASSWD: /usr/local/sbin/mcdx\noppure registra il server con root@%s" % (utente_di(s), host_di(s)))
            muori("Non riesco a usare mcdx su %s: %s" % (dest, msg or "nessuna risposta"))
        v = re.search(r"mcdx\s+(\S+)", r.stdout)
        c["server"][nome] = {"destinazione": dest, "porta": porta}
        if pred or not c.get("predefinito"):
            c["predefinito"] = nome
        scrivi_conf(c)
        log("Server %s registrato%s: %s" % (nome, " (predefinito)" if c["predefinito"] == nome else "", r.stdout.strip()))
        if v:
            controlla_versione(v.group(1), s)
    elif sub in ("list", "ls", "elenco") and "--json" in a:   # per l'estensione di VS Code
        print(json.dumps({"server": c["server"], "predefinito": c.get("predefinito")}, ensure_ascii=False))
    elif sub in ("list", "ls", "elenco"):
        if not c["server"]:
            print("Nessun server. Aggiungine uno: mcdx server add <nome> <utente@host>")
        for n, s in c["server"].items():
            print("%s %-12s %s%s" % ("*" if n == c.get("predefinito") else " ", n, s["destinazione"], "" if str(s.get("porta", 22)) == "22" else " porta %s" % s["porta"]))
    elif sub in ("update", "aggiorna"):   # porta sul server il mcdx del pacchetto (niente GitHub: va anche in solo IPv6)
        nome = a[1] if len(a) > 1 and not a[1].startswith("-") else c.get("predefinito")
        if not nome or nome not in c["server"]:
            muori("Uso: mcdx server update [nome] (mcdx server list)")
        s = dict(c["server"][nome], nome=nome)
        nuovo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server", "mcdx")
        if not os.path.isfile(nuovo):
            muori("Questo pacchetto non contiene il mcdx del server (%s): aggiorna mcdx sul computer." % nuovo)
        log("Invio mcdx a %s" % nome)
        with open(nuovo, "rb") as f:
            r = subprocess.run(["ssh"] + opzioni_ssh(s) + [s["destinazione"], "cat > /tmp/mcdx.nuovo && chmod 600 /tmp/mcdx.nuovo"], stdin=f)
        if r.returncode != 0:
            muori("Invio non riuscito.")
        r = remoto(s, ["self-update", "--file", "/tmp/mcdx.nuovo"], cattura=True)
        if r.returncode != 0 and utente_di(s) == "root":   # mcdx vecchio, senza self-update
            r = subprocess.run(["ssh"] + opzioni_ssh(s) + [s["destinazione"],
                                "bash -n /tmp/mcdx.nuovo && install -m 700 /tmp/mcdx.nuovo /usr/local/sbin/mcdx && mcdx version | head -1"],
                               capture_output=True, text=True)
        subprocess.run(["ssh"] + opzioni_ssh(s) + [s["destinazione"], "rm -f /tmp/mcdx.nuovo"])
        if r.returncode != 0:
            muori("Aggiornamento non riuscito: %s" % (r.stderr or r.stdout).strip()[-300:])
        print((r.stderr + r.stdout).strip().splitlines()[-1] if (r.stderr + r.stdout).strip() else "aggiornato")
    elif sub in ("remove", "rm", "togli"):
        if len(a) < 2 or a[1] not in c["server"]:
            muori("Uso: mcdx server remove <nome> (mcdx server list)")
        del c["server"][a[1]]
        if c.get("predefinito") == a[1]:
            c["predefinito"] = next(iter(c["server"]), None)
        c["progetti"] = {k: v for k, v in c["progetti"].items() if v.get("server") != a[1]}
        scrivi_conf(c)
        log("Server %s tolto" % a[1])
    elif sub in ("default", "predefinito"):
        if len(a) < 2 or a[1] not in c["server"]:
            muori("Uso: mcdx server default <nome> (mcdx server list)")
        c["predefinito"] = a[1]
        scrivi_conf(c)
        log("Server predefinito: %s" % a[1])
    else:
        muori("Uso: mcdx server add|list|remove|default …")


# ------------------------------------------------------------------ comandi: push
def tipo_cartella(d):
    if any(os.path.isfile(os.path.join(d, f)) for f in ("astro.config.mjs", "astro.config.ts", "astro.config.js")):
        return "astro"
    if os.path.isfile(os.path.join(d, "installa-wp.php")):
        return "tema"
    if os.path.isfile(os.path.join(d, "theme.json")) and os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(d)), "installa-wp.php")):
        return "tema-dentro"
    if os.path.isfile(os.path.join(d, "index.html")):   # un template ha sempre la sua home
        return "template"
    return None


def programma(nome):
    """percorso completo (su Windows npm è npm.cmd)"""
    return shutil.which(nome) or nome


def chiave_progetto(d):
    return os.path.normcase(os.path.abspath(d))


def archivio(d):
    """la cartella in un .tar.gz (per chi non ha rsync, per esempio Windows)"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for nome in sorted(os.listdir(d)):
            t.add(os.path.join(d, nome), arcname=nome)
    return buf.getvalue()


def rsync_ok():
    return bool(shutil.which("rsync")) and not os.environ.get("MCDX_SENZA_RSYNC")


def esegui(cmd, cwd=None, env=None):
    cmd = [programma(cmd[0])] + list(cmd[1:])
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode != 0:
        muori("Comando non riuscito: " + " ".join(shlex.quote(x) for x in cmd))


def pubblica_git(s, info, d, messaggio, forza=False):
    if info.get("remoto"):
        log("%s si aggiorna da %s: pubblica facendo git push lì." % (info["dominio"], info["remoto"]))
        return
    if not shutil.which("git"):
        muori("Serve git.")
    if not os.path.isdir(os.path.join(d, ".git")):
        log("Creo il repository git del progetto")
        esegui(["git", "init", "-q", "-b", info.get("ramo") or "main"], cwd=d)
        esegui(["git", "add", "-A"], cwd=d)
        esegui(["git", "commit", "-q", "-m", messaggio or "Prima pubblicazione con mcdx"], cwd=d)
    sporco = subprocess.run(["git", "status", "--porcelain"], cwd=d, capture_output=True, text=True).stdout.strip()
    if sporco:
        if messaggio:
            esegui(["git", "add", "-A"], cwd=d)
            esegui(["git", "commit", "-q", "-m", messaggio], cwd=d)
        else:
            avviso("Modifiche non salvate in git: pubblico l'ultimo commit (per includerle: --messaggio \"…\").")
    dest = accesso_sito(s, info)
    porta = str(s.get("porta", 22))
    url = ("ssh://%s:%s/repo.git" % (dest, porta)) if porta != "22" else "%s:repo.git" % dest
    remoti = subprocess.run(["git", "remote"], cwd=d, capture_output=True, text=True).stdout.split()
    esegui(["git", "remote", "set-url" if "mcdx" in remoti else "add", "mcdx", url], cwd=d)
    log("git push verso %s (il server compila e pubblica)" % info["dominio"])
    env = dict(os.environ, GIT_SSH_COMMAND="ssh " + " ".join(shlex.quote(x) for x in opzioni_ssh(s, porta=False, riusa=False)))
    ramo = info.get("ramo") or "main"
    r = subprocess.run(["git", "push"] + (["--force"] if forza else []) + ["mcdx", "HEAD:refs/heads/%s" % ramo], cwd=d, env=env,
                       capture_output=True, text=True)
    sys.stderr.write(r.stderr)
    if r.returncode != 0:
        if "rejected" in r.stderr or "non-fast-forward" in r.stderr or "fetch first" in r.stderr:
            muori("Sul server il sito ha modifiche che qui non ci sono (o una storia diversa).\n"
                  "  Per unirle:      git pull mcdx %s   (poi di nuovo mcdx push)\n"
                  "  Per sostituirle: mcdx push --force" % ramo)
        muori("git push non riuscito.")


def pubblica_cartella(s, info, d, variabili=None, pronta=False):
    if pronta:   # sito HTML già pronto (nessuna compilazione)
        return invia_cartella(s, info, d, ".")
    if not os.path.isdir(os.path.join(d, "node_modules")):
        log("npm install")
        esegui(["npm", "install", "--no-audit", "--no-fund"], cwd=d)
    log("Compilo: %s%s" % (info.get("build") or "npm run build",
                           ("   (con " + " ".join("%s=%s" % kv for kv in sorted(variabili.items())) + ")") if variabili else ""))
    env = dict(os.environ, **(variabili or {}))
    esegui(shlex.split(info.get("build") or "npm run build", posix=True), cwd=d, env=env)
    out = os.path.join(d, info.get("uscita") or "dist")
    if not os.path.isfile(os.path.join(out, "index.html")):
        muori("Nessun %s/index.html dopo la compilazione." % (info.get("uscita") or "dist"))
    # sito di produzione compilato come «prova»? (noindex nella home o robots.txt che blocca tutto)
    blocchi = []
    try:
        if re.search(r"<meta[^>]+name=[\"']robots[\"'][^>]+noindex", open(os.path.join(out, "index.html"), encoding="utf-8", errors="replace").read(), re.I):
            blocchi.append("noindex nella home")
        rb = os.path.join(out, "robots.txt")
        if os.path.isfile(rb) and re.search(r"^\s*Disallow:\s*/\s*$", open(rb, encoding="utf-8", errors="replace").read(), re.M):
            blocchi.append("robots.txt con Disallow: /")
    except OSError:
        pass
    if blocchi and not info.get("sviluppo"):
        avviso("Il sito compilato blocca i motori di ricerca (%s). Se il progetto ha una modalità «ufficiale», "
               "indicala con --env (es. mcdx push --env SITO=prod): viene ricordata per questa cartella." % ", ".join(blocchi))
    return invia_cartella(s, info, out, info.get("uscita") or "dist")


def invia_cartella(s, info, out, nome):
    dest = accesso_sito(s, info)
    log("Invio %s/ a %s" % (nome, info["dominio"]))
    if rsync_ok():
        esegui(["rsync", "-az", "--delete", "-e", "ssh " + " ".join(shlex.quote(x) for x in opzioni_ssh(s, riusa=False)), out.rstrip("/") + "/", dest + ":"])
    else:   # senza rsync (Windows): solo i file nuovi o cambiati, a pezzi; un invio interrotto riprende da lì
        if not invio_a_pezzi(s, dest, out):
            log("Il server non conosce l'invio a pezzi: mando tutta la cartella")
            r = subprocess.run(["ssh"] + opzioni_ssh(s, riusa=False) + [dest, "mcdx-tar"], input=archivio(out))
            if r.returncode != 0:
                muori("Invio non riuscito (il server ha mcdx aggiornato?).")


PEZZO = 20 * 1024 * 1024   # byte (non compressi) per archivio: se la connessione cade si perde al massimo un pezzo


def invio_a_pezzi(s, dest, out):
    """False se il server è vecchio (nessun mcdx-manifest); muore se l'invio non riesce"""
    ssh = ["ssh"] + opzioni_ssh(s, riusa=False) + [dest]
    r = subprocess.run(ssh + ["mcdx-manifest"], capture_output=True)
    if r.returncode != 0:
        return False
    server = {}
    for riga in r.stdout.decode("utf-8", "replace").splitlines():
        parti = riga.split(" ", 2)
        if len(parti) == 3 and parti[0] in ("I", "P"):
            if parti[0] == "P" or parti[2] not in server:
                server[parti[2]] = parti[1]
    tutti, da_mandare = [], []
    for cart, _, files in os.walk(out):
        for f in files:
            p = os.path.join(cart, f)
            if os.path.islink(p):
                continue
            rel = os.path.relpath(p, out).replace(os.sep, "/")
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for b in iter(lambda: fh.read(1 << 20), b""):
                    h.update(b)
            tutti.append(rel)
            if server.get(rel) != h.hexdigest():
                da_mandare.append((rel, p, os.path.getsize(p)))
    totale = sum(x[2] for x in da_mandare)
    log("%d file, da inviare %d (%.1f MB)" % (len(tutti), len(da_mandare), totale / 1048576.0))
    pezzo, peso, inviati = [], 0, 0
    for i, voce in enumerate(da_mandare):
        pezzo.append(voce); peso += voce[2]
        if peso >= PEZZO or i == len(da_mandare) - 1:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as t:
                for rel, p, _ in pezzo:
                    t.add(p, arcname=rel)
            if subprocess.run(ssh + ["mcdx-tar-add"], input=buf.getvalue()).returncode != 0:
                muori("Invio interrotto: rilancia lo stesso mcdx push, riparte dai file mancanti.")
            inviati += peso
            log("  inviati %.1f / %.1f MB" % (inviati / 1048576.0, totale / 1048576.0))
            pezzo, peso = [], 0
    r = subprocess.run(ssh + ["mcdx-commit"], input=("\n".join(tutti) + "\n").encode("utf-8"))
    if r.returncode != 0:
        muori("Pubblicazione non conclusa: rilancia lo stesso mcdx push (i file già arrivati non si rimandano).")
    return True


def pubblica_tema(s, info, d, tipo, nome_tema):
    if not info.get("wordpress"):
        muori("%s non ha WordPress (né il sito né il suo CMS)." % info["dominio"])
    tmp = None
    if tipo == "tema-dentro":
        d = os.path.dirname(os.path.abspath(d))
    elif tipo == "template":   # template HTML: prima il tema, qui sul computer
        tmp = tempfile.mkdtemp(prefix="mcdx-tema-")
        out = os.path.join(tmp, "tema")
        cmd = [sys.executable, os.path.join(SG, "mcdx_wptema.py"), d, out] + (["--nome", nome_tema] if nome_tema else [])
        log("Creo il tema WordPress dal template")
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stdout + r.stderr)
            muori("Tema non creato.")
        riga = next((x for x in r.stdout.splitlines() if "MCDX Pages" in x), "")
        if riga:
            print("  " + riga.strip(), file=sys.stderr)
        d = out
    slug = re.sub(r"[^a-z0-9-]+", "-", os.path.basename(os.path.abspath(d)).lower()).strip("-") or "tema"
    arrivo = ".mcdx-arrivi/%s" % slug
    log("Invio il tema a %s" % s["nome"])
    q = shlex.quote(arrivo)
    r = subprocess.run(["ssh"] + opzioni_ssh(s) + [s["destinazione"], "rm -rf %s && mkdir -p %s && tar xzf - -C %s" % (q, q, q)], input=archivio(d))
    if r.returncode != 0:
        muori("Invio del tema non riuscito.")
    codice = remoto(s, ["sg", "tema", info["dominio"], '"$HOME/%s"' % arrivo])
    subprocess.run(["ssh"] + opzioni_ssh(s) + [s["destinazione"], "rm -rf %s" % shlex.quote(arrivo)], capture_output=True)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    if codice != 0:
        muori("Tema non installato.")


def cmd_push(a):
    c = leggi_conf()
    pos, srv, messaggio, nome_tema, forza, variabili = [], None, None, None, False, {}
    i = 0
    while i < len(a):
        if a[i] in ("--forza", "--force"):
            forza = True; i += 1
        elif a[i] == "--env" and i + 1 < len(a) and "=" in a[i + 1]:   # variabile per la compilazione, ricordata per la cartella
            k, v = a[i + 1].split("=", 1); variabili[k.strip()] = v; i += 2
        elif a[i] == "--no-env":
            variabili = None; i += 1
        elif a[i] == "--server":
            srv = a[i + 1]; i += 2
        elif a[i] in ("--messaggio", "-m", "--message"):
            messaggio = a[i + 1]; i += 2
        elif a[i] in ("--nome", "--name"):
            nome_tema = a[i + 1]; i += 2
        else:
            pos.append(a[i]); i += 1
    for p in pos:   # una cartella indicata che non esiste (es. zip non estratto): meglio fermarsi che pubblicare la cartella corrente
        if not os.path.isdir(p) and (os.sep in p or "/" in p or p.startswith((".", "~")) or re.match(r"^[A-Za-z]:", p)):
            muori("Cartella non trovata: %s%s" % (p, "  (è uno zip? estrailo prima)" if os.path.isfile(p + ".zip") else ""))
    cartella = next((p for p in pos if os.path.isdir(p)), ".")
    sito = next((p for p in pos if not os.path.isdir(p)), None)
    cartella = os.path.abspath(cartella)
    legame = c["progetti"].get(chiave_progetto(cartella), {})
    sito = sito or legame.get("dominio")
    env_salvate = {} if variabili is None else dict(legame.get("env") or {}, **variabili)
    if not sito:
        muori("Uso: mcdx push <dominio>|<nome> [<cartella>]   (la prima volta il dominio serve; poi basta mcdx push)")
    s = server_scelto(c, srv or legame.get("server"))
    if legame.get("server") and legame["server"] != s["nome"]:
        avviso("Questa cartella era collegata a %s: ora pubblico su %s (e da qui in poi resta collegata a %s)." % (legame["server"], s["nome"], s["nome"]))
    elif not legame and not srv:
        log("Server: %s (predefinito). Per un altro: --server <nome>" % s["nome"])
    tipo = tipo_cartella(cartella)
    if tipo is None:   # zip estratto da Windows: spesso cartella/cartella/index.html
        sotto = [os.path.join(cartella, x) for x in os.listdir(cartella) if os.path.isdir(os.path.join(cartella, x))]
        if len(sotto) == 1 and tipo_cartella(sotto[0]):
            cartella = sotto[0]; tipo = tipo_cartella(cartella)
            log("Uso la cartella interna " + cartella)
    if tipo is None:
        muori("%s: né un progetto Astro, né un template HTML, né un tema generato da mcdx." % cartella)
    info = dove(s, sito)
    if tipo == "astro":
        if info.get("tipo") != "static" or info.get("sorgente") not in ("git", "upload"):
            muori("%s non riceve progetti Astro (crealo con mcdx sites create %s --source git, o mcdx sites dev)." % (info["dominio"], info["dominio"]))
        if info["sorgente"] == "git":
            pubblica_git(s, info, cartella, messaggio, forza)
        else:
            pubblica_cartella(s, info, cartella, env_salvate)
    elif tipo == "template" and info.get("tipo") == "static" and info.get("sorgente") == "upload":
        pubblica_cartella(s, info, cartella, pronta=True)   # cartella HTML già pronta: si pubblica così com'è
    else:
        pubblica_tema(s, info, cartella, tipo, nome_tema)
    c = leggi_conf()
    c["progetti"][chiave_progetto(cartella)] = dict({"server": s["nome"], "dominio": info["dominio"]}, **({"env": env_salvate} if env_salvate else {}))
    scrivi_conf(c)
    log("Fatto: %s su %s" % (info["dominio"], s["nome"]))


# ------------------------------------------------------------------ comandi sul computer
def python_pronto():
    try:
        import bs4  # noqa: F401
        import yaml  # noqa: F401
    except ImportError:
        muori("Mancano BeautifulSoup e PyYAML per %s:\n  %s -m pip install beautifulsoup4 pyyaml" % (sys.executable, sys.executable))
    if not os.path.isfile(os.path.join(SG, "mcdx_template.py")):
        muori("Strumenti di MCDX Sites non trovati in %s: reinstalla mcdx." % SG)


def cartella_template(p):
    """archivio scompattato: la cartella più in alto con index.html"""
    if not os.path.isdir(p) or any(f.endswith(".html") for f in os.listdir(p)):
        return p
    trovate = []
    for radice, dirs, files in os.walk(p):
        dirs[:] = [x for x in dirs if x != "node_modules"]
        if radice[len(p):].count(os.sep) > 4:
            dirs[:] = []
        if "index.html" in files:
            trovate.append((radice[len(p):].count(os.sep), radice))
    if trovate:
        dentro = sorted(trovate)[0][1]
        log("Template in " + dentro)
        return dentro
    return p


def tool(script, args):
    return subprocess.run([sys.executable, os.path.join(SG, script)] + args).returncode


def cmd_mood(a):
    """copia lo starter di MCDX Mood (home, notizie, notizia) in una cartella nuova: da modificare e pubblicare con mcdx push"""
    if not a or a[0].startswith("-"):
        muori("Uso: mcdx mood <cartella>   (poi: cd <cartella> e mcdx push <dominio>)")
    dest = os.path.abspath(a[0])
    if os.path.exists(dest) and os.listdir(dest):
        muori("La cartella %s esiste già e non è vuota." % dest)
    src = os.path.join(SG, "css", "template")
    if not os.path.isfile(os.path.join(src, "index.html")):
        muori("Starter di MCDX Mood non trovato (%s): reinstalla il pacchetto." % src)
    shutil.copytree(src, dest, dirs_exist_ok=True)
    log("Starter MCDX Mood copiato in %s" % dest)
    print("  index.html (home), notizie.html (elenco), notizia.html (articolo), mcdx.css, immagini/")
    print("  Cambia testi e immagini (o il CSS in :root), poi:  cd %s  e  mcdx push <dominio>" % a[0])
    print("  Sul sito WordPress: colori e font da Aspetto → Aspetto MCDX, sezioni da Gutenberg («Sezioni del sito»).")


def cmd_locale(sub, a):
    python_pronto()
    if sub == "template":
        if a and a[0] in ("--mcdx-mood", "--mcdx-css"):
            a = [os.path.join(SG, "css", "template")] + a[1:]
        src = cartella_template(a[0])
        out, wp, nome, wpdir, extra = None, False, None, None, []
        i = 1
        while i < len(a):
            x = a[i]
            if x in ("--wordpress", "--wp"):
                wp = True; i += 1
            elif x in ("--nome", "--name"):
                nome = a[i + 1]; i += 2
            elif x in ("--installa", "--install"):
                wpdir = os.path.abspath(a[i + 1]); i += 2
            elif x in ("--sito", "--site", "--schema", "--lingua", "--lang"):
                extra += [{"--site": "--sito", "--lang": "--lingua"}.get(x, x), a[i + 1]]; i += 2
            elif x in ("--senza-risorse", "--no-assets"):
                extra.append("--senza-risorse"); i += 1
            elif x.startswith("-"):
                muori("Opzione sconosciuta: " + x)
            else:
                out = x; i += 1
        if not os.path.isdir(src):
            muori("Cartella non trovata: " + src)
        if wp:
            out = out or src.rstrip("/") + "-wordpress"
            if tool("mcdx_wptema.py", [src, out] + (["--nome", nome] if nome else [])) != 0:
                return 1
            if wpdir:   # un WordPress sul computer (wp-cli)
                if not shutil.which("wp"):
                    muori("Serve wp-cli per installare il tema.")
                tema = next(os.path.join(out, x) for x in sorted(os.listdir(out)) if os.path.isdir(os.path.join(out, x)))
                dst = os.path.join(wpdir, "wp-content", "themes", os.path.basename(tema))
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(tema, dst)
                subprocess.run(["wp", "--path=" + wpdir, "plugin", "install", "advanced-custom-fields", "--activate"], capture_output=True)
                return subprocess.run(["wp", "--path=" + wpdir, "eval-file", os.path.join(os.path.abspath(out), "installa-wp.php")]).returncode
            print("\n  Al server:  mcdx push <dominio> %s" % out)
            return 0
        out = out or src.rstrip("/") + "-astro"
        if os.path.exists(out) and os.listdir(out):
            muori("%s esiste già e non è vuota." % out)
        r = tool("mcdx_template.py", [src, out] + extra)
        if r == 0:
            print("\n  Prova:        cd %s && npm install && npm run dev   (pannello: /keystatic)" % out)
            print("  Pubblicazione: mcdx push <dominio> %s" % out)
        return r
    if sub == "mark":
        if not a:
            muori("Uso: mcdx mark <cartella-template> [<cartella-uscita>]")
        src = cartella_template(a[0])
        return tool("mcdx_mark.py", [src, a[1] if len(a) > 1 else src.rstrip("/") + "-marcato"])
    if sub in ("mattoni", "ruoli"):
        a = [cartella_template(a[0])] + a[1:]
    return tool(LOCALI[sub], a)


# ------------------------------------------------------------------ avvio
def cmd_version(a):
    """versione qui; sui server solo se rispondono senza chiedere niente (nessuna password, al massimo 8 secondi)"""
    print("MCDX CLI – mcdx %s%s (sul computer)" % (VERSIONE, " – pacchetto " + PACCHETTO if PACCHETTO else ""))
    c = leggi_conf()
    if "--local" in a or "--qui" in a or not c["server"]:
        return
    nomi = [a[a.index("--server") + 1]] if "--server" in a else list(c["server"])
    for n in nomi:
        s = server_scelto(c, n)
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"] + opzioni_ssh(s) + [s["destinazione"], comando_mcdx(s, ["version"], False)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            out = r.stdout.strip() or ("non raggiungibile senza password" if r.returncode == 255 else r.stderr.strip()[:120]) or "nessuna risposta"
        except subprocess.TimeoutExpired:
            out = "nessuna risposta"
        except OSError:
            out = "manca il comando ssh"
        pred = " *" if c.get("predefinito") == n else "  "
        print(" %s%-12s %s" % (pred, n, out))
        m = re.search(r"pacchetto (\w+)", out)
        if PACCHETTO and m and m.group(1) != PACCHETTO:
            print("               ↳ pacchetto diverso da quello sul computer: aggiorna quello più vecchio (il server: mcdx server update %s)" % n)
    if c.get("predefinito"):
        print("(* = server predefinito; per cambiarlo: mcdx server default <nome>)")


def cmd_anteprima(a):
    """mcdx preview <nome> [<cartella>] [--for cliente.it] [--source git|upload] [--password] [--server s]:
    sito d'anteprima sul server (mcdx sites dev), poi la prima pubblicazione della cartella"""
    pos, srv, dev, i = [], None, [], 0
    while i < len(a):
        if a[i] == "--server":
            srv = a[i + 1]; i += 2
        elif a[i] in ("--for", "--source", "--repo"):
            dev += [a[i], a[i + 1]]; i += 2
        elif a[i] == "--password":
            dev.append(a[i]); i += 1
        else:
            pos.append(a[i]); i += 1
    nome = next((p for p in pos if not os.path.isdir(p)), None)
    cartella = next((p for p in pos if os.path.isdir(p)), ".")
    if not nome or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", nome):
        muori("Uso: mcdx preview <nome> [<cartella>] [--for cliente.it] [--source git|upload]   (nome: lettere minuscole, numeri, trattini)")
    if "--source" not in dev:
        dev += ["--source", "git" if tipo_cartella(os.path.abspath(cartella)) == "astro" else "upload"]
    c = leggi_conf()
    s = server_scelto(c, srv)
    log("Sito d'anteprima %s su %s" % (nome, s["nome"]))
    if remoto(s, ["sg", "dev", nome] + dev) != 0:
        muori("Sito d'anteprima non creato.")
    cmd_push([nome, cartella, "--server", s["nome"]])
    return 0


def cmd_collegamento(a):
    """a quale sito e server è collegata la cartella (mcdx push la ricorda); --json per VS Code"""
    pos = [x for x in a if x != "--json"]
    d = chiave_progetto(pos[0] if pos else ".")
    legame = leggi_conf()["progetti"].get(d)
    if "--json" in a:
        print(json.dumps(legame or {}, ensure_ascii=False))
    elif legame:
        print("%s su %s" % (legame["dominio"], legame["server"]))
    else:
        print("Cartella non collegata: la collega il primo mcdx push <dominio>.")
    return 0


def cmd_export(a):
    """mcdx export <dominio> [file.zip] [--version V] [--server nome]: lo zip del sito statico, scaricato qui"""
    c = leggi_conf()
    srv, ver, pos = None, None, []
    i = 0
    while i < len(a):
        if a[i] == "--server" and i + 1 < len(a):
            srv = a[i + 1]; i += 2; continue
        if a[i] == "--version" and i + 1 < len(a):
            ver = a[i + 1]; i += 2; continue
        pos.append(a[i]); i += 1
    if not pos:
        muori("Uso: mcdx export <dominio> [file.zip] [--version V] [--server <nome>]")
    dom = pos[0].lower()
    out = pos[1] if len(pos) > 1 else "%s.zip" % dom
    s = server_scelto(c, srv)
    args = ["sites", "export", dom, "-"] + (["--version", ver] if ver else [])
    cmd = ["ssh"] + opzioni_ssh(s) + [s["destinazione"], comando_mcdx(s, args, False)]
    tmp = out + ".parziale"
    with open(tmp, "wb") as f:
        r = subprocess.run(cmd, stdout=f)
    if r.returncode != 0 or os.path.getsize(tmp) < 22:
        try:
            os.remove(tmp)
        except OSError:
            pass
        muori("Esportazione non riuscita (il sito è statico e pubblicato? mcdx sites status %s)" % dom)
    os.replace(tmp, out)
    print("  %s: %s (%d KB)" % (dom, out, os.path.getsize(out) // 1024))
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help", "aiuto"):
        print(__doc__.strip())
        return 0
    if argv[0] in ("version", "--version", "versione"):
        cmd_version(argv[1:])
        return 0
    if argv[0] == "server":
        cmd_server(argv[1:])
        return 0
    if argv[0] in ("push", "pubblica"):
        cmd_push(argv[1:])
        return 0
    if argv[0] in ("anteprima", "preview"):
        return cmd_anteprima(argv[1:])
    if argv[0] in ("export", "esporta"):
        return cmd_export(argv[1:])
    if argv[0] in ("collegamento", "link"):
        return cmd_collegamento(argv[1:])
    if argv[0] in ("mood", "nuovo-sito"):
        return cmd_mood(argv[1:])
    # mcdx sites <strumento> … oppure mcdx <strumento> …: sul computer se lavora su una cartella di qui
    args = argv[1:] if argv[0] in ("sites", "sg") else argv
    sub, resto = (args[0], args[1:]) if args else ("", [])
    sub = INGLESE.get(sub, sub)
    if sub in LOCALI and resto and (os.path.exists(resto[0]) or (sub == "template" and resto[0] in ("--mcdx-mood", "--mcdx-css"))):
        return cmd_locale(sub, resto)
    if sub in LOCALI and not resto:
        muori("Uso: mcdx %s <cartella> …  (mcdx help)" % sub)
    if sub in LOCALI and argv[0] not in ("sites", "sg") and not resto[0].startswith("-"):
        # strumento da computer con una cartella che qui non c'è: non va al server, che non lo conosce
        muori("Cartella non trovata: %s (cartella corrente: %s)" % (resto[0], os.getcwd()))
    # il resto al server: mcdx sites dev …, mcdx sites promote …, mcdx list …
    c = leggi_conf()
    srv = None
    # --server <nome> sceglie il server; --server senza un nome registrato dopo è un'opzione del comando
    # (es. mcdx forms setup --server: servizio moduli sul server stesso)
    for k, a in enumerate(argv):
        if a == "--server" and k + 1 < len(argv) and argv[k + 1] in c["server"]:
            srv, argv = argv[k + 1], argv[:k] + argv[k + 2:]
            break
    s = server_scelto(c, srv)
    return remoto(s, argv)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
