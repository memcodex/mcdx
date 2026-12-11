---
title: Experimental
description: Modules that work but are lightly tested.
sidebar:
  order: 2
---

These modules live in `src/experimental/` and are built into `mcdx`. They work, but have had little testing.

| Module | Commands |
| --- | --- |
| Bunny CDN | `mcdx bunny setup`, `mcdx sites cdn <domain> bunny` |
| Scaleway Edge Services | `mcdx sites cdn <domain> scaleway` |
| AWS S3 + CloudFront | `mcdx sites cdn <domain> s3 --cloudfront ID` |
| Edge VPS | `mcdx edge add <name> root@<ip>` |
| Scaleway DNS with health checks | `mcdx dns <domain> scaleway` |
