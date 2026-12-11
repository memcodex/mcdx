#!/usr/bin/env bash
# =============================================================================
#  install-stack.sh — LEMP o LAMP di produzione per VPS, tarato sulla RAM del server
#  Parte di MCDX Server – https://mcdx.dev · Licenza MIT
#  Per: Debian 12-13 / Ubuntu 22.04-24.04
#
#  Uso:
#    sudo STACK=lemp DOMAIN=example.com EMAIL=admin@example.com ./install-stack.sh
#
#  Variabili:
#    STACK      lemp (default, consigliato) | lamp (Apache event + PHP-FPM)
#    DOMAIN     dominio principale (obbligatorio). Viene servito anche www.DOMAIN, se non è un sottodominio (WWW=0|1 per scegliere)
#    EMAIL      se impostata e il DNS punta già al server, ottiene HTTPS con Let's Encrypt
#    DB_NAME    default: derivato dal dominio
#    DB_USER    default: derivato dal dominio
#    SWAP_SIZE  default: 1G (0 per non creare swap)
#    PROFILE    standard | prova (server piccolo per pochi siti, es. Scaleway Stardust).
#               Se non indicato: prova con meno di 1,5 GB di RAM, altrimenti standard
#    PHP_VERSION versione PHP principale, default 8.3
#    PHP_EXTRA  versioni aggiuntive da installare subito, es. "7.4 8.1"
#               (si possono aggiungere anche dopo: mcdx create --php 7.4)
# =============================================================================
set -euo pipefail

STACK="${STACK:-lemp}"
DOMAIN="${DOMAIN:-}"
EMAIL="${EMAIL:-}"
SWAP_SIZE="${SWAP_SIZE:-1G}"
PROFILE="${PROFILE:-}"
PHP_VERSION="${PHP_VERSION:-8.3}"
PHP_EXTRA="${PHP_EXTRA:-}"
SLUG="$(echo "${DOMAIN}" | tr -c 'a-zA-Z0-9\n' '_' | cut -c1-16)"
DB_NAME="${DB_NAME:-${SLUG}_db}"
DB_USER="${DB_USER:-${SLUG}_u}"
DB_PASS="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)"
WEBROOT="/var/www/${DOMAIN}"
CRED_FILE="/root/stack-credentials.txt"
# www. solo per un dominio principale (example.com), non per un sottodominio (prod.example.com); WWW=0|1 per forzare
if [[ -z "${WWW:-}" ]]; then [[ "$(tr -cd . <<<"$DOMAIN" | wc -c)" -ge 2 ]] && WWW=0 || WWW=1; fi
ALIAS=""; CERT_DOMS=(-d "$DOMAIN"); [[ "$WWW" == 1 ]] && { ALIAS="www.${DOMAIN}"; CERT_DOMS+=(-d "www.${DOMAIN}"); }

log()  { echo -e "\n\033[1;32m==> $*\033[0m"; }
warn() { echo -e "\033[1;33m[!] $*\033[0m"; }
die()  { echo -e "\033[1;31m[x] $*\033[0m" >&2; exit 1; }
[[ "$PROFILE" == test ]] && PROFILE=prova
[[ -z "$PROFILE" || "$PROFILE" =~ ^(prova|standard|stardust)$ ]] || die "PROFILE deve essere test (o prova) o standard"

# ----------------------------------------------------------------- controlli
[[ $EUID -eq 0 ]] || die "Esegui lo script come root (sudo)."
[[ -n "$DOMAIN" ]] || die "Imposta DOMAIN, es: DOMAIN=example.com"
[[ "$STACK" == "lemp" || "$STACK" == "lamp" ]] || die "STACK deve essere 'lemp' o 'lamp'."
grep -qiE 'debian|ubuntu' /etc/os-release || die "Supportati solo Debian e Ubuntu."
for v in $PHP_VERSION $PHP_EXTRA; do
  [[ "$v" =~ ^[5-8]\.[0-9]$ ]] || die "Versione PHP non valida: '$v' (es. 7.4, 8.3)"
done

export DEBIAN_FRONTEND=noninteractive

# ----------------------------------------------------------------- sistema
log "Aggiornamento del sistema e pacchetti di base"
apt-get update -y
apt-get upgrade -y
apt-get install -y curl ca-certificates openssl gnupg ufw fail2ban \
  unattended-upgrades apt-listchanges unzip htop acl rsync cron bind9-dnsutils wget
