# shellcheck shell=bash disable=SC2034   # variabili globali di mcdx (CDN, CDN_FQDN…) usate nel file principale
# Sperimentale: edge VPS con la copia dei siti statici (mcdx edge, --online edge) e DNS su Scaleway
# con controllo di salute (mcdx dns <dominio> scaleway).
# Parte di MCDX JAM Suite · Licenza MIT · funziona, ma è stato provato poco: usalo sapendolo.
# Nel file distribuito (build.sh) è incorporato in mcdx; dal repository lo carica src/mcdx.

# ----------------------------------------------------------------- DNS di Scaleway (configurazione europea)
# Il dominio usa i nameserver di Scaleway: mcdx crea la zona, copia i record esistenti e gestisce i record
# dei siti, compreso quello con controllo di salute (gli edge; se non rispondono, il server di produzione).
SCW_DOM="/domain/v2beta1"

scw_dns_zona() {  # $1 dominio → stampa "nome stato" della zona Scaleway, se c'è
  local r; r="$(scw_api GET "${SCW_DOM}/dns-zones?dns_zone=$1&project_id=${SCW_PROJECT}" 2>/dev/null)" || return 1
  jget "$r" 'next(("%s %s" % ((z["subdomain"] + "." if z.get("subdomain") else "") + z["domain"], z.get("status", "")) for z in d.get("dns_zones") or [] if not z.get("subdomain")), "")'
}

scw_dns_record() {  # $1 zona, $2 JSON della lista di modifiche (changes) → applica
  scw_api PATCH "${SCW_DOM}/dns-zones/$1/records" "{\"changes\":$2,\"disallow_new_zone_creation\":true,\"return_all_records\":false}" >/dev/null
}

dns_record_attuali() {  # $1 dominio → righe BIND dei record attuali (da Cloudflare se possibile, altrimenti via DNS)
  local dom="$1"
  local zid=""; if cc_load 2>/dev/null && zid="$(zt_zone_id "$dom" 2>/dev/null)" && [[ -n "$zid" ]]; then
    local r; r="$(zt_api GET "/zones/${zid}/dns_records?per_page=1000")" || return 1
    jget "$r" '"\n".join("%s. %s IN %s %s%s" % (x["name"], 3600 if x.get("ttl", 1) == 1 else x["ttl"], x["type"], (str(x["priority"]) + " " if x["type"] == "MX" else ""), ('"%s"' % x["content"].strip("\"") if x["type"] == "TXT" else x["content"] + ("." if x["type"] in ("CNAME", "MX", "NS") else ""))) for x in d if x["type"] in ("A", "AAAA", "CNAME", "MX", "TXT", "CAA", "SRV") and not x["name"].startswith("_scaleway-challenge."))'
    return 0
  fi
  local n t
  for n in "$dom" "www.$dom" "mail.$dom" "cms.$dom" "autodiscover.$dom" "autoconfig.$dom" "webmail.$dom" "ftp.$dom" "_dmarc.$dom" "mcdx._domainkey.$dom" "scw._domainkey.$dom"; do
    for t in A AAAA CNAME MX TXT CAA; do
      dig +short +time=3 +tries=1 "$n" "$t" 2>/dev/null | while read -r v; do
        [[ -n "$v" ]] || continue
        [[ "$t" == CNAME || "$n" != "$dom" || "$t" != CNAME ]] || continue
        echo "${n}. 3600 IN ${t} ${v}"
      done
    done
  done
}

