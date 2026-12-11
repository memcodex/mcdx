#!/usr/bin/env bash
# =============================================================================
#  mcdx-mirror.sh — copia statica di un sito WordPress (o di qualsiasi sito), senza plugin
#  Parte di MCDX Sites, MCDX Sites – https://mcdx.dev · Licenza MIT
#
#  uso:  mcdx-mirror.sh https://sito-sorgente cartella-destinazione
#        AUTH=utente:password mcdx-mirror.sh ...    (sito protetto da password)
#
#  Visita il sito come un browser (link + sitemap), salva HTML, CSS, JS e immagini,
#  scarica anche le risorse citate solo negli script, toglie le versioni dai nomi
#  dei file, rende relativi tutti gli indirizzi del sito e rimuove i riferimenti
#  alle parti dinamiche (feed, API, login). Richiede: wget, curl, sed.
# =============================================================================
set -euo pipefail
[[ $# -eq 2 ]] || { sed -n '3,12p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
SRC="${1%/}"; OUT="$(readlink -f "$2")"
W_AUTH=(); C_AUTH=()
if [[ -n "${AUTH:-}" ]]; then
  W_AUTH=(--user="${AUTH%%:*}" --password="${AUTH#*:}" --auth-no-challenge); C_AUTH=(-u "$AUTH")
fi
HOST="$(sed -E 's#^https?://([^/]+).*#\1#' <<<"$SRC")"
BASE="${HOST#www.}"; H_RE="(www\.)?${BASE//./\\.}"
rm -rf "$OUT"; mkdir -p "$OUT"; cd "$OUT"
EXCL='/wp-admin/|/wp-login\.php|/xmlrpc\.php|/wp-json/|/feed/?$|/comments/feed|[?&](p|page_id|replytocom)='

# 1. pagine trovate seguendo i link + quelle della sitemap (anche se non collegate)
curl -fsS "${C_AUTH[@]}" "${SRC}/wp-sitemap.xml" 2>/dev/null | grep -oE '<loc>[^<]+</loc>' | sed 's#</\?loc>##g' > .sitemaps || true
: > .seed; echo "${SRC}/" >> .seed
while read -r sm; do curl -fsS "${C_AUTH[@]}" "$sm" | grep -oE '<loc>[^<]+</loc>' | sed 's#</\?loc>##g' >> .seed || true; done < .sitemaps
wget "${W_AUTH[@]}" --mirror --page-requisites --convert-links --adjust-extension --no-host-directories \
     -e robots=off --reject-regex "$EXCL" --tries=2 --quiet -i .seed || true

# 1b. pagina 404
wget "${W_AUTH[@]}" --content-on-error --quiet -O 404.html "${SRC}/questa-pagina-non-esiste-$RANDOM/" || true

# 2. risorse citate solo dentro script e JSON (moduli JS, emoji...): scaricate a parte
for _ in 1 2; do
  grep -rhoE "https?:(\\\\?/){2}${H_RE}(\\\\?/)[^\"' )<>]+" --include='*.html' --include='*.css' --include='*.js' . 2>/dev/null \
    | sed 's#\\/#/#g; s#[?].*##' | grep -vE "$EXCL" | grep -E '\.(js|css|png|jpe?g|gif|webp|avif|svg|woff2?|ttf|ico|json)$' \
    | sort -u > .extra || true
  [[ -s .extra ]] || break
  wget "${W_AUTH[@]}" -x --no-host-directories --no-clobber --quiet -i .extra || true
done

# 3. file salvati con la versione nel nome (style.css?ver=1.2) → nome pulito, e riferimenti corretti
find . -name '*\?*' -type f | while read -r f; do
  clean="${f%%\?*}"
  if [[ -e "$clean" ]]; then rm -f "$f"; else mv "$f" "$clean"; fi
done
find . \( -name '*.html' -o -name '*.css' -o -name '*.js' \) -type f -exec sed -i -E \
  "s#(\.(css|js|png|jpe?g|gif|webp|avif|svg|woff2?|ttf|ico))(%3F|\\?)ver=[^\"' )<>&]*#\1#g" {} +

# 5. indirizzi assoluti del sito sorgente → relativi alla radice (anche nella forma JSON)
{ grep -rlE "${H_RE}" --include='*.html' --include='*.css' --include='*.js' --include='*.xml' . 2>/dev/null || true; } | while read -r f; do
  sed -i -E "s#https?:(\\\\?/)\\1${H_RE}##g; s#//${H_RE}##g" "$f"
done
# 6. pulizia: tag che puntano a funzioni dinamiche, file di servizio
find . -name '*.html' -exec sed -i -E \
  -e '/<link[^>]+rel="(EditURI|https:\/\/api\.w\.org\/|shortlink|alternate" type="application\/json\+oembed|alternate" title="oEmbed)/d' \
  -e '/<link[^>]+(oembed|xmlrpc\.php|wp-json)/d' \
  -e '/<link[^>]+application\/rss\+xml/d' {} +
rm -f .seed .sitemaps .extra
[[ -f index.html ]] || { echo "Nessuna pagina scaricata: indirizzo o password errati?" >&2; exit 1; }
echo "Copia statica in ${OUT}"
echo "pagine: $(find . -name '*.html' | wc -l) | file: $(find . -type f | wc -l) | spazio: $(du -sh . | cut -f1)"
