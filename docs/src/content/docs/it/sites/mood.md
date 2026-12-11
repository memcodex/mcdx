---
title: MCDX Mood
description: Lo starter grafico, il pannello Aspetto MCDX e l'amministrazione in stile Mood.
sidebar:
  order: 5
---

MCDX Mood è una grafica in bianco e nero con il font Questrial, fatta per essere cambiata.

```bash
mcdx mood C:\siti\esempio      # copia lo starter
cd C:\siti\esempio
mcdx push cms.esempio.it         # installa il tema
```

Lo starter è un normale template marcato: modifica HTML e CSS, poi rilancia il push.

## Aspetto MCDX

In WordPress, **Aspetto → Aspetto MCDX** cambia la grafica senza toccare il codice, con l'anteprima dal vivo:

| Impostazione | Cosa cambia |
| --- | --- |
| Colori | la tavolozza del tema, con nomi che dicono la tinta |
| Font | font del template, di sistema o caricati da te (WOFF2, WOFF, TTF, OTF, fino a 5 MB) |
| Forme | angoli, spazi, dimensioni |
| Sfondi | sfondo e colore del testo di sito, testata e piè di pagina |

**Ripristina** torna ai valori del template.

## Amministrazione

L'area di amministrazione segue lo stile Mood:

- **Bacheca MCDX**: ultima pubblicazione, bozze, commenti, stato del backup, ultime voci;
- **Serve una mano?**: un modulo di assistenza che manda un'email all'indirizzo che imposti;
- **Guida**: una breve guida per chi scrive;
- un menu più corto per chi non è amministratore.

La bacheca di WordPress resta disponibile su `index.php?wp=1`.
