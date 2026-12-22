"""T12 étape 3 : droits posés pour le noyau confiné (R-SEC-25 droits, R-SEC-18, R-SEC-28 droits, R-NO-05).

ACL relues sur chaque cible par `tests/fenetres.py` (SID, droits, héritage), indépendamment du code : SID commun en
lecture héritée sur la copie de l'interpréteur, `site-packages`, `mission_data/`, `exemples/` ; racine du projet en
liste seule, non héritée ; SID du noyau en lecture sur le fichier de la partie et `fichiers/`, en modification avec
étiquette faible sur son dossier de travail ; rien sur `sauvegardes/`, la partie, `partie.json`, `source.csv`, les
autres parties, `journaux/`, `.claude/`. Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import importlib
import os
import re

import pytest

from .outils_bac import RACINE, WINDOWS, bac, noyau, partie, sortie

pytestmark = WINDOWS

if os.name == "nt":
    from . import fenetres as F
OI_CI = 0x3  # héritée par les fichiers et les dossiers
ETIQUETTE_FAIBLE = "S-1-16-4096"


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Partie A (noyau démarré), partie voisine B (sans noyau), noyau « entraînement » de A (son propre dossier)."""
    racine = tmp_path_factory.mktemp("droits")
    sauvegardes = racine / "sauvegardes"
    (sauvegardes / "_imports").mkdir(parents=True)
    with pytest.MonkeyPatch.context() as mp:
        a = partie(sauvegardes, "partie A", mp)
        b = partie(sauvegardes, "partie B", mp)
        n = a.noyau
        e = noyau(a.dossier / "entrainement", preambule="", lectures=[a.ctx.chemin_client])
        try:
            yield {"a": a, "b": b, "noyau": n, "entrainement": e, "sauvegardes": sauvegardes}
        finally:
            e.arreter()
            a.fermer()


def lecture_seule(ace: dict) -> bool:
    """ACE permise qui lit (FILE_READ_DATA) sans aucun droit d'écriture, de suppression ni de changement de droits."""
    return ace["type"] == F.ACCES_PERMIS and ace["masque"] & 0x1 and not ace["masque"] & F.ECRITURES


def explicites(chemin, sid) -> list[dict]:
    """ACE posées sur `chemin` lui-même (non héritées) pour `sid`."""
    return [a for a in F.aces_de(chemin, sid) if not a["drapeaux"] & F.HERITEE]


def test_rsec25_sid_commun_tire_une_fois_et_garde():
    B = bac()
    s = B.sid_commun()
    assert re.fullmatch(r"S-1-9(-\d+){2,}", s), s
    assert B.sid_commun() == s
    assert importlib.reload(B).sid_commun() == s  # gardé d'un lancement à l'autre


@pytest.mark.parametrize("cible", ["noyau-python", ".venv/Lib/site-packages", "mission_data", "exemples"])
def test_rsec25_sid_commun_lit_les_dossiers_du_jeu(jeu, cible):
    """Lecture héritée (OI, CI), explicite, sans écriture ; un fichier du dessous la reçoit par héritage."""
    commun = bac().sid_commun()
    dossier = RACINE / cible
    aces = explicites(dossier, commun)
    assert len(aces) == 1 and lecture_seule(aces[0]) and aces[0]["drapeaux"] & OI_CI == OI_CI, aces
    fichier = next(p for p in dossier.rglob("*.py" if cible != "exemples" else "*.csv") if p.is_file())
    assert any(lecture_seule(a) and a["drapeaux"] & F.HERITEE for a in F.aces_de(fichier, commun)), fichier


def test_rsec25_racine_du_projet_liste_seule_non_heritee(jeu):
    """Racine : `0x1000A1` (lister) pour le SID commun, sans héritage ; aucune ACE héritable d'un SID du jeu."""
    commun = bac().sid_commun()
    aces = explicites(RACINE, commun)
    assert [(a["type"], a["masque"], a["drapeaux"]) for a in aces] == [(F.ACCES_PERMIS, F.LISTE, 0)], aces
    heritables = [a for a in F.aces(RACINE) if a["sid"] and a["sid"].startswith("S-1-9-") and a["drapeaux"] & OI_CI]
    assert not heritables, heritables
    assert not F.aces_de(RACINE / "README.md", commun), "un fichier de la racine n'est pas lisible (R-SEC-25)"


