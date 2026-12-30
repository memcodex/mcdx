---
title: Cheat sheet
description: All the main mcdx commands on one page.
sidebar:
  order: 1
---

Almost everything runs from your computer with `mcdx <command>`: commands that do not work on a local folder
are sent to the default server over SSH, or to the one given with `--server prod`.
Replace `<domain>` with your site. Every option: `mcdx help` and `mcdx sites` on the server.

## How to run commands

| Where | How | When |
| --- | --- | --- |
| Computer | `mcdx <command>` | normal use (sudo without password for mcdx only) |
| Server, interactive | `ssh -t prod "sudo mcdx <command>"` | when keys must be typed, confirmations, or the sudo password |
| Update the computer | `install-dev.ps1 -Archivio mcdx-dev.tar.gz` (Windows) · `install-dev.sh` | after every new package |
| Update the server | `mcdx server update prod` | right after, so computer and server match |

## On your computer

| Command | What it does |
| --- | --- |
| `mcdx version` | version here and on the server; warns if packages differ |
| `mcdx server add <name> <user@host> [--default]` | register a server |
| `mcdx server list` · `remove <name>` · `default <name>` | list, remove, default server |
| `mcdx server cloud-init --domain D` | configuration for a new server, ready at first boot |
| `mcdx push [<domain>] [<folder>] [--server prod]` | publish the folder: Astro project, template or theme |
| `mcdx link [<folder>]` | which site and server the folder goes to |
| `mcdx mood <folder>` | copy the MCDX Mood starter |
| `mcdx template <template> [<out>] [--wordpress]` | marked template → Astro + Keystatic, or WordPress theme |
| `mcdx mark <template> [<out>]` | propose the `data-mcdx` marking |
| `mcdx preview <name> [<folder>]` | preview site on the server |
| `mcdx seo <folder>` · `<domain>` | SEO table of the pages |

## Sites

| Command | What it does |
| --- | --- |
| `mcdx list [sviluppo\|cms\|online]` | sites and status, optionally only one kind |
| `mcdx tag <domain> sviluppo\|cms\|online\|auto` | label a site (auto: guessed by mcdx) |
| `mcdx info <domain>` | details and database credentials |
| `mcdx list --json`, `mcdx info <domain> --json` | the same as JSON, for scripts and panels ([JSON output](/reference/json/)) |
| `mcdx create <domain> [--php 8.3] [--no-www]` | empty site |
| `mcdx wordpress <domain> --admin-email E` | create the site and install WordPress |
| `mcdx sites create <domain> --admin-email E` | WordPress on `cms.<domain>` + static copy |
| `mcdx sites domain <preview> <production>` | move the static copy to the client's domain (same CMS); the preview redirects there |
| `mcdx sites theme <domain> --mcdx-mood` | install MCDX Mood with sample pages, menu and posts, straight from the server |
| `mcdx sites theme <domain> --from-template site.zip` | an HTML template (zip) becomes the CMS theme, with editable sections |
| `mcdx clone <source> <new>` | copy of a site (e.g. staging), password protected |
| `mcdx promote <staging> <site>` | staging code to the site (database excluded) |
| `mcdx suspend <domain>` · `resume <domain>` | offline / back online (data untouched) |
| `mcdx wp-export <domain> [file.zip]` | full WordPress copy (files + database) for another hosting, without this server's credentials and mcdx plugins |
| `mcdx delete <domain>` | delete the site (with a final archive) |
| `mcdx suspend <domain> --maintenance` | «under maintenance» page until `mcdx resume` |
| `mcdx status [--json]` | server status: services, memory, disks, system updates, certificates expiring |
| `mcdx delete <domain> --later 24h` | suspend now, delete later; `--cancel` to undo |
| `mcdx archive list` · `archive restore <file>` | deleted sites kept in archives / one back as it was, same address |
| `mcdx www <domain> on\|off` | add or remove `www.<domain>` |
| `mcdx ssl <domain>` | retry the HTTPS certificate |
| `mcdx ssl status [<domain>]` | certificates: issuer, names covered, expiry, automatic renewal |
| `mcdx php <domain> <version> [--snap]` | change PHP version (`--snap`: snapshot first) |
| `mcdx php <domain> set memory_limit=512M` | per-site php.ini |
| `mcdx refresh <domain> \| --all` | rewrite vhost and PHP with the current mcdx |
| `mcdx import <domain> --ssh … \| --ftp … \| --archive …` | import a site from another server |

