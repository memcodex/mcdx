---
title: Backup
description: Backup cifrati, ripristino, istantanee e recupero del server.
sidebar:
  order: 5
---

I backup usano **restic**: cifrati, deduplicati, su una o più destinazioni S3 (AWS, OVHcloud, qualsiasi S3).
Conserva la password di restic fuori dal server.

## Configurare

```bash
mcdx backup setup ovh       # aggiunge una destinazione; il backup notturno parte su tutte
mcdx backup dests
```

## Usare

| Comando | A cosa serve |
| --- | --- |
| `mcdx backup status` | ultimo esito e prossima esecuzione |
| `mcdx backup run [dominio]` | backup adesso |
| `mcdx backup list [dominio]` | backup disponibili |
| `mcdx backup restore <dominio> [snapshot]` | ripristina file e database |
| `mcdx backup --dest ovh list <dominio>` | lo stesso, su un'altra destinazione |

La bacheca di WordPress di ogni sito mostra lo stato del backup.

## Istantanee

Copie locali veloci prima di modifiche rischiose:

```bash
mcdx snap esempio.it "prima del nuovo tema"
mcdx snap list esempio.it
mcdx snap restore esempio.it last
```

`mcdx snap-plugin <dominio> on` porta le istantanee anche nel pannello di WordPress. Quando il server ha finito un ripristino, la prima pagina della bacheca mostra l'esito, anche dopo un nuovo accesso; con l'SMTP del server (`mcdx email smtp`) chi l'ha chiesto lo riceve anche per email.

## Un server nuovo

```bash
mcdx recover            # ricrea tutti i siti dai backup, con le stesse credenziali
```
