---
title: WordPress → statico
description: Il CMS su un sottodominio, il sito pubblico in HTML.
sidebar:
  order: 2
---

## Sito nuovo

```bash
mcdx sites create esempio.it --admin-email tu@esempio.it
```

WordPress va su `cms.esempio.it`, la copia statica su `esempio.it`.

## WordPress esistente

```bash
mcdx sites convert esempio.it
mcdx sites revert esempio.it      # torna un WordPress normale
```

Prima di convertire, `mcdx sites audit esempio.it` elenca font, servizi e plugin commerciali da sistemare.

## Pubblicazione

Ogni modifica in WordPress ripubblica la copia statica dopo una breve pausa.

| Comando | A cosa serve |
| --- | --- |
| `mcdx sites publish <dominio>` | pubblica adesso |
| `mcdx sites status <dominio>` | ultima pubblicazione e dove è online il sito |
| `mcdx sites rollback <dominio>` | torna alla versione precedente |
| `mcdx sites auto <dominio> on\|off` | pubblicazione automatica |

## In più

| Comando | A cosa serve |
| --- | --- |
| `mcdx sites search <dominio> on` | ricerca con Pagefind |
| `mcdx sites stats <dominio> on` | clic su telefono, WhatsApp ed email, senza cookie |
| `mcdx sites noindex <dominio> on` | sito di prova fuori dai motori di ricerca |
| `mcdx sites seo <dominio>` | tabella SEO di tutte le pagine |
