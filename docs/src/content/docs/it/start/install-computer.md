---
title: Installazione sul computer
description: Il comando mcdx su Windows, macOS e Linux.
sidebar:
  order: 3
---

Il comando `mcdx` sul computer lavora sui file (template, temi, progetti Astro)
e manda tutto il resto al tuo server via SSH. Nessun account e nessun servizio in mezzo.

**Serve:** Python 3 con BeautifulSoup e PyYAML; Node.js per i progetti Astro; una chiave SSH.

Scarica `mcdx-dev.tar.gz` e il programma di installazione dall'ultima release, poi:

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File install-dev.ps1 -Archivio mcdx-dev.tar.gz
```

```bash
# macOS e Linux
bash install-dev.sh mcdx-dev.tar.gz
```

## Collegare un server

```bash
mcdx server add prod mcdx@ip-del-server --default
mcdx version          # versione qui e sul server
```

L'utente sul server deve avere `sudo` senza password solo per `/usr/local/sbin/mcdx`.
`mcdx server list`, `mcdx server default <nome>` e `--server <nome>` su qualsiasi comando scelgono il server.

## Aggiornamenti

```bash
mcdx server update prod
```

`mcdx version` avvisa se computer e server hanno pacchetti diversi.

:::note[Windows]
Un argomento che contiene `&` va tra apici singoli e doppi: `'"a&b"'`.
:::
