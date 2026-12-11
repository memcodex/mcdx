---
title: Email e moduli
description: Email in uscita per Authelia e moduli, moduli di contatto sui siti statici.
sidebar:
  order: 6
---

## Email in uscita

Va bene qualsiasi servizio SMTP:

```bash
mcdx email smtp --host smtp.esempio.it --port 587 --login L --key K --from "Esempio <noreply@esempio.it>"
mcdx email test tu@esempio.it
```

Scorciatoie: `brevo`, `tem` (Scaleway), `ses --region`.

## Moduli di contatto

I moduli funzionano anche sulle copie statiche. Il plugin **Moduli** aggiunge lo shortcode `[mcdx_form id="contatti"]`,
con l'antispam Turnstile.

```bash
mcdx sites forms esempio.it on --from noreply@esempio.it
mcdx sites forms esempio.it messages --days 30
mcdx sites forms esempio.it email --fix      # SPF, DKIM, DMARC del mittente
```

I messaggi si possono ricevere sul server, su Scaleway (`mcdx sites forms setup`) o su Cloudflare
(`mcdx sites forms setup --cloudflare`).
