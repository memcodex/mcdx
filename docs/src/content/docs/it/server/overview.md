---
title: Panoramica
description: Cosa gestisce MCDX Server e com'è fatto un sito.
sidebar:
  order: 1
---

MCDX Server gestisce tutti i siti di un VPS con il comando `mcdx`: creazione, PHP, HTTPS, WordPress,
accessi, backup, email, moduli e redirect.

## Come è isolato un sito

| Parte | Per ogni sito |
| --- | --- |
| Utente di sistema | sì, con la sua cartella `/var/www/<dominio>` |
| Pool PHP-FPM | sì, `ondemand`, con `open_basedir` sulla cartella del sito |
| Database | sì, con il suo utente |
| HTTPS | certificato Let's Encrypt, rinnovato da solo |

## Configurazione

Le impostazioni stanno in `/etc/mcdx/mcdx.conf` (per esempio `EMAIL`, `TIMEZONE`, `MAX_CHILDREN`, `PHP_MEMORY_LIMIT`).
`DATI=ue` tiene i dati nell'Unione Europea: i servizi che passano da Cloudflare vengono rifiutati.
I record DNS sono di norma solo IPv4; con `IPV6=1` e `SERVER_IP6` si aggiungono i record `AAAA`.
I lavori pesanti (pubblicazione, backup, importazioni) girano a priorità bassa, così i siti continuano a rispondere; OPcache ha 128 MB e 30.000 file, condivisa dai siti con la stessa versione di PHP.

## Comandi utili

| Comando | A cosa serve |
| --- | --- |
| `mcdx list` | siti e stato |
| `mcdx info <dominio>` | dettagli e credenziali del database |
| `mcdx data` | dove stanno i dati e quali servizi esterni si usano |
| `mcdx refresh --all` | riscrive vhost e pool PHP con la versione attuale |
| `mcdx logs` | spazio occupato dai log |