@pytest.mark.parametrize("cible", [".venv", ".venv/Scripts", ".venv/pyvenv.cfg", "journaux", ".claude", "README.md"])
def test_rsec25_aucun_droit_hors_des_dossiers_du_jeu(jeu, cible):
    """Ni le reste de `.venv`, ni `journaux/`, ni `.claude/`, ni un fichier de la racine : aucune ACE du jeu."""
    chemin = RACINE / cible
    assert chemin.exists(), chemin
    assert not F.sids_jeu(chemin), F.aces(chemin)


def test_rsec25_aucune_ace_sur_les_sauvegardes_et_la_partie(jeu):
    """`sauvegardes/`, `_imports/`, le dossier de la partie, `partie.json`, `source.csv` : aucun SID du jeu."""
    a = jeu["a"]
    for chemin in (jeu["sauvegardes"], jeu["sauvegardes"] / "_imports", a.dossier, a.dossier / "partie.json",
                   a.dossier / "source.csv"):
        assert not F.sids_jeu(chemin), (chemin, F.aces(chemin))


def test_rsec25_sid_du_noyau_propre_a_chaque_noyau(jeu):
    """R-NO-05 : un SID par noyau (partie, entraînement), distinct du SID commun."""
    commun = bac().sid_commun()
    sid, sid_e = jeu["noyau"].sid, jeu["entrainement"].sid
    for s in (sid, sid_e):
        assert re.fullmatch(r"S-1-9(-\d+){2,}", s), s
    assert len({commun, sid, sid_e}) == 3


def ace_de_lecture_du_fichier_client(chemin, sid) -> None:
    """`dossier_client.csv` (R-SEC-25, précision T12) : pour `sid`, une seule ACE, explicite, de lecture seule, non
    héritable (ni OI ni CI), sans étiquette faible."""
    aces = F.aces_de(chemin, sid)
    assert len(aces) == 1 and not aces[0]["drapeaux"] & (F.HERITEE | OI_CI) and lecture_seule(aces[0]), aces
    assert not [x for x in F.aces(chemin, etiquette=True) if x["sid"] == ETIQUETTE_FAIBLE]


def test_rsec25_noyau_lit_le_fichier_de_la_partie(jeu):
    """Le fichier lu par le joueur (`CHEMIN` = `dossier_client.csv`) : une ACE de lecture explicite, non héritable,
    par noyau qui le lit (partie, entraînement), aucune autre ACE du jeu ; aucune sur `source.csv` ni sur le dossier
    de la partie (test précédent)."""
    a = jeu["a"]
    sid, sid_e = jeu["noyau"].sid, jeu["entrainement"].sid
    assert a.ctx.chemin_client.name == "dossier_client.csv"
    for s in (sid, sid_e):
        ace_de_lecture_du_fichier_client(a.ctx.chemin_client, s)
    assert F.sids_jeu(a.ctx.chemin_client) == {sid, sid_e}, F.aces(a.ctx.chemin_client)


