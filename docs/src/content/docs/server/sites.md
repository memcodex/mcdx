---
title: Sites
description: Create, copy, suspend and move sites.
sidebar:
  order: 2
---

## Create

| Command | Result |
| --- | --- |
| `mcdx create <domain> [--php 8.3] [--no-www]` | empty PHP site |
| `mcdx wordpress <domain> --admin-email E` | site with WordPress installed |
| `mcdx sites create <domain> --admin-email E` | WordPress on `cms.<domain>` + static copy |

`www` is added automatically for main domains and not for subdomains; change it with `mcdx www <domain> on|off`.

## Copies and staging

```bash
mcdx clone example.com staging.example.com      # password protected, out of search engines
mcdx promote staging.example.com example.com    # code back to production (database excluded)
```

Add `--db` to `promote` to copy the database too.

A WordPress copy sends **no email**: orders, sign-ups, password resets and forms stay in *Tools → Email bloccate*, so a
staging shop never writes to real customers. `--mail` on `clone` keeps email on. For any WordPress in development:

```bash
mcdx mail-stop dev.example.com on                    # nothing leaves
mcdx mail-stop dev.example.com on --to you@studio.it # everything goes to you, real recipient in the subject
mcdx mail-stop dev.example.com off                   # email back on
```

## Daily operations

| Command | What it does |
| --- | --- |
| `mcdx suspend <domain>` · `mcdx resume <domain>` | 503 page / back online, data untouched |
| `mcdx delete <domain>` | delete, with a final archive in `/root/site-archives` |
| `mcdx delete <domain> --later 24h` | suspend now and delete when the time is up (timer every 10 minutes); `mcdx delete <domain> --cancel` undoes it |
| `mcdx ssl <domain>` | retry the HTTPS certificate |
| `mcdx ssl status [<domain>]` | certificates: issuer, names covered and missing, expiry, automatic renewal |
| `mcdx sites switch-cms <domain> <new-cms>` | the public site moves to another CMS (e.g. the copy you worked on) and is republished from it; the old CMS stays untouched |
| `mcdx php <domain> 8.3` | change PHP version |
| `mcdx php <domain> set memory_limit=512M` | per-site `php.ini` |
| `mcdx perms <domain>` | fix owners and permissions |

When a certificate is refused, `mcdx ssl` says why with the site's real answer. During the check the name goes without
Cloudflare's proxy (then turns orange again); after a server error it does not retry, so Let's Encrypt's limit of
5 failed checks per hour is not hit. A stray `AAAA` record or a `CNAME` elsewhere is reported.

## Import from another host

```bash
mcdx import example.com --ssh user@old-host:/var/www/site
mcdx import example.com --ftp ftp://user@old-host/public_html
mcdx import example.com --archive site.zip --db dump.sql
```

For hosts without SSH, install the **MCDX Migrate** plugin on the old site (`mcdx export-plugin`), then
`mcdx import example.com --from <address shown by the plugin>`.
