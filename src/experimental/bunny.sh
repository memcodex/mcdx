# shellcheck shell=bash disable=SC2034   # variabili globali di mcdx (CDN, CDN_FQDN…) usate nel file principale
# Sperimentale: Bunny CDN (pull zone davanti al server, o spazio di archiviazione in UE + CDN)
# Parte di MCDX JAM Suite · Licenza MIT · funziona, ma è stato provato poco: usalo sapendolo.
# Nel file distribuito (build.sh) è incorporato in mcdx; dal repository lo carica src/mcdx.

# ----------------------------------------------------------------- Bunny CDN (UE) davanti al server
# Una "pull zone" di Bunny (azienda slovena, rete europea) prende le pagine dal server e le distribuisce.
# Rispetta le intestazioni di cache: catalogo e pagine statiche in cache, carrello e cassa sempre al server.
BUNNY_CONF="$CONF_DIR/bunny.conf"
BUNNY_API="${BUNNY_API:-https://api.bunny.net}"
BUNNY_REALIP=/etc/nginx/mcdx-bunny-realip.conf

bunny_load() {
  BUNNY_KEY=""
  # shellcheck disable=SC1090
  [[ -f "$BUNNY_CONF" ]] && source "$BUNNY_CONF"
  [[ -n "$BUNNY_KEY" ]]
}

bunny_api() {  # METODO PERCORSO [JSON]
  local out code
  out="$(curl -sS --max-time 60 -w '\n%{http_code}' -X "$1" -H "AccessKey: ${BUNNY_KEY}" -H 'Content-Type: application/json' \
    -H 'Accept: application/json' ${3:+--data "$3"} "${BUNNY_API}$2")" || return 1
  code="${out##*$'\n'}"; out="${out%$'\n'*}"
  if [[ ! "$code" =~ ^2 ]]; then
    echo "Bunny: HTTP ${code} ($1 $2) $(python3 -c 'import json,sys
try: d = json.loads(sys.stdin.read()); print(d.get("Message") or "")
except Exception: print("")' <<<"$out")" >&2
    return 1
  fi
  printf '%s' "$out"
}

bunny_realip_conf() {  # indirizzi dei server di Bunny: nginx registra l'IP vero del visitatore (limiti, log)
  [[ -s "$BUNNY_REALIP" && $(( $(date +%s) - $(stat -c %Y "$BUNNY_REALIP") )) -lt 604800 ]] && return 0
  local v4 v6
  v4="$(curl -fsS -m 20 "${BUNNY_API}/system/edgeserverlist" 2>/dev/null || true)"
  v6="$(curl -fsS -m 20 "${BUNNY_API}/system/edgeserverlist/ipv6" 2>/dev/null || true)"
  [[ -n "$v4" ]] || { [[ -f "$BUNNY_REALIP" ]] || echo "# elenco di Bunny non disponibile" > "$BUNNY_REALIP"; return 0; }
  python3 - "$v4" "$v6" > "${BUNNY_REALIP}.new" <<'PYEOF'
import json, sys, ipaddress
ips = []
for raw in sys.argv[1:]:
    try: ips += json.loads(raw or "[]")
    except Exception: pass
print("# Gestito da mcdx: server di Bunny CDN (elenco aggiornato ogni settimana)")
for ip in ips:
    try: ipaddress.ip_address(ip); print("set_real_ip_from %s;" % ip)
    except ValueError: pass
print("real_ip_header X-Forwarded-For;\nreal_ip_recursive on;")
PYEOF
  mv -f "${BUNNY_REALIP}.new" "$BUNNY_REALIP"
}

bunny_purge() {  # sul sito caricato
  bunny_load && [[ -n "${BUNNY_ZONE:-}" ]] || return 1
  bunny_api POST "/pullzone/${BUNNY_ZONE}/purgeCache" >/dev/null
}

server_ip() {  # indirizzo IPv4 pubblico del server
  if [[ -n "${SERVER_IP:-}" ]]; then echo "$SERVER_IP"; return; fi
  curl -4 -fsS -m 10 https://api.ipify.org 2>/dev/null || true
}

