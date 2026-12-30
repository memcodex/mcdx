---
title: Hybrid shop
description: Static catalogue, dynamic cart and checkout with WooCommerce.
sidebar:
  order: 8
---

For WooCommerce sites: product pages are static and fast, cart and checkout stay dynamic,
on the same domain.

```bash
mcdx sites shop example.com ibrido
mcdx sites shop example.com status
mcdx sites shop example.com off
```

The default dynamic pages are cart, checkout and my account; change them with
`--pages carrello,cassa,il-mio-ordine`. On Cloudflare, the checkout gets a challenge and rate limits.

A plugin of the shop with its own REST API (e.g. a review or newsletter endpoint) is opened on the public domain with
`--rest tfa/v1` (several separated by commas); everything else under `/wp-json/` stays closed.

## Catalogue on Cloudflare Pages

```bash
mcdx sites cdn example.com cloudflare --nome-origine origin.example.com
```

The catalogue is served by Cloudflare Pages; a small `_worker.js` sends cart, checkout, search and the shop's API
to the server through the **origin name** (DNS record without proxy, its own certificate and a secret key, so only Pages can use it).
WordPress always sees the public name. The origin's zone must be on Cloudflare with SSL/TLS set to *Full (strict)*.
If the server is down, visitors get a courtesy page instead of an error.