cmd_dns() {  # mcdx dns <dominio> scaleway [--zone file-bind] | status
  [[ $# -ge 1 ]] || die "Uso: mcdx dns <dominio> scaleway [--zone file.txt] | status"
  local dom="${1,,}" sub="${2:-status}" zfile=""; shift; [[ $# -gt 0 ]] && shift
  while [[ $# -gt 0 ]]; do case "$1" in --zona|--zone) zfile="${2:-}"; shift ;; *) die "Opzione sconosciuta: $1" ;; esac; shift; done
  validate_domain "$dom"
  scw_load || die "Chiavi Scaleway mancanti: mcdx scaleway setup (policy DomainsDNSFullAccess sul progetto)"
  local z st
  case "$sub" in
    scaleway)
      read -r z st <<<"$(scw_dns_zona "$dom" || true)"
      if [[ -z "${z:-}" ]]; then
        log "${dom}: dominio esterno su Scaleway"
        local r tok; r="$(scw_api POST "${SCW_DOM}/external-domains" "{\"domain\":\"${dom}\",\"project_id\":\"${SCW_PROJECT}\"}")" \
          || die "Dominio non aggiunto (permesso DomainsDNSFullAccess? dominio già in un altro progetto?)."
        tok="$(jget "$r" 'd.get("validation_token") or ""')"
        if [[ -n "$tok" ]]; then
          local zid=""; if cc_load 2>/dev/null && zid="$(zt_zone_id "$dom" 2>/dev/null)" && [[ -n "$zid" ]]; then
            zt_api POST "/zones/${zid}/dns_records" "{\"type\":\"TXT\",\"name\":\"_scaleway-challenge.${dom}\",\"content\":\"${tok}\",\"ttl\":300}" >/dev/null \
              && echo "  verifica: record TXT _scaleway-challenge aggiunto su Cloudflare" >&2
          else
            echo "  Verifica del dominio: aggiungi presso il DNS attuale" >&2
            echo "    _scaleway-challenge.${dom}  TXT  \"${tok}\"" >&2
          fi
        fi
        read -r z st <<<"$(scw_dns_zona "$dom" || true)"
      fi
      [[ -n "${z:-}" ]] || die "Zona di ${dom} non trovata su Scaleway: riprova tra qualche minuto (mcdx dns ${dom} status)."
      log "${dom}: copio i record esistenti nella zona Scaleway"
      local bind; if [[ -n "$zfile" ]]; then [[ -f "$zfile" ]] || die "File non trovato: $zfile"; bind="$(cat "$zfile")"; else bind="$(dns_record_attuali "$dom")"; fi
      if [[ -n "$bind" ]]; then
        scw_api POST "${SCW_DOM}/dns-zones/${z}/raw" "$(python3 -c 'import json,sys; print(json.dumps({"content": sys.stdin.read(), "format": "bind", "project_id": sys.argv[1]}))' "$SCW_PROJECT" <<<"$bind")" >/dev/null \
          && echo "  $(grep -c . <<<"$bind") record copiati" >&2 || warn "Copia dei record non riuscita: controllali nella console (Domini e DNS)."
      else
        warn "Nessun record trovato da copiare: controlla posta (MX, SPF, DKIM) e sottodomini prima di cambiare i nameserver."
      fi
      dns_scw_siti "$dom"
      local ns; ns="$(scw_api GET "${SCW_DOM}/dns-zones/${z}/nameservers" 2>/dev/null | python3 -c 'import json,sys; print(" ".join(n["name"] for n in json.load(sys.stdin).get("ns") or []))' 2>/dev/null || true)"
      echo >&2
      echo "  Ultimo passo, presso il registrar del dominio: nameserver ${ns:-ns0.dom.scw.cloud ns1.dom.scw.cloud}" >&2
      echo "  Poi: mcdx dns ${dom} status (controlla che il dominio risponda da Scaleway)." >&2 ;;
    status)
      read -r z st <<<"$(scw_dns_zona "$dom" || true)"
      if [[ -z "${z:-}" ]]; then echo "${dom}: nessuna zona su Scaleway (mcdx dns ${dom} scaleway)"; return 0; fi
      echo "${dom}: zona Scaleway, stato ${st:-?}"
      echo "  nameserver pubblici: $(dig +short NS "$dom" 2>/dev/null | tr '\n' ' ')"
      dig +short NS "$dom" 2>/dev/null | grep -q 'scw.cloud' && echo "  ✓ il dominio risponde da Scaleway" || echo "  ! i nameserver non sono ancora quelli di Scaleway" ;;
    *) die "Uso: mcdx dns <dominio> scaleway [--zone file.txt] | status" ;;
  esac
}

dns_scw_siti() {  # $1 zona: record dei siti di quel dominio serviti dagli edge (controllo di salute)
  local f
  shopt -s nullglob
  for f in "$SITES_DIR"/*.conf; do
    ( load_site "$(basename "$f" .conf)"
      [[ "$D" == "$1" || "$D" == *".$1" ]] || exit 0
      [[ "${CDN:-server}" == edge ]] && edge_dns ) || true
  done
  shopt -u nullglob
}

# ----------------------------------------------------------------- Edge nostri: VPS con la copia dei siti statici
# Ogni edge tiene una copia di ogni sito con CDN=edge, aggiornata a ogni pubblicazione, e la serve con nginx.
# Il DNS (Scaleway, record con controllo di salute) manda i visitatori agli edge che rispondono e, se nessuno
# risponde, al server di produzione, che ha anch'esso la copia. Niente bilanciatore. I certificati li ottiene
# il server di produzione (gli edge gli passano le richieste di Let's Encrypt) e li copia sugli edge.
EDGE_CONF="${CONF_DIR}/edge.conf"   # una riga per edge: nome destinazione porta ipv4 ipv6
EDGE_KEY="/root/.ssh/mcdx_edge"
EDGE_ROOT="/srv/mcdx-edge"

server_ip6() {  # IPv6 pubblico del server, se c'è
  if [[ -n "${SERVER_IP6:-}" ]]; then echo "$SERVER_IP6"; return; fi
  ip -6 addr show scope global 2>/dev/null | awk '/inet6/ && !/temporary|deprecated/ {sub(/\/.*/, "", $2); print $2; exit}'
}
edge_presenti() { [[ -f "$EDGE_CONF" ]] && grep -qE '^[a-z0-9]' "$EDGE_CONF"; }
edge_righe() { [[ -f "$EDGE_CONF" ]] && grep -E '^[a-z0-9]' "$EDGE_CONF" || true; }
edge_chiave() {
  [[ -f "$EDGE_KEY" ]] && return 0
  install -d -m 700 /root/.ssh
  ssh-keygen -q -t ed25519 -N "" -C "mcdx-edge@$(hostname -f 2>/dev/null || hostname)" -f "$EDGE_KEY"
}
edge_ssh() {  # destinazione porta comando
  local dest="$1" porta="$2"; shift 2
  ssh -i "$EDGE_KEY" -p "$porta" -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 "$dest" "$@"
}
edge_sudo() { [[ "${1%%@*}" == root ]] && echo "" || echo "sudo -n "; }
edge_rsync() {  # destinazione porta sorgente/ arrivo/ [opzioni rsync...]
  local dest="$1" porta="$2" src="$3" dst="$4"; shift 4
  local rp=(); [[ "${dest%%@*}" == root ]] || rp=(--rsync-path="sudo -n rsync")
  rsync -rlt --delete --no-owner --no-group --chmod=D755,F644 "${rp[@]}" "$@" -e "ssh -i ${EDGE_KEY} -p ${porta} -o BatchMode=yes -o StrictHostKeyChecking=accept-new" "$src" "${dest}:${dst}"
}

edge_prepara() {  # destinazione porta: nginx, cartelle e configurazione di base sull'edge
  edge_ssh "$1" "$2" "$(edge_sudo "$1")bash -s" <<'EOS'
set -e
export DEBIAN_FRONTEND=noninteractive
command -v nginx >/dev/null && command -v rsync >/dev/null || { apt-get update -qq && apt-get install -y -qq nginx rsync >/dev/null; }
install -d -m 755 /srv/mcdx-edge/siti /srv/mcdx-edge/salute /etc/nginx/mcdx-edge
install -d -m 700 /etc/mcdx-edge/certs
{ echo "# Gestito da mcdx (edge): compressione e siti"
  for r in "gzip on" "gzip_comp_level 5" "gzip_min_length 512" "gzip_vary on" "server_tokens off" \
           "gzip_types text/css application/javascript text/javascript application/json image/svg+xml application/xml text/xml text/plain"; do
    grep -qE "^[[:space:]]*${r%% *}[[:space:]]" /etc/nginx/nginx.conf || echo "${r};"
  done
  echo "include /etc/nginx/mcdx-edge/*.conf;"; } > /etc/nginx/conf.d/mcdx-edge.conf
cat > /etc/nginx/sites-available/000-mcdx-edge-default.conf <<'EOF'
# Gestito da mcdx (edge): nomi sconosciuti, nessuna risposta
server { listen 80 default_server; listen [::]:80 default_server; server_name _; return 444; }
EOF
[ -e /proc/net/if_inet6 ] || sed -i 's/ listen \[::\]:80 default_server;//' /etc/nginx/sites-available/000-mcdx-edge-default.conf
ln -sf /etc/nginx/sites-available/000-mcdx-edge-default.conf /etc/nginx/sites-enabled/000-mcdx-edge-default.conf
rm -f /etc/nginx/sites-enabled/default
if command -v ufw >/dev/null && ufw status | grep -q active; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; fi
nginx -t -q && systemctl reload nginx 2>/dev/null || systemctl restart nginx
echo "pronto: $(nginx -v 2>&1 | sed 's/.*\///')"
EOS
}

edge_vhost() {  # sul sito caricato; $1 = 1 se l'edge ha IPv6 → configurazione nginx dell'edge
  local names v6="$1" o; names="$(server_names)"; o="$(server_ip4)"
  local l6=""; [[ "$v6" == 1 ]] && l6="    listen [::]:80;"
  local s6=""; [[ "$v6" == 1 ]] && s6="    listen [::]:443 ssl http2;"
  local corpo
  corpo="    root ${EDGE_ROOT}/siti/${D};
    index index.html index.xml;
    add_header X-Content-Type-Options \"nosniff\" always;
    add_header X-Frame-Options \"SAMEORIGIN\" always;
    add_header Referrer-Policy \"strict-origin-when-cross-origin\" always;
    include /etc/nginx/mcdx-edge/redirect-${D}[.]inc;
    if (\$host = www.${D}) { return 301 \$scheme://${D}\$request_uri; }
    error_page 404 /404.html;
    location = /.mcdx-salute { default_type text/plain; alias ${EDGE_ROOT}/salute/${D}; }
    location / { expires 0; try_files \$uri \$uri/ \$uri.html =404; }
    location ~* \\.(css|js|jpg|jpeg|png|gif|webp|avif|svg|ico|woff2?|ttf|mp4|webm|pdf)\$ { expires 30d; access_log off; try_files \$uri =404; }
    location ~ /\\.(?!well-known) { deny all; }"
  echo "# Gestito da mcdx: copia di ${D} (origine ${o}) — non modificare a mano"
  if has_cert; then
    cat <<EOF
server {
    listen 80;
${l6}
    server_name ${names};
    location = /.mcdx-salute { default_type text/plain; alias ${EDGE_ROOT}/salute/${D}; }
    location ^~ /.well-known/acme-challenge/ { proxy_pass http://${o}; proxy_set_header Host \$host; }
    location / { return 301 https://\$host\$request_uri; }
}
server {
    listen 443 ssl http2;
${s6}
    server_name ${names};
    ssl_certificate     /etc/mcdx-edge/certs/${D}/fullchain.pem;
    ssl_certificate_key /etc/mcdx-edge/certs/${D}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
${corpo}
}
EOF
  else
    cat <<EOF
server {
    listen 80;
${l6}
    server_name ${names};
    location ^~ /.well-known/acme-challenge/ { proxy_pass http://${o}; proxy_set_header Host \$host; }
${corpo}
}
EOF
  fi
}

edge_push() {  # sul sito statico caricato (CDN=edge): copia su tutti gli edge; 1 se nessun edge è aggiornato
  edge_presenti || { warn "Nessun edge: mcdx edge add <nome> root@<ip>"; return 1; }
  local src; src="$(readlink -f "$PUBLIC")"
  [[ -f "${src}/index.html" ]] || { warn "${D}: nessuna versione pubblicata da copiare"; return 1; }
  local tmp nome dest porta ip4 ip6 ok=0 tot=0 sudo
  tmp="$(mktemp -d)"
  echo "mcdx-ok ${D} $(date -r "${src}/index.html" +%s)" > "${tmp}/salute"
  [[ -f "/etc/nginx/mcdx-redirects/${D}.conf" ]] && cp "/etc/nginx/mcdx-redirects/${D}.conf" "${tmp}/redirect.inc"
  while read -r nome dest porta ip4 ip6; do
    tot=$((tot + 1)); sudo="$(edge_sudo "$dest")"
    edge_vhost "$([[ "$ip6" != - ]] && echo 1 || echo 0)" > "${tmp}/vhost.conf"
    if edge_rsync "$dest" "$porta" "${src}/" "${EDGE_ROOT}/siti/${D}/" --exclude='.mcdx*' \
       && edge_rsync "$dest" "$porta" "${tmp}/salute" "${EDGE_ROOT}/salute/${D}" \
       && { ! has_cert || { edge_ssh "$dest" "$porta" "${sudo}install -d -m 700 /etc/mcdx-edge/certs/${D}" \
            && edge_rsync "$dest" "$porta" "$(dirname "$(readlink -f "$(cert_crt)")")/" "/etc/mcdx-edge/certs/${D}/" -L --chmod=D700,F600 \
                 --include='fullchain*.pem' --include='privkey*.pem' --exclude='*' \
            && edge_ssh "$dest" "$porta" "cd /etc/mcdx-edge/certs/${D} && ${sudo}ln -sf \$(ls -t fullchain*.pem | head -1) fullchain.pem && ${sudo}ln -sf \$(ls -t privkey*.pem | head -1) privkey.pem" 2>/dev/null; }; } \
       && edge_rsync "$dest" "$porta" "${tmp}/vhost.conf" "/etc/nginx/mcdx-edge/${D}.conf" \
       && { [[ ! -f "${tmp}/redirect.inc" ]] || edge_rsync "$dest" "$porta" "${tmp}/redirect.inc" "/etc/nginx/mcdx-edge/redirect-${D}.inc"; } \
       && edge_ssh "$dest" "$porta" "${sudo}nginx -t -q && ${sudo}systemctl reload nginx"; then
      ok=$((ok + 1))
    else
      warn "${D}: edge ${nome} NON aggiornato (il DNS lo esclude finché non risponde con la versione giusta)"
    fi
  done < <(edge_righe)
  rm -rf "$tmp"
  echo "  edge aggiornati: ${ok} su ${tot}" >&2
  [[ $ok -gt 0 ]]
}

edge_dns() {  # sul sito caricato (CDN=edge): record con controllo di salute su Scaleway, oppure i record da inserire
  local o4 o6 ips4 ips6 h z st
  o4="$(server_ip4)"; o6="$(server_ip6)"
  ips4="$(edge_righe | awk '$4 != "-" {print $4}' | paste -sd, -)"
  ips6="$(edge_righe | awk '$5 != "-" {print $5}' | paste -sd, -)"
  if scw_load 2>/dev/null; then read -r z st <<<"$(scw_dns_zona "$(dom_radice "$D")" 2>/dev/null || true)"; fi
  if [[ -z "${z:-}" ]]; then
    echo "  DNS da impostare (TTL 60): $(server_names) → A ${ips4//,/ } (edge), riserva ${o4}" >&2
    echo "  Con il DNS su Scaleway lo fa mcdx, con il controllo di salute: mcdx dns $(dom_radice "$D") scaleway" >&2
    return 0
  fi
  local changes; changes="$(python3 - "$z" "$(server_names)" "$D" "$o4" "$ips4" "$o6" "$ips6" <<'PYEOF'
import json, sys
zona, nomi, d, o4, ips4, o6, ips6 = sys.argv[1:8]
ch = []
for h in nomi.split():
    rel = "" if h == zona else h[: -len(zona) - 1]
    for typ, orig, ips in (("A", o4, ips4), ("AAAA", o6, ips6)):
        ch.append({"delete": {"id_fields": {"name": rel, "type": typ}}})
        if not orig: continue
        rec = {"name": rel, "type": typ, "data": orig, "ttl": 60, "priority": 0, "comment": "mcdx: edge, riserva il server"}
        if ips:
            rec["http_service_config"] = {"ips": ips.split(","), "url": "http://%s/.mcdx-salute" % h, "must_contain": "mcdx-ok " + d,
                                          "strategy": "all", "user_agent": "mcdx-salute"}
        ch.append({"add": {"records": [rec]}})
    ch.append({"delete": {"id_fields": {"name": rel, "type": "CNAME"}}})
print(json.dumps(ch))
PYEOF
)"
  if scw_dns_record "$z" "$changes"; then
    echo "  DNS Scaleway: $(server_names) → edge ${ips4//,/ } (controllo /.mcdx-salute), riserva ${o4}, TTL 60" >&2
  else
    warn "${D}: record DNS non aggiornati su Scaleway (mcdx dns $(dom_radice "$D") status)"
  fi
}

dom_radice() {  # dominio registrabile del nome (semplice: le ultime due parti, tre per i domini come .co.uk)
  local d="$1" p; p="$(awk -F. '{print NF}' <<<"$d")"
  if [[ "$d" =~ \.(co|com|org|net|gov|ac|edu)\.[a-z]{2}$ ]]; then echo "$d" | awk -F. '{print $(NF-2)"."$(NF-1)"."$NF}'
  elif [[ $p -ge 2 ]]; then echo "$d" | awk -F. '{print $(NF-1)"."$NF}'; else echo "$d"; fi
}

edge_tutti() {  # azione su ogni sito con CDN=edge: push | dns
  local f
  shopt -s nullglob
  for f in "$SITES_DIR"/*.conf; do
    ( load_site "$(basename "$f" .conf)"; [[ "${CDN:-server}" == edge ]] || exit 0
      log "${D}"; if [[ "$1" == dns ]]; then edge_dns; else edge_push; fi ) || true
  done
  shopt -u nullglob
}

cmd_edge() {  # mcdx edge add <nome> <utente@ip> [--port N] | remove <nome> | list | sync | key | cloud-init
  local sub="${1:-list}"; shift || true
  case "$sub" in
    key)
      edge_chiave; cat "${EDGE_KEY}.pub" ;;
    cloud-init)
      edge_chiave
      cat <<EOF
#cloud-config
# MCDX edge: VPS che serve la copia dei siti statici (generato da: mcdx edge cloud-init su $(hostname -f 2>/dev/null || hostname))
# Debian 12/13 o Ubuntu 22.04/24.04. Poi, sul server di produzione: mcdx edge add <nome> root@<ip>
disable_root: false
ssh_pwauth: false
users:
  - name: root
    ssh_authorized_keys:
      - $(cat "${EDGE_KEY}.pub")
package_update: true
packages: [nginx, rsync, ufw]
runcmd:
  - [ufw, allow, OpenSSH]
  - [ufw, allow, 80/tcp]
  - [ufw, allow, 443/tcp]
  - [ufw, --force, enable]
EOF
      ;;
    add)
      [[ $# -ge 2 ]] || die "Uso: mcdx edge add <nome> <root@ip> [--port 22]"
      local nome="${1,,}" dest="$2" porta=22; shift 2
      while [[ $# -gt 0 ]]; do case "$1" in --porta|--port) porta="${2:-}"; shift ;; *) die "Opzione sconosciuta: $1" ;; esac; shift; done
      [[ "$nome" =~ ^[a-z0-9][a-z0-9-]{0,30}$ ]] || die "Nome dell'edge: lettere minuscole, cifre e trattini."
      [[ "$dest" =~ ^[a-z_][a-z0-9_-]*@[A-Za-z0-9.:-]+$ ]] || die "Destinazione: utente@indirizzo (es. root@203.0.113.20)."
      [[ "$porta" =~ ^[0-9]+$ ]] || die "--port: un numero."
      edge_righe | awk '{print $1}' | grep -qx "$nome" && die "Edge ${nome} già presente (mcdx edge remove ${nome})."
      edge_chiave
      if ! edge_ssh "$dest" "$porta" true 2>/dev/null; then
        echo "Il server di produzione non entra ancora in ${dest}. Aggiungi questa chiave in /root/.ssh/authorized_keys dell'edge" >&2
        echo "(oppure crea l'edge con: mcdx edge cloud-init > edge.yaml):" >&2
        echo >&2; cat "${EDGE_KEY}.pub" >&2; echo >&2
        die "Poi riprova: mcdx edge add ${nome} ${dest}$([[ $porta == 22 ]] || echo " --port $porta")"
      fi
      log "Preparo l'edge ${nome} (${dest})"
      edge_prepara "$dest" "$porta" || die "Edge non preparato."
      local h="${dest#*@}" ip4 ip6
      if [[ "$h" =~ ^[0-9.]+$ ]]; then ip4="$h"; else ip4="$(dig +short A "$h" | head -1)"; fi
      ip6="$(edge_ssh "$dest" "$porta" "ip -6 addr show scope global 2>/dev/null | awk '/inet6/ {sub(/\/.*/, \"\", \$2); print \$2; exit}'" 2>/dev/null || true)"
      [[ "$ip4" =~ ^[0-9.]+$ ]] || die "Indirizzo IPv4 dell'edge sconosciuto."
      mkdir -p "$CONF_DIR"; echo "${nome} ${dest} ${porta} ${ip4} ${ip6:--}" >> "$EDGE_CONF"; chmod 600 "$EDGE_CONF"
      ensure_edge_hook
      log "Edge ${nome} aggiunto (${ip4}${ip6:+, ${ip6}})"
      edge_tutti push; edge_tutti dns
      echo "  Siti sugli edge: mcdx sites online <dominio> edge" >&2 ;;
    remove|rm)
      [[ $# -ge 1 ]] || die "Uso: mcdx edge remove <nome>"
      edge_righe | awk '{print $1}' | grep -qx "$1" || die "Edge ${1} non trovato (mcdx edge list)."
      sed -i "/^$1 /d" "$EDGE_CONF"
      edge_tutti dns
      log "Edge ${1} tolto: i DNS non lo indicano più (la copia sulla VPS resta finché non la spegni)" ;;
    list|"")
      edge_presenti || { echo "Nessun edge (mcdx edge add <nome> root@<ip>)"; return 0; }
      local nome dest porta ip4 ip6 r
      while read -r nome dest porta ip4 ip6; do
        if edge_ssh "$dest" "$porta" true 2>/dev/null; then r="raggiungibile"; else r="NON raggiungibile"; fi
        printf '  %-12s %-28s %-16s %s\n' "$nome" "$dest" "$ip4" "$r"
      done < <(edge_righe) ;;
    sync)
      edge_tutti push ;;
    *) die "Uso: mcdx edge add <nome> <root@ip> [--port N] | remove <nome> | list | sync | key | cloud-init" ;;
  esac
}

ensure_edge_hook() {  # certificati rinnovati → copiati sugli edge
  local h=/etc/letsencrypt/renewal-hooks/deploy/mcdx-edge
  [[ -d /etc/letsencrypt ]] || return 0
  mkdir -p "$(dirname "$h")"
  printf '#!/bin/sh\n# Gestito da mcdx: certificati rinnovati → sugli edge\n/usr/local/sbin/mcdx edge sync >/dev/null 2>&1 || true\n' > "$h"
  chmod 755 "$h"
}
