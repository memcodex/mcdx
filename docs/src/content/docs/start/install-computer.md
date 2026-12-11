---
title: Install on your computer
description: The mcdx command on Windows, macOS and Linux.
sidebar:
  order: 3
---

Download `mcdx-dev.tar.gz` and the installer from the latest release, then:

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File install-dev.ps1 -Archivio mcdx-dev.tar.gz
```

```bash
# macOS and Linux
bash install-dev.sh mcdx-dev.tar.gz
```

Connect your server and check the versions:

```bash
mcdx server add prod mcdx@server-ip --default
mcdx version
```

:::tip
After every update on your computer, update the server too: `mcdx server update prod`.
:::
