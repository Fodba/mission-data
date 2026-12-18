"""Préambule du noyau et préparation d'une mission dans le noyau du joueur."""
from __future__ import annotations

from .contexte import Contexte
from .missions.base import Mission
from .noyau import Noyau


def preambule(ctx: Contexte) -> str:
    return "\n".join([
        "import warnings",
        "warnings.filterwarnings('ignore', category=FutureWarning)",
        "import pandas as pd",
        "import numpy as np",
        "import matplotlib.pyplot as plt",
        "pd.set_option('display.max_columns', 40)",
        "pd.set_option('display.width', 160)",
        f"CHEMIN = {str(ctx.chemin_client)!r}",
    ])


def nouveau_noyau(ctx: Contexte) -> Noyau:
    travail = ctx.dossier / "travail"
    travail.mkdir(parents=True, exist_ok=True)
    n = Noyau(preambule(ctx), dossier_travail=travail)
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
