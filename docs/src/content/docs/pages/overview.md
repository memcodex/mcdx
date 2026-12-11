---
title: Overview
description: Template sections as Gutenberg blocks.
sidebar:
  order: 1
---

MCDX Pages turns every section of your template into a Gutenberg block, in the **Sezioni del sito** category.
You compose pages in the normal block editor; the site keeps the template's design.

## Where sections come from

Every part of a page between menu and footer becomes a section:

- titles, paragraphs and texts → text fields;
- images and backgrounds → image fields;
- links and buttons → text and address;
- identical items side by side (cards, testimonials, questions) → a list you can extend and reorder;
- lists of posts marked with `data-mcdx="elenco"` → a section filled with the real posts.

Classes, columns and structure stay fixed, so the design cannot break. Sections that are the same on several
pages become one block. See the names MCDX will use with `mcdx blocks <template>`.

## Full width

Pages, posts and content types made of sections use the **full-width** template automatically.
