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
