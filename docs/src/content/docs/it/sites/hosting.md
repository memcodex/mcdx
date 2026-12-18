---
title: Dove è servito il sito
description: Server, Cloudflare Pages, Vercel, Netlify, cache di Cloudflare o un bucket S3.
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
| `vercel` | Vercel: il sito pronto caricato come deploy già compilato |
| `netlify` | Netlify: il sito pronto caricato come deploy già compilato |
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

## Vercel e Netlify

```bash
mcdx vercel setup            # oppure: mcdx netlify setup — token digitato sul server
mcdx sites cdn esempio.it vercel --host www.esempio.it
```

Sulla piattaforma non si compila nulla: MCDX carica la copia già pubblicata sul server, e solo i file
cambiati. Il sito va prima online sull'indirizzo di prova (`*.vercel.app`, `*.netlify.app`, fuori dai
motori di ricerca); dopo il tuo controllo MCDX collega il dominio (`--dns` per non chiederlo). Con il
dominio su Cloudflare i record si impostano senza proxy; altrimenti MCDX li stampa. Il certificato lo
emette la piattaforma. Ogni `mcdx push` o pubblicazione aggiorna anche la piattaforma. I moduli
continuano ad arrivare al server.

Si torna al server quando vuoi: `mcdx sites cdn esempio.it server`.
