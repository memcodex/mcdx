---
title: JSON output
description: Machine-readable output of mcdx for scripts and control panels.
sidebar:
  order: 3
---

Add `--json` to a command to get one JSON object on standard output instead of the text meant for people.
Messages and progress still go to standard error, so scripts can read standard output safely.

```bash
mcdx list --json
mcdx list cms --json
mcdx info example.com --json
```

Available for `list`, `info`, `snap list`, `backup list|status`, `wp-check`, `access|sleep|mail-stop <domain> status`, `archive list`, `redirect <domain> list`, `redirect domains`, `email status` and `monitor status`. On any other command `--json` stops with an error.

## Format

Every object has `"format": 1`. Keys are in English and do not change within a format; new keys may be added.
Passwords and keys are never part of the output (use `mcdx info` without `--json` for the database password).

`mcdx list --json` → `{"format":1,"mcdx":"0.1.0","sites":[ … ]}`, `mcdx info <domain> --json` → `{"format":1,"mcdx":"0.1.0","site":{ … }}`.

| Key | Value |
|-----|-------|
| `domain` | the site's domain |
| `kind` | `sviluppo`, `cms` or `online` (see `mcdx tag`) |
| `kind_set` | `true` if set with `mcdx tag`, `false` if guessed |
| `engine` | `php` (WordPress or PHP) or `static` |
| `status` | `active`, `suspended`… |
| `php` | PHP version, `null` for static sites |
| `https`, `https_expires` | certificate present, and its expiry date (`YYYY-MM-DD`) |
| `access`, `authelia` | protected by Cloudflare Access / by Authelia |
| `database` | database name, or `null` |
| `cms` | for a static copy: the WordPress it comes from |
| `static_copy` | for a WordPress: the static site it publishes |
| `online` | for a static site: where it is served (`server`, `cfpages`, `scaleway`…) |
| `noindex` | kept out of search engines (`mcdx sites noindex`) |
| `noindex_dev` | development copy: always out of search engines |
| `maintenance` | suspended with the «under maintenance» page (`mcdx suspend --maintenance`) |
| `delete_at` | deletion planned with `mcdx delete --later` (`null` if none) |
| `sleep_after_min`, `asleep` | automatic pause of the CMS, in minutes (0 = off), and whether it is sleeping now |
| `locked` | WordPress files are write-locked |
| `unlocked_until` | files unlocked with `wp-lock off --for`: when they lock again (`null` otherwise) |
| `created` | creation date |
| `source` | static sites only: `upload` (zip from the panel or rsync), `git`, or `null` for the copy of a WordPress |
| `preview_of` | the site that collects snapshot previews (`mcdx snap preview`): the CMS they come from (`null` otherwise) |
| `copy_of` | the site it was copied from with `mcdx clone` (also the panel «Duplicate»); `null` for older copies |

## Snapshots and backups

`mcdx snap list <domain> --json` → `{"format":1,"mcdx":"…","domain":"…","auto":{"every_min":60,"remote":false,"last":"…","keep_local":24},"local":[…],"previews":{"host":"…","ids":[…]},"remote":{"destination":"…","snapshots":[…]}}`:
`local` are the snapshots on the server (`id`, `time`, `bytes` = space each one adds, `note`), `remote` those in the bucket (`id`, `time`, `note`, `static` = also has the public copy).

`mcdx stats <domain> --days 7|30|90 --json` → `{"format":1,"domain":"…","enabled":true,"days":30,"since":"…","views":{"total","by_day","pages","referrers","devices","countries"},"interactions":{"total","by_day","kinds","targets","pages"}}` (`{"enabled":false}` when counting is off). `mcdx privacy-check <domain> --json` → `{"format":1,"domain":"…","pages":14,"result":"pulito|informativa|consenso","services":[{"host","service","level","kinds","pages","example"}]}`.

`mcdx redirect <domain> list --json` → `{"format":1,"domain":"…","redirects":[{"from":"/old/","to":"/new/","code":301}]}`; `mcdx redirect domains --json` → `{"format":1,"domains":[{"from":"old.it","to":"https://new.it","code":301,"keep_path":true}]}`.

`mcdx archive list --json` → `{"format":1,"archives":[{"domain":"…","time":"…","bytes":…,"file":"…","exists":false}]}`: archives of deleted sites, newest first; `exists` = a site with that name is on the server again.

`mcdx backup list [<domain>] --json` → `{"format":1,"mcdx":"…","destination":"…","backups":[…]}`, each with `id`, `time`,
`kind` (`backup` or `snapshot`), `sites` and `note`. `--dest <name>` picks another destination.

