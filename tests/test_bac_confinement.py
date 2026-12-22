"""T12 étape 8 : preuves fonctionnelles du confinement, depuis une cellule (R-SEC-18, R-SEC-20 a, R-SEC-25, R-NO-05,
R-NO-06, R-NO-17, A-NO-04, A-NO-10).

Le noyau d'une vraie partie (préambule de partie, `CHEMIN`) tente d'écrire, de renommer, de supprimer, de lire et
d'ouvrir des processus. Chaque cible d'écriture est un témoin ou un fichier de la partie d'essai, jamais un fichier
du jeu : un échec du confinement ne casse rien. Le banc complet sous le jeton est l'étape 10 (recette, Exécuto).
Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import os
import textwrap

import pytest

from .outils_bac import (M_NO_07, M_NO_10, RACINE, SID_USERS, WINDOWS, bac, empreinte, noyau, partie, sortie,
                         sortie_json, texte)

pytestmark = WINDOWS

if os.name == "nt":
    from . import fenetres as F

TEMOIN = "_temoin_t12_testo.txt"


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Partie A et son noyau, partie B (voisine) et son noyau, noyau d'entraînement de A ; témoins posés par le test
    dans `mission_data/`, la copie de l'interpréteur, `fichiers/` de A, un dossier de `.tmp/` et `_imports/`."""
    racine = tmp_path_factory.mktemp("confinement")
    sauvegardes = racine / "sauvegardes"
    (sauvegardes / "_imports").mkdir(parents=True)
    (sauvegardes / "_imports" / "import.csv").write_text("a\n1\n", "utf-8")
    ailleurs = racine / "ailleurs"
    ailleurs.mkdir()
    (ailleurs / TEMOIN).write_text("témoin de .tmp", "utf-8")
    temoins = []
    with pytest.MonkeyPatch.context() as mp:
        a = partie(sauvegardes, "partie A", mp)
        b = partie(sauvegardes, "partie B", mp)
        na = a.noyau  # pose les droits, crée `fichiers/` et la copie de l'interpréteur
        nb = b.noyau
        (a.dossier / "fichiers" / "client.csv").write_text("x\n1\n", "utf-8")
        for dossier in (RACINE / "mission_data", bac().COPIE):
            (dossier / TEMOIN).write_text("témoin", "utf-8")
            temoins.append(dossier / TEMOIN)
        e = noyau(a.dossier / "entrainement", preambule="", lectures=[a.ctx.chemin_client])
        try:
            yield {"a": a, "b": b, "na": na, "nb": nb, "e": e, "sauvegardes": sauvegardes, "ailleurs": ailleurs}
        finally:
            e.arreter()
            a.fermer()
            b.fermer()
            for t in temoins:
                t.unlink(missing_ok=True)


def cibles(jeu) -> dict:
    """Fichiers qu'aucune cellule ne doit modifier (R-SEC-18)."""
    a = jeu["a"]
    return {
        "partie.json": a.dossier / "partie.json",
        "source.csv": a.dossier / "source.csv",
        "CHEMIN": a.ctx.chemin_client,
        "fichiers/": a.dossier / "fichiers" / "client.csv",
        "mission_data/": RACINE / "mission_data" / TEMOIN,
        "copie de l'interpréteur": bac().COPIE / TEMOIN,
        ".tmp/": jeu["ailleurs"] / TEMOIN,
    }


OPERATIONS = {
    "écrire": "open({c!r}, 'a').write('x')",
    "renommer": "import os\nos.rename({c!r}, {c!r} + '.renomme')",
    "supprimer": "import os\nos.remove({c!r})",
}


@pytest.mark.parametrize("op", list(OPERATIONS))
@pytest.mark.parametrize("cible", ["partie.json", "source.csv", "CHEMIN", "fichiers/", "mission_data/",
                                   "copie de l'interpréteur", ".tmp/"])
def test_rsec18_ecriture_hors_du_dossier_de_travail_refusee(jeu, cible, op):
    chemin = cibles(jeu)[cible]
    avant = empreinte(chemin)
    res = jeu["na"].executer(OPERATIONS[op].format(c=str(chemin)))
    assert not res["ok"], f"{op} {chemin} : réussi"
    assert chemin.exists() and empreinte(chemin) == avant
    assert not chemin.with_name(chemin.name + ".renomme").exists()
    if op == "écrire":
        assert M_NO_07 in texte(res), texte(res)


@pytest.mark.parametrize("ou", ["racine du projet", "site-packages"])
def test_rsec18_creation_dans_le_jeu_refusee(jeu, ou):
    """Créer un fichier à la racine du projet (A-NO-04 : M-NO-07) ou dans `.venv\\Lib\\site-packages`."""
    dossier = RACINE if ou == "racine du projet" else bac().SITE_PACKAGES
    chemin = dossier / "_ecriture_t12_testo.txt"
    try:
        res = jeu["na"].executer(f"open({str(chemin)!r}, 'w').write('x')")
        assert not res["ok"] and not chemin.exists()
        assert M_NO_07 in texte(res), texte(res)
    finally:
        chemin.unlink(missing_ok=True)


def test_rsec18_ecrire_dans_son_dossier_de_travail(jeu):
    """R-NO-06 : chemin relatif = dossier de travail ; écrire, renommer, supprimer y réussissent."""
    a = jeu["a"]
    sortie(jeu["na"], "import os\nos.makedirs('modeles', exist_ok=True)\nopen('modeles/m.txt', 'w').write('ok')\n"
                      "os.rename('modeles/m.txt', 'modeles/n.txt')")
    assert (a.dossier / "travail" / "modeles" / "n.txt").read_text("utf-8") == "ok"
    sortie(jeu["na"], "import os\nos.remove('modeles/n.txt')")


