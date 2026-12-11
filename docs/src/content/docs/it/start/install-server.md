---
title: Installazione sul server
description: Preparare un VPS con MCDX Server.
sidebar:
  order: 2
---

**Serve:** un VPS con Debian 12–13 o Ubuntu 22.04–24.04, accesso root, un dominio.
Meglio con il DNS su Cloudflare: così MCDX imposta da solo record, cache e accessi.

## Strada A: a mano

```bash
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/install-stack.sh
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/mcdx
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

sudo STACK=lemp DOMAIN=server.esempio.it EMAIL=tu@esempio.it bash install-stack.sh
sudo install -m 700 mcdx /usr/local/sbin/mcdx
```

`install-stack.sh` installa nginx (`STACK=lemp`) o Apache (`STACK=lamp`), PHP-FPM, MariaDB, Let's Encrypt,
firewall, fail2ban e la sincronizzazione dell'orologio.

## Strada B: cloud-init (pronto al primo avvio)

Dal tuo computer generi una configurazione con la tua chiave SSH e la incolli nel campo
«cloud-init» o «user data» del provider (Hetzner, Scaleway, DigitalOcean, OVHcloud, AWS…):

```bash
mcdx server cloud-init --domain server.esempio.it --email tu@esempio.it -o user-data.yaml
```

Dopo 5–15 minuti il server è pronto: `mcdx server add prod mcdx@<ip> --wait`.

## Profilo del server

| Profilo | Per |
| --- | --- |
| `standard` | server normali (predefinito) |
| `prova` | piccoli server di prova con pochi siti |

Si cambia con `mcdx profile standard|prova`; `mcdx profile` mostra RAM e siti.

## Il primo sito WordPress

```bash
sudo mcdx wordpress esempio.it --admin-email tu@esempio.it
```

Ogni sito ha il suo utente di sistema, il suo pool PHP-FPM, `open_basedir`, database e certificato Let's Encrypt.
