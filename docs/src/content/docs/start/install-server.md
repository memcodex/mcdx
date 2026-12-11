---
title: Install on the server
description: Set up a VPS with MCDX.
sidebar:
  order: 2
---

**Requirements:** a VPS with Debian 12–13 or Ubuntu 22.04–24.04, root access, a domain (DNS on Cloudflare recommended).

```bash
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/install-stack.sh
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/mcdx
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

sudo STACK=lemp DOMAIN=server.example.com EMAIL=you@example.com bash install-stack.sh
sudo install -m 700 mcdx /usr/local/sbin/mcdx
```

Your first WordPress site:

```bash
sudo mcdx wordpress example.com --admin-email you@example.com
```