## WordPress

| Command | What it does |
| --- | --- |
| `mcdx wp-check <domain> \| --all` | available updates, without installing |
| `mcdx wp-update <domain> \| --all` | backup, then core, plugins, themes, translations |
| `mcdx wp-autoupdate <domain> \| --all on\|off` | automatic core security updates |
| `mcdx wp-lock <domain> on\|off\|status` | lock WordPress files |
| `mcdx wp-lock <domain> off --for 1h` | unlock for a while, then they lock again by themselves |
| `mcdx wp-users <domain> [list]` | WordPress users, with those not approved |
| `mcdx wp-users <domain> add <email> --role editor` | new user (and Authelia access, if the site uses it) |
| `mcdx wp-users <domain> role\|remove <email>` | change role, delete |
| `mcdx wp-users <domain> lock on\|off\|status` | users managed only by mcdx (on by default on new WordPress sites) |
| `mcdx wp-password <domain> [user]` | new password for a user |
| `mcdx wp <domain> <wp-cli command>` | any WP-CLI command |
| `mcdx wpcron <domain> on\|off` | WordPress cron from the system |
| `mcdx db optimize <domain> \| --all` | clean and compact the database |
| `mcdx snap <domain> [note]` | snapshot of files and database |
| `mcdx snap list <domain>` · `snap restore <domain> last` | list / back to the last snapshot |
| `mcdx snap clone <domain> <id|last> <new-domain>` | a new site from a snapshot (e.g. to try updates on yesterday's copy) |
| `mcdx snap preview <cms> <id|last>` · `snap zip <cms> <id|last>` | the public copy of that snapshot on a preview subdomain (list with notes on its home page) / as a zip; a bucket snapshot id is downloaded first (also for `snap clone`) |
| `mcdx snap auto <domain> 1h [--remote]` | automatic snapshots (10m, 30m, 1h, 6h) only when something changed; `--remote` also to the bucket; `off` |
| `mcdx cache <domain> local on\|off\|purge` | page cache on the server |

## Static sites and hosting

| Command | What it does |
| --- | --- |
| `mcdx sites publish <domain>` | rebuild and publish the static copy |
| `mcdx sites status <domain>` | last publication and where it is online |
| `mcdx export <domain> [file.zip]` · `mcdx sites export <domain>` | the published static site as a zip |
| `mcdx sites switch-cms <domain> <new-cms> [--yes]` | the public site is generated by another CMS (e.g. the copy you worked on) and republished; the old CMS stays as it is (to go back: same command). Shops: orders, customers and stock arriving on the old CMS after the copy are not carried over |
| `mcdx sites upload <domain> <site.zip>` | new version of a static site created with `--source upload`, from a zip, then publish |
| `mcdx sites rollback <domain>` | back to the previous version |
| `mcdx sites convert <domain>` | an existing WordPress becomes CMS + static site |
| `mcdx sites revert <domain>` | back to a normal WordPress |
| `mcdx sites online <domain> server\|cloudflare\|cloudflare-cache` | where the static site is served |
| `mcdx sites cdn <domain> s3 --profile P --bucket B --host www.<domain> --cname C --dns` | served from an S3 bucket; the bare domain is redirected by the server |
| `mcdx vercel setup` / `mcdx netlify setup` | platform token, typed on the server |
| `mcdx sites cdn <domain> vercel\|netlify --host www.<domain>` | the ready site on Vercel or Netlify (test address first, then the domain) |
| `mcdx sites cdn <domain> server` | back to the server |
| `mcdx s3 setup <profile> --provider hms` | keys of an S3 bucket (typed on the server) |
| `mcdx s3 list` · `s3 test <profile> <bucket>` | S3 profiles / test |
| `mcdx sites forms <domain> on` | contact forms |
| `mcdx sites search <domain> on\|off` | search in the static site |
| `mcdx sites noindex <domain> on\|off` | out of search engines |
| `mcdx sites stats <domain> on\|off` | page views (page, referrer, device, country) and clicks on phone, WhatsApp, email: no cookies, no IP stored |
| `mcdx privacy-check <domain>` | which outside services the published pages contact (fonts, video, maps, scripts) and whether they need consent |
| `mcdx sites shop <domain> check [--json]` | before the hybrid shop: plugins that won't work statically, public AJAX actions, payment gateways |
| `mcdx sites shop <domain> ibrido [--install]` | hybrid WooCommerce shop (`--install`: new shop, WooCommerce installed in euro/Italy) |
| `mcdx sites cdn <domain> cloudflare [--nome-origine origine.<domain>]` | hybrid shop on Cloudflare Pages: catalogue on Pages, cart and checkout forwarded to the server by a Pages worker (grey DNS record, own certificate, secret key); if the server is down the catalogue stays online |

## Redirects, Cloudflare and DNS

| Command | What it does |
| --- | --- |
| `mcdx redirect <domain> add /old/ /new/ [--code 302]` | page redirect |
| `mcdx redirect <domain> list` · `remove <from>` · `import file.csv` | list, remove, import |
| `mcdx redirect domain <old-domain> <destination>` | redirect of a whole domain |
| `mcdx redirect sync` | rewrite every redirect |
| `mcdx monitor hub --host monitor.domain` | monitoring panel (Beszel) |
| `mcdx monitor agent --hub https://… --key 'ssh-ed25519 …'` | monitoring agent on this server |
| `mcdx cloudflare setup` | single Cloudflare token |
| `mcdx cloudflare zone <domain> --check` | DNS, SSL, security and cache of the zone |
| `mcdx cloudflare sealed on\|off\|status` | ports 80/443 open to Cloudflare only |
| `mcdx cache <domain> on\|off\|purge\|status` | pages in Cloudflare's cache |

## Access and security

| Command | What it does |
| --- | --- |
| `mcdx access <domain> on --via authelia --users a,b` | CMS protected by Authelia (password + second factor) |
| `mcdx access <domain> users <list>` | change who can enter |
| `mcdx access user <email> add <sites>` · `remove <sites>\|--all` · `list` | one person (e.g. an agency) on many sites |
| `mcdx access <domain> off` · `status` | remove protection / status |
| `mcdx app <host> on --port N --users a,b` · `users` · `off` · `status` | a local application (e.g. a control panel) on its own address, behind Authelia; it receives the person in `Remote-Email` |
| `mcdx access <domain> on --users …` | Cloudflare Access instead of Authelia |
| `mcdx auth <domain> on\|off` | simple password and noindex (staging) |
| `mcdx sleep <domain> on [--after 60]` · `off` · `status` | automatic sleep of unused CMSs |
| `mcdx email smtp --host H --login L --key K --from "Name <noreply@domain>"` | server SMTP for Authelia and forms |
| `mcdx email test <email>` | test sending |
| `mcdx email wordpress on <domain>\|--all` · `status` | WordPress email through the server SMTP |

## Backups and server

| Command | What it does |
| --- | --- |
| `mcdx backup status` | last result and next run |
| `mcdx backup run [domain]` | back up now |
| `mcdx backup list [domain]` | available backups |
| `mcdx backup restore <domain> [snapshot]` | restore files and database |
| `mcdx backup --dest ovh list <domain>` | same on another destination |
| `mcdx backup setup [name]` · `dests` · `remove <name>` | destinations |
| `mcdx recover [domain…]` | new server: recreate sites from backups |
| `mcdx db list` · `db export <domain> [file]` · `db import <domain> <file>` | databases |
| `mcdx profile` | server profile, RAM and sites |
| `mcdx logs` | space used by logs |
| `mcdx data` | where data is and which external services are used |
| `mcdx tune` | fit MariaDB to the RAM |
