---
title: Installazione sul computer
description: Il comando mcdx su Windows, macOS e Linux.
sidebar:
  order: 3
---

Scarica `mcdx-dev.tar.gz` e il programma di installazione dall'ultima release, poi:

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File install-dev.ps1 -Archivio mcdx-dev.tar.gz
```

```bash
# macOS e Linux
bash install-dev.sh mcdx-dev.tar.gz
```

Collega il server e controlla le versioni:

```bash
mcdx server add prod mcdx@ip-del-server --default
mcdx version
```

:::tip
Dopo ogni aggiornamento sul computer, aggiorna anche il server: `mcdx server update prod`.
:::
