"""T12 étape 9 : le dossier de travail est une zone non fiable pour le serveur (R-SEC-24, M-21).

Un noyau peut créer dans `travail/` une jonction vers un dossier qu'il ne peut pas lire lui-même ; le serveur, qui a
tous les droits du compte, ne doit pas la suivre en relisant (vérifications de missions) ni en supprimant (partie).
Le serveur n'y lit que des fichiers ordinaires, sans point d'analyse sur le chemin. Témoins : contenus qu'une
vérification accepterait s'ils étaient lus, pour que le suivi d'une jonction se voie (réussite au lieu d'un échec).
Non couvert ici : vidage d'`entrainement/` (le noyau d'entraînement, R-EL-12, n'existe pas encore) ; plafond de
taille des lectures (aucune valeur dans les spécifications).
"""
from __future__ import annotations

import os

import pytest

from mission_data.contexte import Contexte
from mission_data.missions import TOUTES

from .outils_bac import JEUX, WINDOWS, partie

pytestmark = WINDOWS

if os.name == "nt":
    from . import fenetres as F


def mission(nom_de_classe: str):
    return next(m for m in TOUTES if type(m).__name__ == nom_de_classe)


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    return Contexte(JEUX / "titanic.csv", "Survived", tmp_path_factory.mktemp("non_fiable") / "partie")


def livraison_valide(dossier, ctx) -> None:
    """Les deux fichiers que la mission d'export accepte (sa solution)."""
    dossier.mkdir(parents=True, exist_ok=True)
    ctx.propre.to_csv(dossier / "donnees_propres.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
    ctx.propre.to_json(dossier / "donnees_propres.json", orient="records", force_ascii=False)


def test_rsec24_temoin_d_export_accepte_dans_un_vrai_dossier(ctx):
    """Témoin : les fichiers valides, dans un vrai dossier `livraison/`, sont acceptés (le test suivant a un sens)."""
    d = ctx.dossier / "travail" / "livraison"
    livraison_valide(d, ctx)
    try:
        assert mission("Export").verifier(ctx, None).ok
    finally:
        for f in d.iterdir():
            f.unlink()
        d.rmdir()


def test_rsec24_export_ne_suit_pas_une_jonction(ctx, tmp_path):
    """`travail/livraison` est une jonction vers un dossier témoin aux fichiers valides : refusé, témoin intact."""
    temoin = tmp_path / "temoin"
    livraison_valide(temoin, ctx)
    avant = {f.name: f.read_bytes() for f in temoin.iterdir()}
    lien = ctx.dossier / "travail" / "livraison"
    lien.parent.mkdir(parents=True, exist_ok=True)
    F.creer_jonction(lien, temoin)
    try:
        verdict = mission("Export").verifier(ctx, None)
        assert not verdict.ok, verdict.message
    finally:
        os.rmdir(lien)
    assert {f.name: f.read_bytes() for f in temoin.iterdir()} == avant


def experiences(chemin) -> None:
    chemin.write_text("date,modele,parametres,score\n2026-01-01,a,{},0.5\n2026-01-02,b,{},0.6\n"
                      "2026-01-03,c,{},0.7\n", "utf-8")


def test_rsec24_suivi_ne_suit_pas_un_lien_symbolique(ctx, tmp_path):
    """`travail/experiences.csv` lien symbolique vers un témoin valide (possible en mode développeur) : refusé."""
    travail = ctx.dossier / "travail"
    travail.mkdir(parents=True, exist_ok=True)
    experiences(travail / "experiences.csv")
    assert mission("Suivi").verifier(ctx, None).ok  # témoin : accepté en fichier ordinaire
    (travail / "experiences.csv").unlink()
    temoin = tmp_path / "experiences.csv"
    experiences(temoin)
    try:
        os.symlink(temoin, travail / "experiences.csv")
    except OSError:
        pytest.skip("lien symbolique impossible sans privilège sur ce poste : le noyau ne peut pas en créer non plus")
    try:
        assert not mission("Suivi").verifier(ctx, None).ok
    finally:
        (travail / "experiences.csv").unlink()


def test_rsec24_supprimer_la_partie_ne_suit_pas_une_jonction(tmp_path, monkeypatch):
    """Suppression de la partie avec une jonction dans `travail/` : dossier de la partie effacé, témoin intact."""
    import mission_data.partie as P
    sauvegardes = tmp_path / "sauvegardes"
    p = partie(sauvegardes, "à supprimer", monkeypatch)
    temoin = tmp_path / "temoin"
    temoin.mkdir()
    (temoin / "garder.txt").write_text("à garder", "utf-8")
    (p.dossier / "travail").mkdir(exist_ok=True)
    F.creer_jonction(p.dossier / "travail" / "lien", temoin)
    registre = P.Registre()
    registre.obtenir(p.id)
    registre.supprimer(p.id)
    assert not p.dossier.exists()
    assert (temoin / "garder.txt").read_text("utf-8") == "à garder"
