---
title: Convertire un sito WordPress esistente
description: Portare un sito WordPress su MCDX e pubblicarlo come sito statico.
sidebar:
  order: 1
---

Hai un sito WordPress su un altro hosting e lo vuoi più veloce e sicuro, senza cambiare il modo in cui si scrive.

1. **Controlla il sito prima di spostarlo.** L'audit elenca font a pagamento, servizi esterni e plugin
   commerciali la cui licenza va spostata sul nuovo indirizzo.

   ```bash
   mcdx sites audit --url https://esempio.it
   ```

2. **Importalo.** Con l'accesso SSH al vecchio hosting:

   ```bash
   mcdx import esempio.it --ssh utente@vecchio-host:/var/www/esempio
   ```

   Senza SSH, installa sul vecchio sito il plugin MCDX Migrate (lo crea `mcdx export-plugin`) e importa
   dall'indirizzo che mostra il plugin: `mcdx import esempio.it --from <indirizzo>`.

3. **Convertilo.** WordPress passa su `cms.esempio.it`; `esempio.it` diventa la copia statica.

   ```bash
   mcdx sites convert esempio.it
   ```

4. **Proteggi il CMS.**

   ```bash
   mcdx access cms.esempio.it on --via authelia --users anna@esempio.it
   ```

5. **Sposta il DNS** sul server (con Cloudflare: `mcdx cloudflare zone esempio.it --switch-dns`) e controlla:

   ```bash
   mcdx sites status esempio.it
   ```

6. **Attiva quello che serve:** ricerca (`mcdx sites search esempio.it on`), moduli di contatto
   (`mcdx sites forms esempio.it on`), backup (`mcdx backup status`).

Se qualcosa non va, `mcdx sites revert esempio.it` riporta un WordPress normale.
