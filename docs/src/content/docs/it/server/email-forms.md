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

### Email di WordPress

Il server non ha un servizio di posta proprio: WordPress (recupero password, notifiche, plugin di moduli)
non invia nulla finché non lo attivi:

```bash
mcdx email wordpress on esempio.it        # o --all per tutti i siti WordPress
mcdx email wordpress status
```

WordPress consegna le email a un servizio locale (raggiungibile solo dal server) che le inoltra all'SMTP
qui sopra. Le credenziali restano al server: né WordPress né il database le vedono.
Il mittente diventa l'indirizzo verificato; chi ha scritto (il visitatore di un modulo) resta come **Rispondi a**.

Un sito può inviare dal proprio dominio, una volta verificato presso il fornitore SMTP (DKIM, SPF):

```bash
mcdx email wordpress from esempio.it noreply@invio.esempio.it   # off: di nuovo il mittente del server
```

Altri programmi del server che inviano con un indirizzo proprio (per esempio un help desk da `help@esempio.it`)
si abilitano un indirizzo alla volta; gli altri vengono riscritti con il mittente del server:

```bash
mcdx email sender add help@esempio.it   # remove <indirizzo> | list
```

Un mittente può anche usare un account o un progetto suo presso lo stesso fornitore, con la sua chiave: con Plunk,
per esempio, un progetto per sito tiene separati i contatti di ogni sito. La chiave si scrive sul server e non si vede:

```bash
mcdx email key add vendite@esempio.it   # remove <indirizzo> | list
```

Contro un sito compromesso che manda spam, l'inoltro accetta al massimo 200 email all'ora da tutto il server
e ne invia una ogni 2 secondi; oltre, WordPress riceve un errore e `status` ti avvisa.
I limiti si cambiano con `MAIL_HOURLY_LIMIT` e `MAIL_RATE_DELAY` in `/etc/mcdx/mcdx.conf`, poi di nuovo `on`.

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
