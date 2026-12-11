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
