---
title: HTML templates
description: Mark a template so MCDX knows titles, lists and fields.
sidebar:
  order: 3
---

Any HTML template (Bootstrap, Tailwind, hand-made) can become a WordPress theme or an Astro project.
MCDX reads the structure; `data-mcdx` attributes tell it what each part is.

## Automatic marking

```bash
mcdx mark my-template/ marked/
```

It writes a marked copy, a preview with the regions highlighted and `resoconto.md` with what it found.
The VS Code extension in `vscode/` shows the proposals inline.

## Main attributes

| Attribute | Meaning |
| --- | --- |
| `data-mcdx="elenco"` · `"ultimi"` · `"correlati"` | list of posts (all, latest, related) |
| `data-mcdx="articolo"` | the card used as a model for each post |
| `data-mcdx="titolo"` · `"data"` · `"autore"` · `"immagine"` · `"riassunto"` · `"categoria"` · `"link"` | fields of a post |
| `data-mcdx="esempio"` | sample element, removed from the theme |
| `data-mcdx-campo="Price"` | name of a field in a section |
| `data-mcdx-voce="Service"` | name of one item in a repeated list |
| `data-mcdx-elenco="Paragraphs"` | name of a list, on its first item |
| `data-mcdx-mattone="Name"` | name of a section |
| `data-mcdx-tipo="Review"` + `data-mcdx-tipo-plurale="Reviews"` | on `<body>`: the posts of this page are a content type of their own |

Attributes never reach the published site.

## Other tools

| Command | What it does |
| --- | --- |
| `mcdx ruoli <template>` | role of each page: home, inner page, post, list, category |
| `mcdx blocks <template>` | the sections MCDX Pages will create |
| `mcdx risorse <folder>` | copies Google Fonts and CDN libraries into the site |
