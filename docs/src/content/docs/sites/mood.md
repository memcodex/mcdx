---
title: MCDX Mood
description: The design starter, the Aspetto MCDX panel and the admin in Mood style.
sidebar:
  order: 5
---

MCDX Mood is a black and white design with the Questrial font, made to be changed.

```bash
mcdx mood C:\sites\example      # copy the starter
cd C:\sites\example
mcdx push cms.example.com         # install the theme
```

The starter is a normal marked template: edit its HTML and CSS, then push again.

## Aspetto MCDX

In WordPress, **Appearance → Aspetto MCDX** changes the look without touching code, with a live preview:

| Setting | What it changes |
| --- | --- |
| Colours | the theme palette, with names that say the hue |
| Fonts | template fonts, system fonts, fonts you upload (WOFF2, WOFF, TTF, OTF, up to 5 MB) or installed from Google Fonts in Editor → Styles → Typography (WordPress copies them to the site) |
| Shapes | corners, spacing, sizes |
| Backgrounds | site, header and footer background and text colour |
| Header | transparent over the first section (home only or every page), solid again when scrolling |
| Header icons | GitHub, LinkedIn, Instagram, Facebook, X, YouTube, TikTok, WhatsApp, Telegram, Bluesky, Mastodon, Threads, Pinterest, email, phone: next to the menu, only those you fill in |

**Restore** goes back to the template's values. Header settings show on the site after saving, not in the live preview.

## Admin

The admin area follows the Mood style:

- **Bacheca MCDX**: last publication, drafts, comments, backup status, latest items;
- **Serve una mano?**: a support form that sends an email to the address you set;
- **Guida**: a short guide for people who write;
- a shorter menu for non-administrators.

WordPress's own dashboard is still at `index.php?wp=1`.
