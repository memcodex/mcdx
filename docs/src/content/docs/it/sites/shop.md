---
title: Negozio ibrido
description: Catalogo statico, carrello e cassa dinamici con WooCommerce.
sidebar:
  order: 8
---

Per i siti WooCommerce: le pagine dei prodotti sono statiche e veloci, carrello e cassa restano dinamici,
sullo stesso dominio.

```bash
mcdx sites shop esempio.it ibrido
mcdx sites shop esempio.it status
mcdx sites shop esempio.it off
```

Le pagine dinamiche predefinite sono carrello, cassa e il mio account; si cambiano con
`--pages carrello,cassa,il-mio-ordine`. Su Cloudflare, la cassa ha una verifica e limiti di richieste.
