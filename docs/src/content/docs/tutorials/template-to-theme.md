---
title: From an HTML template to a WordPress theme
description: Turn a bought or hand-made template into an editable WordPress site.
sidebar:
  order: 2
---

You have an HTML template (Bootstrap, Tailwind, hand-made) and want the client to edit it in WordPress.

1. **Mark the template.**

   ```bash
   mcdx mark my-template\ marked\
   ```

   Open `marked\index.anteprima.html` (one preview per page): the regions MCDX recognised are highlighted. Read `resoconto.md` and fix what is
   wrong by hand, for example `data-mcdx="elenco"` on the list of posts or `data-mcdx-campo="Price"` on a field.

2. **See the sections** MCDX Pages will create:

   ```bash
   mcdx blocks marked\
   ```

3. **Create the site** on the server, if it does not exist:

   ```bash
   mcdx sites create example.com --admin-email you@example.com
   ```

4. **Send the theme** from the template folder:

   ```bash
   cd marked
   mcdx push cms.example.com
   ```

   The theme is installed with sample pages and menus. Every page of the template made of sections opens
   already composed in the block editor.

5. **Adjust the look** in **Appearance → Aspetto MCDX**: colours, fonts, backgrounds.

6. **Change the template and push again.** Content written in WordPress stays; the theme is updated.
