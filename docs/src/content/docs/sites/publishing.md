---
title: Publishing from your computer
description: mcdx push for themes, templates and Astro projects.
sidebar:
  order: 6
---

`mcdx push` publishes the folder you are in:

| Folder | What happens |
| --- | --- |
| HTML template | theme generated and installed in WordPress |
| Generated theme | theme installed in WordPress |
| Astro project, site with `--source upload` | built on your computer, compiled folder sent |
| Astro project, site with `--source git` | `git push`, the server builds |

```bash
mcdx push example.com
mcdx push                       # next times: domain and server are remembered
mcdx link                       # which site and server this folder goes to
```

Only changed files are sent; an interrupted transfer resumes where it stopped.

## Options

| Option | Use |
| --- | --- |
| `--server <name>` | another server |
| `--env NAME=value` | variable for the build, remembered for the folder |
| `--message "…"` | commit message (git sites) |
| `--force` | send even if nothing seems changed |

## Astro sites

```bash
mcdx sites create example.com --source upload     # you build, the server serves
mcdx sites create example.com --source git        # the server builds at every push
mcdx sites editor example.com on --users anna@example.com   # Keystatic panel on the server
```
