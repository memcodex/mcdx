---
title: Panoramica
description: Le sezioni del template come blocchi di Gutenberg.
sidebar:
  order: 1
---

MCDX Pages trasforma ogni sezione del template in un blocco di Gutenberg, nella categoria **Sezioni del sito**.
Componi le pagine nel normale editor a blocchi; il sito mantiene la grafica del template.

## Da dove vengono le sezioni

Ogni parte di una pagina tra menu e piè di pagina diventa una sezione:

- titoli, paragrafi e testi → campi di testo;
- immagini e sfondi → campi immagine;
- link e pulsanti → testo e indirizzo;
- elementi uguali uno accanto all'altro (schede, testimonianze, domande) → un elenco da allungare e riordinare;
- elenchi di articoli marcati con `data-mcdx="elenco"` → una sezione con gli articoli veri.

Classi, colonne e struttura restano fisse, così la grafica non si rompe. Le sezioni uguali in più pagine
diventano un solo blocco. I nomi che userà MCDX si vedono con `mcdx blocks <template>`.

## Tutta larghezza

Pagine, articoli e tipi di contenuto fatti di sezioni usano da soli il modello a **tutta larghezza**.
