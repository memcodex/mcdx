---
title: WordPress themes
description: From a marked template to a block theme with fields, menus and sections.
sidebar:
  order: 4
---

From the template folder on your computer:

```bash
mcdx push cms.example.com
```

`mcdx push` recognises a template, generates the theme and installs it in the site's WordPress,
with sample pages and menus. Run it again after every change to the template.

## What the theme contains

- a **block theme** for the Site Editor, with the template's CSS and scripts;
- **menus**: main and footer, with an automatic phone menu if the template has none;
- **header and footer** editable from the dashboard: brand (logo or text), contacts, social links;
- **fields** (ACF) for the parts marked in the template;
- **content types** from `data-mcdx-tipo` (e.g. «Reviews»), with taxonomies and the «Featured» box;
- **sections** as Gutenberg blocks: see [MCDX Pages](/pages/overview/);
- the **Aspetto MCDX** panel and the Mood-style admin: see [MCDX Mood](/sites/mood/);
- a theme screenshot taken from the template.

Existing pages are never overwritten; new sample pages are added only the first time.

To generate the theme without installing it: `mcdx template my-template/ out/ --wordpress`.
