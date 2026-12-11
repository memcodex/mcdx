---
title: Template HTML
description: Marcare un template perché MCDX riconosca titoli, elenchi e campi.
sidebar:
  order: 3
---

Qualsiasi template HTML (Bootstrap, Tailwind, fatto a mano) può diventare un tema WordPress o un progetto Astro.
MCDX legge la struttura; gli attributi `data-mcdx` gli dicono cos'è ogni parte.

## Marcatura automatica

```bash
mcdx mark mio-template/ marcato/
```

Scrive una copia marcata, un'anteprima con le regioni evidenziate e `resoconto.md` con quello che ha trovato.
L'estensione di VS Code nella cartella `vscode/` mostra le proposte direttamente nel file.

## Attributi principali

| Attributo | Significato |
| --- | --- |
| `data-mcdx="elenco"` · `"ultimi"` · `"correlati"` | elenco di articoli (tutti, ultimi, correlati) |
| `data-mcdx="articolo"` | la scheda usata come modello per ogni articolo |
| `data-mcdx="titolo"` · `"data"` · `"autore"` · `"immagine"` · `"riassunto"` · `"categoria"` · `"link"` | campi di un articolo |
| `data-mcdx="esempio"` | elemento d'esempio, tolto dal tema |
| `data-mcdx-campo="Prezzo"` | nome di un campo in una sezione |
| `data-mcdx-voce="Servizio"` | nome di una voce in un elenco ripetuto |
| `data-mcdx-elenco="Paragrafi"` | nome di un elenco, sulla sua prima voce |
| `data-mcdx-mattone="Nome"` | nome di una sezione |
| `data-mcdx-tipo="Recensione"` + `data-mcdx-tipo-plurale="Recensioni"` | sul `<body>`: gli articoli di questa pagina sono un tipo di contenuto a sé |

Gli attributi non arrivano mai nel sito pubblicato.

## Altri strumenti

| Comando | A cosa serve |
| --- | --- |
| `mcdx ruoli <template>` | ruolo di ogni pagina: home, pagina interna, articolo, elenco, categoria |
| `mcdx blocks <template>` | le sezioni che creerà MCDX Pages |
| `mcdx risorse <cartella>` | copia nel sito Google Fonts e librerie dei CDN |
