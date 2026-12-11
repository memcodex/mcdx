---
title: Redirects
description: Redirects of pages and whole domains.
sidebar:
  order: 7
---

Redirects are written on Cloudflare (Bulk Redirects) when possible, and always on the server.

```bash
mcdx redirect example.com add /old/ /new/
mcdx redirect example.com add "/blog/*" "/news/*"
mcdx redirect example.com import redirects.csv
mcdx redirect example.com list
```

A whole domain:

```bash
mcdx redirect domain old-example.com example.com
```

`mcdx redirect sync` rewrites every redirect after a change of server or Cloudflare settings.
