---
title: Convert an existing WordPress site
description: Move a WordPress site to MCDX and publish it as a static site.
sidebar:
  order: 1
---

You have a WordPress site on another host and want it faster and safer, without changing how people write.

1. **Check the site before moving it.** The audit lists paid fonts, external services and commercial
   plugins whose licence must be moved to the new address.

   ```bash
   mcdx sites audit --url https://example.com
   ```

2. **Import it.** With SSH access to the old host:

   ```bash
   mcdx import example.com --ssh user@old-host:/var/www/example
   ```

   Without SSH, install the MCDX Migrate plugin on the old site (`mcdx export-plugin` creates it) and import
   from the address the plugin shows: `mcdx import example.com --from <address>`.

3. **Convert it.** WordPress moves to `cms.example.com`; `example.com` becomes the static copy.

   ```bash
   mcdx sites convert example.com
   ```

4. **Protect the CMS.**

   ```bash
   mcdx access cms.example.com on --via authelia --users anna@example.com
   ```

5. **Move the DNS** to the server (with Cloudflare: `mcdx cloudflare zone example.com --switch-dns`) and check:

   ```bash
   mcdx sites status example.com
   ```

6. **Turn on what you need:** search (`mcdx sites search example.com on`), contact forms
   (`mcdx sites forms example.com on`), backups (`mcdx backup status`).

If something is wrong, `mcdx sites revert example.com` brings back a normal WordPress.
