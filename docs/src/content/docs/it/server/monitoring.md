---
title: Monitoraggio
description: Grafici di CPU, memoria, disco e rete dei tuoi server, con lo storico e gli avvisi, anche per i clienti.
sidebar:
  order: 8
---

MCDX installa [Beszel](https://github.com/henrygd/beszel) (MIT): un **hub** con i grafici, gli utenti e gli avvisi, e un
**agente** su ogni server che segui. L'agente si collega da solo all'hub (WebSocket in uscita), quindi sul server
controllato non si apre nessuna porta.

## L'hub

Sul server che ospita il pannello (il nome deve puntare a lui, senza proxy, per il certificato):

```bash
sudo mcdx monitor hub --host monitor.esempio.it
```

Apri `https://monitor.esempio.it` e crea l'amministratore (il primo utente che si registra).

## L'agente su ogni server

Nell'hub, **Aggiungi sistema**: copia la chiave e il token. Poi, su quel server:

```bash
sudo mcdx monitor agent --hub https://monitor.esempio.it --key 'ssh-ed25519 AAAA…'
```

Il token te lo chiede senza mostrarlo (oppure `--token`). Entro un minuto il sistema risulta *up*.

## I tuoi clienti

Nelle impostazioni dell'hub crea un utente per ogni cliente e condividi con lui i suoi sistemi: ogni cliente vede solo
i propri server. Gli avvisi (CPU, memoria, disco, banda, temperatura, stato) si impostano per ogni sistema.

## Altri comandi

| Comando | Cosa fa |
|---|---|
| `mcdx monitor status` | hub e agente su questo server |
| `mcdx monitor update [versione]` | nuova versione di hub e agente (download controllato con SHA-256) |
| `mcdx monitor agent off` | toglie l'agente |
| `mcdx monitor hub off` | ferma l'hub (i dati restano in `/var/lib/beszel`) |
