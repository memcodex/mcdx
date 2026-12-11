#!/bin/sh
# MCDX CLI – installazione di mcdx sul computer (Mac, Linux; Windows con WSL)
#
#   curl -fsSL https://github.com/memcodex/mcdx/releases/latest/download/install-dev.sh | sh
#   sh install-dev.sh [mcdx-dev.tar.gz]      da un archivio già scaricato
#
# Installa in ~/.local/share/mcdx (strumenti di MCDX Sites e un ambiente Python suo) e il comando in ~/.local/bin/mcdx.
# Nessun privilegio di amministratore, nessun servizio in background, nessun dato inviato a nessuno.
# Per toglierlo: rm -rf ~/.local/share/mcdx ~/.local/bin/mcdx ~/.config/mcdx
set -eu

DEST="${MCDX_DEST:-$HOME/.local/share/mcdx}"
BIN="${MCDX_BIN:-$HOME/.local/bin}"
URL="${MCDX_URL:-https://github.com/memcodex/mcdx/releases/latest/download/mcdx-dev.tar.gz}"
ARCHIVIO="${1:-}"

ok() { printf '\033[1;32m==>\033[0m %s\n' "$1"; }
avviso() { printf '\033[1;33m!!\033[0m %s\n' "$1"; }
muori() { printf '\033[1;31mErrore:\033[0m %s\n' "$1" >&2; exit 1; }

command -v python3 >/dev/null 2>&1 || muori "Serve Python 3.9 o più recente (Mac: brew install python, oppure python.org)."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || muori "Serve Python 3.9 o più recente: $(python3 --version 2>&1)"
python3 -c 'import venv' 2>/dev/null || muori "Manca il modulo venv di Python (Debian/Ubuntu: sudo apt install python3-venv)."
command -v ssh >/dev/null 2>&1 || muori "Serve ssh."
for c in git rsync; do command -v "$c" >/dev/null 2>&1 || avviso "Manca $c: serve per pubblicare (mcdx push)."; done
command -v node >/dev/null 2>&1 || avviso "Manca Node.js: serve per provare e compilare i progetti Astro (npm run dev)."

TMP="$(mktemp -d 2>/dev/null || mktemp -d -t mcdx)"
trap 'rm -rf "$TMP"' EXIT INT TERM
if [ -z "$ARCHIVIO" ]; then
  ok "Scarico mcdx"
  command -v curl >/dev/null 2>&1 || muori "Serve curl."
  curl -fsSL "$URL" -o "$TMP/mcdx-dev.tar.gz" || muori "Download non riuscito: $URL"
  ARCHIVIO="$TMP/mcdx-dev.tar.gz"
fi
[ -f "$ARCHIVIO" ] || muori "Archivio non trovato: $ARCHIVIO"

NUOVA="${DEST}.nuova"
rm -rf "$NUOVA"
mkdir -p "$NUOVA"
tar xzf "$ARCHIVIO" -C "$NUOVA" --strip-components=1 || muori "Archivio non valido."
[ -f "$NUOVA/mcdx.py" ] || muori "Archivio non valido: manca mcdx.py."

ok "Preparo l'ambiente Python (BeautifulSoup, PyYAML)"
python3 -m venv "$NUOVA/venv" || muori "Ambiente Python non creato."
"$NUOVA/venv/bin/python" -m pip install -q --disable-pip-version-check beautifulsoup4 pyyaml || muori "Installazione di BeautifulSoup e PyYAML non riuscita."

rm -rf "$DEST"
mv "$NUOVA" "$DEST"
mkdir -p "$BIN"
cat > "$BIN/mcdx" <<EOF
#!/bin/sh
exec "$DEST/venv/bin/python" "$DEST/mcdx.py" "\$@"
EOF
chmod 755 "$BIN/mcdx"

ok "Installato: $("$BIN/mcdx" version 2>/dev/null | head -n 1)"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) avviso "Aggiungi $BIN al PATH, per esempio:  echo 'export PATH=\"$BIN:\$PATH\"' >> ~/.zshrc  (o ~/.bashrc), poi apri un nuovo terminale." ;;
esac
echo
echo "  Poi:  mcdx server add studio admin@ip-del-tuo-server"
echo "        mcdx template il-template/ sito/   e   mcdx push dominio.it sito/"
