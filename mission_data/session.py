"""Préambule du noyau et préparation d'une mission dans le noyau du joueur."""
from __future__ import annotations

from .contexte import Contexte
from .missions.base import Mission
from .noyau import Noyau


def preambule(ctx: Contexte) -> str:
    """Code exécuté au démarrage du noyau de la partie : imports usuels, affichage de pandas, `CHEMIN` (le fichier
    du client, seul fichier de la partie lisible par le noyau) et `FICHIERS` (fichiers ajoutés par le joueur)."""
    return "\n".join([
        "import warnings",
        "warnings.filterwarnings('ignore', category=FutureWarning)",
        "import pandas as pd",
        "import numpy as np",
        "import matplotlib.pyplot as plt",
        "pd.set_option('display.max_columns', 40)",
        "pd.set_option('display.width', 160)",
        f"CHEMIN = {str(ctx.chemin_client)!r}",
        "from pathlib import Path",
        f"FICHIERS = Path({str(ctx.dossier / 'fichiers')!r})",
    ])


def creer_noyau(ctx: Contexte) -> Noyau:
    """Noyau de la partie, pas encore démarré : il écrit dans `travail/`, lit `dossier_client.csv` (`CHEMIN`) et
    `fichiers/` (`FICHIERS`, créé ici s'il manque), rien d'autre de la partie (R-NO-05, R-NO-07, R-NO-16)."""
    fichiers = ctx.dossier / "fichiers"
    fichiers.mkdir(parents=True, exist_ok=True)
    return Noyau(preambule(ctx), dossier_travail=ctx.dossier / "travail", lectures=(ctx.chemin_client, fichiers))


def nouveau_noyau(ctx: Contexte) -> Noyau:
    """Noyau de la partie, démarré (le banc et les outils s'en servent sans objet `Partie`)."""
    n = creer_noyau(ctx)
    n.demarrer()
    return n


def preparer_mission(mission: Mission, ctx: Contexte, noyau: Noyau) -> list[dict]:
    """Place dans le noyau les variables fournies par la mission ; renvoie leur description."""
    fournies = mission.fournies(ctx) if mission.disponible(ctx) is None else {}
    if fournies:
        noyau.injecter(**{nom: valeur for nom, (valeur, _) in fournies.items()})
    res = []
    for nom, (valeur, desc) in fournies.items():
        forme = getattr(valeur, "shape", None)
        res.append({"nom": nom, "description": desc, "type": type(valeur).__name__,
                    "forme": list(forme) if forme is not None else (len(valeur) if isinstance(valeur, (list, dict)) else None)})
    return res
