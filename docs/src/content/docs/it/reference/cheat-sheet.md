---
title: Cheat sheet
description: Tutti i comandi principali di mcdx in una pagina.
sidebar:
  order: 1
---

Quasi tutto si lancia dal computer con `mcdx <comando>`: quello che non riguarda una cartella del computer
va al server predefinito via SSH, o a quello indicato con `--server prod`.
Sostituisci `<dominio>` con il tuo sito. Tutte le opzioni: `mcdx help` e `mcdx sites` sul server.

## Come si lanciano

| Dove | Come | Quando |
| --- | --- | --- |
| Computer | `mcdx <comando>` | uso normale (sudo senza password solo per mcdx) |
| Server, interattivo | `ssh -t prod "sudo mcdx <comando>"` | quando servono chiavi da digitare, conferme o la password di sudo |
| Aggiornare il computer | `install-dev.ps1 -Archivio mcdx-dev.tar.gz` (Windows) · `install-dev.sh` | dopo ogni pacchetto nuovo |
| Aggiornare il server | `mcdx server update prod` | subito dopo, così computer e server coincidono |

## Sul computer

| Comando | A cosa serve |
| --- | --- |
| `mcdx version` | versione sul computer e sul server; avvisa se i pacchetti non coincidono |
| `mcdx server add <nome> <utente@host> [--default]` | registra un server |
| `mcdx server list` · `remove <nome>` · `default <nome>` | elenco, rimozione, server predefinito |
| `mcdx server cloud-init --domain D` | configurazione per un server nuovo, pronto al primo avvio |
| `mcdx push [<dominio>] [<cartella>] [--server prod]` | pubblica la cartella: progetto Astro, template o tema |
| `mcdx link [<cartella>]` | a quale sito e server va la cartella |
| `mcdx mood <cartella>` | copia lo starter MCDX Mood |
| `mcdx template <template> [<uscita>] [--wordpress]` | template marcato → Astro + Keystatic, o tema WordPress |
| `mcdx mark <template> [<uscita>]` | propone la marcatura `data-mcdx` |
| `mcdx preview <nome> [<cartella>]` | sito d'anteprima sul server |
| `mcdx seo <cartella>` · `<dominio>` | tabella SEO delle pagine |

## Siti

