---
title: Installazione sul server
description: Preparare un VPS con MCDX.
sidebar:
  order: 2
---

**Serve:** un VPS con Debian 12–13 o Ubuntu 22.04–24.04, accesso root, un dominio (meglio con DNS su Cloudflare).

```bash
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/install-stack.sh
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/mcdx
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

sudo STACK=lemp DOMAIN=server.esempio.it EMAIL=tu@esempio.it bash install-stack.sh
sudo install -m 700 mcdx /usr/local/sbin/mcdx
```

Il primo sito WordPress:

```bash
sudo mcdx wordpress esempio.it --admin-email tu@esempio.it
```
