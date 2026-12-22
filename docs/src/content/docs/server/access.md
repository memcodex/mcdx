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
Sessions live in a small Redis of their own (socket only, no port): adding a site or a person restarts Authelia without signing anyone out.
People with several sites get a **Your sites** page after signing in.

### Look of the login page

```bash
mcdx access brand --logo logo.png --favicon favicon.ico --theme light   # whole server
mcdx access brand cms-client.example.com --logo client.png              # one site (white label)
mcdx access brand status
```

Use a transparent PNG for the logo. Themes: `light`, `dark`, `grey`, `auto`.

### One person on many sites (agencies)

Each site has its own list: a person only enters the sites they are listed on, and Authelia blocks the others.
To manage one person across many sites in a single command:

```bash
mcdx access user agency@example.com add cms-client1.example.com,cms-client2.example.com
mcdx access user agency@example.com                     # which sites they can enter
mcdx access user agency@example.com remove cms-client1.example.com
mcdx access user agency@example.com remove --all        # out of every site
```

The **Your sites** list is grouped by main domain, because a login is valid for one domain:
put an agency's CMSs under one working domain (e.g. `cms-<client>.agency.com`) and they get one login and one list.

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
