---
title: Install on the server
description: Set up a VPS with MCDX Server.
sidebar:
  order: 2
---

**Requirements:** a VPS with Debian 12–13 or Ubuntu 22.04–24.04, root access, a domain.
DNS on Cloudflare is recommended: MCDX can then set records, cache and access for you.

## Option A: by hand

```bash
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/install-stack.sh
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/mcdx
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

sudo STACK=lemp DOMAIN=server.example.com EMAIL=you@example.com bash install-stack.sh
sudo install -m 700 mcdx /usr/local/sbin/mcdx
```

`install-stack.sh` installs nginx (`STACK=lemp`) or Apache (`STACK=lamp`), PHP-FPM, MariaDB, Let's Encrypt,
firewall, fail2ban and time synchronisation.

## Option B: cloud-init (ready at first boot)

From your computer, generate a configuration with your SSH key and paste it in your provider's
«cloud-init» or «user data» field (Hetzner, Scaleway, DigitalOcean, OVHcloud, AWS…):

```bash
mcdx server cloud-init --domain server.example.com --email you@example.com -o user-data.yaml
```

After 5–15 minutes the server is ready: `mcdx server add prod mcdx@<ip> --wait`.

## Server profile

| Profile | For |
| --- | --- |
| `standard` | normal servers (default) |
| `prova` | small test servers with few sites |

Change it with `mcdx profile standard|prova`; `mcdx profile` shows RAM and sites.

## Your first WordPress site

```bash
sudo mcdx wordpress example.com --admin-email you@example.com
```

Every site gets its own system user, PHP-FPM pool, `open_basedir`, database and Let's Encrypt certificate.
