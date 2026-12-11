---
title: Your first site
description: From the MCDX Mood starter to a published static site in a few commands.
sidebar:
  order: 4
---

This walk-through creates a site with WordPress as CMS and a static public copy, using the MCDX Mood starter.

1. **Create the site on the server.** WordPress goes on `cms.example.com`, the static copy on `example.com`.

   ```bash
   mcdx sites create example.com --admin-email you@example.com
   ```

2. **Protect the CMS** with Authelia (password and second factor):

   ```bash
   mcdx access cms.example.com on --via authelia --users you@example.com
   ```

3. **Copy the starter** on your computer and send the theme:

   ```bash
   mcdx mood C:\sites\example
   cd C:\sites\example
   mcdx push cms.example.com
   ```

   The theme arrives with sample pages, menus and the **Aspetto MCDX** panel.

4. **Write and publish.** Every change in WordPress republishes the static copy within a minute.
   You can also publish by hand:

   ```bash
   mcdx sites publish example.com
   mcdx sites status example.com
   ```

5. **Choose where it is served** (optional): `mcdx sites online example.com cloudflare` for Cloudflare Pages.
