---
title: Output JSON
description: Output di mcdx leggibile dai programmi, per script e pannelli di controllo.
sidebar:
  order: 3
---

Aggiungi `--json` a un comando per avere un oggetto JSON sull'output standard al posto del testo per le persone.
Messaggi e avanzamento restano sull'errore standard, quindi gli script possono leggere l'output senza sorprese.

```bash
mcdx list --json
mcdx list cms --json
mcdx info esempio.it --json
```

Disponibile per `list`, `info`, `snap list`, `backup list|status`, `wp-check`, `access|sleep|mail-stop <dominio> status`, `archive list`, `redirect <dominio> list`, `redirect domains`, `email status` e `monitor status`. Con gli altri comandi `--json` si ferma con un errore.

## Formato

Ogni oggetto ha `"format": 1`. Le chiavi sono in inglese e non cambiano all'interno di un formato; se ne possono aggiungere di nuove.
Password e chiavi non compaiono mai (la password del database si legge con `mcdx info` senza `--json`).

`mcdx list --json` → `{"format":1,"mcdx":"0.1.0","sites":[ … ]}`, `mcdx info <dominio> --json` → `{"format":1,"mcdx":"0.1.0","site":{ … }}`.

| Chiave | Valore |
|--------|--------|
| `domain` | il dominio del sito |
| `kind` | `sviluppo`, `cms` o `online` (vedi `mcdx tag`) |
| `kind_set` | `true` se scelto con `mcdx tag`, `false` se ricavato |
| `engine` | `php` (WordPress o PHP) o `static` |
| `status` | `active`, `suspended`… |
| `php` | versione di PHP, `null` per i siti statici |
| `https`, `https_expires` | certificato presente e data di scadenza (`AAAA-MM-GG`) |
| `access`, `authelia` | protetto con Cloudflare Access / con Authelia |
| `database` | nome del database, o `null` |
| `cms` | per una copia statica: il WordPress da cui viene |
| `static_copy` | per un WordPress: il sito statico che pubblica |
| `online` | per un sito statico: dove è servito (`server`, `cfpages`, `scaleway`…) |
| `noindex` | fuori dai motori di ricerca (`mcdx sites noindex`) |
| `noindex_dev` | copia di sviluppo: sempre fuori dai motori di ricerca |
| `maintenance` | sospeso con la pagina «in manutenzione» (`mcdx suspend --maintenance`) |
| `delete_at` | eliminazione prevista con `mcdx delete --later` (`null` se nessuna) |
| `sleep_after_min`, `asleep` | pausa automatica del CMS in minuti (0 = spenta) e se dorme adesso |
| `locked` | file di WordPress bloccati in scrittura |
| `unlocked_until` | file sbloccati con `wp-lock off --for`: quando si ribloccano (`null` altrimenti) |
| `created` | data di creazione |
| `source` | solo siti statici: `upload` (zip dal pannello o rsync), `git`, oppure `null` per la copia di un WordPress |
| `preview_of` | il sito che raccoglie le anteprime delle istantanee (`mcdx snap preview`): il CMS da cui vengono (`null` altrimenti) |
| `copy_of` | il sito da cui è stato copiato con `mcdx clone` (anche «Duplica» del pannello); `null` per le copie più vecchie |

## Istantanee e backup

