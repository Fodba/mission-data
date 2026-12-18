"""Registre des missions, dans l'ordre de jeu."""
from __future__ import annotations

from . import annexe, atelier, nonsup, production, reco, semaine1, semaine2, semaine3, temps

TOUTES = [*semaine1.MISSIONS, *semaine2.MISSIONS, *semaine3.MISSIONS, *annexe.MISSIONS, *atelier.MISSIONS,
          *nonsup.MISSIONS, *production.MISSIONS, *temps.MISSIONS, *reco.MISSIONS]
PAR_ID = {m.id: m for m in TOUTES}


def prechauffer(ctx) -> None:
    """Calcule à l'avance les références coûteuses de tous les chapitres (fil d'arrière-plan)."""
    for module in (semaine3, nonsup, production, temps, reco):
        try:
            module.prechauffer(ctx)
        except Exception:  # une référence indisponible sur ce fichier : la mission le dira elle-même
            pass
