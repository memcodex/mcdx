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

Un plugin del negozio con una sua API REST (es. recensioni o newsletter) si apre sul dominio pubblico con
`--rest tfa/v1` (più di uno separati da virgola); il resto di `/wp-json/` resta chiuso.

## Catalogo su Cloudflare Pages

```bash
mcdx sites cdn esempio.it cloudflare --nome-origine origine.esempio.it
```

Il catalogo lo serve Cloudflare Pages; un piccolo `_worker.js` gira carrello, cassa, ricerca e API del negozio al server
tramite il **nome di origine** (record DNS senza proxy, certificato proprio e una chiave segreta, così lo usa solo Pages).
WordPress vede sempre il nome pubblico. La zona del nome di origine deve stare su Cloudflare con SSL/TLS *Full (strict)*.
Se il server è giù, i visitatori vedono una pagina di cortesia invece di un errore.
