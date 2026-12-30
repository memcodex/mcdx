---
title: Overview
description: What MCDX Server manages and how a site is built.
sidebar:
  order: 1
---

MCDX Server manages all the sites of one VPS with the `mcdx` command: creation, PHP, HTTPS, WordPress,
access, backups, email, forms and redirects.

## How a site is isolated

| Part | Per site |
| --- | --- |
| System user | yes, with its own home in `/var/www/<domain>` |
| PHP-FPM pool | yes, `ondemand`, with `open_basedir` on the site folder |
| Database | yes, with its own database user |
| HTTPS | Let's Encrypt certificate, renewed automatically |

## Configuration

Settings live in `/etc/mcdx/mcdx.conf` (for example `EMAIL`, `TIMEZONE`, `MAX_CHILDREN`, `PHP_MEMORY_LIMIT`).
`DATI=ue` keeps data in the European Union: services that go through Cloudflare are then refused.
DNS records are IPv4 only by default; set `IPV6=1` and `SERVER_IP6` to add `AAAA` records.
Heavy jobs (publishing, backups, imports) run at low priority, so the sites keep answering; OPcache has 128 MB and 30,000 files, shared by the sites on the same PHP version.

## Useful commands

| Command | What it does |
| --- | --- |
| `mcdx list` | sites and their status |
| `mcdx info <domain>` | details and database credentials |
| `mcdx data` | where data is stored and which external services are used |
| `mcdx refresh --all` | rewrite vhosts and PHP pools with the current version |
| `mcdx logs` | space used by logs |
