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

Available for `list`, `info`, `snap list`, `backup list` and `backup status`; more commands will follow. On any other command `--json` stops with an error.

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
| `noindex` | kept out of search engines |
| `sleep_after_min`, `asleep` | automatic pause of the CMS, in minutes (0 = off), and whether it is sleeping now |
| `locked` | WordPress files are write-locked |
| `created` | creation date |

## Snapshots and backups

`mcdx snap list <domain> --json` → `{"format":1,"mcdx":"…","domain":"…","local":[…],"remote":{"destination":"…","snapshots":[…]}}`:
`local` are the snapshots on the server (`id`, `time`, `bytes` = space each one adds, `note`), `remote` those in the bucket (`id`, `time`, `note`).

`mcdx backup list [<domain>] --json` → `{"format":1,"mcdx":"…","destination":"…","backups":[…]}`, each with `id`, `time`,
`kind` (`backup` or `snapshot`), `sites` and `note`. `--dest <name>` picks another destination.

`mcdx backup status --json` → `{"format":1,"mcdx":"…","destinations":[{"name","repository","default"}],"next_run":"…","runs":[…]}`:
the last 10 runs with `started`, `finished` (`null` while running or if interrupted), `scope`, `destinations` and `errors`.
Repository addresses never include credentials. Times are in the server's time zone.

## Errors

The command exits with a non-zero status and prints `{"format":1,"error":"…"}` on standard output.