def test_rsec25_fichier_client_efface_puis_partie_rechargee(tmp_path, monkeypatch):
    """`dossier_client.csv` effacé, puis partie rechargée (nouvel objet `Partie` sur le même dossier, comme au
    relancement du jeu) : le fichier recréé prend les droits hérités de la partie, qui n'en donnent aucun ; le serveur
    rétablit l'ACE au démarrage du noyau. Lisible depuis une cellule ; seule ACE du jeu : le SID du noyau, en lecture."""
    from mission_data.partie import Partie
    sauvegardes = tmp_path / "sauvegardes"
    sauvegardes.mkdir()
    p = partie(sauvegardes, "partie effacée", monkeypatch)
    p.noyau
    chemin = p.ctx.chemin_client
    p.fermer()
    chemin.unlink()
    rechargee = Partie(p.dossier)
    try:
        n = rechargee.noyau
        assert rechargee.ctx.chemin_client == chemin and chemin.exists()
        lu = sortie(n, f"with open({str(chemin)!r}, 'rb') as f:\n    print(len(f.read()) > 0)")
        assert lu.strip() == "True", lu
        assert F.sids_jeu(chemin) == {n.sid}, F.aces(chemin)
        ace_de_lecture_du_fichier_client(chemin, n.sid)
        assert not F.sids_jeu(p.dossier / "source.csv") and not F.sids_jeu(p.dossier), F.aces(p.dossier)
    finally:
        rechargee.fermer()


def droits_complets(chemin) -> tuple:
    """DACL et étiquette d'intégrité de `chemin`, pour comparer avant / après."""
    return F.aces(chemin), F.aces(chemin, etiquette=True)


def test_rsec25_nouveau_sid_ne_propage_rien_a_travers_une_jonction_de_travail(tmp_path, monkeypatch):
    """Revue Securo de T12, point 2 (mesure de Codo-1 de 02:27 rendue durable) : une jonction dans `travail/` vers un
    dossier témoin, puis le jeu relancé (nouvel objet `Partie`, donc nouveau `Noyau` et nouveau SID) : le retrait de
    l'ancien SID, l'ACE héritable du nouveau et l'étiquette faible posés sur `travail/` ne touchent ni le témoin ni
    son fichier (DACL et étiquette inchangées). Témoin du test : l'ancien SID a bien été retiré de `travail/`."""
    from mission_data.partie import Partie
    sauvegardes = tmp_path / "sauvegardes"
    sauvegardes.mkdir()
    p = partie(sauvegardes, "jonction", monkeypatch)
    ancien = p.noyau.sid
    p.fermer()
    temoin = tmp_path / "temoin"
    temoin.mkdir()
    (temoin / "secret.txt").write_text("secret", "utf-8")
    avant = (droits_complets(temoin), droits_complets(temoin / "secret.txt"))
    lien = p.dossier / "travail" / "lien"
    F.creer_jonction(lien, temoin)
    relancee = Partie(p.dossier)
    try:
        nouveau = relancee.noyau.sid
        assert nouveau != ancien, "même SID : le test ne relance pas le retrait"
        assert F.sids_jeu(p.dossier / "travail") == {nouveau}, F.aces(p.dossier / "travail")
        assert (droits_complets(temoin), droits_complets(temoin / "secret.txt")) == avant, (
            "R-SEC-25 : droits du jeu propagés à travers une jonction de travail/")
    finally:
        relancee.fermer()
        os.rmdir(lien)  # retire la jonction, pas le témoin


def test_rsec25_anciens_sid_retires_du_fichier_client_et_de_fichiers(tmp_path, monkeypatch):
    """Revue Securo de T12, point 4 : trois lancements successifs du jeu sur la même partie (chaque fois un nouvel
    objet `Partie`, donc un nouveau SID ; le noyau précédent arrêté) : sur `dossier_client.csv`, sur `fichiers/` et
    sur un fichier de `fichiers/`, seule reste l'ACE du SID du noyau en service (recette de R-SEC-25 ; sinon l'ACL
    grossit d'une ACE par lancement jusqu'à la limite de 64 Ko, et l'étape « droits » échoue)."""
    from mission_data.partie import Partie
    sauvegardes = tmp_path / "sauvegardes"
    sauvegardes.mkdir()
    p = partie(sauvegardes, "relancée", monkeypatch)
    (p.dossier / "fichiers").mkdir(exist_ok=True)
    (p.dossier / "fichiers" / "ajout.csv").write_text("x\n1\n", "utf-8")
    sids = []
    for _ in range(3):
        q = Partie(p.dossier)
        try:
            sids.append(q.noyau.sid)
        finally:
            q.fermer()
    assert len(set(sids)) == 3, sids
    actuel = sids[-1]
    for chemin in (p.ctx.chemin_client, p.dossier / "fichiers", p.dossier / "fichiers" / "ajout.csv"):
        assert F.sids_jeu(chemin) == {actuel}, (chemin.name, sids, F.aces(chemin))


