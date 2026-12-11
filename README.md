# MCDX JAM Suite

**One VPS for many WordPress and static sites, managed from the command line. A control panel without the panel.**

MCDX turns any VPS into a multi-site server with a single command: `mcdx`. WordPress stays where it is useful,
for writing content; visitors get fast static pages that are hard to attack. It is made for agencies,
freelancers and developers who look after content sites.

Documentation: **https://docs.mcdx.dev** (English, Italiano) · Version: **0.1.0**

The suite has three parts:

- **MCDX Server**: the server and its sites (WordPress, PHP, static), access control, backups, email, forms.
- **MCDX Sites**: static sites from WordPress or from an HTML template, WordPress themes generated from templates,
  publishing from your computer, and MCDX Mood, the design starter.
- **MCDX Pages**: page sections for the block editor. Every section of a template becomes a Gutenberg block
  («Sezioni del sito»), with backgrounds, spacing and the site's own look.

---

## What it does (0.1.0)

**Server**
- Any VPS with Debian or Ubuntu: `install-stack.sh` sets up nginx (or Apache), PHP-FPM, MariaDB, firewall, fail2ban.
- **WordPress** with write-locked files (`mcdx wp-lock`), Cloudflare cache, several PHP versions, automatic HTTPS,
  updates tested and applied on request (`mcdx wp-update`).
- **Access with Authelia** on the server (user, password and second factor, no external service) or with
  Cloudflare Access; single sign-on into WordPress; a «Your sites» page for people who manage several sites;
  **automatic sleep** for unused CMSs, woken up when an authorised person signs in.
- **Encrypted backups** with restic to one or more S3 destinations, status shown in the WordPress dashboard,
  full server rebuild with `mcdx recover`.
- **Outgoing email** via any SMTP service, **forms** received on the server, redirects of pages and whole domains.

**Sites**
- **WordPress → static**: the CMS on a protected subdomain, the public site in HTML, republished automatically.
- **Template → WordPress → static**: a marked HTML template (`data-mcdx-…`) becomes a block theme with fields,
  taxonomies, content types (e.g. «Reviews»), menus and sample content.
- **MCDX Mood**: the design starter (`mcdx mood <folder>`), with the **Aspetto MCDX** panel (colours, fonts —
  including uploaded ones — shapes, live preview) and an admin area in the Mood style (dashboard, support, guide).
- **WooCommerce → hybrid shop**: static catalogue, cart and checkout from WooCommerce on the same domain.
- **Where the static site is served**: the server, Cloudflare Pages, Cloudflare cache, or an S3 bucket
  (e.g. HostMyServers) with the bare domain redirected by the server.
- **Publishing from your computer** (`mcdx push`, Windows too): sends only changed files and resumes after interruptions.

**Pages**
- Template sections as Gutenberg blocks, full-width page template, backgrounds (colour, gradient, image with overlay).
- Older composed pages are converted to blocks automatically.

**Experimental** (in `src/experimental/`, working but lightly tested): Bunny CDN, AWS S3 + CloudFront,
Scaleway Edge Services, edge VPS with a copy of the static sites and Scaleway DNS with health checks.

## Requirements

- VPS with Debian 12–13 or Ubuntu 22.04–24.04, root access (or sudo)
- A domain with DNS on Cloudflare (recommended)
- Optional: one or more S3 buckets for backups, an SMTP service for email

## Install on the server

```bash
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/install-stack.sh
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/mcdx
curl -fsSLO https://github.com/memcodex/mcdx/releases/latest/download/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

sudo STACK=lemp DOMAIN=server.example.com EMAIL=you@example.com bash install-stack.sh
sudo install -m 700 mcdx /usr/local/sbin/mcdx

sudo mcdx wordpress example.com --admin-email you@example.com
```

## On your computer (Windows, macOS, Linux)

```powershell
powershell -ExecutionPolicy Bypass -File install-dev.ps1 -Archivio mcdx-dev.tar.gz   # Windows
mcdx server add prod mcdx@server-ip
mcdx mood C:\sites\new-site           # MCDX Mood starter
cd C:\sites\new-site
mcdx push example.com                 # theme, sample pages and menus in the site's WordPress
```

On macOS and Linux use `install-dev.sh`. Update the server from your computer: `mcdx server update <name>`.
On Windows, an argument containing `&` goes in single and double quotes: `'"a&b"'`.

All commands: `mcdx help`. Version here and on the server: `mcdx version`.

The commands and messages are currently in Italian; the documentation is in English and Italian.

## Repository layout

| Path | Contents | Licence |
|---|---|---|
| `src/mcdx` | the server command | MIT |
| `src/experimental/` | experimental modules, built into `mcdx` | MIT |
| `plugins/` | WordPress plugins installed by `mcdx` on the sites (they work only with MCDX) | GPL-2.0-or-later (MCDX Authelia: MIT) |
| `sg/` | MCDX Sites: templates, WordPress themes, MCDX Mood (Python 3 + BeautifulSoup) | MIT |
| `sg/builder/` | MCDX Pages: the Gutenberg blocks and the PHP that ends up in generated themes | MIT (GPL-compatible) |
| `sg/css/` | MCDX Mood (CSS) and its starter; `fonts/` Questrial | MIT; Questrial: SIL OFL 1.1 |
| `dev/` | the command on your computer (`mcdx.py`) | MIT |
| `vscode/` | VS Code extension for marking templates | MIT |
| `docs/` | documentation site (Starlight) and PDF files | CC BY 4.0 (code: MIT) |
| `install-stack.sh`, `install-dev.*` | server and computer setup | MIT |
| `build.sh` | builds `dist/mcdx` (a single file) and `dist/mcdx-dev.tar.gz` | MIT |

## Licence

The software is released under the **MIT** licence (see `LICENSE`), except the WordPress plugins in `plugins/`,
released under **GPL-2.0-or-later** (MCDX Authelia: MIT). The documentation in `docs/` (site and PDF files) is released
under **CC BY 4.0**: reuse it freely, citing the source (see `docs/LICENSE`). MIT code is compatible with the GPL, so generated themes
can be distributed under the GPL like any WordPress theme. The Questrial font is released under the SIL Open Font License 1.1.

## Support

Community support: GitHub issues and discussions. Professional services (site creation, management, migration,
white label for agencies): [memcodex.it](https://memcodex.it).

## Security

To report a vulnerability see [SECURITY.md](SECURITY.md). Please do not open a public issue.

## Trademarks

WordPress, WooCommerce, Cloudflare, Authelia, OVHcloud, HostMyServers, Bunny, AWS, Scaleway, GitHub, Astro,
Keystatic and the other names mentioned are trademarks of their respective owners, cited only to describe
compatibility. Memcodex is not affiliated with, sponsored or endorsed by them.
