---
title: Accesso e sicurezza
description: Authelia, Cloudflare Access, pausa automatica e firewall.
sidebar:
  order: 4
---

## Authelia sul server

Protegge un CMS con utente, password e secondo fattore, senza servizi esterni.
Chi entra, entra anche in WordPress senza un secondo login.

```bash
mcdx access cms.esempio.it on --via authelia --users anna@esempio.it,marco@esempio.it
mcdx access cms.esempio.it users anna@esempio.it      # cambia chi può entrare
mcdx access cms.esempio.it off
```

Authelia ha bisogno dell'email in uscita: vedi [Email e moduli](/it/server/email-forms/).
Chi ha più siti, dopo l'accesso trova la pagina **I tuoi siti**.

## Cloudflare Access

La stessa protezione con Cloudflare Zero Trust (serve `mcdx tunnel setup`):

```bash
mcdx access cms.esempio.it on --users anna@esempio.it,@esempio.it
```

## Pausa automatica

Un CMS che nessuno usa si ferma dopo un periodo di inattività e si riattiva quando una persona ammessa entra.

```bash
mcdx sleep cms.esempio.it on --after 60
mcdx sleep                                 # CMS con la pausa e ultimi eventi
```

## Firewall e Cloudflare

| Comando | A cosa serve |
| --- | --- |
| `mcdx cloudflare setup` | un solo token per tutte le funzioni Cloudflare |
| `mcdx cloudflare zone <dominio> --check` | DNS, SSL, regole di sicurezza per WordPress e cache della zona |
| `mcdx cloudflare sealed on` | porte 80/443 aperte solo a Cloudflare |