# orologio sincronizzato (secondo fattore di Authelia, certificati, log): alcune immagini VPS non lo hanno
command -v chronyd >/dev/null || apt-get install -y systemd-timesyncd || true
timedatectl set-ntp true || true

# Aggiornamenti di sicurezza automatici
dpkg-reconfigure -f noninteractive unattended-upgrades

# Fuso orario
timedatectl set-timezone Europe/Rome || true

# ----------------------------------------------------------------- swap
if [[ "$SWAP_SIZE" != "0" ]] && ! swapon --show | grep -q '/swapfile'; then
  log "Creazione swap da ${SWAP_SIZE}"
  fallocate -l "$SWAP_SIZE" /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=1024
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
cat > /etc/sysctl.d/99-lowmem.conf <<'EOF'
vm.swappiness = 10
vm.vfs_cache_pressure = 50
EOF
sysctl --system >/dev/null

# ----------------------------------------------------------------- MariaDB
log "Installazione MariaDB"
apt-get install -y mariadb-server mariadb-client

# Cache e connessioni in base alla RAM del server
MEM_MB=$(( $(awk '/MemTotal/{print $2}' /proc/meminfo) / 1024 ))
if   (( MEM_MB <= 1300 )); then BUF=128M; CONN=40
elif (( MEM_MB <= 2600 )); then BUF=256M; CONN=60
elif (( MEM_MB <= 4600 )); then BUF=512M; CONN=80
else                            BUF=1G;   CONN=120; fi
log "MariaDB: cache ${BUF} per ${MEM_MB} MB di RAM"
if [[ -z "$PROFILE" ]]; then
  if (( MEM_MB < 1500 )); then PROFILE=prova; else PROFILE=standard; fi
fi
[[ "$PROFILE" == stardust ]] && PROFILE=prova
[[ "$PROFILE" == prova || "$PROFILE" == standard ]] || die "PROFILE deve essere prova o standard"

mkdir -p /var/log/mysql; chown mysql:adm /var/log/mysql 2>/dev/null || true
cat > /etc/mysql/mariadb.conf.d/99-lowmem.cnf <<EOF
# Tuning automatico per ${MEM_MB} MB di RAM (dopo un cambio di piano: mcdx tune)
[mysqld]
bind-address            = 127.0.0.1
skip-name-resolve
performance_schema      = OFF
max_connections         = ${CONN}
innodb_buffer_pool_size = ${BUF}
innodb_log_buffer_size  = 8M
innodb_flush_method     = O_DIRECT
innodb_flush_log_at_trx_commit = 2
key_buffer_size         = 8M
tmp_table_size          = 16M
max_heap_table_size     = 16M
table_open_cache        = 400
thread_cache_size       = 8
sort_buffer_size        = 1M
join_buffer_size        = 1M

# Query lente (oltre 2 secondi): per capire quale plugin rallenta un sito
slow_query_log          = 1
slow_query_log_file     = /var/log/mysql/mariadb-slow.log
long_query_time         = 2
EOF
systemctl restart mariadb
systemctl enable mariadb

# Equivalente non interattivo di mysql_secure_installation
# (su Debian/Ubuntu root usa già l'autenticazione via unix_socket)
mysql <<SQL
DELETE FROM mysql.global_priv WHERE User='';
DELETE FROM mysql.global_priv WHERE User='root' AND Host NOT IN ('localhost','127.0.0.1','::1');
DROP DATABASE IF EXISTS test;
DELETE FROM mysql.db WHERE Db='test' OR Db='test\\_%';
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
ALTER USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';
FLUSH PRIVILEGES;
SQL

# ----------------------------------------------------------------- PHP-FPM
# Repository di Ondřej Surý: più versioni PHP affiancate, una per sito se serve
log "Repository PHP multi-versione (Ondřej Surý)"
# shellcheck disable=SC1091
. /etc/os-release
if ! grep -rqsE 'sury|ondrej' /etc/apt/sources.list /etc/apt/sources.list.d/; then
  if [[ "$ID" == ubuntu ]]; then
    apt-get install -y software-properties-common
    add-apt-repository -y ppa:ondrej/php
  else
    curl -fsSL -o /tmp/debsuryorg-archive-keyring.deb https://packages.sury.org/debsuryorg-archive-keyring.deb
    dpkg -i /tmp/debsuryorg-archive-keyring.deb
    echo "deb [signed-by=/usr/share/keyrings/debsuryorg-archive-keyring.gpg] https://packages.sury.org/php/ ${VERSION_CODENAME} main" \
      > /etc/apt/sources.list.d/php-sury.list
  fi
  apt-get update -y
