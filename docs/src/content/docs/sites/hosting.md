---
title: Where the site is served
description: Server, Cloudflare Pages, Cloudflare cache or an S3 bucket.
sidebar:
  order: 7
---

The static copy is always built on the server. You choose where visitors get it:

```bash
mcdx sites online example.com cloudflare
```

| Destination | What it means |
| --- | --- |
| `server` | the server serves the pages |
| `cloudflare` | Cloudflare Pages: the whole site on Cloudflare |
| `cloudflare-cache` | the server, with pages in Cloudflare's cache |
| S3 bucket | any S3 storage with a website endpoint (e.g. HostMyServers) |

`mcdx sites status <domain>` shows where the site is online.

## S3 bucket

```bash
mcdx s3 setup hms --provider hms           # keys typed on the server
mcdx sites cdn example.com s3 --profile hms --bucket my-bucket \
  --host www.example.com --cname <bucket address> --dns
```

The bucket serves `www`. The bare domain points to the server, which redirects it to `www`.
With `--dns` and Cloudflare, MCDX sets the records; otherwise it prints them.

Back to the server at any time: `mcdx sites cdn example.com server`.