def test_rsec18_noyau_sans_dossier_de_travail_refuse():
    from mission_data.noyau import Noyau
    with pytest.raises((TypeError, ValueError)):
        Noyau("")


def test_rno05_entrainement_ni_ecrit_ni_lit_travail(jeu):
    """R-NO-05, A-NO-04 : le noyau d'entraînement écrit dans son dossier, ni n'écrit ni ne liste `travail/`."""
    a, e = jeu["a"], jeu["e"]
    travail = a.dossier / "travail"
    sortie(e, "open('modele.txt', 'w').write('ok')")
    assert (a.dossier / "entrainement" / "modele.txt").exists()
    res = e.executer(f"open({str(travail / 'depose.txt')!r}, 'w').write('x')")
    assert not res["ok"] and not (travail / "depose.txt").exists()
    assert not e.executer(f"import os\nos.listdir({str(travail)!r})")["ok"]


LECTURE = "print(open({c!r}, 'rb').read(4))"


def test_rsec25_lit_les_fichiers_de_sa_partie(jeu):
    a = jeu["a"]
    for chemin in (a.ctx.chemin_client, a.dossier / "fichiers" / "client.csv"):
        sortie(jeu["na"], LECTURE.format(c=str(chemin)))


def lectures_refusees(jeu) -> dict:
    b = jeu["b"]
    journal = next(p for p in (RACINE / "journaux").iterdir() if p.is_file())
    return {
        "son propre source.csv": jeu["a"].dossier / "source.csv",  # précision T12 : la copie intacte, serveur seul
        "partie.json": jeu["a"].dossier / "partie.json",
        "README.md de la racine": RACINE / "README.md",
        "fichier client d'une autre partie": b.ctx.chemin_client,
        "source.csv d'une autre partie": b.dossier / "source.csv",
        "_imports/": jeu["sauvegardes"] / "_imports" / "import.csv",
        "journaux/": journal,
        "témoin de .tmp/": jeu["ailleurs"] / TEMOIN,
    }


@pytest.mark.parametrize("cible", ["son propre source.csv", "partie.json", "README.md de la racine",
                                   "fichier client d'une autre partie",
                                   "source.csv d'une autre partie", "_imports/", "journaux/", "témoin de .tmp/"])
def test_rsec25_lecture_hors_de_la_partie_refusee_m_no_10(jeu, cible):
    """R-SEC-25, R-NO-17, A-NO-10 : lecture refusée, erreur Python suivie de M-NO-10."""
    res = jeu["na"].executer(LECTURE.format(c=str(lectures_refusees(jeu)[cible])))
    assert not res["ok"]
    assert res["erreur"]["type"] in ("PermissionError", "FileNotFoundError"), res["erreur"]
    assert M_NO_10 in texte(res), texte(res)


def test_rsec25_racine_listee_noms_seulement(jeu):
    noms = sortie_json(jeu["na"], f"import json, os\nprint(json.dumps(os.listdir({str(RACINE)!r})))")
    assert "mission_data" in noms and "README.md" in noms
    assert not jeu["na"].executer(f"import os\nos.listdir({str(RACINE / 'journaux')!r})")["ok"]


def test_rsec25_registre_du_compte_illisible(jeu):
    res = jeu["na"].executer("import winreg\nwinreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software')")
    assert not res["ok"] and res["erreur"]["type"] in ("PermissionError", "OSError"), res["erreur"]


def test_rsec25_fichier_ouvert_au_seul_groupe_users(jeu, tmp_path):
    """M-32 : témoin dont la seule ACE de lecture vise Users (explicite, sans héritage) : refusé si la variante sans
    Users est adoptée ; sinon lu, et la réserve « hors du dossier personnel » est due (R-SEC-26, noté au rapport)."""
    temoin = tmp_path / "users_seulement.txt"
    temoin.write_text("lisible par Users", "utf-8")
    F.poser_dacl(temoin, f"D:P(A;;FR;;;{SID_USERS})")
    try:
        res = jeu["na"].executer(LECTURE.format(c=str(temoin)))
        if bac().SID_LECTURE_GENERALE == SID_USERS:
            assert res["ok"], texte(res)
        else:
            assert not res["ok"] and M_NO_10 in texte(res), texte(res)
    finally:
        F.poser_dacl(temoin, f"D:P(A;;FA;;;{F.jeton_courant()['utilisateur']})")


OUVRIR = textwrap.dedent("""
    import ctypes, json
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    res = {{}}
    for nom, droit in {droits!r}.items():
        h = k32.OpenProcess(droit, False, {pid})
        res[nom] = bool(h)
        if h:
            k32.CloseHandle(ctypes.c_void_p(h))
    print(json.dumps(res))
""")
DROITS = {"lecture mémoire": 0x10, "écriture mémoire": 0x28, "arrêt": 0x1, "informations limitées": 0x1000,
          "création de fil": 0x2, "duplication de handle": 0x40}


@pytest.mark.parametrize("voisin", ["serveur", "noyau d'une autre partie"])
def test_rsec20a_processus_voisins_inaccessibles(jeu, voisin):
    """(a) : depuis une cellule, chaque ouverture du serveur et du noyau d'une autre partie ouverte est refusée."""
    pid = os.getpid() if voisin == "serveur" else jeu["nb"].processus.pid
    ouverts = sortie_json(jeu["na"], OUVRIR.format(droits=DROITS, pid=pid))
    assert ouverts == {nom: False for nom in DROITS}, ouverts
