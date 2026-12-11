#!/usr/bin/env bash
# =============================================================================
#  build.sh — crea dist/mcdx (un solo file con plugin WordPress, strumenti SG,
#  MCDX Pages e CSS incorporati) e dist/mcdx-dev.tar.gz (server + client)
#  Parte di MCDX JAM Suite · Licenza MIT
#
#  Uso:  ./build.sh [versione]        (default: il tag git, altrimenti "0.1.0-dev")
#
# =============================================================================
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

VERSION="${1:-$(git describe --tags --abbrev=0 2>/dev/null | sed 's/^v//' || true)}"
VERSION="${VERSION:-0.1.0-dev}"
EOFMARK="MCDX_PLUGIN_EOF"
# impronta del pacchetto: dai sorgenti (uguale per client e server dello stesso pacchetto)
BUILD_ID="$( { cat src/mcdx src/experimental/*.sh dev/mcdx.py plugins/mcdx-*.php; find sg -type f ! -path '*/__pycache__/*' ! -path 'sg/builder/node_modules/*' -print0 | LC_ALL=C sort -z | xargs -0 cat; } | sha256sum | cut -c1-12)"

plugins=(plugins/mcdx-*.php)
for f in "${plugins[@]}" sg/*.py sg/lingue/*.json; do
  [[ -f "$f" ]] || { echo "Manca $f" >&2; exit 1; }
  if grep -qx "$EOFMARK" "$f"; then echo "$f contiene la riga $EOFMARK" >&2; exit 1; fi
done

mkdir -p dist
extra_b64="$(tar czf - --owner=0 --group=0 -C sg builder/php builder/lingue builder/blocchi.js builder/fonts css | base64 -w 76)"
{
  sed -n '1,/^#@@PLUGINS-BEGIN@@$/p' src/mcdx | sed '$d'
  echo 'plugin_src() {  # plugin WordPress incorporati (GPL-2.0-or-later)'
  echo '  case "$1" in'
  for f in "${plugins[@]}"; do
    n="$(basename "$f" .php)"
    echo "    ${n}) cat <<'${EOFMARK}'"
    cat "$f"
    echo "${EOFMARK}"
    echo "    ;;"
  done
  echo '    *) die "Plugin sconosciuto: $1" ;;'
  echo '  esac'
  echo '}'
  sed -n '/^#@@PLUGINS-END@@$/,/^#@@SGTOOLS-BEGIN@@$/p' src/mcdx | sed '1d;$d'
  sghash="$(cat sg/*.py sg/lingue/*.json | sha256sum | cut -c1-12)"
  echo 'sg_tools_dir() {'
  echo "  local d=\"/usr/local/lib/mcdx/sg-${sghash}\""
  echo "  [[ -w /usr/local/lib || -d \"\$d\" ]] || d=\"\${XDG_CACHE_HOME:-\$HOME/.cache}/mcdx/sg-${sghash}\""
  echo '  if [[ ! -f "$d/.ok" ]]; then'
  echo '    mkdir -p "$d/lingue"'
  for f in sg/*.py sg/lingue/*.json; do
    echo "    cat > \"\$d/${f#sg/}\" <<'${EOFMARK}'"
    cat "$f"
    [[ -z "$(tail -c1 "$f")" ]] || echo
    echo "${EOFMARK}"
  done
  echo "    base64 -d <<'${EOFMARK}' | tar xz -C \"\$d\""
  echo "$extra_b64"
  echo "${EOFMARK}"
  echo '    touch "$d/.ok"'
  echo '  fi'
  echo '  echo "$d"'
  echo '}'
  sed -n '/^#@@SGTOOLS-END@@$/,$p' src/mcdx | sed '1d'
} > dist/mcdx.tmp.0
# moduli sperimentali (src/experimental/*.sh) incorporati al posto del blocco che li carica dai file
awk '
  /^#@@EXPERIMENTAL-BEGIN@@$/ { salta = 1
    print "# ---- moduli sperimentali (src/experimental/), incorporati da build.sh"
    while ((getline r < "/dev/stdin") > 0) print r
    next }
  /^#@@EXPERIMENTAL-END@@$/ { salta = 0; next }
  !salta' dist/mcdx.tmp.0 < <(for f in src/experimental/*.sh; do cat "$f"; echo; done) > dist/mcdx.tmp
rm -f dist/mcdx.tmp.0
grep -q 'EXPERIMENTAL-BEGIN' dist/mcdx.tmp && { echo "Moduli sperimentali non incorporati" >&2; exit 1; }

sed -i "s/^MCDX_VERSION=\"[^\"]*\"/MCDX_VERSION=\"${VERSION}\"/; s/^MCDX_BUILD=\"[^\"]*\"/MCDX_BUILD=\"${BUILD_ID}\"/" dist/mcdx.tmp
chmod 755 dist/mcdx.tmp
bash -n dist/mcdx.tmp
mv dist/mcdx.tmp dist/mcdx
cp install-stack.sh mcdx-mirror.sh install-dev.ps1 install-dev.sh dist/

# pacchetto per il computer (install-dev): client, server, strumenti SG
rm -rf dist/pkg && mkdir -p dist/pkg/mcdx-dev/server
cp dev/mcdx.py LICENSE dist/pkg/mcdx-dev/
sed -i "s/^PACCHETTO = \"[^\"]*\"/PACCHETTO = \"${BUILD_ID}\"/" dist/pkg/mcdx-dev/mcdx.py
cp dist/mcdx dist/pkg/mcdx-dev/server/mcdx
mkdir -p dist/pkg/mcdx-dev/sg && cp -r sg/*.py sg/lingue sg/builder sg/css dist/pkg/mcdx-dev/sg/
tar czf dist/mcdx-dev.tar.gz --owner=0 --group=0 -C dist/pkg mcdx-dev && rm -rf dist/pkg

( cd dist && sha256sum mcdx install-stack.sh mcdx-mirror.sh install-dev.ps1 install-dev.sh mcdx-dev.tar.gz > SHA256SUMS )
echo "pacchetto ${BUILD_ID} · dist/mcdx ${VERSION} ($(wc -l < dist/mcdx) righe) · mcdx-dev.tar.gz $(sha256sum dist/mcdx-dev.tar.gz | cut -c1-16)"
