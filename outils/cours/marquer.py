"""Marquage des termes du lexique dans les cours (docs/specs/cours.md R-CO-07, A-CO-02).

Chaque terme du lexique (`mission_data/cours/lexique.md`) est marqué `[[terme]]` à sa **première** occurrence dans
chaque section d'un cours (ouverture et compétences), et une seule fois : le jeu le souligne alors en pointillé,
avec sa définition en infobulle. Dans le lexique, toutes les occurrences d'un autre terme sont marquées (une
définition n'emploie un autre terme que marqué).

L'outil est rejouable : il retire d'abord les marques existantes, puis les replace. Il ne touche ni aux titres,
ni aux cellules de code, ni au code en ligne, ni aux liens et images ; la section « Sources » n'est pas marquée.
Il signale un terme qui se trouve dans un texte de lien (un lien n'est pas marquable : à reformuler à la main).

Usage : `python -X utf8 outils/cours/marquer.py` (les 20 cours et le lexique).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "mission_data" / "cours"
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from mission_data import cours as C  # noqa: E402

MARQUE = re.compile(r"\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]")
MASQUES = [re.compile(p) for p in (r"`[^`\n]*`", r"!?\[[^\]\n]*\]\([^)\n]*\)")]
"""Ce qui n'est jamais marqué : code en ligne, liens et images."""


def termes(texte: str) -> list[str]:
    """Termes du lexique, du plus long au plus court (le plus long gagne quand deux termes se chevauchent)."""
    noms = [l[3:].strip() for l in texte.replace("\r", "").split("\n") if l.startswith("## ")]
    return sorted(noms, key=len, reverse=True)


def sans_marques(texte: str) -> str:
    """Texte sans marques : chaque `[[terme|forme]]` redevient sa forme affichée."""
    return MARQUE.sub(lambda m: m.group(2) or m.group(1), texte)


def motif(terme: str) -> re.Pattern:
    """Terme entier (mot, sans tenir compte de la casse), chaque mot de plus de trois lettres pouvant prendre un
    pluriel en `s` : « variables explicatives » marque le terme « variable explicative »."""
    mots = [re.escape(m) + ("s?" if len(m) > 3 and not m.endswith("s") else "") for m in terme.split(" ")]
    return re.compile(rf"(?<!\w){' '.join(mots)}(?!\w)", re.IGNORECASE)


def marquer(texte: str, noms: list[str], tout: bool, exclus: str | None = None) -> tuple[str, list[str]]:
    """Marque les termes dans `texte` : la première occurrence de chacun (ou toutes si `tout`).

    Rend le texte marqué et les alertes (terme pris dans un texte de lien). `exclus` : terme que l'on ne marque
    pas (celui que définit le texte)."""
    texte = sans_marques(texte)
    pris = [False] * len(texte)
    for m in MASQUES:
        for r in m.finditer(texte):
            for i in range(r.start(), r.end()):
                pris[i] = True
    choix: list[tuple[int, int, str, str]] = []
    alertes: list[str] = []
    for nom in noms:
        if exclus is not None and nom.casefold() == exclus.casefold():
            continue
        for r in motif(nom).finditer(texte):
            if any(pris[r.start():r.end()]):
                continue
            affiche = r.group(0)
            choix.append((r.start(), r.end(), nom, affiche))
            for i in range(r.start(), r.end()):
                pris[i] = True
            if not tout:
                break
    sortie, depart = [], 0
    for debut, fin, nom, affiche in sorted(choix):
        sortie.append(texte[depart:debut])
        sortie.append(f"[[{nom}]]" if affiche == nom else f"[[{nom}|{affiche}]]")
        depart = fin
    sortie.append(texte[depart:])
    for m in MASQUES[1].finditer(texte):
        for nom in noms:
            if motif(nom).search(re.sub(r"\]\([^)]*\)", "", m.group(0))):
                alertes.append(f"terme « {nom} » dans le lien « {m.group(0)[:60]} »")
    return "".join(sortie), alertes


def marquer_cours(texte: str, noms: list[str]) -> tuple[str, list[str]]:
    """Cours entier : chaque section (hors « Sources ») est marquée séparément, ses lignes de texte seulement."""
    lignes = texte.replace("\r", "").split("\n")
    en_code, section, groupes = False, None, {}
    for i, l in enumerate(lignes):
        if l.startswith("```"):
            en_code = not en_code
            continue
        if en_code:
            continue
        if l.startswith("## "):
            m = re.search(r"\{#([^}\s]+)\}\s*$", l)
            section = m.group(1) if m else None
        elif l.startswith("#") or not l.strip():
            continue
        elif section and section != "sources":
            groupes.setdefault(section, []).append(i)
    alertes: list[str] = []
    for section, indices in groupes.items():
        marque, a = marquer("\n".join(lignes[i] for i in indices), noms, tout=False)
        alertes += [f"{section} : {x}" for x in a]
        for i, l in zip(indices, marque.split("\n")):
            lignes[i] = l
    return "\n".join(lignes), alertes


def marquer_lexique(texte: str, noms: list[str]) -> tuple[str, list[str]]:
    """Lexique : dans chaque ligne de définition ou d'analogie, tous les autres termes sont marqués."""
    lignes, courant, alertes = texte.replace("\r", "").split("\n"), None, []
    for i, l in enumerate(lignes):
        if l.startswith("## "):
            courant = l[3:].strip()
        elif courant and re.match(r"^(Définition|Analogie)\s*:", l):
            etiquette, _, corps = l.partition(":")
            corps, a = marquer(corps.strip(), noms, tout=True, exclus=courant)
            alertes += [f"{courant} : {x}" for x in a]
            lignes[i] = f"{etiquette}: {corps}"
    return "\n".join(lignes), alertes


def main() -> int:
    """Remarque les 20 cours et le lexique ; affiche les alertes. Code 1 s'il y en a."""
    lexique = DOSSIER / "lexique.md"
    noms = termes(lexique.read_text(encoding="utf-8"))
    alertes: list[str] = []
    texte, a = marquer_lexique(lexique.read_text(encoding="utf-8"), noms)
    lexique.write_text(texte, encoding="utf-8", newline="\n")
    alertes += a
    for theme in C.THEMES:
        chemin = DOSSIER / f"{theme[0]}.md"
        texte, a = marquer_cours(chemin.read_text(encoding="utf-8"), noms)
        chemin.write_text(texte, encoding="utf-8", newline="\n")
        alertes += [f"{theme[0]} : {x}" for x in a]
    for a in alertes:
        print(a)
    print(f"{len(noms)} termes ; {len(alertes)} alerte(s)")
    return 1 if alertes else 0


if __name__ == "__main__":
    sys.exit(main())
