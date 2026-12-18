"""Registre des missions, dans l'ordre de jeu."""
from __future__ import annotations

from . import semaine1

TOUTES = [*semaine1.MISSIONS]
PAR_ID = {m.id: m for m in TOUTES}
