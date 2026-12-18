---
title: Where the site is served
description: Server, Cloudflare Pages, Vercel, Netlify, Cloudflare cache or an S3 bucket.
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
| `vercel` | Vercel: the ready site uploaded as a prebuilt deployment |
| `netlify` | Netlify: the ready site uploaded as a prebuilt deployment |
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

## Vercel and Netlify

```bash
mcdx vercel setup            # or: mcdx netlify setup — token typed on the server
mcdx sites cdn example.com vercel --host www.example.com
```

Nothing is built on the platform: MCDX uploads the copy already published on the server, and only the
changed files. The site first goes online on the test address (`*.vercel.app`, `*.netlify.app`, kept out
of search engines); after your check, MCDX connects the domain (`--dns` to skip the question). With the
domain on Cloudflare the records are set without proxy; otherwise MCDX prints them. The platform issues
the certificate. Every `mcdx push` or publication updates the platform too. Forms keep reaching the server.

Back to the server at any time: `mcdx sites cdn example.com server`.
