---
title: Dove è servito il sito
description: Server, Cloudflare Pages, cache di Cloudflare o un bucket S3.
sidebar:
  order: 7
---

La copia statica si genera sempre sul server. Scegli tu da dove la ricevono i visitatori:

```bash
mcdx sites online esempio.it cloudflare
```

| Destinazione | Significato |
| --- | --- |
| `server` | le pagine le serve il server |
| `cloudflare` | Cloudflare Pages: tutto il sito su Cloudflare |
| `cloudflare-cache` | il server, con le pagine nella cache di Cloudflare |
| bucket S3 | qualsiasi storage S3 con sito web (es. HostMyServers) |

`mcdx sites status <dominio>` mostra dove è online il sito.

## Bucket S3

```bash
mcdx s3 setup hms --provider hms           # chiavi digitate sul server
mcdx sites cdn esempio.it s3 --profile hms --bucket mio-bucket \
  --host www.esempio.it --cname <indirizzo del bucket> --dns
```

Il bucket serve `www`. Il dominio senza www punta al server, che lo rinvia a `www`.
Con `--dns` e Cloudflare, MCDX imposta i record; altrimenti li stampa.

Si torna al server quando vuoi: `mcdx sites cdn esempio.it server`.
