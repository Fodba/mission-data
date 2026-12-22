"""T23, revue de sécurité (Securo, 2026-12-22 15:46, mineurs 2 et 3) : vie des noyaux des parties.

Contrat fixé par ces tests :
- Une partie fermée (supprimée, ou jeu en cours d'arrêt) ne démarre plus de noyau : `Partie.noyau` lève
  `ErreurNoyau`, même pour une demande qui attendait le verrou de la partie pendant la suppression.
- Une partie en cours de suppression n'est plus ouverte par le registre (404), et rien ne reste de son dossier de
  sauvegarde : une sauvegarde demandée après la suppression répond 404, sans rien écrire (R-SEC-13).
- Préchauffage : seul le noyau de la dernière partie dont la carte a été lue est gardé préchauffé. Le noyau
  préchauffé d'une autre partie, qui n'a encore servi à aucune action du joueur, est arrêté (M-18, mémoire) ; un
  noyau qui a servi garde les variables du joueur et reste en vie ; revenir à une partie la préchauffe de nouveau.

Le noyau est remplacé par un témoin sans processus (`NoyauTemoin`) : ces tests portent sur le moment où les noyaux
démarrent et s'arrêtent, pas sur le bac à sable.
"""
from __future__ import annotations

import itertools
import sys
import threading
import time

import pytest

from .conftest import client_securise
from .outils_bac import JEUX

ATTENTE = 30
"""Secondes au plus pour qu'un fil d'arrière-plan (préchauffage, arrêt) aboutisse."""


class NoyauTemoin:
    """Noyau sans processus : démarre et s'arrête aussitôt, et note chaque démarrage dans `journal`."""

    def __init__(self, journal: list):
        self.journal = journal
        self.vivant = False
        self.etat = "arrete"

    def demarrer(self):
        self.journal.append(self)
        self.vivant, self.etat = True, "pret"

    def arreter(self):
        self.vivant, self.etat = False, "arrete"

    def variables(self):
        return []


@pytest.fixture()
def demarrages(serveur, monkeypatch):
    """Noyaux témoins (liste des démarrages) et préchauffage actif, comme au lancement réel."""
    journal: list[NoyauTemoin] = []
    monkeypatch.setattr(sys.modules["mission_data.partie"], "creer_noyau", lambda ctx: NoyauTemoin(journal))
    monkeypatch.setattr(serveur, "PRECHAUFFAGE_NOYAU", True)
    return journal


_NUMEROS = itertools.count(1)
"""Numéro du nom de chaque partie créée : l'identifiant d'une partie est son nom suivi de la seconde de création
(`Partie.creer`), deux parties du même nom créées dans la même seconde se disputeraient le même dossier."""


def _partie(serveur):
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived", nom=f"titanic-{next(_NUMEROS)}")
    serveur.registre.ajouter(p)
    return p


def _mission_jouable(serveur, p) -> str:
    for mid, m in serveur.PAR_ID.items():
        if m.disponible(p.ctx) is None:
            return mid
    pytest.fail("aucune mission jouable sur le Titanic")


def _attendre(condition, message: str):
    fin = time.monotonic() + ATTENTE
    while not condition():
        assert time.monotonic() < fin, message
        time.sleep(0.05)


def _vivant(p) -> bool:
    return p._noyau is not None and p._noyau.vivant


# ---------------------------------------------------------------------------
# Mineur 2 : partie fermée ou en cours de suppression
# ---------------------------------------------------------------------------
def test_t23_partie_fermee_ne_demarre_aucun_noyau(serveur, demarrages):
    p = _partie(serveur)
    p.fermer()
    with pytest.raises(serveur.ErreurNoyau):
        p.noyau
    assert demarrages == [], "un noyau a démarré pour une partie fermée"


def test_t23_registre_n_ouvre_plus_une_partie_en_suppression(serveur, demarrages):
    """La suppression attend la fin d'un démarrage (verrou de la partie, tenu ici par le test) ; pendant ce temps, le
    registre ne rend plus la partie, et sa carte répond 404 au lieu de la rouvrir depuis son dossier."""
    with client_securise(serveur) as client:
        p = _partie(serveur)
        reponse = {}
        with p.verrou:
            fil = threading.Thread(target=lambda: reponse.setdefault("r", client.delete(f"/api/parties/{p.id}")))
            fil.start()
            _attendre(lambda: p._fermee, "la suppression n'a pas fermé la partie")
            with pytest.raises(KeyError):
                serveur.registre.obtenir(p.id)
            assert client.get(f"/api/parties/{p.id}").status_code == 404
        fil.join(ATTENTE)
        assert reponse["r"].status_code == 200, reponse["r"].text[:300]
        assert not p.dossier.exists()
        assert demarrages == [], "un noyau a démarré pour une partie supprimée"


