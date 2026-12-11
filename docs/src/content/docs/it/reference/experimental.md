---
title: Sperimentale
description: Moduli che funzionano ma sono stati provati poco.
sidebar:
  order: 2
---

Questi moduli stanno in `src/experimental/` e sono inclusi in `mcdx`. Funzionano, ma sono stati provati poco.

| Modulo | Comandi |
| --- | --- |
| Bunny CDN | `mcdx bunny setup`, `mcdx sites cdn <dominio> bunny` |
| Scaleway Edge Services | `mcdx sites cdn <dominio> scaleway` |
| AWS S3 + CloudFront | `mcdx sites cdn <dominio> s3 --cloudfront ID` |
| Edge VPS | `mcdx edge add <nome> root@<ip>` |
| DNS Scaleway con controllo di salute | `mcdx dns <dominio> scaleway` |