fi

install_php() {  # $1 = versione, $2 = MB di OPcache
  local v="$1" p pkgs=()
  apt-cache show "php${v}-fpm" >/dev/null 2>&1 || die "PHP ${v} non disponibile per questo sistema."
  log "Installazione PHP ${v}"
  for p in fpm cli mysql curl gd mbstring xml zip intl bcmath imagick opcache json; do
    # solo i pacchetti installabili per quella versione: json è dentro PHP dalla 8.0 e il repository
    # di Ondřej Surý lo elenca solo come pacchetto «virtuale» (apt-cache show lo trova, apt-get no)
    [[ "$p" == json && "${v%%.*}" -ge 8 ]] && continue
    [[ "$(apt-cache policy "php${v}-${p}" 2>/dev/null | awk '/Candidate:/ {print $2}')" =~ ^[0-9] ]] && pkgs+=("php${v}-${p}")
  done
  apt-get install -y "${pkgs[@]}"

  # Pool di serie: ondemand libera RAM quando il sito è inattivo
  sed -i \
    -e 's/^pm = .*/pm = ondemand/' \
    -e 's/^pm.max_children = .*/pm.max_children = 6/' \
    -e 's/^;*pm.process_idle_timeout = .*/pm.process_idle_timeout = 10s/' \
    -e 's/^;*pm.max_requests = .*/pm.max_requests = 500/' \
    "/etc/php/${v}/fpm/pool.d/www.conf"

  cat > "/etc/php/${v}/fpm/conf.d/99-production.ini" <<EOF
expose_php = Off
memory_limit = 128M
upload_max_filesize = 32M
post_max_size = 34M
max_execution_time = 60
max_input_vars = 3000
date.timezone = Europe/Rome

opcache.enable = 1
opcache.memory_consumption = $2
opcache.interned_strings_buffer = 8
opcache.max_accelerated_files = 10000
opcache.validate_timestamps = 1
opcache.revalidate_freq = 60
EOF
  systemctl enable "php${v}-fpm"
  systemctl restart "php${v}-fpm"
}

install_php "$PHP_VERSION" 64
for v in $PHP_EXTRA; do
  [[ "$v" == "$PHP_VERSION" ]] || install_php "$v" 32
done

# Il comando "php" da terminale usa la versione principale
update-alternatives --set php "/usr/bin/php${PHP_VERSION}"

PHP_VER="$PHP_VERSION"
PHP_SOCK="/run/php/php${PHP_VER}-fpm.sock"

# ----------------------------------------------------------------- webroot
mkdir -p "$WEBROOT"
if [[ ! -f "$WEBROOT/index.php" && ! -f "$WEBROOT/index.html" ]]; then
  echo "<?php echo 'Server pronto: ' . php_uname('n');" > "$WEBROOT/index.php"
fi
chown -R www-data:www-data "$WEBROOT"
find "$WEBROOT" -type d -exec chmod 755 {} \;
find "$WEBROOT" -type f -exec chmod 644 {} \;

# ----------------------------------------------------------------- web server
if [[ "$STACK" == "lemp" ]]; then
  log "Installazione e configurazione Nginx"
  apt-get install -y nginx

  # le stesse direttive attive in nginx.conf (Debian e Ubuntu hanno gzip on e keepalive_timeout 65):
  # restano solo in 00-tuning.conf, altrimenti nginx si ferma con «directive is duplicate»
  sed -i -E 's/^([[:space:]]*)((gzip|gzip_[a-z_]+|server_tokens|keepalive_timeout|client_max_body_size)[[:space:]])/\1# (mcdx: vedi conf.d\/00-tuning.conf) \2/' /etc/nginx/nginx.conf
  cat > /etc/nginx/conf.d/00-tuning.conf <<'EOF'
server_tokens off;
client_max_body_size 34M;
keepalive_timeout 15;

gzip on;
gzip_comp_level 5;
gzip_min_length 256;
gzip_proxied any;
gzip_vary on;
gzip_types text/plain text/css application/json application/javascript
           text/xml application/xml application/rss+xml image/svg+xml;
EOF

  cat > "/etc/nginx/sites-available/${DOMAIN}" <<EOF
