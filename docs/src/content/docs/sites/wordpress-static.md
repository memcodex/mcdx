---
title: WordPress → static
description: The CMS on a subdomain, the public site in HTML.
sidebar:
  order: 2
---

## New site

```bash
mcdx sites create example.com --admin-email you@example.com
```

WordPress goes on `cms.example.com`, the static copy on `example.com`.

## Existing WordPress

```bash
mcdx sites convert example.com
mcdx sites revert example.com      # back to a normal WordPress
```

Before converting, `mcdx sites audit example.com` lists fonts, services and commercial plugins that need attention.

## Publishing

Every change in WordPress republishes the static copy after a short pause.

| Command | What it does |
| --- | --- |
| `mcdx sites publish <domain>` | publish now |
| `mcdx sites status <domain>` | last publication and where the site is online |
| `mcdx sites rollback <domain>` | back to the previous version |
| `mcdx sites auto <domain> on\|off` | automatic publishing |

## Extras

| Command | What it does |
| --- | --- |
| `mcdx sites search <domain> on` | search with Pagefind |
| `mcdx sites stats <domain> on` | clicks on phone, WhatsApp and email, without cookies |
| `mcdx sites noindex <domain> on` | test site out of search engines |
| `mcdx sites seo <domain>` | SEO table of all pages |
