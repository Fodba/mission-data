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
    partie.ouvrir("s1.doublons")
    partie.indice("s1.doublons")
    r = partie.soumettre("s1.doublons")  # rien n'est défini : échec
    assert not r["ok"] and r["gain"] == 0
    partie.noyau.executer("reponse = int(df_brut.duplicated().sum())")
    r = partie.soumettre("s1.doublons")
    assert r["ok"] and r["gain"] == 70  # 100 - 20 (indice) - 10 (un essai raté)
    assert partie.xp() == 70


def test_solution_vue_ne_rapporte_rien(partie):
    partie.ouvrir("s1.doublons")
    partie.voir_solution("s1.doublons")
    partie.noyau.executer("reponse = int(df_brut.duplicated().sum())")
    r = partie.soumettre("s1.doublons")
    assert r["ok"] and r["gain"] == 0 and r["suivi"]["statut"] == "vue"
