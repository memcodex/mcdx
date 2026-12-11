---
title: Commands
description: The most used mcdx commands.
sidebar:
  order: 1
---

Run `mcdx help` on the server and `mcdx sites` for every option. Replace `<domain>` with your site. Each section of this documentation has its own tables.

## Sites

| Command | What it does |
| --- | --- |
| `mcdx list` | sites and their status |
| `mcdx wordpress <domain> --admin-email E` | new WordPress site |
| `mcdx sites create <domain> --admin-email E` | WordPress on `cms.<domain>` + static copy |
| `mcdx clone <source> <new>` | copy of a site (e.g. staging) |
| `mcdx suspend <domain>` · `resume <domain>` | take offline / back online |

## WordPress

| Command | What it does |
| --- | --- |
| `mcdx wp-check --all` | available updates |
| `mcdx wp-update <domain>` | backup, then update everything |
| `mcdx wp-autoupdate <domain> on` | core security updates on their own |

## Static sites

| Command | What it does |
| --- | --- |
| `mcdx sites publish <domain>` | rebuild and publish the static copy |
| `mcdx sites cdn <domain> status` | where the site is served |

## Backups

| Command | What it does |
| --- | --- |
| `mcdx backup status` | last result |
| `mcdx backup run [domain]` | back up now |
| `mcdx backup restore <domain>` | restore files and database |
