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

Disponibile per `list`, `info`, `snap list`, `backup list` e `backup status`; altri comandi seguiranno. Con gli altri comandi `--json` si ferma con un errore.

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
| `noindex` | fuori dai motori di ricerca |
| `sleep_after_min`, `asleep` | pausa automatica del CMS in minuti (0 = spenta) e se dorme adesso |
| `locked` | file di WordPress bloccati in scrittura |
| `created` | data di creazione |

## Istantanee e backup

`mcdx snap list <dominio> --json` → `{"format":1,"mcdx":"…","domain":"…","local":[…],"remote":{"destination":"…","snapshots":[…]}}`:
`local` sono le istantanee sul server (`id`, `time`, `bytes` = spazio che aggiunge ognuna, `note`), `remote` quelle nel bucket (`id`, `time`, `note`).

`mcdx backup list [<dominio>] --json` → `{"format":1,"mcdx":"…","destination":"…","backups":[…]}`, ognuno con `id`, `time`,
`kind` (`backup` o `snapshot`), `sites` e `note`. Con `--dest <nome>` un'altra destinazione.

`mcdx backup status --json` → `{"format":1,"mcdx":"…","destinations":[{"name","repository","default"}],"next_run":"…","runs":[…]}`:
le ultime 10 esecuzioni con `started`, `finished` (`null` se è in corso o si è interrotta), `scope`, `destinations` ed `errors`.
Gli indirizzi dei repository non contengono mai credenziali. Gli orari sono nel fuso del server.

## Errori

Il comando esce con uno stato diverso da zero e scrive `{"format":1,"error":"…"}` sull'output standard.
