---
title: Pubblicare dal computer
description: mcdx push per temi, template e progetti Astro.
sidebar:
  order: 6
---

`mcdx push` pubblica la cartella in cui ti trovi:

| Cartella | Cosa succede |
| --- | --- |
| Template HTML | tema generato e installato in WordPress |
| Tema generato | tema installato in WordPress |
| Progetto Astro, sito con `--source upload` | compilato sul computer, cartella compilata inviata |
| Progetto Astro, sito con `--source git` | `git push`, compila il server |

```bash
mcdx push esempio.it
mcdx push                       # le volte dopo: dominio e server sono ricordati
mcdx link                       # a quale sito e server va questa cartella
```

Si inviano solo i file cambiati; un invio interrotto riprende da dove si era fermato.

## Opzioni

| Opzione | Uso |
| --- | --- |
| `--server <nome>` | un altro server |
| `--env NOME=valore` | variabile per la compilazione, ricordata per la cartella |
| `--message "…"` | messaggio del commit (siti git) |
| `--force` | invia anche se sembra non cambiato niente |

## Siti Astro

```bash
mcdx sites create esempio.it --source upload     # compili tu, il server pubblica
mcdx sites create esempio.it --source git        # il server compila a ogni push
mcdx sites editor esempio.it on --users anna@esempio.it   # pannello Keystatic sul server
```

## Esportazione in zip

Il sito statico pubblicato, in uno zip da caricare su qualsiasi hosting (o da tenere come archivio):

```bash
mcdx export esempio.it                  # sul computer: scarica qui esempio.it.zip
mcdx sites export esempio.it            # sul server: salvato in /root/site-archives
mcdx sites export esempio.it --version 20270110-153000   # una versione pubblicata prima
```

## Sito statico da uno zip

Un sito creato con `--source upload` riceve una nuova versione da uno zip (anche dal pannello):

```bash
mcdx sites upload esempio.it sito.zip
```

L'archivio viene controllato prima dell'estrazione (niente percorsi fuori dalla cartella, niente collegamenti); la versione precedente torna con `mcdx sites rollback`.
