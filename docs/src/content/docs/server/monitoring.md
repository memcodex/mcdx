---
title: Monitoring
description: CPU, memory, disk and network charts for your servers, with history and alerts, also for your clients.
sidebar:
  order: 8
---

MCDX installs [Beszel](https://github.com/henrygd/beszel) (MIT): a **hub** with the charts, users and alerts, and an
**agent** on every server you follow. The agent connects to the hub on its own (outbound WebSocket), so no port is opened
on the monitored server.

## The hub

On the server that hosts the panel (the name must point to it, without a proxy, for the certificate):

```bash
sudo mcdx monitor hub --host monitor.example.com
```

Open `https://monitor.example.com` and create the administrator (the first user who signs up).

## The agent on each server

In the hub, **Add system**: copy the key and the token. Then, on that server:

```bash
sudo mcdx monitor agent --hub https://monitor.example.com --key 'ssh-ed25519 AAAA…'
```

The token is asked without showing it (or `--token`). Within a minute the system shows as *up*.

## Your clients

In the hub settings create a user for each client and share their systems with them: each client sees only their own
servers. Alerts (CPU, memory, disk, bandwidth, temperature, status) are set per system.

## Other commands

| Command | What it does |
|---|---|
| `mcdx monitor status` | hub and agent on this server |
| `mcdx monitor update [version]` | new version of hub and agent (download checked with SHA-256) |
| `mcdx monitor agent off` | removes the agent |
| `mcdx monitor hub off` | stops the hub (the data stay in `/var/lib/beszel`) |