bunny_geo() {  # campi delle zone geografiche: solo Europa con DATI=ue o --eu
  local fuori=true; [[ "${DATI:-}" == ue || "${BUNNY_EU:-0}" == 1 ]] && fuori=false
  # la zona «Europa» di Bunny comprende anche Istanbul, Londra, Zurigo…: il filtro «eu» tiene solo i nodi negli Stati UE
  printf '"EnableGeoZoneEU": true, "EnableGeoZoneUS": %s, "EnableGeoZoneASIA": %s, "EnableGeoZoneSA": %s, "EnableGeoZoneAF": %s' \
    "$fuori" "$fuori" "$fuori" "$fuori"
}

bunny_eu_check() {  # $1 zona: con --eu attiva il filtro dei soli nodi UE e controlla che Bunny l'abbia preso
  [[ "${DATI:-}" == ue || "${BUNNY_EU:-0}" == 1 ]] || return 0
  bunny_api POST "/pullzone/$1" '{"RoutingFilters": ["eu"]}' >/dev/null || true
  local r; r="$(bunny_api GET "/pullzone/$1")" || return 0
  if [[ "$(jget "$r" 'int("eu" in [str(x).lower() for x in (d.get("RoutingFilters") or [])])')" == 1 ]]; then
    echo "  ✓ solo nodi negli Stati UE (filtro di instradamento «eu»)" >&2
  else
    warn "Bunny non ha attivato il filtro «solo UE»: pannello Bunny → zona $1 → Pricing & Routing → Routing filters → European Union. Senza, rispondono anche i nodi europei fuori UE (Istanbul, Londra, Zurigo)."
  fi
}

