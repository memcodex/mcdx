---
title: Comandi
description: I comandi di mcdx più usati.
sidebar:
  order: 1
---

Tutte le opzioni con `mcdx help` sul server e `mcdx sites`. Sostituisci `<dominio>` con il tuo sito. Ogni sezione della documentazione ha le sue tabelle.

## Siti

| Comando | A cosa serve |
| --- | --- |
| `mcdx list` | siti e stato |
| `mcdx wordpress <dominio> --admin-email E` | nuovo sito WordPress |
| `mcdx sites create <dominio> --admin-email E` | WordPress su `cms.<dominio>` + copia statica |
| `mcdx clone <sorgente> <nuovo>` | copia di un sito (es. staging) |
| `mcdx suspend <dominio>` · `resume <dominio>` | offline / di nuovo online |

## WordPress

| Comando | A cosa serve |
| --- | --- |
| `mcdx wp-check --all` | aggiornamenti disponibili |
| `mcdx wp-update <dominio>` | backup, poi aggiorna tutto |
| `mcdx wp-autoupdate <dominio> on` | aggiornamenti di sicurezza del core automatici |

## Siti statici

| Comando | A cosa serve |
| --- | --- |
| `mcdx sites publish <dominio>` | rigenera e pubblica la copia statica |
| `mcdx sites cdn <dominio> status` | dove è servito il sito |

## Backup

| Comando | A cosa serve |
| --- | --- |
| `mcdx backup status` | ultimo esito |
| `mcdx backup run [dominio]` | backup adesso |
| `mcdx backup restore <dominio>` | ripristina file e database |
