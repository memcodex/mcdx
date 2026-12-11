---
title: Redirect
description: Redirect di pagine e di interi domini.
sidebar:
  order: 7
---

I redirect si scrivono su Cloudflare (Bulk Redirects) quando è possibile, e sempre sul server.

```bash
mcdx redirect esempio.it add /vecchia/ /nuova/
mcdx redirect esempio.it add "/blog/*" "/notizie/*"
mcdx redirect esempio.it import redirect.csv
mcdx redirect esempio.it list
```

Un dominio intero:

```bash
mcdx redirect domain vecchio-esempio.it esempio.it
```

`mcdx redirect sync` riscrive tutti i redirect dopo un cambio di server o delle impostazioni di Cloudflare.
