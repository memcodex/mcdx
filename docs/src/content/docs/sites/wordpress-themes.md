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
- **menus**: main and footer, with sub-menus (drop-down on desktop, indented on the phone) and an automatic phone menu if the template has none;
- **header and footer** editable from the dashboard: brand (logo or text), contacts, social links;
- **fields** (ACF) for the parts marked in the template;
- **content types** from `data-mcdx-tipo` (e.g. «Reviews»), with taxonomies and the «Featured» box;
- **sections** as Gutenberg blocks: see [MCDX Pages](/pages/overview/);
- the **Aspetto MCDX** panel and the Mood-style admin: see [MCDX Mood](/sites/mood/);
- a theme screenshot taken from the template.

Sample pages, sample posts and menus are created **once**, at the first install. On later pushes:

- the menu is left as you arranged it in Appearance → Menus;
- sample posts and pages you deleted stay deleted;
- pages you edited are never touched; sample pages nobody has edited take the template's new sections;
- new pages of the template are added (add them to the menu yourself).

To generate the theme without installing it: `mcdx template my-template/ out/ --wordpress`.
