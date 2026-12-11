---
title: Access and security
description: Authelia, Cloudflare Access, automatic sleep and firewall.
sidebar:
  order: 4
---

## Authelia on the server

Protects a CMS with user, password and second factor, without external services.
People who are let in also enter WordPress without a second login.

```bash
mcdx access cms.example.com on --via authelia --users anna@example.com,marco@example.com
mcdx access cms.example.com users anna@example.com      # change who can enter
mcdx access cms.example.com off
```

Authelia needs outgoing email: see [Email and forms](/server/email-forms/).
People with several sites get a **Your sites** page after signing in.

## Cloudflare Access

The same protection through Cloudflare Zero Trust (needs `mcdx tunnel setup`):

```bash
mcdx access cms.example.com on --users anna@example.com,@example.com
```

## Automatic sleep

A CMS nobody uses is stopped after a period of inactivity and woken up when an authorised person signs in.

```bash
mcdx sleep cms.example.com on --after 60
mcdx sleep                                 # CMSs with sleep and latest events
```

## Firewall and Cloudflare

| Command | What it does |
| --- | --- |
| `mcdx cloudflare setup` | one token for every Cloudflare function |
| `mcdx cloudflare zone <domain> --check` | DNS, SSL, WordPress security rules and cache of the zone |
| `mcdx cloudflare sealed on` | ports 80/443 open to Cloudflare only |
