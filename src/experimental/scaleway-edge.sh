# shellcheck shell=bash disable=SC2034   # variabili globali di mcdx (CDN, CDN_FQDN…) usate nel file principale
# Sperimentale: Scaleway Object Storage + Edge Services per i siti statici (mcdx sites cdn <dominio> scaleway).
# Chiavi e API di Scaleway (scw_load, scw_api, scw_s3) restano in mcdx: servono anche ai moduli e al DNS
# Parte di MCDX JAM Suite · Licenza MIT · funziona, ma è stato provato poco: usalo sapendolo.
# Nel file distribuito (build.sh) è incorporato in mcdx; dal repository lo carica src/mcdx.

scw_bucket_setup() {  # $1 bucket: lo crea se manca e attiva la funzione "sito web"
  if ! scw_s3 s3api head-bucket --bucket "$1" >/dev/null 2>&1; then
    scw_s3 s3api create-bucket --bucket "$1" --create-bucket-configuration "LocationConstraint=${SCW_REGION}" >/dev/null || die "Bucket ${1} non creato (nome già usato da altri? i nomi sono unici in tutta Scaleway)."
    echo "  bucket ${1} creato (${SCW_REGION})" >&2
  fi
  scw_s3 s3api put-bucket-website --bucket "$1" \
    --website-configuration '{"IndexDocument":{"Suffix":"index.html"},"ErrorDocument":{"Key":"404.html"}}' \
    || die "Funzione sito web non attivata sul bucket ${1}."
}

scw_pipeline_create() {  # $1 bucket, $2 nome a dominio → stampa "ID_PIPELINE FQDN_PREDEFINITO"
  local p b c t d fq
  p="$(scw_api POST "${SCW_ES}/pipelines" "{\"project_id\":\"${SCW_PROJECT}\",\"name\":\"mcdx-${2//./-}\",\"description\":\"mcdx: ${2}\"}")" || return 1
  p="$(jget "$p" 'd["id"]')"
  b="$(scw_api POST "${SCW_ES}/pipelines/${p}/backend-stages" "{\"scaleway_s3\":{\"bucket_name\":\"$1\",\"bucket_region\":\"${SCW_REGION}\",\"is_website\":true}}")" || return 1
  c="$(scw_api POST "${SCW_ES}/pipelines/${p}/cache-stages" "{\"fallback_ttl\":\"3600s\",\"backend_stage_id\":\"$(jget "$b" 'd["id"]')\"}")" || return 1
  t="$(scw_api POST "${SCW_ES}/pipelines/${p}/tls-stages" "{\"managed_certificate\":true,\"cache_stage_id\":\"$(jget "$c" 'd["id"]')\"}")" || return 1
  d="$(scw_api POST "${SCW_ES}/pipelines/${p}/dns-stages" "{\"fqdns\":[\"$2\"],\"tls_stage_id\":\"$(jget "$t" 'd["id"]')\"}")" || return 1
  scw_api POST "${SCW_ES}/pipelines/${p}/set-head-stage" "{\"add_new_head_stage\":{\"new_stage_id\":\"$(jget "$d" 'd["id"]')\"}}" >/dev/null || return 1
  fq="$(jget "$d" 'd.get("default_fqdn") or ""')"
  echo "$p ${fq:--}"
}

scw_pipeline_fqdn() {  # $1 pipeline → FQDN predefinito della sua prima fase DNS
  local r; r="$(scw_api GET "${SCW_ES}/pipelines/$1/dns-stages")" || return 1
  jget "$r" '(d.get("stages") or [{}])[0].get("default_fqdn") or ""'
}

scw_push() {  # sul sito statico caricato (CDN=scaleway): carica i file cambiati e svuota la cache
  scw_load || { warn "Chiavi Scaleway mancanti: mcdx scaleway setup"; return 1; }
  [[ -n "${SCW_BUCKET:-}" ]] || { warn "${D}: bucket Scaleway non impostato (mcdx sites cdn ${D} scaleway)"; return 1; }
  ensure_awscli
  s3_carica scw_s3 "$SCW_BUCKET" "${ROOT}/scaleway" 0 "${SCW_ACL:-}" || return 1
  if [[ -n "${SCW_PIPELINE:-}" ]]; then
    scw_api POST "${SCW_ES}/purge-requests" "{\"pipeline_id\":\"${SCW_PIPELINE}\",\"all\":true}" >/dev/null \
      || warn "${D}: cache di Edge Services non svuotata (le pagine vecchie restano visibili fino a un'ora)"
  fi
}

