"""Banc d'essai des missions : la solution officielle doit passer, la réponse fausse échouer.

Usage direct (ciblé) : python -m tests.banc assurance s1.nettoyer s1.iqr
"""
from __future__ import annotations

import sys
import tempfile
import time
import traceback
from pathlib import Path

from mission_data.contexte import Contexte
from mission_data.missions import PAR_ID, TOUTES
from mission_data.noyau import RACINE
from mission_data.session import nouveau_noyau, preparer_mission

JEUX = Path(__file__).parent / "jeux"
CIBLES = {
    "assurance": "charges",
    "titanic": "Survived",
    "diabete": "progression",
    "vins": "cepage",
    "tumeurs": "target",
    "logements_fr": "prix_eur",
    "ventes": "ventes",
}


def essayer(mission, ctx, noyau, reponse):
    """Joue une réponse (code ou formulaire) et renvoie le verdict."""
    preparer_mission(mission, ctx, noyau)
    if mission.type == "code":
        res = noyau.executer(reponse, delai=300)
        if not res["ok"] and reponse is not None:
            return None, res["erreur"]
        return mission.verifier(ctx, noyau), None
    return mission.verifier_decision(ctx, reponse, {}), None


def banc(jeu: str, ids: list[str] | None = None, dossier: Path | None = None) -> list[str]:
    if dossier is None:  # dans le projet : un noyau ne démarre que sur des sauvegardes du projet (R-NO-02, T12)
        (RACINE / ".tmp" / "banc").mkdir(parents=True, exist_ok=True)
        dossier = Path(tempfile.mkdtemp(prefix=f"banc_{jeu}_", dir=RACINE / ".tmp" / "banc"))
    ctx = Contexte(JEUX / f"{jeu}.csv", CIBLES[jeu], dossier)
    noyau = nouveau_noyau(ctx)
    echecs = []
    joues = []
    missions = [PAR_ID[i] for i in ids] if ids else TOUTES
    try:
        for m in missions:
            if m.disponible(ctx) is not None:
                continue
            t0 = time.perf_counter()
            joues.append(m.id)
            try:
                v, err = essayer(m, ctx, noyau, m.solution(ctx))
                if err:
                    echecs.append(f"{jeu}/{m.id} : la solution lève {err['type']} : {err['message']}\n{err['trace']}")
                    continue
                if not v.ok:
                    echecs.append(f"{jeu}/{m.id} : la solution est refusée : {v.message} {v.details}")
                    continue
                v2, err2 = essayer(m, ctx, noyau, m.fausse(ctx))
                if v2 is not None and v2.ok:
                    echecs.append(f"{jeu}/{m.id} : la réponse fausse est acceptée")
                # textes : ne doivent pas lever
                m.description(ctx, {})
                m.indices(ctx)
                m.bilan(ctx)
            except Exception:
                echecs.append(f"{jeu}/{m.id} : exception\n{traceback.format_exc()}")
            duree = time.perf_counter() - t0
            print(f"    {jeu}/{m.id} {duree:.0f} s", flush=True)
            if duree > (90 if m.lourde else 30):
                echecs.append(f"{jeu}/{m.id} : trop lent ({duree:.0f} s)")
    finally:
        noyau.arreter()
    print(f"  {jeu} : {len(joues)} missions jouées, {len(missions) - len(joues)} indisponibles")
    return echecs


if __name__ == "__main__":
    jeu, *ids = sys.argv[1:]
    jeux = list(CIBLES) if jeu == "tous" else [jeu]
    total = []
    for j in jeux:
        t0 = time.perf_counter()
        e = banc(j, ids or None)
        print(f"{j} : {len(e)} échec(s) en {time.perf_counter() - t0:.0f} s", flush=True)
        for x in e:
            print("  ÉCHEC", x, flush=True)
        total += e
    for e in total:
        print("-", e)
    sys.exit(1 if total else 0)
