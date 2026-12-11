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
