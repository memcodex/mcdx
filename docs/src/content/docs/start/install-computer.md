---
title: Install on your computer
description: The mcdx command on Windows, macOS and Linux.
sidebar:
  order: 3
---

The `mcdx` command on your computer does the work on files (templates, themes, Astro projects)
and sends everything else to your server over SSH. There is no account and no service in between.

**Requirements:** Python 3 with BeautifulSoup and PyYAML; Node.js for Astro projects; an SSH key.

Download `mcdx-dev.tar.gz` and the installer from the latest release, then:

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File install-dev.ps1 -Archivio mcdx-dev.tar.gz
```

```bash
# macOS and Linux
bash install-dev.sh mcdx-dev.tar.gz
```

## Connect a server

```bash
mcdx server add prod mcdx@server-ip --default
mcdx version          # version here and on the server
```

The user on the server needs `sudo` without password for `/usr/local/sbin/mcdx` only.
`mcdx server list`, `mcdx server default <name>` and `--server <name>` on any command choose the server.

## Updates

```bash
mcdx server update prod
```

`mcdx version` warns when your computer and the server have different packages.

:::note[Windows]
An argument containing `&` must be wrapped in single and double quotes: `'"a&b"'`.
:::