cdn_bunny_storage() {  # $1 nome servito: spazio di archiviazione in Germania (UE, senza repliche) + zona CDN
  local host="$1" r zone fq
  if [[ -z "${BUNNY_STORAGE:-}" ]]; then
    local nome; nome="mcdx-$(tr -c 'a-z0-9\n' - <<<"${D}" | cut -c1-40)-$(openssl rand -hex 2)"
    log "${D}: spazio di archiviazione Bunny ${nome} (Germania, senza repliche fuori UE)"
    r="$(bunny_api POST /storagezone "{\"Name\":\"${nome}\",\"Region\":\"DE\",\"ReplicationRegions\":[],\"ZoneTier\":0}")" \
      || die "Spazio di archiviazione non creato."
    BUNNY_STORAGE="$nome"
    BUNNY_STORAGE_ID="$(jget "$r" 'd["Id"]')"
    BUNNY_STORAGE_KEY="$(jget "$r" 'd.get("Password") or ""')"
    BUNNY_STORAGE_HOST="$(jget "$r" 'd.get("StorageHostname") or "storage.bunnycdn.com"')"
    [[ -n "$BUNNY_STORAGE_KEY" ]] || die "Password dello spazio non ricevuta da Bunny."
  fi
  # pagina 404 del sito
  bunny_api POST "/storagezone/${BUNNY_STORAGE_ID}" '{"Custom404FilePath":"/404.html","Rewrite404To200":false}' >/dev/null 2>&1 || true
  zone="${BUNNY_ZONE:-}"
  local cfg; cfg="{\"StorageZoneId\": ${BUNNY_STORAGE_ID}, \"OriginType\": 2, \"UseStaleWhileOffline\": true, \"UseStaleWhileUpdating\": true, $(bunny_geo)}"
  if [[ -z "$zone" ]]; then
    r="$(bunny_api POST /pullzone "$(jget "$cfg" 'json.dumps(dict(d, Name="'"${BUNNY_STORAGE}"'", Type=0))')")" || die "Zona CDN Bunny non creata."
    zone="$(jget "$r" 'd["Id"]')"; echo "  zona CDN ${zone} creata" >&2
  else
    bunny_api POST "/pullzone/${zone}" "$cfg" >/dev/null || die "Zona Bunny ${zone} non aggiornata."
    r="$(bunny_api GET "/pullzone/${zone}")" || die "Zona Bunny ${zone} non leggibile."
  fi
  bunny_eu_check "$zone"
  fq="$(jget "$r" '([h["Value"] for h in d.get("Hostnames") or [] if h["Value"].endswith(".b-cdn.net")] or [""])[0]')"
  [[ -n "$fq" ]] || die "Nome b-cdn.net della zona non trovato."
  if [[ "$(jget "$r" 'int(any(h["Value"] == "'"$host"'" for h in d.get("Hostnames") or []))')" != 1 ]]; then
    bunny_api POST "/pullzone/${zone}/addHostname" "{\"Hostname\":\"${host}\"}" >/dev/null || die "Nome ${host} non aggiunto alla zona."
  fi
  CDN=bunny; BUNNY_ZONE="$zone"; CDN_HOST="$host"; CDN_FQDN="$fq"; SCW_BUCKET=""; SCW_PIPELINE=""; CFP_PROJECT=""
  save_site
  cdn_after_switch
  rm -f "${ROOT}/bunny/elenco.json"   # primo caricamento completo
  bunny_store_push || warn "Primo caricamento non riuscito: mcdx sites publish ${D}"
  if ! cdn_conferma_dns "https://${fq}/" "bunny$([[ "${BUNNY_EU:-0}" == 1 ]] && echo ' --eu')"; then
    log "${D}: caricato su Bunny, in prova su https://${fq}/"; return 0
  elif cf_unified_load 2>/dev/null; then
    CF_HDR="Cloudflare (${D}):" cf_engine apply dns,cache || warn "DNS incompleto: mcdx cloudflare zone ${D} --check"
  else
    echo "  DNS da impostare presso il tuo fornitore:" >&2
    echo "    ${host}  CNAME  ${fq}" >&2
  fi
  if bunny_api GET "/pullzone/loadFreeCertificate?hostname=${host}" >/dev/null 2>&1; then
    bunny_api POST "/pullzone/${zone}/setForceSSL" "{\"Hostname\":\"${host}\",\"ForceSSL\":true}" >/dev/null 2>&1 || true
    echo "  ✓ certificato per ${host}" >&2
  else
    warn "Certificato per ${host} non ancora emesso (il DNS deve puntare a ${fq}): ripeti tra qualche minuto mcdx sites cdn ${D} bunny"
  fi
  log "${D}: servito da Bunny CDN (spazio ${BUNNY_STORAGE} in Germania, zona ${zone}$([[ "${DATI:-}" == ue || "${BUNNY_EU:-0}" == 1 ]] && echo ', solo nodi europei'))"
  echo "  Prova intanto: https://${fq}/" >&2
}

