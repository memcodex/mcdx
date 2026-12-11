---
title: Il primo sito
description: Dallo starter MCDX Mood a un sito statico pubblicato, in pochi comandi.
sidebar:
  order: 4
---

Questa guida crea un sito con WordPress come CMS e una copia statica pubblica, partendo dallo starter MCDX Mood.

1. **Crea il sito sul server.** WordPress va su `cms.esempio.it`, la copia statica su `esempio.it`.

   ```bash
   mcdx sites create esempio.it --admin-email tu@esempio.it
   ```

2. **Proteggi il CMS** con Authelia (password e secondo fattore):

   ```bash
   mcdx access cms.esempio.it on --via authelia --users tu@esempio.it
   ```

3. **Copia lo starter** sul computer e invia il tema:

   ```bash
   mcdx mood C:\siti\esempio
   cd C:\siti\esempio
   mcdx push cms.esempio.it
   ```

   Il tema arriva con pagine d'esempio, menu e il pannello **Aspetto MCDX**.

4. **Scrivi e pubblica.** Ogni modifica in WordPress ripubblica la copia statica entro un minuto.
   Puoi anche pubblicare a mano:

   ```bash
   mcdx sites publish esempio.it
   mcdx sites status esempio.it
   ```

5. **Scegli dove è servito** (facoltativo): `mcdx sites online esempio.it cloudflare` per Cloudflare Pages.
