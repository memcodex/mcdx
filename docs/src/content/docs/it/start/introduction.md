---
title: Introduzione
description: Cos'è MCDX e a chi serve.
sidebar:
  order: 1
---

MCDX trasforma qualsiasi VPS in un server per più siti, gestito con un solo comando: `mcdx`.
WordPress resta dove serve, per scrivere i contenuti; chi visita il sito riceve pagine statiche, veloci e difficili da attaccare.

È pensato per agenzie, freelance e sviluppatori che curano siti di contenuti.

## Le tre parti

| Parte | Cosa fa |
| --- | --- |
| **MCDX Server** | siti, WordPress, PHP, HTTPS, accesso, backup, email, moduli |
| **MCDX Sites** | copie statiche, temi generati da template HTML, MCDX Mood, pubblicazione dal computer |
| **MCDX Pages** | sezioni del template come blocchi di Gutenberg |

## Come funziona un sito

1. Scrivi in WordPress su un indirizzo protetto (per esempio `cms.esempio.it`).
2. MCDX pubblica una copia statica sull'indirizzo pubblico (`esempio.it`).
3. La copia statica è servita dal server, da Cloudflare o da un bucket S3.