server {
    listen 80;
$( [[ -e /proc/net/if_inet6 ]] && echo "    listen [::]:80;" )
    server_name ${DOMAIN}${ALIAS:+ ${ALIAS}};
    root ${WEBROOT};
    index index.php index.html;

    access_log /var/log/nginx/${DOMAIN}.access.log;
    error_log  /var/log/nginx/${DOMAIN}.error.log;

    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location / {
        try_files \$uri \$uri/ /index.php?\$args;
    }

    location ~ \.php\$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:${PHP_SOCK};
    }

    location ~* \.(css|js|jpg|jpeg|png|gif|webp|avif|svg|ico|woff2?)\$ {
        expires 30d;
        access_log off;
    }

    location ~ /\.(?!well-known) { deny all; }
    location = /xmlrpc.php       { deny all; }
}
EOF
  ln -sf "/etc/nginx/sites-available/${DOMAIN}" "/etc/nginx/sites-enabled/${DOMAIN}"
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
  systemctl enable nginx
  CERTBOT_PLUGIN="python3-certbot-nginx"
  CERTBOT_FLAG="--nginx"

else
  log "Installazione e configurazione Apache (MPM event + PHP-FPM)"
  apt-get install -y apache2
  a2dismod -q mpm_prefork "php${PHP_VER}" 2>/dev/null || true
  a2enmod -q mpm_event proxy_fcgi setenvif rewrite headers expires deflate http2 ssl
  a2enconf -q "php${PHP_VER}-fpm"

  cat > /etc/apache2/conf-available/zz-lowmem.conf <<'EOF'
ServerTokens Prod
ServerSignature Off
KeepAlive On
KeepAliveTimeout 5
<IfModule mpm_event_module>
    StartServers            1
    ServerLimit             2
    ThreadsPerChild         25
    MaxRequestWorkers       50
    MinSpareThreads         10
    MaxSpareThreads         35
    MaxConnectionsPerChild  1000
</IfModule>
EOF
  a2enconf -q zz-lowmem

  cat > "/etc/apache2/sites-available/${DOMAIN}.conf" <<EOF
<VirtualHost *:80>
    ServerName ${DOMAIN}
$( [[ -n "$ALIAS" ]] && echo "    ServerAlias ${ALIAS}" )
    DocumentRoot ${WEBROOT}
    Protocols h2 http/1.1

    <Directory ${WEBROOT}>
        AllowOverride All
        Require all granted
        Options -Indexes +FollowSymLinks
    </Directory>

    Header always set X-Content-Type-Options "nosniff"
    Header always set X-Frame-Options "SAMEORIGIN"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"

    <Files xmlrpc.php>
        Require all denied
    </Files>

    ErrorLog \${APACHE_LOG_DIR}/${DOMAIN}_error.log
    CustomLog \${APACHE_LOG_DIR}/${DOMAIN}_access.log combined
</VirtualHost>
EOF
  a2dissite -q 000-default 2>/dev/null || true
  a2ensite -q "${DOMAIN}.conf"
  apache2ctl configtest
  systemctl restart apache2
  systemctl enable apache2
  CERTBOT_PLUGIN="python3-certbot-apache"
  CERTBOT_FLAG="--apache"
fi

# ----------------------------------------------------------------- firewall
log "Configurazione firewall (UFW)"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# ----------------------------------------------------------------- IP reale dietro Cloudflare
# Senza questo, con il proxy Cloudflare attivo log, WordPress e fail2ban
# vedrebbero solo gli IP di Cloudflare (e fail2ban bannerebbe quelli).
log "IP reale dei visitatori dietro Cloudflare"
CF_V4="$(curl -fsSL https://www.cloudflare.com/ips-v4 || true)"
CF_V6="$(curl -fsSL https://www.cloudflare.com/ips-v6 || true)"
if [[ -n "$CF_V4" ]]; then
  if [[ "$STACK" == "lemp" ]]; then
    {
      echo "# Range Cloudflare — generato da install-stack.sh"
      for ip in $CF_V4 $CF_V6; do echo "set_real_ip_from ${ip};"; done
      echo "real_ip_header CF-Connecting-IP;"
    } > /etc/nginx/conf.d/cloudflare-realip.conf
    nginx -t && systemctl reload nginx
  else
    a2enmod -q remoteip
    {
      echo "# Range Cloudflare — generato da install-stack.sh"
      echo "RemoteIPHeader CF-Connecting-IP"
      for ip in $CF_V4 $CF_V6; do echo "RemoteIPTrustedProxy ${ip}"; done
      # %a = IP reale del client (dopo remoteip)
      echo 'LogFormat "%a %l %u %t \"%r\" %>s %O \"%{Referer}i\" \"%{User-Agent}i\"" combined'
    } > /etc/apache2/conf-available/cloudflare-realip.conf
    a2enconf -q cloudflare-realip
    apache2ctl configtest && systemctl reload apache2
  fi
