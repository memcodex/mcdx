---
title: Da un template HTML a un tema WordPress
description: Trasformare un template comprato o fatto a mano in un sito WordPress modificabile.
sidebar:
  order: 2
---

Hai un template HTML (Bootstrap, Tailwind, fatto a mano) e vuoi che il cliente lo modifichi in WordPress.

1. **Marca il template.**

   ```bash
   mcdx mark mio-template\ marcato\
   ```

   Apri `marcato\index.anteprima.html` (un'anteprima per pagina): le regioni riconosciute da MCDX sono evidenziate. Leggi `resoconto.md` e correggi
   a mano quello che non va, per esempio `data-mcdx="elenco"` sull'elenco degli articoli o `data-mcdx-campo="Prezzo"` su un campo.

2. **Guarda le sezioni** che creerà MCDX Pages:

   ```bash
   mcdx blocks marcato\
   ```

3. **Crea il sito** sul server, se non c'è:

   ```bash
   mcdx sites create esempio.it --admin-email tu@esempio.it
   ```

4. **Invia il tema** dalla cartella del template:

   ```bash
   cd marcato
   mcdx push cms.esempio.it
   ```

   Il tema si installa con pagine d'esempio e menu. Ogni pagina del template fatta di sezioni si apre
   già composta nell'editor a blocchi.

5. **Sistema la grafica** in **Aspetto → Aspetto MCDX**: colori, font, sfondi.

6. **Cambia il template e rifai il push.** I contenuti scritti in WordPress restano; il tema si aggiorna.
