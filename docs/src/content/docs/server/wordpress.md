---
title: WordPress
description: Updates, file lock, cache and WP-CLI.
sidebar:
  order: 3
---

## Updates

WordPress automatic updates are **off** on purpose: an update never breaks a site while nobody is watching.

| Command | What it does |
| --- | --- |
| `mcdx wp-check --all` | available updates, without installing |
| `mcdx wp-update <domain> \| --all` | backup first, then core, plugins, themes, translations |
| `mcdx wp-autoupdate <domain> on` | automatic core security releases |

## Protection

| Command | What it does |
| --- | --- |
| `mcdx wp-lock <domain> on` | WordPress files cannot be changed (updates still work through `mcdx`) |
| `mcdx auth <domain> on` | password and noindex, for staging sites |
| `mcdx wp-password <domain> [user]` | new password for a user |

## Performance

| Command | What it does |
| --- | --- |
| `mcdx cache <domain> on` | pages in Cloudflare's cache, purged on every change |
| `mcdx cache <domain> local on` | page cache on the server (nginx), without Cloudflare |
| `mcdx wpcron <domain> on` | WordPress scheduled tasks from the system cron |
| `mcdx db optimize <domain>` | clean and compact the database |

## Anything else

```bash
mcdx wp example.com plugin list
```

runs any WP-CLI command as the site's user.
