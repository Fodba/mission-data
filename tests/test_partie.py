import os
import threading
from pathlib import Path

import pytest

JEUX = Path(__file__).parent / "jeux"


@pytest.fixture()
def partie(tmp_path, monkeypatch):
    monkeypatch.setenv("MISSION_DATA_SAUVEGARDES", str(tmp_path))
    import importlib
    import mission_data.partie as P
    importlib.reload(P)
    p = P.Partie.creer(JEUX / "assurance.csv", "charges")
    yield p
    p.fermer()


def test_sauvegardes_concurrentes_sans_erreur(partie):
    erreurs = []

    def ecrire(i):
        try:
            for k in range(30):
                partie.enregistrer_cellules("s1.charger", [f"x = {i}-{k}"])
        except Exception as exc:  # noqa: BLE001
            erreurs.append(exc)

    fils = [threading.Thread(target=ecrire, args=(i,)) for i in range(6)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert erreurs == []
    assert (partie.dossier / "partie.json").exists()


def test_score_indice_et_essai(partie):
    """R-ER-15 : une soumission sans `reponse` (M-ER-01) n'est pas un essai raté et ne coûte rien ; seul
    l'indice retire des points."""
    partie.ouvrir("s1.doublons")
    partie.indice("s1.doublons")
    r = partie.soumettre("s1.doublons")  # `reponse` n'est pas définie : non évaluée
    assert not r["ok"] and r["gain"] == 0
    assert r["message_jeu"]["id"] == "M-ER-01"
    assert r["suivi"]["essais"] == 0  # pas compté comme un essai (R-ER-15)
    partie.noyau.executer("reponse = int(df_brut.duplicated().sum())")
    r = partie.soumettre("s1.doublons")
    assert r["ok"] and r["gain"] == 80  # 100 - 20 (indice) ; la soumission sans reponse n'est pas comptée (R-ER-15)
    assert r["suivi"]["essais"] == 1
    assert partie.xp() == 80


def test_solution_vue_ne_rapporte_rien(partie):
    partie.ouvrir("s1.doublons")
    partie.voir_solution("s1.doublons")
    partie.noyau.executer("reponse = int(df_brut.duplicated().sum())")
    r = partie.soumettre("s1.doublons")
    assert r["ok"] and r["gain"] == 0 and r["suivi"]["statut"] == "vue"


def test_contexte_construit_une_seule_fois_sous_acces_concurrents(tmp_path, monkeypatch):
    """T17 (revue Testo) : le préchauffage lancé par `_partie()` et la première requête demandent `Partie.ctx`
    ensemble ; construit deux fois, le contexte réécrit l'export abîmé pendant que l'autre fil le relit
    (EmptyDataError). Un `Contexte` lent rend la course certaine : il ne doit être construit qu'une fois."""
    import json
    import time

    import mission_data.partie as P

    (tmp_path / "partie.json").write_text(json.dumps({"id": "course", "cible": "charges", "missions": {}}),
                                          encoding="utf-8")
    constructions = []

    class ContexteLent:
        def __init__(self, *args):
            constructions.append(args)
            time.sleep(0.3)  # assez long pour que l'autre fil trouve le contexte encore absent

    monkeypatch.setattr(P, "Contexte", ContexteLent)
    p = P.Partie(tmp_path)
    depart = threading.Barrier(3)
    obtenus = []

    def lire():
        depart.wait()
        obtenus.append(p.ctx)

    fils = [threading.Thread(target=lire) for _ in range(3)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(5)
    assert len(constructions) == 1
    assert len(obtenus) == 3 and all(o is obtenus[0] for o in obtenus)
