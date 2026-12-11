"""Opzioni in inglese per gli strumenti di MCDX Sites: i nomi inglesi sono quelli documentati,
quelli italiani restano validi. Ogni strumento chiama opzioni() prima di leggere sys.argv."""
import sys

OPZIONI = {
    "--dry-run": "--prova", "--test": "--prova",
    "--replace": "--sostituisci",
    "--no-assets": "--senza-risorse",
    "--collection": "--collezione",
    "--item": "--voce",
    "--problems-only": "--solo-problemi",
    "--map": "--mappa",
    "--from-site": "--dal-sito",
    "--connector": "--connettore",
    "--preview": "--anteprima",
    "--add-fields": "--aggiungi-campi",
    "--only": "--solo",
    "--example": "--esempio",
    "--check": "--controlla",
    "--site": "--sito",
    "--name": "--nome",
    "--lang": "--lingua",
}


def opzioni(argv=None):
    """sys.argv con le opzioni inglesi tradotte (anche nella forma --opzione=valore)."""
    a = sys.argv if argv is None else argv
    out = []
    for x in a:
        k, sep, v = x.partition("=") if x.startswith("--") else (x, "", "")
        out.append(OPZIONI.get(k, k) + sep + v if k in OPZIONI else x)
    if argv is None:
        sys.argv[:] = out
    return out