cdn_scaleway() {  # sul sito statico caricato; $1 nome servito, $2 bucket, $3 pipeline (vuoti: predefiniti)
  local host="$1" bucket="$2" pipe="$3"
  [[ "${SHOP:-0}" != 1 ]] || die "${D}: il negozio ibrido ha bisogno del server (carrello e cassa): resta su server + Cloudflare."
  scw_load || die "Chiavi Scaleway mancanti: mcdx scaleway setup"
  host="${host:-${CDN_HOST:-}}"; [[ -n "$host" ]] || { [[ "${WWW:-0}" == 1 ]] && host="www.${D}" || host="$D"; }
  [[ " $(server_names) " == *" ${host} "* ]] || die "--host ${host}: non è un nome del sito ($(server_names))."
  bucket="${bucket:-${SCW_BUCKET:-}}"
  if [[ -z "$bucket" ]]; then bucket="$(tr -c 'a-z0-9\n' - <<<"${D}")-sito"; bucket="${bucket:0:63}"; fi
  [[ "$bucket" =~ ^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$ ]] || die "Nome del bucket non valido: ${bucket}"
  ensure_awscli
  log "${D}: bucket ${bucket} ed Edge Services per ${host}"
  scw_bucket_setup "$bucket"
  pipe="${pipe:-${SCW_PIPELINE:-}}"
  local fq=""
  if [[ -z "$pipe" ]]; then
    local r; r="$(scw_pipeline_create "$bucket" "$host")" \
      || die "Pipeline Edge Services non creata. Serve un piano attivo (console Scaleway → Edge Services). In alternativa creala a mano e indica --pipeline ID."
    pipe="${r%% *}"; fq="${r#* }"; [[ "$fq" == - ]] && fq=""
    echo "  pipeline ${pipe} creata" >&2
  fi
  [[ -n "$fq" ]] || fq="$(scw_pipeline_fqdn "$pipe" 2>/dev/null || true)"
  CDN=scaleway; SCW_BUCKET="$bucket"; SCW_PIPELINE="$pipe"; CDN_HOST="$host"; CDN_FQDN="$fq"
  save_site
  cdn_after_switch
  rm -rf "${ROOT:?}/scaleway"   # primo caricamento completo: il bucket potrebbe essere vuoto o diverso
  scw_push || warn "Primo caricamento non riuscito: mcdx sites publish ${D}"
  if [[ -z "$fq" ]]; then
    warn "Indirizzo della pipeline non disponibile: lo trovi nella console (Edge Services → pipeline), poi: mcdx sites cdn ${D} scaleway"
  elif ! cdn_conferma_dns "https://${fq}/" scaleway; then
    :
  elif cf_unified_load 2>/dev/null; then
    CF_HDR="Cloudflare (${D}):" cf_engine apply dns,cache || warn "DNS incompleto: mcdx cloudflare zone ${D} --check"
  else
    echo "  DNS da impostare presso il tuo fornitore:" >&2
    echo "    ${host}  CNAME  ${fq}" >&2
    local h; for h in $(server_names); do [[ "$h" == "$host" ]] || echo "    ${h}  redirect 301 verso https://${host}" >&2; done
  fi
  log "${D}: servito da Scaleway (bucket ${bucket}, pipeline ${pipe})"
  echo "  Il certificato viene emesso quando ${host} punta alla pipeline. Prova intanto: https://${fq:-<indirizzo della pipeline>}/" >&2
  [[ "${FORMS:-0}" == 1 ]] && warn "Moduli: senza il proxy di Cloudflare l'invio passa dall'indirizzo workers.dev del servizio moduli."
}
