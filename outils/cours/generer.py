"""Génération des sorties pré-calculées des cours (docs/specs/cours.md R-CO-11, R-CO-13 ; R-NO-01, `R-SEC-23`).

Exécute dans l'ordre, dans **un** noyau confiné (`mission_data.noyau.Noyau`, le même que celui du joueur), les
cellules exécutables d'un cours, et enregistre pour chacune sa sortie avec l'empreinte de son code :
- `<sorties>/<id>.json` : `{"cours": "<id>", "cellules": [{"empreinte", "sorties", "resultat", "figures"}, …]}`,
  une entrée par cellule ```` ```python ````, dans l'ordre du fichier ; les cellules ```` ```python illustratif ````
  ne s'exécutent pas et n'ont pas de sortie. Les tableaux gardent leur grille (pas de HTML) : le jeu reconstruit
  le HTML à la lecture, selon le schéma fermé de `mission_data/rendu.py`.
- `<sorties>/<id>/<id>-NN.png` : les figures, vérifiées par le noyau.

Une cellule en erreur arrête tout par une exception, sans rien écrire : le joueur ne voit jamais un résultat
faux ou partiel. Les fichiers de `exemples/` se lisent par leur nom seul (R-CO-12) : ils sont copiés dans le
dossier de travail du noyau, qui est aussi son dossier courant.

Usage : `python -X utf8 outils/cours/generer.py [<id>…]` régénère `mission_data/cours/sorties/` (les 20 cours
sans argument). Sous Windows seulement (noyau confiné, ADR-0003).
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from mission_data import cours as C  # noqa: E402
from mission_data.noyau import Noyau  # noqa: E402
from mission_data.recit import EXEMPLES  # noqa: E402

OUVERTURE = re.compile(r"^```python( illustratif)?\s*$")
FERMETURE = re.compile(r"^```\s*$")
PREAMBULE = "import warnings\nwarnings.filterwarnings('ignore')\n"
DELAI_CELLULE = 180


class CelluleEnErreur(RuntimeError):
    """Une cellule du cours a échoué : la génération s'arrête sans rien écrire."""


def empreinte(code: str) -> str:
    """Empreinte d'une cellule (R-CO-13) : SHA-256 hexadécimal du code en UTF-8, sans `\\r` ni saut de ligne final.
    Le test de contenu recalcule la même valeur pour dire si une sortie est périmée."""
    return hashlib.sha256(code.replace("\r", "").rstrip("\n").encode("utf-8")).hexdigest()


def cellules_executables(texte: str) -> list[str]:
    """Codes des cellules exécutables d'un cours, dans l'ordre du fichier (les illustratives sont ignorées)."""
    lignes = texte.replace("\r", "").split("\n")
    codes, i = [], 0
    while i < len(lignes):
        m = OUVERTURE.match(lignes[i])
        if not m:
            i += 1
            continue
        i += 1
        bloc = []
        while i < len(lignes) and not FERMETURE.match(lignes[i]):
            bloc.append(lignes[i])
            i += 1
        i += 1
        if not m.group(1):
            codes.append("\n".join(bloc))
    return codes


def _erreur(rep: dict) -> str | None:
    """Description courte de l'échec d'une exécution, `None` si elle a réussi."""
    e = rep.get("erreur")
    if e:
        return f"{e.get('type')} : {e.get('message')}"
    return None if rep.get("ok", True) else str(rep.get("message") or rep.get("detail") or "noyau en échec")


def generer_cours(source: Path, dossier_sorties: Path) -> dict:
    """Exécute le cours `source` et écrit ses sorties dans `dossier_sorties` ; rend ce qui a été écrit.

    Tout se joue en mémoire d'abord : le JSON et les figures ne sont écrits qu'une fois toutes les cellules
    réussies, et l'ancienne sortie n'est remplacée qu'à ce moment-là."""
    source, dossier_sorties = Path(source), Path(dossier_sorties)
    nom = source.stem
    codes = cellules_executables(source.read_text(encoding="utf-8"))
    travail = Path(tempfile.mkdtemp(prefix="cours-", dir=_dossier_temporaire()))
    noyau = Noyau(PREAMBULE, travail / "travail")
    try:
        (travail / "travail").mkdir()
        for exemple in EXEMPLES.glob("*.csv"):
            shutil.copy2(exemple, travail / "travail" / exemple.name)
        noyau.demarrer()
        cellules, figures = [], []
        for k, code in enumerate(codes, 1):
            rep = noyau.executer(code, delai=DELAI_CELLULE, brut=True)
            erreur = _erreur(rep)
            if erreur:
                raise CelluleEnErreur(f"{nom}, cellule exécutable {k} : {erreur}")
            noms = []
            for f in rep["figures"]:
                if not isinstance(f, str):  # figure écartée par le noyau : le cours ne doit pas en dépendre
                    raise CelluleEnErreur(f"{nom}, cellule exécutable {k} : figure refusée par le noyau")
                noms.append(f"{nom}-{len(figures) + 1:02d}.png")
                figures.append((noms[-1], base64.b64decode(f)))
            cellules.append({"empreinte": empreinte(code), "sorties": rep["sorties"], "resultat": rep["resultat"],
                             "figures": noms})
    finally:
        noyau.arreter()
        shutil.rmtree(travail, ignore_errors=True)
    rendu = {"cours": nom, "cellules": cellules}
    dossier_sorties.mkdir(parents=True, exist_ok=True)
    dossier_figures = dossier_sorties / nom
    shutil.rmtree(dossier_figures, ignore_errors=True)
    if figures:
        dossier_figures.mkdir()
        for fichier, octets in figures:
            (dossier_figures / fichier).write_bytes(octets)
    (dossier_sorties / f"{nom}.json").write_text(json.dumps(rendu, ensure_ascii=False, indent=1) + "\n",
                                                 encoding="utf-8")
    return rendu


def _dossier_temporaire() -> Path:
    """Dossier des travaux de génération : sous le projet, où le bac à sable du noyau est permis (R-SEC-18)."""
    dossier = RACINE / ".tmp" / "cours-generation"
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def main(argv: list[str]) -> int:
    """Régénère les sorties des cours demandés (tous sans argument) ; code de sortie 1 au premier échec."""
    ids = argv or [t[0] for t in C.THEMES]
    for cid in ids:
        if cid not in C.PAR_ID:
            print(f"cours inconnu : {cid}")
            return 1
        try:
            rendu = generer_cours(C.DOSSIER / f"{cid}.md", C.SORTIES)
        except (CelluleEnErreur, OSError) as exc:
            print(f"ÉCHEC {exc}")
            return 1
        print(f"{cid} : {len(rendu['cellules'])} cellule(s), "
              f"{sum(len(c['figures']) for c in rendu['cellules'])} figure(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
