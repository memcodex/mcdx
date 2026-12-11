# MCDX Mood

Variables, components and ready-made blocks for light websites. One file, no build step, no CDN.

```html
<link rel="stylesheet" href="mcdx.css">
```

## Change the look with variables

Everything reads a handful of variables. Override them in your own stylesheet (the `cliente` layer always wins, no `!important` needed):

```css
@layer cliente {
  :root {
    --colore-primario: #0b5fa5;   /* primary colour */
    --font-titoli: "Fraunces", Georgia, serif;
    --raggio: 12px;               /* corner radius: small = ½, large = ×2 */
    --ombra-forza: 1.4;           /* shadow strength: 0 = flat */
  }
}
```

Dark theme: `<html data-tema="scuro">`, or `data-tema="auto"` to follow the visitor's system.

## What's inside

- **Layers**: `base` (variables, reset), `struttura` (container, sections, grids), `componenti` (buttons, cards, fields), `mattoni` (blocks), `cliente` (your overrides).
- **Blocks** (`template/index.html`): hero with image, services, text and image, numbers, testimonials, FAQ (no JavaScript), contacts, latest news, call to action, header and footer. Blocks adapt to the space they get.
- **Starter site** (`template/`): home, news list and article. Placeholder images are plain SVG.

## With MCDX

`template/` is a regular MCDX template, so every section becomes a block in **MCDX Pages**:

```sh
mcdx sites template --mcdx-mood my-site                 # Astro + Keystatic
mcdx sites template --mcdx-mood my-theme --wordpress    # WordPress block theme, colours and fonts in Styles
```

No code needed to change the look afterwards:

- **Astro + Keystatic**: the *Appearance* panel has logo, favicon, phone icon (180/192/512 px generated at build), colours, fonts and the MCDX Mood adjustments (corner radius, shadow strength, content width).
- **WordPress**: colours and fonts in *Appearance → Editor → Styles*; logo and the MCDX Mood adjustments in *Appearance → Theme settings*; the template favicon becomes the site icon (*Settings → General*).

The brand font of Memcodex is Glacial Indifference; the stylesheet falls back to Questrial, Century Gothic and the system font. Host your font files with the site.

License: MIT. Part of MCDX – https://mcdx.dev
