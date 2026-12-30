---
title: Email and forms
description: Outgoing email for Authelia and forms, contact forms on static sites.
sidebar:
  order: 6
---

## Outgoing email

Any SMTP service works:

```bash
mcdx email smtp --host smtp.example.com --port 587 --login L --key K --from "Example <noreply@example.com>"
mcdx email test you@example.com
```

Shortcuts: `brevo`, `tem` (Scaleway), `ses --region`.

### WordPress email

The server has no mail service of its own, so WordPress (password resets, notifications, form plugins)
sends nothing until you turn this on:

```bash
mcdx email wordpress on example.com       # or --all for every WordPress site
mcdx email wordpress status
```

WordPress hands its email to a local relay (reachable only from the server), which forwards it to the SMTP
above. The credentials stay with the server: neither WordPress nor its database sees them.
The sender becomes the verified address; whoever wrote (a form visitor) is kept as **Reply-To**.

A site can send from its own domain, once that domain is verified with the SMTP provider (DKIM, SPF):

```bash
mcdx email wordpress from example.com noreply@mail.example.com   # off: back to the server sender
```

Other programs on the server that send with their own address (e.g. a help desk from `help@example.com`)
are allowed one address at a time; the others are rewritten to the server sender:

```bash
mcdx email sender add help@example.com   # remove <address> | list
```

A sender can also use its own account or project at the same provider, with its own key: with Plunk, for example,
one project per site keeps each site's contacts apart. The key is typed on the server and never shown:

```bash
mcdx email key add sales@example.com   # remove <address> | list
```

Against a compromised site sending spam, the relay accepts at most 200 email an hour from the whole server
and sends one every 2 seconds; beyond that, WordPress gets an error and `status` warns you.
Change the limits with `MAIL_HOURLY_LIMIT` and `MAIL_RATE_DELAY` in `/etc/mcdx/mcdx.conf`, then run `on` again.

## Contact forms

Forms work on static copies too. The **Moduli** plugin adds the shortcode `[mcdx_form id="contatti"]`,
with Turnstile antispam.

```bash
mcdx sites forms example.com on --from noreply@example.com
mcdx sites forms example.com messages --days 30
mcdx sites forms example.com email --fix      # SPF, DKIM, DMARC of the sender
```

Messages can be received on the server, on Scaleway (`mcdx sites forms setup`) or on Cloudflare
(`mcdx sites forms setup --cloudflare`).
