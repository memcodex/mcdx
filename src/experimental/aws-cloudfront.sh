# shellcheck shell=bash disable=SC2034   # variabili globali di mcdx (CDN, CDN_FQDN…) usate nel file principale
# Sperimentale: AWS S3 + CloudFront (mcdx sites cdn <dominio> s3 --cloudfront ID)
# Parte di MCDX JAM Suite · Licenza MIT · funziona, ma è stato provato poco: usalo sapendolo.
# Nel file distribuito (build.sh) è incorporato in mcdx; dal repository lo carica src/mcdx.

s3_aws() {  # aws con le chiavi del profilo, senza endpoint (servizi AWS: CloudFront)
  AWS_ACCESS_KEY_ID="$S3_ACCESS_KEY" AWS_SECRET_ACCESS_KEY="$S3_SECRET_KEY" AWS_DEFAULT_REGION=us-east-1 \
  AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null AWS_EC2_METADATA_DISABLED=true aws "$@"
}

cloudfront_svuota() {  # sul sito caricato (CDN=s3, S3_PURGE=cloudfront)
  s3_aws cloudfront create-invalidation --distribution-id "$S3_DIST" --paths '/*' >/dev/null \
    || { warn "${D}: cache di CloudFront non svuotata (pagine vecchie fino a 5 minuti): permesso cloudfront:CreateInvalidation?"; return 1; }
}

cloudfront_dominio() {  # $1 distribuzione → dominio *.cloudfront.net (vuoto se non si legge)
  s3_aws cloudfront get-distribution --id "$1" --query 'Distribution.DomainName' --output text 2>/dev/null || true
}