`mcdx snap list <dominio> --json` → `{"format":1,"mcdx":"…","domain":"…","auto":{"every_min":60,"remote":false,"last":"…","keep_local":24},"local":[…],"previews":{"host":"…","ids":[…]},"remote":{"destination":"…","snapshots":[…]}}`:
`local` sono le istantanee sul server (`id`, `time`, `bytes` = spazio che aggiunge ognuna, `note`), `remote` quelle nel bucket (`id`, `time`, `note`, `static` = c'è anche la copia pubblica).

`mcdx stats <dominio> --days 7|30|90 --json` → `{"format":1,"domain":"…","enabled":true,"days":30,"since":"…","views":{"total","by_day","pages","referrers","devices","countries"},"interactions":{"total","by_day","kinds","targets","pages"}}` (`{"enabled":false}` se il conteggio è spento). `mcdx privacy-check <dominio> --json` → `{"format":1,"domain":"…","pages":14,"result":"pulito|informativa|consenso","services":[{"host","service","level","kinds","pages","example"}]}`.

`mcdx redirect <dominio> list --json` → `{"format":1,"domain":"…","redirects":[{"from":"/vecchia/","to":"/nuova/","code":301}]}`; `mcdx redirect domains --json` → `{"format":1,"domains":[{"from":"vecchio.it","to":"https://nuovo.it","code":301,"keep_path":true}]}`.

`mcdx archive list --json` → `{"format":1,"archives":[{"domain":"…","time":"…","bytes":…,"file":"…","exists":false}]}`: archivi dei siti eliminati, dal più recente; `exists` = sul server c'è di nuovo un sito con quel nome.

`mcdx backup list [<dominio>] --json` → `{"format":1,"mcdx":"…","destination":"…","backups":[…]}`, ognuno con `id`, `time`,
`kind` (`backup` o `snapshot`), `sites` e `note`. Con `--dest <nome>` un'altra destinazione.

`mcdx backup status --json` → `{"format":1,"mcdx":"…","destinations":[{"name","repository","default"}],"next_run":"…","runs":[…]}`:
le ultime 10 esecuzioni con `started`, `finished` (`null` se è in corso o si è interrotta), `scope`, `destinations` ed `errors`.
Gli indirizzi dei repository non contengono mai credenziali. Gli orari sono nel fuso del server.

## Dettagli del sito, aggiornamenti e servizi

`mcdx info <dominio> --json` contiene anche `access_detail` (`via`: `authelia`, `cloudflare`, `password` o `none`; `scope`: `site` o `admin`;
`second_factor`; `users`), `sleep_detail` (`enabled`, `after_min`, `asleep`, `since`, `last_activity`) e, per WordPress, `php_detail` (`version`, `memory_limit`, `memory_limit_custom`, `installed`: versioni PHP sul server) `mcdx_plugins` (`wordpress`, `woocommerce` (installato), `snapshots`: plugin Istantanee in WordPress, `snapshots_db_restore`, `present`: plugin di mcdx in mu-plugins) ed `email`
(`server_smtp`, `sender`, `sender_key`, `stopped`, `redirect_to`). Gli stessi oggetti escono da `mcdx access <dominio> status --json`,
`mcdx sleep <dominio> status --json` (o `mcdx sleep --json` per tutti i CMS con la pausa) e `mcdx mail-stop <dominio> status --json`.

`mcdx wp-check <dominio>|--all --json` → `{"format":1,"mcdx":"…","sites":[…]}`, ognuno con `wordpress`, `core_update` (`null` se aggiornato),
`plugins` e `themes` da aggiornare (`name`, `title`, `version`, `update_version`), `translations` (quante), `auto_updates` e `locked`.

`mcdx email status --json` → l'SMTP del server (`configured`, `via`, `host`, `port`, `from`; mai la chiave) e i `senders` aggiunti con
`mcdx email sender add`. `mcdx monitor status --json` → `hub` e `agent` (`state`, `url` / `hub`, o `null` se non installati) e `version`.

`mcdx forms <dominio> status --json` → `service` (servizio moduli configurato sul server), `backend`, `enabled`, `managed_in`
(il WordPress dove si modificano i moduli, o `astro`), `sender`, `sender_name`, `own_tem`, `keep_days`, `contact_email`, `contact_tel`,
`messages` (`count`, `unsent`, `last`), `forms` (`id`, `title`, `to`, `fields`) e `allowed_senders`; mai chiavi.
`mcdx forms <dominio> messages --json [--limit N|--all] [--days N] [--form id]` → `messages` (`id`, `form`, `time`, `sent`, `error`,
`data`: `label`/`value`) e `more`. Contengono dati personali: dai accesso solo a chi gestisce i contatti.

`mcdx sites online <dominio> --json` → `online` (dove è adesso), `detail`, `url`, `host`, `pending` (destinazione applicata alla prima
pubblicazione), `published` e `available` (destinazioni con l'account già configurato sul server), `eu_only`.

`mcdx sites shop <dominio> check --json` → `wordpress`, `woocommerce`, `products`, `dynamic_plugins`, `ajax_actions`, `payment_gateways`.

`mcdx status --json` → `host`, `os`, `kernel`, `uptime_days`, `load`, `cpus`, `memory` (`total`, `available`, `swap_total`, `swap_free`, in byte),
`disks` (`mount`, `total`, `used`, `free`, `percent`), `services` (`unit`, `state`, `enabled`), `updates` (`packages`, `security`,
`reboot_required`) e `certificates_expiring` (entro 21 giorni: `domain`, `expires`, `days`).

`mcdx ssl status [<dominio>] --json` → `certbot_timer` (rinnovo automatico attivo) e `certificates`, uno per sito: `domain`, `names`
(i nomi a cui risponde il sito), `certificate`, `kind` (`letsencrypt`, oppure `origine` per il certificato d'origine dietro Cloudflare Access),
`issuer`, `expires`, `days`, `covers` (nomi nel certificato), `missing` (nomi del sito non coperti), `online`, `auto_renew`
e `state`: `ok`, `in scadenza` (21 giorni o meno), `scaduto`, `nomi mancanti`, `nessuno`, `fuori dal server` (copia statica su Pages,
Vercel, Netlify…: il certificato è loro).

## Comandi che modificano

Anche tutti gli altri comandi accettano `--json`: vengono eseguiti come sempre e finiscono con un resoconto sull'output standard:

```json
{"format":1,"mcdx":"0.1.0","command":["ssl","esempio.it"],"ok":false,"exit_code":1,
 "steps":["Certificato per esempio.it"],"warnings":[],"error":"Il DNS di esempio.it non punta a questo server","output":""}
```

`steps` sono le righe di avanzamento (escono anche sull'errore standard mentre il comando lavora, così un pannello le mostra subito),
`warnings` gli avvisi, `error` il motivo per cui si è fermato (`null` se `ok` è `true`), `output` quello che il comando ha scritto (ultimi 64 KB).
In questa modalità i comandi non leggono conferme: usa `--yes` dove il comando lo prevede.

## Errori

Il comando esce con uno stato diverso da zero e scrive `{"format":1,"error":"…"}` sull'output standard.
