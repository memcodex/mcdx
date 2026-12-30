---
title: WordPress
description: Aggiornamenti, blocco dei file, cache e WP-CLI.
sidebar:
  order: 3
---

## Aggiornamenti

Gli aggiornamenti automatici di WordPress sono **spenti** di proposito: un aggiornamento non rompe mai un sito mentre nessuno lo controlla.

| Comando | A cosa serve |
| --- | --- |
| `mcdx wp-check --all` | aggiornamenti disponibili, senza installarli |
| `mcdx wp-update <dominio> \| --all` | prima il backup, poi core, plugin, temi, traduzioni |
| `mcdx wp-autoupdate <dominio> on` | aggiornamenti di sicurezza del core automatici |

## Protezione

| Comando | A cosa serve |
| --- | --- |
| `mcdx wp-lock <dominio> on` | i file di WordPress non si possono modificare (gli aggiornamenti passano comunque da `mcdx`) |
| `mcdx wp-users <dominio> lock on` | gli utenti si aggiungono, modificano ed eliminano solo da `mcdx` o dal pannello; un utente scritto direttamente nel database non entra |
| `mcdx auth <dominio> on` | password e noindex, per gli staging |
| `mcdx wp-password <dominio> [utente]` | nuova password per un utente |

### Utenti bloccati

Attivo di norma sui WordPress nuovi. L'elenco degli approvati sta fuori da WordPress (il sito lo legge, lo scrive solo root):
un utente scritto direttamente nel database non entra e il controllo orario lo elimina; i cambi di ruolo fatti dal sito vengono annullati.

```bash
mcdx wp-users esempio.it                        # utenti e se sono approvati
mcdx wp-users esempio.it add anna@esempio.it --role editor --name "Anna Rossi"
mcdx wp-users esempio.it role anna@esempio.it author
mcdx wp-users esempio.it remove anna@esempio.it --reassign marco@esempio.it
mcdx wp-users esempio.it approve                # dopo un cambio voluto: gli utenti di adesso diventano gli approvati
mcdx wp-users esempio.it check                  # quello che fa il timer orario
```

Le password per le applicazioni sono disattivate; WP-CLI tramite `mcdx wp` continua a funzionare.

## Prestazioni

| Comando | A cosa serve |
| --- | --- |
| `mcdx cache <dominio> on` | pagine nella cache di Cloudflare, svuotata a ogni modifica |
| `mcdx cache <dominio> local on` | cache delle pagine sul server (nginx), senza Cloudflare |
| `mcdx wpcron <dominio> on` | attività pianificate di WordPress dal cron di sistema |
| `mcdx db optimize <dominio>` | pulizia e compattazione del database |

## Tutto il resto

```bash
mcdx wp esempio.it plugin list
```

esegue qualsiasi comando WP-CLI come utente del sito.

## Lingue

Un sito WordPress in più lingue, con [Polylang](https://wordpress.org/plugins/polylang/):

```bash
mcdx wp-lang esempio.it it en --copy     # italiano principale, inglese su /en/
mcdx wp-lang esempio.it status
```

La prima lingua è la principale (indirizzi senza prefisso); le altre stanno in `/xx/`.
`--copy` crea le copie collegate di pagine, articoli e menu, da tradurre nell'editor. Quando un template nuovo cambia le sezioni di una pagina, il push le porta anche nelle copie (non in quelle già tradotte) e le elenca da tradurre.
Il tema generato da MCDX mostra il selettore di lingua nel menu principale e la copia statica comprende tutte le lingue.