`mcdx backup status --json` → `{"format":1,"mcdx":"…","destinations":[{"name","repository","default"}],"next_run":"…","runs":[…]}`:
the last 10 runs with `started`, `finished` (`null` while running or if interrupted), `scope`, `destinations` and `errors`.
Repository addresses never include credentials. Times are in the server's time zone.

## Site details, updates and services

`mcdx info <domain> --json` also has `access_detail` (`via`: `authelia`, `cloudflare`, `password` or `none`; `scope`: `site` or `admin`;
`second_factor`; `users`), `sleep_detail` (`enabled`, `after_min`, `asleep`, `since`, `last_activity`) and, for WordPress, `php_detail` (`version`, `memory_limit`, `memory_limit_custom`, `installed`: PHP versions on the server) `mcdx_plugins` (`wordpress`, `woocommerce` (installed), `snapshots`: the Snapshots plugin in WordPress, `snapshots_db_restore`, `present`: mcdx plugins in mu-plugins) and `email`
(`server_smtp`, `sender`, `sender_key`, `stopped`, `redirect_to`). The same objects come from `mcdx access <domain> status --json`,
`mcdx sleep <domain> status --json` (or `mcdx sleep --json` for every CMS with the pause) and `mcdx mail-stop <domain> status --json`.

`mcdx wp-check <domain>|--all --json` → `{"format":1,"mcdx":"…","sites":[…]}`, each with `wordpress`, `core_update` (`null` if up to date),
`plugins` and `themes` to update (`name`, `title`, `version`, `update_version`), `translations` (count), `auto_updates` and `locked`.

`mcdx email status --json` → the server SMTP (`configured`, `via`, `host`, `port`, `from`; never the key) and `senders` added with
`mcdx email sender add`. `mcdx monitor status --json` → `hub` and `agent` (`state`, `url` / `hub`, or `null` if not installed) and `version`.

`mcdx forms <domain> status --json` → `service` (forms service set up on the server), `backend`, `enabled`, `managed_in`
(the WordPress where forms are edited, or `astro`), `sender`, `sender_name`, `own_tem`, `keep_days`, `contact_email`, `contact_tel`,
`messages` (`count`, `unsent`, `last`), `forms` (`id`, `title`, `to`, `fields`) and `allowed_senders`; never keys.
`mcdx forms <domain> messages --json [--limit N|--all] [--days N] [--form id]` → `messages` (`id`, `form`, `time`, `sent`, `error`,
`data`: `label`/`value`) and `more`. They hold personal data: give access only to whoever handles the contacts.

`mcdx sites online <domain> --json` → `online` (where it is now), `detail`, `url`, `host`, `pending` (destination applied at the first
publication), `published` and `available` (destinations whose account is already set up on the server), `eu_only`.

`mcdx sites shop <domain> check --json` → `wordpress`, `woocommerce`, `products`, `dynamic_plugins`, `ajax_actions`, `payment_gateways`.

`mcdx status --json` → `host`, `os`, `kernel`, `uptime_days`, `load`, `cpus`, `memory` (`total`, `available`, `swap_total`, `swap_free`, bytes),
`disks` (`mount`, `total`, `used`, `free`, `percent`), `services` (`unit`, `state`, `enabled`), `updates` (`packages`, `security`,
`reboot_required`) and `certificates_expiring` (within 21 days: `domain`, `expires`, `days`).

`mcdx ssl status [<domain>] --json` → `certbot_timer` (automatic renewal running) and `certificates`, one per site: `domain`, `names`
(the names the site answers to), `certificate`, `kind` (`letsencrypt`, or `origine` for the origin certificate behind Cloudflare Access),
`issuer`, `expires`, `days`, `covers` (names in the certificate), `missing` (site names it does not cover), `online`, `auto_renew`
and `state`: `ok`, `in scadenza` (21 days or less), `scaduto`, `nomi mancanti`, `nessuno`, `fuori dal server` (static copy on Pages,
Vercel, Netlify…: the certificate is theirs).

## Commands that change something

Every other command also accepts `--json`: it runs as usual and ends with one report on standard output:

```json
{"format":1,"mcdx":"0.1.0","command":["ssl","example.com"],"ok":false,"exit_code":1,
 "steps":["Certificate for example.com"],"warnings":[],"error":"The DNS of example.com does not point to this server","output":""}
```

`steps` are the progress lines (they are also printed on standard error while the command runs, so a panel can show them live),
`warnings` the warnings, `error` the reason it stopped (`null` when `ok` is `true`), `output` what the command printed (last 64 KB).
Commands that ask for confirmation read nothing in this mode: pass `--yes` where the command offers it.

## Errors

The command exits with a non-zero status and prints `{"format":1,"error":"…"}` on standard output.
