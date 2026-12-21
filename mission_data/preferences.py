"""Préférences de l'installation, hors de toute partie (R-SC-05) : aujourd'hui, « introduction vue ».

Elles vivent dans `preferences.json`, à la racine du dossier des sauvegardes : gardées d'un lancement à l'autre,
jamais prises pour une partie (le registre ne lit que les sous-dossiers qui contiennent un `partie.json`).
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, StrictBool

FICHIER = "preferences.json"
DEFAUT = {"introduction_vue": False}


class Preferences(BaseModel):
    """Schéma fermé : une clé inconnue ou une valeur non booléenne est refusée (422), rien n'est écrit."""
    model_config = ConfigDict(extra="forbid")

    introduction_vue: StrictBool


def lire(sauvegardes: Path) -> dict:
    """Préférences enregistrées ; valeurs par défaut si le fichier manque ou ne se lit pas (premier lancement)."""
    try:
        brut = json.loads((Path(sauvegardes) / FICHIER).read_text(encoding="utf-8"))
        return Preferences(**{**DEFAUT, **brut}).model_dump()
    except (OSError, ValueError):  # absent, illisible ou hors schéma : on repart des valeurs par défaut
        return dict(DEFAUT)


def ecrire(sauvegardes: Path, prefs: Preferences) -> dict:
    """Enregistre les préférences (écriture atomique) et rend ce qui est désormais en vigueur."""
    dossier = Path(sauvegardes)
    dossier.mkdir(parents=True, exist_ok=True)
    valeurs = {**lire(dossier), **prefs.model_dump()}
    tmp = dossier / f"{FICHIER}.tmp"
    tmp.write_text(json.dumps(valeurs, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(dossier / FICHIER)
    return valeurs
