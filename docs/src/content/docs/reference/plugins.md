---
title: WordPress plugins
description: The plugins MCDX installs on the sites.
sidebar:
  order: 3
---

MCDX installs these plugins itself when a feature needs them. They work only with an MCDX server.

| Plugin | What it does | Licence |
| --- | --- | --- |
| MCDX Authelia | single sign-on: who enters through Authelia enters WordPress | MIT |
| MCDX Mail | WordPress email through the server SMTP (`mcdx email wordpress`) | MIT |
| Pubblicazione statica | publishes the static copy, «publish now» button | GPL-2.0-or-later |
| Cache Cloudflare | purges the cache when content changes | GPL-2.0-or-later |
| Moduli | contact forms, on static copies too | GPL-2.0-or-later |
| Negozio ibrido | static WooCommerce catalogue, dynamic cart and checkout | GPL-2.0-or-later |
| Istantanee del sito | snapshots and restore from the admin | GPL-2.0-or-later |
| MCDX Migrate | prepares a site on another host for the move | GPL-2.0-or-later |

Generated themes also need **ACF** (Advanced Custom Fields) for the fields.
