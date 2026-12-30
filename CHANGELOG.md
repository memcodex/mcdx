# Changelog

Versions follow [semantic versioning](https://semver.org/).

## [0.1.0] – unreleased

First public release of MCDX JAM Suite: MCDX Server, MCDX Sites and MCDX Pages.

**MCDX Server**
- `mcdx`: WordPress sites, several PHP versions (`mcdx php <domain> <version> --snap` takes a snapshot before switching), a kind for each site in `mcdx list` (sviluppo, cms, online; `mcdx tag`), new sites, previews and zips from a snapshot (`mcdx snap clone`, `snap preview`, `snap zip`), automatic snapshots only when something changed, locally and in the bucket (`mcdx snap auto`), drop-down submenus on phones (closed until tapped), a full WordPress copy to take elsewhere (`mcdx wp-export`), a check before turning a shop hybrid (`mcdx sites shop <domain> check`), new hybrid shops with WooCommerce installed (`mcdx sites shop <domain> ibrido --install`), the static copy moved from the preview to the production domain (`mcdx sites domain`), MCDX Mood or an HTML template (zip) installed straight from the server (`mcdx sites theme <domain> --mcdx-mood | --from-template`), `mcdx status` for the server at a glance, `--json` output for the commands a control panel reads (list, info, snapshots, backups, updates, access, pause, email, monitoring, forms and their messages) and a JSON report with steps and outcome for every other command, HTTPS (with retries when a name has just been created), Authelia sessions in a private Redis (restarts sign nobody out), passwords changed in Authelia kept when the configuration is rewritten, a default server on IPv4 and IPv6 so an unknown name never gets another site, sites under maintenance (`mcdx suspend --maintenance`), deferred deletion that can be undone (`mcdx delete --later 24h`, `--cancel`), deleted sites restored from their archive (`mcdx archive`), files unlocked for a while (`mcdx wp-lock off --for 1h`), the maintenance page also on Vercel, Netlify and Cloudflare Pages, bucket snapshots for clones, previews and zips, anonymous page views next to the click counter (page, referrer domain, device, country; no cookies, no IP stored, also with forms on the server), a privacy check of the published pages (`mcdx privacy-check`), redirects and server senders readable as JSON, staging, clones and promotion, import from other hosts;
  copies send no email (`mcdx mail-stop`, also for any WordPress in development), local applications behind Authelia (`mcdx app`); the Authelia login pages of every protected address lead to the one address that hosts them for the domain
  (`mcdx import`, MCDX Migrate plugin).
- Access with Authelia on the server (password and second factor) or Cloudflare Access; single sign-on into
  WordPress; «Your sites» page; automatic sleep of unused CMSs; `mcdx access user` to manage one person
  (e.g. an agency) across many sites.
- Encrypted restic backups to one or more S3 destinations, status per site in the WordPress dashboard,
  `mcdx recover` to rebuild a whole server, snapshots from WordPress (the result of a restore shows in the admin and, with the server SMTP, arrives by email).
- WordPress updates on request with a backup first (`mcdx wp-update`); automatic updates off by default.
- Outgoing email via SMTP; forms received on the server, on Scaleway or on Cloudflare; WordPress email
  through the server SMTP via a local relay (`mcdx email wordpress`); other programs can keep their own sender
  (`mcdx email sender add`).
- Redirects of pages and whole domains, on Cloudflare and on the server.
- Resource monitoring with Beszel (MIT): `mcdx monitor hub` and `mcdx monitor agent`, with charts, alerts and a user per client.
- `PROVIDER=` in mcdx.conf and site data (public address, CDN, SMTP host, forms) written into the publishing plugin
  for other plugins, such as privacy pages.
- Server profiles (`mcdx profile`), log cleanup, Bleemeo monitoring URLs, `mcdx version` with package check.
- Locked WordPress users (`mcdx wp-users`): created, changed and deleted only by `mcdx` or the panel, approved list outside WordPress, hourly check; on by default for new WordPress sites.
- Own SMTP key per sender (`mcdx email key`), e.g. one Plunk project per site so contacts stay separate.
- Authelia: the certificate check stays outside the login; when the site hosting the login page changes, the other sites of the domain are rewritten to point to it.
- `mcdx ssl status`, clearer certificate errors, `mcdx sites switch-cms`, `mcdx sites upload`, hybrid shop catalogue on Cloudflare Pages (`--nome-origine`), shop REST APIs on the public domain (`--rest`), IPv4-only DNS by default, heavy jobs at low priority.

**MCDX Sites**
- WordPress themes: menu items keep "Open link in a new tab", the link relationship (XFN) and the title attribute set in Appearance → Menus.
- Static copy of WordPress sites with the CMS on a subdomain; Pagefind search; privacy-friendly click counter.
- Template → WordPress block theme: fields, taxonomies, content types (`data-mcdx-tipo`), menus, sample content,
  theme screenshot, automatic phone menu.
- MCDX Mood starter (`mcdx mood`) with the Questrial font; **Aspetto MCDX** panel (colours with clear names,
  uploadable fonts, shapes, backgrounds of site, header and footer, live preview); admin area in the Mood style
  (dashboard with publishing, drafts, backups and support form, guide).
- Hybrid WooCommerce shop: static catalogue, dynamic cart and checkout on the same domain.
- Static site served by the server, Cloudflare Pages, Vercel, Netlify, Cloudflare cache or an S3 bucket (e.g. HostMyServers);
  with a bucket the bare domain points to the server, which redirects it to `www`.
- Astro + Keystatic sites from upload, git or a panel on the server; `mcdx sites audit` before a conversion.
- `mcdx push` from Windows, macOS and Linux: only changed files, resumable.
- `mcdx-mirror.sh`: static copy of any site from any computer.

**MCDX Pages**
- Every template section is a Gutenberg block («Sezioni del sito»), with a full-width page template. Other WordPress blocks between sections stay within the sections' margins (full width still runs edge to edge). Post lists can show one category; new «Articolo in evidenza» section for a chosen post.
- Section backgrounds: colour with transparency, gradient, image with dark overlay, position, fixed.
- Pages composed with the previous editor are converted to blocks automatically.
- Section previews in the inserter; theme images next to the media library; section spacing that replaces the
  template's own.
- Aspetto MCDX: transparent header over the first section, icons next to the menu; sub-menus in generated themes. Fonts installed from Google Fonts with the WordPress font library show up in Aspetto MCDX, served from the site.
- Sample pages, posts and menus are installed once: later pushes keep your menu and your deletions, and update
  only the sample pages nobody edited, or made only of sections the new template no longer has. Their copies in
  other languages (Polylang) follow, when untouched or outdated in the same way, and the push lists them to translate.

**Experimental** (`src/experimental/`): Bunny CDN, AWS S3 + CloudFront, Scaleway Edge Services,
edge VPS (`mcdx edge`) and Scaleway DNS with health checks (`mcdx dns`).

**Removed before release**
- The previous page editor (MCDX Builder, based on Puck) and the composed pages for Astro (`/costruttore`):
  pages are composed in Gutenberg.
