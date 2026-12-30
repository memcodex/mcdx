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

## Export as a zip

The published static site, as a zip you can upload to any hosting (or keep as an archive):

```bash
mcdx export example.com                 # on your computer: downloads example.com.zip here
mcdx sites export example.com           # on the server: saved in /root/site-archives
mcdx sites export example.com --version 20270110-153000   # an earlier published version
```

## Static site from a zip

A site created with `--source upload` gets a new version from a zip (also from the panel):

```bash
mcdx sites upload example.com site.zip
```

The archive is checked before extraction (no paths outside the folder, no links); the previous version can be restored with `mcdx sites rollback`.
