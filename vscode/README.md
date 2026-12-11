# MCDX Sites per VS Code

Da un template HTML (Bootstrap, Tailwind…) a un sito **Astro + Keystatic**, con il pannello per il cliente.
Parte di [MCDX Sites](https://mcdx.dev), il site generator di MCDX: software libero, licenza MIT.

## Proposte di marcatura

Apri una pagina del template e scegli **MCDX: Proponi le marcature** (icona in alto a destra, menu del tasto destro o
palette dei comandi). L'estensione legge la pagina insieme alle altre del template e riconosce elenchi, schede,
titolo, data, autore, immagine, riassunto, categoria, paginazione, moduli…

- ogni proposta è evidenziata nel codice: blu se sicura, arancione se da controllare;
- sopra la riga: **✓ titolo** aggiunge `data-mcdx="titolo"`, **cambia…** sceglie un altro valore, **✗** la ignora;
- in cima al file: **accetta tutte** e **ignora tutte**;
- le stesse azioni sono nel menu della lampadina e le proposte nel pannello Problemi.

Le marcature scritte a mano si controllano a ogni salvataggio: valori sconosciuti, campi fuori da una scheda,
campi doppi nella stessa scheda, elenchi senza scheda modello. Dentro `data-mcdx="…"` c'è il completamento dei valori.

## Strumenti

| Comando | Cosa fa |
|---|---|
| MCDX: Converti il template in Astro | Cartella del template → progetto Astro + Keystatic |
| MCDX: Applica lo schema | `mcdx-schema.yaml` → `keystatic.config.ts`, con le differenze |
| MCDX: Tabella SEO | Titoli, descrizioni e problemi di ogni pagina (dopo `npm run build`) |
| MCDX: Importa da WordPress | Esportazione XML di WordPress → contenuti, immagini, redirect |
| MCDX: Importa da un foglio | CSV o Excel → voci di una collezione (prodotti, articoli…) |
| MCDX: MCDX Optimizer | Font e librerie nel sito, immagini WebP, CSS ripulito a ogni compilazione |

Anche dal menu del tasto destro sulle cartelle. Gli strumenti girano sul tuo computer, senza server e senza
servizi esterni.

## Requisiti

Python 3.8 o successivo con BeautifulSoup e PyYAML: se mancano, l'estensione propone di installarli
(`pip install --user beautifulsoup4 pyyaml`). Il comando di Python si cambia in **mcdx.python**.

Memcodex · [mcdx.dev](https://mcdx.dev) · Made in Italy
