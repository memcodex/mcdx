---
title: Temi WordPress
description: Da un template marcato a un tema a blocchi con campi, menu e sezioni.
sidebar:
  order: 4
---

Dalla cartella del template sul tuo computer:

```bash
mcdx push cms.esempio.it
```

`mcdx push` riconosce il template, genera il tema e lo installa nel WordPress del sito,
con pagine d'esempio e menu. Rilancialo dopo ogni modifica al template.

## Cosa contiene il tema

- un **tema a blocchi** per il Site Editor, con CSS e script del template;
- **menu** principale e del piè di pagina, con i sottomenu (a tendina sul computer, rientrati sul telefono) e il menu per il telefono aggiunto da solo se il template non ce l'ha;
- **testata e piè di pagina** modificabili dalla bacheca: marchio (logo o testo), contatti, social;
- **campi** (ACF) per le parti marcate nel template;
- **tipi di contenuto** da `data-mcdx-tipo` (es. «Recensioni»), con tassonomie e la casella «In evidenza»;
- le **sezioni** come blocchi di Gutenberg: vedi [MCDX Pages](/it/pages/overview/);
- il pannello **Aspetto MCDX** e l'amministrazione in stile Mood: vedi [MCDX Mood](/it/sites/mood/);
- l'immagine d'anteprima del tema, presa dal template.

Pagine d'esempio, articoli d'esempio e menu si creano **una volta sola**, alla prima installazione. Ai push successivi:

- il menu resta come l'hai sistemato in Aspetto → Menu;
- articoli e pagine d'esempio che hai cancellato restano cancellati;
- le pagine che hai modificato non si toccano mai; le pagine d'esempio mai modificate prendono le sezioni nuove del template;
- le pagine nuove del template si aggiungono (al menu le aggiungi tu).

Per generare il tema senza installarlo: `mcdx template mio-template/ uscita/ --wordpress`.