bunny_store_push() {  # sul sito caricato (CDN=bunny con spazio): carica i file cambiati, toglie quelli spariti, svuota la cache
  bunny_load && [[ -n "${BUNNY_STORAGE:-}" && -n "${BUNNY_STORAGE_KEY:-}" ]] || { warn "${D}: spazio Bunny non impostato"; return 1; }
  local src; src="$(readlink -f "$PUBLIC")"
  [[ -f "${src}/index.html" ]] || { warn "${D}: nessuna versione pubblicata da caricare"; return 1; }
  mkdir -p "${ROOT}/bunny"; chmod 700 "${ROOT}/bunny"
  BUNNY_STORAGE_KEY="$BUNNY_STORAGE_KEY" BUNNY_STORAGE_SCHEME="${BUNNY_STORAGE_SCHEME:-https}" python3 - "$src" "${ROOT}/bunny/elenco.json" "${BUNNY_STORAGE_HOST:-storage.bunnycdn.com}" "$BUNNY_STORAGE" <<'PYEOF' || return 1
import hashlib, json, mimetypes, os, sys, time, urllib.error, urllib.parse, urllib.request
src, elenco, host, zona = sys.argv[1:5]
key = os.environ["BUNNY_STORAGE_KEY"]
try: prima = json.load(open(elenco))
except Exception: prima = {}
ora = {}
for root, dirs, files in os.walk(src):
    dirs[:] = [x for x in dirs if not x.startswith(".mcdx")]
    for f in files:
        if f.startswith(".mcdx"): continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, src).replace(os.sep, "/")
        ora[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
def req(metodo, rel, dati=None, extra=None):
    url = "%s://%s/%s/%s" % (os.environ.get("BUNNY_STORAGE_SCHEME", "https"), host, zona, urllib.parse.quote(rel))
    h = {"AccessKey": key}
    h.update(extra or {})
    r = urllib.request.Request(url, data=dati, method=metodo, headers=h)
    # uno spazio appena creato rifiuta la chiave (401) per qualche secondo: riprova con pause crescenti
    for prova in range(6):
        try:
            with urllib.request.urlopen(r, timeout=120) as risp:
                return risp.status
        except urllib.error.HTTPError as e:
            if e.code not in (401, 429, 500, 502, 503, 504) or prova == 5: raise
        except urllib.error.URLError:
            if prova == 5: raise
        time.sleep(2 * (prova + 1))
su = [r for r, h in ora.items() if prima.get(r) != h]
via = [r for r in prima if r not in ora]
errori = 0
for rel in su:
    tipo = mimetypes.guess_type(rel)[0] or "application/octet-stream"
    try:
        req("PUT", rel, open(os.path.join(src, rel), "rb").read(), {"Content-Type": tipo, "Checksum": ora[rel].upper()})
    except Exception as e:
        errori += 1; ora.pop(rel, None); print("  ! %s: %s" % (rel, e), file=sys.stderr)
for rel in via:
    try: req("DELETE", rel)
    except Exception: pass
json.dump(ora, open(elenco, "w"))
print("  Bunny: %d file caricati, %d tolti%s" % (len(su) - errori, len(via), (", %d errori" % errori) if errori else ""), file=sys.stderr)
sys.exit(1 if errori else 0)
PYEOF
  bunny_purge
}

bunny_html_rule() {  # sul sito caricato, zona con origine server: pagine statiche in cache sui nodi (svuotata a ogni pubblicazione)
  local zone="$1" r guid body pats p
  r="$(bunny_api GET "/pullzone/${zone}")" || return 1
  guid="$(jget "$r" '([e["Guid"] for e in d.get("EdgeRules") or [] if (e.get("Description") or "").startswith("mcdx: pagine statiche")] or [""])[0]')"
  # escluse: pagine dinamiche del negozio, pagamenti, API, amministrazione; errori (le pagine statiche non hanno cookie)
  pats='"*/wc-api/*","*/wp-json/*","*/wp-admin/*","*/wp-login.php*"'
  for p in ${SHOP_PATHS:-}; do pats+=",\"*${p%/}*\""; done
  body="$(python3 -c '
import json, sys
guid, pats, ttl = sys.argv[1], json.loads("[" + sys.argv[2] + "]"), sys.argv[3]
r = {"ActionType": 3, "ActionParameter1": ttl, "TriggerMatchingType": 1, "Enabled": True,
     "Description": "mcdx: pagine statiche in cache (svuotata a ogni pubblicazione)",
     # Bunny: al massimo 5 indirizzi per condizione
     "Triggers": [{"Type": 0, "PatternMatches": pats[i:i + 5], "PatternMatchingType": 2} for i in range(0, len(pats), 5)] + [
        {"Type": 6, "PatternMatches": ["*add-to-cart=*", "*wc-ajax=*", "*wc-api=*", "*remove_item=*", "*undo_item=*"], "PatternMatchingType": 2},
        {"Type": 6, "PatternMatches": ["s=*", "*&s=*"], "PatternMatchingType": 2},
        {"Type": 8, "PatternMatches": ["200"], "PatternMatchingType": 0}]}
if guid: r["Guid"] = guid
print(json.dumps(r))' "$guid" "$pats" "${BUNNY_HTML_TTL:-2592000}")"
  bunny_api POST "/pullzone/${zone}/edgerules/addOrUpdate" "$body" >/dev/null
}

