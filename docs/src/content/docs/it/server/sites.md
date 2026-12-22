---
title: Siti
description: Creare, copiare, sospendere e spostare i siti.
sidebar:
  order: 2
---

## Creare

| Comando | Risultato |
| --- | --- |
| `mcdx create <dominio> [--php 8.3] [--no-www]` | sito PHP vuoto |
| `mcdx wordpress <dominio> --admin-email E` | sito con WordPress installato |
| `mcdx sites create <dominio> --admin-email E` | WordPress su `cms.<dominio>` + copia statica |

`www` si aggiunge da solo per i domini principali e non per i sottodomini; si cambia con `mcdx www <dominio> on|off`.

## Copie e staging

```bash
mcdx clone esempio.it staging.esempio.it      # protetto da password, fuori dai motori di ricerca
mcdx promote staging.esempio.it esempio.it    # il codice torna in produzione (database escluso)
```

Con `--db`, `promote` copia anche il database.

Una copia di WordPress **non invia email**: ordini, registrazioni, reset della password e moduli restano in *Strumenti →
Email bloccate*, così un negozio di staging non scrive ai clienti veri. Con `--mail` su `clone` le email restano attive.
Per qualsiasi WordPress in sviluppo:

```bash
mcdx mail-stop dev.esempio.it on                     # non parte niente
mcdx mail-stop dev.esempio.it on --to tu@studio.it   # tutto a te, con il destinatario vero nell'oggetto
mcdx mail-stop dev.esempio.it off                    # email di nuovo attive
```

## Gestione quotidiana

| Comando | A cosa serve |
| --- | --- |
| `mcdx suspend <dominio>` · `mcdx resume <dominio>` | pagina 503 / di nuovo online, dati intatti |
| `mcdx delete <dominio>` | elimina, con archivio finale in `/root/site-archives` |
| `mcdx delete <dominio> --later 24h` | sospende subito ed elimina alla scadenza (timer ogni 10 minuti); `mcdx delete <dominio> --cancel` annulla |
| `mcdx ssl <dominio>` | riprova il certificato HTTPS |
| `mcdx php <dominio> 8.3` | cambia versione di PHP |
| `mcdx php <dominio> set memory_limit=512M` | `php.ini` del sito |
| `mcdx perms <dominio>` | sistema proprietari e permessi |

## Importare da un altro hosting

```bash
mcdx import esempio.it --ssh utente@vecchio-host:/var/www/sito
mcdx import esempio.it --ftp ftp://utente@vecchio-host/public_html
mcdx import esempio.it --archive sito.zip --db dump.sql
```

Per gli hosting senza SSH, installa sul vecchio sito il plugin **MCDX Migrate** (`mcdx export-plugin`), poi
`mcdx import esempio.it --from <indirizzo mostrato dal plugin>`.
