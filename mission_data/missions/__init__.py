"""Registre des missions, dans l'ordre de jeu."""
from __future__ import annotations

from . import annexe, atelier, semaine1, semaine2, semaine3

TOUTES = [*semaine1.MISSIONS, *semaine2.MISSIONS, *semaine3.MISSIONS, *annexe.MISSIONS, *atelier.MISSIONS]
PAR_ID = {m.id: m for m in TOUTES}