cdn_bunny() {  # sul sito statico caricato; $1 = nome servito (vuoto: www se attivo)
  bunny_load || die "Chiave di Bunny mancante: mcdx bunny setup"
  local host="${1:-${CDN_HOST:-}}" ip zone r fq
  [[ -n "$host" ]] || { [[ "${WWW:-0}" == 1 ]] && host="www.${D}" || host="$D"; }
  [[ " $(server_names) " == *" ${host} "* ]] || die "--host ${host}: non è un nome del sito ($(server_names))."
  # sito statico: i file stanno nello spazio di archiviazione di Bunny (resta online a server spento);
  # negozio ibrido o --origin server: Bunny prende le pagine dal server
  local origine="${BUNNY_ORIGINE:-}"
  [[ -n "$origine" ]] || { [[ "${SHOP:-0}" == 1 ]] && origine=server || origine=storage; }
  [[ "$origine" =~ ^(storage|server)$ ]] || die "--origin: storage | server"
  [[ "$origine" == storage && "${SHOP:-0}" == 1 ]] && die "${D}: il negozio ibrido ha bisogno del server: --origin server"
  if [[ "$origine" == storage ]]; then cdn_bunny_storage "$host"; return; fi
  BUNNY_STORAGE=""; BUNNY_STORAGE_ID=""; BUNNY_STORAGE_KEY=""; BUNNY_STORAGE_HOST=""
  ip="$(server_ip4)"
  if [[ ! "$ip" =~ ^[0-9.]+$ ]]; then   # server solo IPv6: Bunny raggiunge l'origine all'indirizzo IPv6
    ip="$(server_ip6)"; [[ -n "$ip" ]] || die "Indirizzo del server sconosciuto: imposta SERVER_IP o SERVER_IP6 in mcdx.conf."
    ip="[${ip}]"
    warn "Server solo IPv6: Bunny userà l'origine https://${ip} (se la zona non risponde, serve un IPv4 per il server)."
  fi
  # solo nodi europei: con DATI=ue o --eu (le richieste da USA, Asia… sono servite dall'Europa)
  local eu=0; [[ "${DATI:-}" == ue || "${BUNNY_EU:-0}" == 1 ]] && eu=1
  has_cert || warn "${D} non ha un certificato sul server: Bunny lo raggiunge comunque in https senza verificarlo, ma conviene mcdx ssl ${D}."
  zone="${BUNNY_ZONE:-}"
  # origine: il server, chiamato con il nome del sito; cookie e parametri dell'indirizzo passano (WooCommerce)
  local cfg
  cfg="$(python3 -c '
import json, sys
ip, d, eu = sys.argv[1:4]
fuori = eu != "1"
print(json.dumps({"OriginUrl": "https://" + ip, "OriginHostHeader": d, "AddHostHeader": False, "VerifyOriginSSL": False,
    "IgnoreQueryStrings": False, "DisableCookies": False, "CacheControlMaxAgeOverride": -1, "UseStaleWhileOffline": True,
    "UseStaleWhileUpdating": True, "EnableGeoZoneEU": True, "EnableGeoZoneUS": fuori, "EnableGeoZoneASIA": fuori,
    "EnableGeoZoneSA": fuori, "EnableGeoZoneAF": fuori}))' "$ip" "$D" "$eu")"
  if [[ -z "$zone" ]]; then
    r="$(bunny_api POST /pullzone "$(jget "$cfg" 'json.dumps(dict(d, Name="mcdx-" + "'"${D//./-}"'" + "-'"$(openssl rand -hex 2)"'", Type=0))')")" \
      || die "Zona Bunny non creata."
    zone="$(jget "$r" 'd["Id"]')"
    echo "  zona Bunny ${zone} creata" >&2
  else
    bunny_api POST "/pullzone/${zone}" "$cfg" >/dev/null || die "Zona Bunny ${zone} non aggiornata."
    r="$(bunny_api GET "/pullzone/${zone}")" || die "Zona Bunny ${zone} non leggibile."
  fi
  bunny_eu_check "$zone"
  # il server manda l'HTML con max-age=0 (i browser ricontrollano sempre): sui nodi resta in cache fino alla prossima pubblicazione
  if bunny_html_rule "$zone"; then echo "  ✓ pagine statiche in cache sui nodi (escluse le pagine dinamiche del negozio)" >&2
  else warn "Regola di cache delle pagine non creata: l'HTML passerà sempre dal server."; fi
  fq="$(jget "$r" '([h["Value"] for h in d.get("Hostnames") or [] if h["Value"].endswith(".b-cdn.net")] or [""])[0]')"
  [[ -n "$fq" ]] || die "Nome b-cdn.net della zona non trovato."
  if [[ "$(jget "$r" 'int(any(h["Value"] == "'"$host"'" for h in d.get("Hostnames") or []))')" != 1 ]]; then
    bunny_api POST "/pullzone/${zone}/addHostname" "{\"Hostname\":\"${host}\"}" >/dev/null || die "Nome ${host} non aggiunto alla zona."
  fi
  CDN=bunny; BUNNY_ZONE="$zone"; CDN_HOST="$host"; CDN_FQDN="$fq"; SCW_BUCKET=""; SCW_PIPELINE=""
  save_site
  bunny_realip_conf
  write_vhost active; reload_web
  cdn_after_switch
  if ! cdn_conferma_dns "https://${fq}/" "bunny --origin server"; then
    log "${D}: zona Bunny pronta, in prova su https://${fq}/"; return 0
  elif cf_unified_load 2>/dev/null; then
    CF_HDR="Cloudflare (${D}):" cf_engine apply dns,cache || warn "DNS incompleto: mcdx cloudflare zone ${D} --check"
  else
    echo "  DNS da impostare presso il tuo fornitore:" >&2
    echo "    ${host}  CNAME  ${fq}" >&2
    local h; for h in $(server_names); do [[ "$h" == "$host" ]] || echo "    ${h}  redirect 301 verso https://${host}" >&2; done
  fi
  # certificato gratuito di Bunny: va chiesto quando il nome punta già alla zona (si riprova con status/purge)
  if bunny_api GET "/pullzone/loadFreeCertificate?hostname=${host}" >/dev/null 2>&1; then
    bunny_api POST "/pullzone/${zone}/setForceSSL" "{\"Hostname\":\"${host}\",\"ForceSSL\":true}" >/dev/null 2>&1 || true
    echo "  ✓ certificato per ${host}" >&2
  else
    warn "Certificato per ${host} non ancora emesso (il DNS deve puntare a ${fq}): ripeti tra qualche minuto mcdx sites cdn ${D} bunny"
  fi
  log "${D}: servito da Bunny CDN (zona ${zone}), origine ${ip}"
  [[ "${SHOP:-0}" == 1 ]] && echo "  Negozio ibrido: carrello, cassa e pagamenti passano da Bunny al server (mai in cache)." >&2
  return 0
}