| Comando | A cosa serve |
| --- | --- |
| `mcdx list [sviluppo\|cms\|online]` | elenco dei siti e stato, anche di un solo tipo |
| `mcdx tag <dominio> sviluppo\|cms\|online\|auto` | etichetta del sito (auto: la ricava mcdx) |
| `mcdx info <dominio>` | dettagli e credenziali del database |
| `mcdx list --json`, `mcdx info <dominio> --json` | gli stessi dati in JSON, per script e pannelli ([Output JSON](/it/reference/json/)) |
| `mcdx create <dominio> [--php 8.3] [--no-www]` | sito vuoto |
| `mcdx wordpress <dominio> --admin-email E` | crea il sito e installa WordPress |
| `mcdx sites create <dominio> --admin-email E` | WordPress su `cms.<dominio>` + copia statica |
| `mcdx sites domain <anteprima> <produzione>` | porta la copia statica sul dominio del cliente (stesso CMS); l'anteprima rimanda lì |
| `mcdx sites theme <dominio> --mcdx-mood` | installa MCDX Mood con pagine, menu e articoli d'esempio, direttamente dal server |
| `mcdx sites theme <dominio> --from-template sito.zip` | un template HTML (zip) diventa il tema del CMS, con le sezioni modificabili |
| `mcdx clone <sorgente> <nuovo>` | copia di un sito (es. staging), protetta da password |
| `mcdx promote <staging> <sito>` | porta sul sito il codice dello staging (database escluso) |
| `mcdx suspend <dominio>` · `resume <dominio>` | offline / di nuovo online (dati intatti) |
| `mcdx wp-export <dominio> [file.zip]` | copia completa di WordPress (file + database) per un altro hosting, senza le credenziali di questo server né i plugin di mcdx |
| `mcdx delete <dominio>` | elimina il sito (con archivio finale) |
| `mcdx suspend <dominio> --maintenance` | pagina «in manutenzione» fino a `mcdx resume` |
| `mcdx status [--json]` | stato del server: servizi, memoria, dischi, aggiornamenti di sistema, certificati in scadenza |
| `mcdx delete <dominio> --later 24h` | sospende subito, elimina dopo; `--cancel` annulla |
| `mcdx archive list` · `archive restore <file>` | siti eliminati negli archivi / uno torna com'era, stesso indirizzo |
| `mcdx www <dominio> on\|off` | aggiunge o toglie `www.<dominio>` |
| `mcdx ssl <dominio>` | riprova il certificato HTTPS |
| `mcdx ssl status [<dominio>]` | certificati: chi li ha emessi, nomi coperti, scadenza, rinnovo automatico |
| `mcdx php <dominio> <versione> [--snap]` | cambia versione di PHP (`--snap`: prima un'istantanea) |
| `mcdx php <dominio> set memory_limit=512M` | php.ini del sito |
| `mcdx refresh <dominio> \| --all` | rigenera vhost e PHP con la versione attuale di mcdx |
| `mcdx import <dominio> --ssh … \| --ftp … \| --archive …` | importa un sito da un altro server |

## WordPress

| Comando | A cosa serve |
| --- | --- |
| `mcdx wp-check <dominio> \| --all` | aggiornamenti disponibili, senza installarli |
| `mcdx wp-update <dominio> \| --all` | backup, poi aggiorna core, plugin, temi, traduzioni |
| `mcdx wp-autoupdate <dominio> \| --all on\|off` | aggiornamenti automatici di sicurezza del core |
| `mcdx wp-lock <dominio> on\|off\|status` | blocca le modifiche ai file |
| `mcdx wp-lock <dominio> off --for 1h` | sblocca per un po', poi si ribloccano da soli |
| `mcdx wp-users <dominio> [list]` | utenti di WordPress, con quelli non approvati |
| `mcdx wp-users <dominio> add <email> --role editor` | utente nuovo (e accesso Authelia, se il sito lo usa) |
| `mcdx wp-users <dominio> role\|remove <email>` | cambia ruolo, elimina |
| `mcdx wp-users <dominio> lock on\|off\|status` | utenti gestiti solo da mcdx (attivo di default sui WordPress nuovi) |
| `mcdx wp-password <dominio> [utente]` | nuova password per un utente |
| `mcdx wp <dominio> <comando wp-cli>` | qualsiasi comando WP-CLI |
| `mcdx wpcron <dominio> on\|off` | cron di WordPress dal sistema |
| `mcdx db optimize <dominio> \| --all` | pulizia e compattazione del database |
| `mcdx snap <dominio> [nota]` | istantanea di file e database |
| `mcdx snap list <dominio>` · `snap restore <dominio> last` | elenco / ritorno all'ultima istantanea |
| `mcdx snap clone <dominio> <id|last> <nuovo-dominio>` | un nuovo sito da un'istantanea (es. per provare gli aggiornamenti sulla copia di ieri) |
| `mcdx snap preview <cms> <id|last>` · `snap zip <cms> <id|last>` | la copia pubblica di quell'istantanea su un sottodominio di anteprime (elenco con le note in home) / in uno zip; un'istantanea del bucket si scarica prima (anche per `snap clone`) |
| `mcdx snap auto <dominio> 1h [--remote]` | istantanee automatiche (10m, 30m, 1h, 6h) solo quando qualcosa cambia; `--remote` anche nel bucket; `off` |
| `mcdx cache <dominio> local on\|off\|purge` | cache delle pagine sul server |

## Siti statici e hosting

| Comando | A cosa serve |
| --- | --- |
| `mcdx sites publish <dominio>` | rigenera e pubblica la copia statica |
| `mcdx sites status <dominio>` | ultima pubblicazione e dove è online |
| `mcdx export <dominio> [file.zip]` · `mcdx sites export <dominio>` | il sito statico pubblicato in uno zip |
| `mcdx sites switch-cms <dominio> <nuovo-cms> [--yes]` | il sito pubblico è generato da un altro CMS (es. la copia su cui hai lavorato) e si ripubblica; il CMS di prima resta com'è (per tornare: stesso comando). Negozi: ordini, clienti e giacenze arrivati al vecchio CMS dopo la copia non passano |
| `mcdx sites upload <dominio> <sito.zip>` | nuova versione di un sito statico creato con `--source upload`, da uno zip, poi pubblica |
| `mcdx sites rollback <dominio>` | torna alla versione precedente |
| `mcdx sites convert <dominio>` | un WordPress esistente diventa CMS + sito statico |
| `mcdx sites revert <dominio>` | torna un WordPress normale |
| `mcdx sites online <dominio> server\|cloudflare\|cloudflare-cache` | dove è servito il sito statico |
| `mcdx sites cdn <dominio> s3 --profile P --bucket B --host www.<dominio> --cname C --dns` | servito da un bucket S3; il dominio senza www lo rinvia il server |
| `mcdx vercel setup` / `mcdx netlify setup` | token della piattaforma, digitato sul server |
| `mcdx sites cdn <dominio> vercel\|netlify --host www.<dominio>` | il sito pronto su Vercel o Netlify (prima l'indirizzo di prova, poi il dominio) |
| `mcdx sites cdn <dominio> server` | torna sul server |
| `mcdx s3 setup <profilo> --provider hms` | chiavi di un bucket S3 (da digitare sul server) |
| `mcdx s3 list` · `s3 test <profilo> <bucket>` | profili S3 / prova |
| `mcdx sites forms <dominio> on` | moduli di contatto |
| `mcdx sites search <dominio> on\|off` | ricerca nel sito statico |
| `mcdx sites noindex <dominio> on\|off` | fuori dai motori di ricerca |
| `mcdx sites stats <dominio> on\|off` | visite (pagina, provenienza, dispositivo, paese) e clic su telefono, WhatsApp, email: niente cookie, IP non salvato |
| `mcdx privacy-check <dominio>` | quali servizi esterni contattano le pagine pubblicate (font, video, mappe, script) e se serve il consenso |
| `mcdx sites shop <dominio> check [--json]` | prima del negozio ibrido: plugin che in statico non funzionano, azioni AJAX pubbliche, pagamenti |
| `mcdx sites cdn <dominio> cloudflare [--nome-origine origine.<dominio>]` | negozio ibrido su Cloudflare Pages: catalogo su Pages, carrello e cassa girati al server da un programma di Pages (record DNS senza proxy, certificato proprio, chiave segreta); se il server è giù il catalogo resta online |
| `mcdx sites shop <dominio> ibrido [--install]` | negozio WooCommerce ibrido (`--install`: negozio nuovo, WooCommerce installato in euro/Italia) |

## Redirect, Cloudflare e DNS

| Comando | A cosa serve |
| --- | --- |
| `mcdx redirect <dominio> add /vecchia/ /nuova/ [--code 302]` | redirect di una pagina |
| `mcdx redirect <dominio> list` · `remove <da>` · `import file.csv` | elenco, rimozione, importazione |
| `mcdx redirect domain <vecchio-dominio> <destinazione>` | redirect di un dominio intero |
| `mcdx redirect sync` | riallinea tutti i redirect |
| `mcdx monitor hub --host monitor.dominio` | pannello di monitoraggio (Beszel) |
| `mcdx monitor agent --hub https://… --key 'ssh-ed25519 …'` | agente di monitoraggio su questo server |
| `mcdx cloudflare setup` | token unico di Cloudflare |
| `mcdx cloudflare zone <dominio> --check` | DNS, SSL, sicurezza e cache della zona |
| `mcdx cloudflare sealed on\|off\|status` | porte 80/443 aperte solo a Cloudflare |
| `mcdx cache <dominio> on\|off\|purge\|status` | pagine nella cache di Cloudflare |

## Accesso e sicurezza

| Comando | A cosa serve |
| --- | --- |
| `mcdx access <dominio> on --via authelia --users a,b` | CMS protetto da Authelia (password + secondo fattore) |
| `mcdx access <dominio> users <elenco>` | cambia chi può entrare |
| `mcdx access user <email> add <siti>` · `remove <siti>\|--all` · `list` | una persona (es. un'agenzia) su più siti |
| `mcdx access <dominio> off` · `status` | toglie la protezione / stato |
| `mcdx app <host> on --port N --users a,b` · `users` · `off` · `status` | un'applicazione locale (es. un pannello) su un indirizzo suo, dietro Authelia; riceve la persona in `Remote-Email` |
| `mcdx access <dominio> on --users …` | Cloudflare Access invece di Authelia |
| `mcdx auth <dominio> on\|off` | password semplice e noindex (staging) |
| `mcdx sleep <dominio> on [--after 60]` · `off` · `status` | pausa automatica del CMS quando nessuno lo usa |
| `mcdx email smtp --host H --login L --key K --from "Nome <noreply@dominio>"` | SMTP del server per Authelia e moduli |
| `mcdx email test <email>` | prova l'invio |
| `mcdx email wordpress on <dominio>\|--all` · `status` | email di WordPress tramite l'SMTP del server |

## Backup e server

| Comando | A cosa serve |
| --- | --- |
| `mcdx backup status` | ultimo esito e prossima esecuzione |
| `mcdx backup run [dominio]` | backup adesso |
| `mcdx backup list [dominio]` | backup disponibili |
| `mcdx backup restore <dominio> [snapshot]` | ripristina file e database |
| `mcdx backup --dest ovh list <dominio>` | stessa cosa su un'altra destinazione |
| `mcdx backup setup [nome]` · `dests` · `remove <nome>` | destinazioni |
| `mcdx recover [dominio…]` | server nuovo: ricrea i siti dal backup |
| `mcdx db list` · `db export <dominio> [file]` · `db import <dominio> <file>` | database |
| `mcdx profile` | profilo del server, RAM e siti |
| `mcdx logs` | spazio occupato dai log |
| `mcdx data` | dove stanno i dati e servizi esterni usati |
| `mcdx tune` | adegua MariaDB alla RAM |