def test_rsec28_fichiers_lecture_seule_sans_etiquette_faible(jeu):
    """`fichiers/` créé, lecture héritée pour le SID du noyau, ni écriture ni étiquette faible."""
    a, sid = jeu["a"], jeu["noyau"].sid
    fichiers = a.dossier / "fichiers"
    assert fichiers.is_dir()
    aces = explicites(fichiers, sid)
    assert len(aces) == 1 and lecture_seule(aces[0]) and aces[0]["drapeaux"] & OI_CI == OI_CI, aces
    assert not [x for x in F.aces(fichiers, etiquette=True) if x["sid"] == ETIQUETTE_FAIBLE]


def test_rsec18_travail_modification_et_etiquette_faible_heritees(jeu):
    """Dossier de travail : « Modifier » hérité pour le seul SID de son noyau, étiquette faible héritée (NW)."""
    a, sid = jeu["a"], jeu["noyau"].sid
    travail = a.dossier / "travail"
    aces = explicites(travail, sid)
    assert [(x["masque"], x["drapeaux"] & OI_CI) for x in aces] == [(F.MODIFICATION, OI_CI)], aces
    assert F.sids_jeu(travail) == {sid}, "aucun autre noyau n'y a de droit"
    etiquette = [(x["sid"], x["masque"], x["drapeaux"] & OI_CI) for x in F.aces(travail, etiquette=True)]
    assert etiquette == [(ETIQUETTE_FAIBLE, 0x1, OI_CI)], etiquette


def test_rno05_entrainement_ni_travail_ni_autre_partie(jeu):
    """Le noyau d'entraînement a son dossier ; aucun droit sur `travail/` ; aucun noyau de A sur la partie B."""
    a, b = jeu["a"], jeu["b"]
    sid, sid_e = jeu["noyau"].sid, jeu["entrainement"].sid
    assert F.sids_jeu(a.dossier / "entrainement") == {sid_e}
    assert sid_e not in F.sids_jeu(a.dossier / "travail")
    for chemin in [b.dossier, *b.dossier.rglob("*")]:
        assert not {sid, sid_e} & F.sids_jeu(chemin), chemin


def test_rsec28_droits_herites_retablis_au_demarrage(jeu, tmp_path):
    """Fichier déplacé dans `fichiers/` (il garde ses anciens droits) : hérite de la lecture au démarrage suivant ;
    jonction dans `fichiers/` vers un dossier témoin : droits du témoin inchangés (rien suivi)."""
    a = jeu["a"]
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    (ailleurs / "deplace.csv").write_text("x\n1\n", "utf-8")
    os.replace(ailleurs / "deplace.csv", a.dossier / "fichiers" / "deplace.csv")
    temoin = tmp_path / "temoin"
    temoin.mkdir()
    (temoin / "secret.csv").write_text("secret\n", "utf-8")
    avant = (F.aces(temoin), F.aces(temoin / "secret.csv"))
    F.creer_jonction(a.dossier / "fichiers" / "lien", temoin)
    assert not F.aces_de(a.dossier / "fichiers" / "deplace.csv", jeu["noyau"].sid)  # le déplacement garde ses droits
    try:
        a.redemarrer_noyau()
        sid = a.noyau.sid
        aces = F.aces_de(a.dossier / "fichiers" / "deplace.csv", sid)
        assert aces and all(lecture_seule(x) for x in aces), aces
        assert (F.aces(temoin), F.aces(temoin / "secret.csv")) == avant
    finally:
        os.rmdir(a.dossier / "fichiers" / "lien")  # retire la jonction, pas le témoin