def test_t23_mission_en_attente_pendant_la_suppression_ne_redemarre_rien(serveur, demarrages):
    """Scénario de Securo : une ouverture de mission attend le verrou de la partie pendant sa suppression. Elle
    l'obtient après `fermer` : aucun noyau ne démarre, elle répond 404, et le dossier de la partie ne revient pas."""
    with client_securise(serveur) as client:
        p = _partie(serveur)
        mid = _mission_jouable(serveur, p)
        reponses = {}
        with p.verrou:
            ouverture = threading.Thread(
                target=lambda: reponses.setdefault("mission", client.get(f"/api/parties/{p.id}/missions/{mid}")))
            ouverture.start()
            time.sleep(0.5)  # l'ouverture est en attente du verrou de la partie
            suppression = threading.Thread(
                target=lambda: reponses.setdefault("suppression", client.delete(f"/api/parties/{p.id}")))
            suppression.start()
            _attendre(lambda: p._fermee, "la suppression n'a pas fermé la partie")
        ouverture.join(ATTENTE)
        suppression.join(ATTENTE)
        assert demarrages == [], "un noyau a démarré après la fermeture de la partie"
        assert reponses["suppression"].status_code == 200, reponses["suppression"].text[:300]
        assert reponses["mission"].status_code == 404, reponses["mission"].text[:300]
        assert not p.dossier.exists(), "le dossier de la partie supprimée est encore là"


# ---------------------------------------------------------------------------
# Mineur 3 : un seul noyau préchauffé
# ---------------------------------------------------------------------------
def test_t23_carte_d_une_autre_partie_arrete_le_noyau_prechauffe_inutilise(serveur, demarrages):
    with client_securise(serveur) as client:
        a, b = _partie(serveur), _partie(serveur)
        assert client.get(f"/api/parties/{a.id}").status_code == 200
        _attendre(lambda: _vivant(a), "la carte de A ne préchauffe pas son noyau")
        assert client.get(f"/api/parties/{b.id}").status_code == 200
        _attendre(lambda: _vivant(b), "la carte de B ne préchauffe pas son noyau")
        _attendre(lambda: not _vivant(a), "le noyau préchauffé de A, jamais utilisé, est resté en vie")


def test_t23_noyau_qui_a_servi_reste_en_vie(serveur, demarrages):
    """Le noyau de A a exécuté du code du joueur (ses variables comptent) : lire la carte de B ne l'arrête pas."""
    with client_securise(serveur) as client:
        a, b = _partie(serveur), _partie(serveur)
        assert client.get(f"/api/parties/{a.id}/variables").status_code == 200  # action du joueur sur A
        assert _vivant(a)
        assert client.get(f"/api/parties/{b.id}").status_code == 200
        _attendre(lambda: _vivant(b), "la carte de B ne préchauffe pas son noyau")
        time.sleep(1.0)
        assert _vivant(a), "le noyau de A, qui a servi au joueur, a été arrêté"


def test_t23_retour_a_une_partie_la_prechauffe_de_nouveau(serveur, demarrages):
    with client_securise(serveur) as client:
        a, b = _partie(serveur), _partie(serveur)
        for p in (a, b, a):
            assert client.get(f"/api/parties/{p.id}").status_code == 200
            _attendre(lambda: _vivant(p), "la carte lue ne préchauffe pas le noyau de sa partie")
        _attendre(lambda: not _vivant(b), "le noyau préchauffé de B, jamais utilisé, est resté en vie")
        assert len(demarrages) == 3


def _fils_finis(*parties):
    """Plus aucun fil de préchauffage en vie pour ces parties."""
    noms = {f"prechauffage-{p.id}" for p in parties}
    return not any(f.name in noms for f in threading.enumerate())


def test_t23_retour_rapide_garde_le_noyau_de_la_partie_lue_en_dernier(serveur, demarrages):
    """Revue de Testo (a0266df) : A, puis B, puis A de nouveau pendant que le verrou de A est encore tenu (au jeu
    réel, par le préchauffage de A, ~10 s ; ici par le test). La libération de A demandée par la carte de B ne
    s'exécute qu'après : elle ne doit pas arrêter le noyau de A, redevenue la partie lue en dernier (M-18 : le seul
    noyau préchauffé gardé est celui de la dernière carte lue)."""
    with client_securise(serveur) as client:
        a, b = _partie(serveur), _partie(serveur)
        assert client.get(f"/api/parties/{a.id}").status_code == 200
        _attendre(lambda: _vivant(a) and _fils_finis(a), "la carte de A ne préchauffe pas son noyau")
        with a.verrou:
            assert client.get(f"/api/parties/{b.id}").status_code == 200  # son fil attend le verrou de A
            assert client.get(f"/api/parties/{a.id}").status_code == 200  # retour à A avant la fin de ce fil
            _attendre(lambda: _fils_finis(a), "le fil de préchauffage de A ne finit pas")
        _attendre(lambda: _fils_finis(a, b), "les fils de préchauffage ne finissent pas")
        assert _vivant(a), "le noyau de A, partie lue en dernier, a été arrêté par la libération demandée avant"
        assert not _vivant(b), "le noyau de B, partie quittée, est resté en vie"
