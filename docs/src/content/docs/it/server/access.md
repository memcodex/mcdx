---
title: Accesso e sicurezza
description: Authelia, Cloudflare Access, pausa automatica e firewall.
sidebar:
  order: 4
---

## Authelia sul server

Protegge un CMS con utente, password e secondo fattore, senza servizi esterni.
Chi entra, entra anche in WordPress senza un secondo login.

```bash
mcdx access cms.esempio.it on --via authelia --users anna@esempio.it,marco@esempio.it
mcdx access cms.esempio.it users anna@esempio.it      # cambia chi può entrare
mcdx access cms.esempio.it off
```

Authelia ha bisogno dell'email in uscita: vedi [Email e moduli](/it/server/email-forms/).
Le sessioni stanno in un piccolo Redis tutto suo (solo socket, nessuna porta): aggiungere un sito o una persona riavvia Authelia senza far uscire nessuno.
Chi ha più siti, dopo l'accesso trova la pagina **I tuoi siti**.

### Aspetto della pagina di accesso

```bash
mcdx access brand --logo logo.png --favicon favicon.ico --theme light   # tutto il server
mcdx access brand cms-cliente.esempio.it --logo cliente.png             # un sito (white label)
mcdx access brand status
```

Per il logo usa un PNG trasparente. Temi: `light`, `dark`, `grey`, `auto`.

### Una persona su molti siti (agenzie)

Ogni sito ha il suo elenco: una persona entra solo nei siti in cui è indicata, gli altri Authelia li blocca.
Per gestire una persona su più siti con un solo comando:

```bash
mcdx access user agenzia@esempio.it add cms-cliente1.esempio.it,cms-cliente2.esempio.it
mcdx access user agenzia@esempio.it                     # su quali siti può entrare
mcdx access user agenzia@esempio.it remove cms-cliente1.esempio.it
mcdx access user agenzia@esempio.it remove --all        # fuori da tutti i siti
```

La lista **I tuoi siti** è divisa per dominio principale, perché il login vale per un dominio:
metti i CMS di un'agenzia sotto un solo dominio di lavoro (es. `cms-<cliente>.agenzia.it`) e avrà un login e una lista.

### Aggiungere una persona

```bash
mcdx access user anna@esempio.it add cms-cliente.esempio.it
```

Una persona nuova riceve un'email di benvenuto senza password: apre la pagina di login, sceglie **Password dimenticata?**,
imposta la sua password dal link e al primo accesso configura il secondo fattore (app di autenticazione o passkey).
Senza l'email del server, `mcdx` stampa una password iniziale da consegnare.
Sui siti WordPress il login unico cerca un utente WordPress con la **stessa email**; con gli utenti bloccati
(`mcdx wp-users`) quell'utente deve anche essere approvato: `mcdx wp-users <cms> add anna@esempio.it --role editor`.

### Dove sta la pagina di login

Il cookie di Authelia vale per un intero dominio principale (es. `esempio.it`), quindi c'è una sola pagina di login per dominio
principale, ospitata da uno dei suoi siti protetti; gli altri siti mandano lì le persone e poi le riportano indietro. Quando quel sito
cambia (un sito viene protetto, sprotetto o eliminato), `mcdx` riscrive gli altri perché puntino al nuovo.
La verifica del certificato (`/.well-known/acme-challenge/`) resta fuori dal login: l'HTTPS si ottiene e si rinnova anche sui siti protetti.

### Siti protetti e motori di ricerca

Su un sito protetto da Authelia o da password, `robots.txt` resta raggiungibile e dice `Disallow: /` a tutti;
la copia statica si genera da quello vero.

## Cloudflare Access

La stessa protezione con Cloudflare Zero Trust (serve `mcdx tunnel setup`):

```bash
mcdx access cms.esempio.it on --users anna@esempio.it,@esempio.it
```

## Pausa automatica

Un CMS che nessuno usa si ferma dopo un periodo di inattività e si riattiva quando una persona ammessa entra.

```bash
mcdx sleep cms.esempio.it on --after 60
mcdx sleep                                 # CMS con la pausa e ultimi eventi
```

## Firewall e Cloudflare

| Comando | A cosa serve |
| --- | --- |
| `mcdx cloudflare setup` | un solo token per tutte le funzioni Cloudflare |
| `mcdx cloudflare zone <dominio> --check` | DNS, SSL, regole di sicurezza per WordPress e cache della zona |
| `mcdx cloudflare sealed on` | porte 80/443 aperte solo a Cloudflare |
