---
title: Backups
description: Encrypted backups, restore, snapshots and server recovery.
sidebar:
  order: 5
---

Backups use **restic**: encrypted, deduplicated, on one or more S3 destinations (AWS, OVHcloud, any S3).
Keep the restic password outside the server.

## Set up

```bash
mcdx backup setup ovh       # add a destination; the nightly backup starts on all of them
mcdx backup dests
```

## Use

| Command | What it does |
| --- | --- |
| `mcdx backup status` | last result and next run |
| `mcdx backup run [domain]` | back up now |
| `mcdx backup list [domain]` | available backups |
| `mcdx backup restore <domain> [snapshot]` | restore files and database |
| `mcdx backup --dest ovh list <domain>` | same, on another destination |

The WordPress dashboard of each site shows the backup status.

## Snapshots

Quick local copies before risky changes:

```bash
mcdx snap example.com "before the new theme"
mcdx snap list example.com
mcdx snap restore example.com last
```

`mcdx snap-plugin <domain> on` adds snapshots to the WordPress admin. When the server finishes a restore, the next admin page shows the result, also after a new login; with the server SMTP (`mcdx email smtp`) the user who asked also gets it by email.

## A new server

```bash
mcdx recover            # recreate every site from the backups, with the same credentials
```