else
  warn "Range Cloudflare non scaricati: IP reale non configurato."
fi

# ----------------------------------------------------------------- fail2ban
log "Configurazione fail2ban (SSH + login WordPress)"

# Login WordPress fallito = POST a wp-login.php con risposta 200
# (un login riuscito risponde 302). Anche xmlrpc.php è un bersaglio classico.
cat > /etc/fail2ban/filter.d/wordpress-login.conf <<'EOF'
[Definition]
failregex = ^<HOST> \S+ \S+ .*"POST /wp-login\.php[^"]*" 200 
            ^<HOST> \S+ \S+ .*"(?:GET|POST) /xmlrpc\.php[^"]*" 
ignoreregex =
EOF

if [[ "$STACK" == "lemp" ]]; then
  WEB_LOGS="/var/log/nginx/*access.log"
else
  WEB_LOGS="/var/log/apache2/*access.log"
fi

cat > /etc/fail2ban/jail.local <<EOF
[DEFAULT]
bantime  = 1h
findtime = 10m
maxretry = 5
backend  = systemd
ignoreip = 127.0.0.1/8 ::1
# Chi viene bannato più volte resta fuori sempre più a lungo (fino a 1 settimana)
bantime.increment = true
bantime.maxtime   = 1w

[sshd]
enabled = true

[wordpress-login]
enabled  = true
backend  = auto
filter   = wordpress-login
port     = http,https
logpath  = ${WEB_LOGS}
maxretry = 5
findtime = 10m
EOF
systemctl restart fail2ban
systemctl enable fail2ban

# ----------------------------------------------------------------- HTTPS
apt-get install -y certbot "$CERTBOT_PLUGIN"
if [[ -n "$EMAIL" ]]; then
  log "Richiesta certificato Let's Encrypt"
  if certbot "$CERTBOT_FLAG" "${CERT_DOMS[@]}" \
       --non-interactive --agree-tos -m "$EMAIL" --redirect; then
    log "HTTPS attivo"
  else
    warn "Certificato non ottenuto: verifica che il DNS di ${DOMAIN}${ALIAS:+ e ${ALIAS}} punti a questo server."
    warn "Poi esegui: certbot ${CERTBOT_FLAG} ${CERT_DOMS[*]}"
  fi
else
  warn "EMAIL non impostata: HTTPS saltato. Quando il DNS è pronto: certbot ${CERTBOT_FLAG} ${CERT_DOMS[*]}"
fi

# ----------------------------------------------------------------- profilo per mcdx
mkdir -p /etc/mcdx; touch /etc/mcdx/mcdx.conf; chmod 600 /etc/mcdx/mcdx.conf
if grep -q '^PROFILE=' /etc/mcdx/mcdx.conf; then sed -i "s/^PROFILE=.*/PROFILE=${PROFILE}/" /etc/mcdx/mcdx.conf
else echo "PROFILE=${PROFILE}" >> /etc/mcdx/mcdx.conf; fi
# l'email di Let's Encrypt vale anche per i siti creati poi con mcdx
if [[ -n "${EMAIL:-}" ]] && ! grep -q '^EMAIL=' /etc/mcdx/mcdx.conf; then echo "EMAIL=${EMAIL}" >> /etc/mcdx/mcdx.conf; fi
if [[ "$PROFILE" == prova ]]; then
  log "Profilo prova: pochi siti con PHP (5), monitoraggio remoto senza agente (mcdx bleemeo urls)"
else
  log "Profilo standard"
fi

# ----------------------------------------------------------------- riepilogo
umask 077
cat > "$CRED_FILE" <<EOF
Stack:     ${STACK} (profilo ${PROFILE})
Dominio:   ${DOMAIN}
Webroot:   ${WEBROOT}
PHP:       ${PHP_VER} (FPM socket ${PHP_SOCK})
Database:  ${DB_NAME}
DB user:   ${DB_USER}
DB pass:   ${DB_PASS}
DB host:   localhost
EOF

log "Installazione completata"
cat "$CRED_FILE"
echo
echo "Credenziali salvate in ${CRED_FILE} (leggibile solo da root)."
free -h