cmd_bunny() {  # mcdx bunny setup | status
  case "${1:-status}" in
    setup)
      bunny_load || true
      local k="${BUNNY_KEY:-}"
      if [[ -t 0 ]]; then
        echo "Bunny → Account settings → API: copia la API Key dell'account." >&2
        read -rsp "API Key${k:+ [invariata]}: " x; echo >&2; k="${x:-$k}"
      fi
      [[ "$k" =~ ^[0-9a-f-]{30,80}$ ]] || die "API Key non valida."
      curl -sS --max-time 15 -o /dev/null "${BUNNY_API}/" 2>/dev/null \
        || die "api.bunny.net non raggiungibile da questo server (Bunny non ha IPv6): aggiungi un IPv4 al server e riprova."
      BUNNY_KEY="$k"; bunny_api GET /pullzone >/dev/null || die "Bunny non accetta la chiave."
      ( umask 077; printf 'BUNNY_KEY=%q\n' "$k" > "$BUNNY_CONF" )
      log "Chiave di Bunny salvata (${BUNNY_CONF})" ;;
    status) if bunny_load; then echo "Bunny: chiave configurata"; else echo "Bunny non configurato (mcdx bunny setup)"; fi ;;
    *) die "Uso: mcdx bunny setup | status" ;;
  esac
}
