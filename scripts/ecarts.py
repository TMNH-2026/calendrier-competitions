"""
Ce qui a changé d'une version du calendrier à la suivante, écrit en Markdown
pour le ticket « à reporter dans TirPerf ».

Les épreuves sont rapprochées par leur titre ; une épreuve sur deux week-ends
(même titre deux fois) est rapprochée dans l'ordre des dates.

Usage à la main : python scripts/ecarts.py ancien.json nouveau.json
"""
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

MOIS = ["janv.", "févr.", "mars", "avril", "mai", "juin",
        "juil.", "août", "sept.", "oct.", "nov.", "déc."]
CHAMPS = [("lieu", "lieu"), ("niveau", "niveau"), ("famille", "famille"),
          ("disciplines", "disciplines"), ("categories", "catégories"), ("type", "type")]


def cle(titre):
    t = unicodedata.normalize("NFD", titre.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t)


def date(iso):
    a, m, j = iso.split("-")
    return f"{int(j)} {MOIS[int(m) - 1]} {a}"


def periode(e):
    fin = e.get("fin") or e["debut"]
    return date(e["debut"]) if fin == e["debut"] else f"{date(e['debut'])} → {date(fin)}"


def valeur(v):
    if v is None or v == []:
        return "—"
    return ", ".join(v) if isinstance(v, list) else str(v)


def ligne(e):
    lieu = f", {e['lieu']}" if e.get("lieu") else ""
    return f"**{e['titre']}** : {periode(e)}{lieu}"


def comparer(ancien, nouveau):
    """Renvoie (texte Markdown, nombre d'écarts)."""
    av, ap = defaultdict(list), defaultdict(list)
    for e in ancien.get("evenements", []):
        av[cle(e["titre"])].append(e)
    for e in nouveau.get("evenements", []):
        ap[cle(e["titre"])].append(e)

    deplacees, modifiees, ajoutees, retirees = [], [], [], []
    for k in sorted(set(av) | set(ap)):
        a = sorted(av.get(k, []), key=lambda e: e["debut"])
        n = sorted(ap.get(k, []), key=lambda e: e["debut"])
        if len(a) != len(n):
            # Occurrences en plus ou en moins : on garde celles qui sont identiques
            # en date, le reste est ajouté ou retiré.
            dates_a = {(e["debut"], e.get("fin")) for e in a}
            dates_n = {(e["debut"], e.get("fin")) for e in n}
            retirees += [e for e in a if (e["debut"], e.get("fin")) not in dates_n]
            ajoutees += [e for e in n if (e["debut"], e.get("fin")) not in dates_a]
            continue
        for x, y in zip(a, n):
            if (x["debut"], x.get("fin") or x["debut"]) != (y["debut"], y.get("fin") or y["debut"]):
                deplacees.append((x, y))
            diff = [(nom, x.get(c), y.get(c)) for c, nom in CHAMPS
                    if valeur(x.get(c)) != valeur(y.get(c))]
            if diff:
                modifiees.append((y, diff))

    par_date = lambda e: e["debut"]  # noqa: E731
    morceaux = []
    if deplacees:
        morceaux.append("### Dates changées")
        morceaux += [f"- **{y['titre']}** : {periode(x)} ➜ **{periode(y)}**"
                     for x, y in sorted(deplacees, key=lambda p: p[1]["debut"])]
    if ajoutees:
        morceaux.append("### Nouvelles épreuves")
        morceaux += [f"- {ligne(e)} ({valeur(e.get('disciplines'))} ; {valeur(e.get('categories'))})"
                     for e in sorted(ajoutees, key=par_date)]
    if retirees:
        morceaux.append("### Épreuves retirées")
        morceaux += [f"- {ligne(e)}" for e in sorted(retirees, key=par_date)]
    if modifiees:
        morceaux.append("### Autres changements")
        for e, diff in sorted(modifiees, key=lambda p: p[0]["debut"]):
            d = " ; ".join(f"{nom} : {valeur(a)} ➜ {valeur(b)}" for nom, a, b in diff)
            morceaux.append(f"- **{e['titre']}** ({periode(e)}) : {d}")

    total = len(deplacees) + len(ajoutees) + len(retirees) + len(modifiees)
    if not total:
        morceaux.append("Aucune épreuve n'a changé (seule la mise en page du PDF a bougé).")
    return "\n".join(morceaux), total


if __name__ == "__main__":
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    n = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    texte, total = comparer(a, n)
    sys.stdout.reconfigure(encoding="utf-8")
    print(texte)
    print(f"\n({total} écart(s))")
