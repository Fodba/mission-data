"""T31, tour 1 : texte exact de la cellule copiée dans le carnet d'une mission (docs/specs/cours.md R-CO-15,
réécrite par Concepto après le refus du tour 1 ; M-CO-05 a et b).

Défaut (Concepto, majeur) : la cellule copiée lit `CHEMIN` ; exécutée, elle remplace sans prévenir le `df` du joueur
ou de la mission (`annexe.py:96`, données nettoyées) par le fichier abîmé du dossier client.

Règle R-CO-15 calculée ici (`_attendue`), cellule ajoutée dans l'ordre :
1. `# Exemple du cours « {thème} » : adaptez les noms de colonnes à votre fichier` ;
2. si au moins un fichier du cours est remplacé : `# « a » (fichier du cours) est remplacé par CHEMIN, le fichier de
   votre mission` (plusieurs : `« a » et « b » (fichiers du cours) sont remplacés par …`) ;
3. si au moins un nom est affecté par une lecture remplacée (`^[ \\t]*nom = pd.read_csv(CHEMIN`, ligne à ligne,
   noms distincts dans l'ordre) : `# Attention : exécutée, cette cellule remplace « df » par le fichier de votre
   mission tel qu'il est, avant nettoyage.` (plusieurs noms : `« t » et « v »`, verdict de Concepto) ;
4. le code du cours où chaque fichier du cours devient `CHEMIN`.

Comportements neufs de la correction, testés ici :
- ligne « Attention » exacte, à sa place, sur les 21 cellules des 20 cours qui lisent un fichier du cours ;
- plusieurs noms dans une cellule (cours servi modifié) : une seule ligne, noms distincts dans l'ordre, lecture
  indentée comptée, lecture sans affectation (`print(pd.read_csv(…))`) sans nom ;
- aucune ligne « Attention » sans lecture remplacée (cellule sans fichier, relecture de `fumeurs.csv`) ;
- confirmations exactes : M-CO-05 a (fichier remplacé), M-CO-05 b (aucun fichier lu).
"""
from __future__ import annotations

import re

from .outils_cours import IDS, TITRES, lire_cours
from .test_cours_copie_carnet import (FICHIER_DU_COURS, _copier, _message, _mission, _panneau,
                                      _servir_a_la_place_de_lire)
# Fixtures du jeu lancé, d'Edge et de la partie (une par module) : celles des tests de pages du cours.
from .test_cours_page import jeu, navigateur, page, partie  # noqa: F401

AFFECTATION = re.compile(r"^[ \t]*([A-Za-z_]\w*)[ \t]*=[ \t]*pd\.read_csv\(CHEMIN", re.M)
M_CO_05_A = ("Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de "
             "votre mission : adaptez les noms de colonnes avant de l'exécuter.")
M_CO_05_B = ("Exemple ajouté à la fin de votre carnet. Il travaille sur les données du cours : adaptez les noms de "
             "colonnes avant de l'exécuter.")
LECTURE_DE_LIRE = 'df = pd.read_csv("assurance.csv")'
# Cellule de synthèse servie à la place de la lecture de `lire` : deux noms (dont un réaffecté et un indenté), une
# lecture sans affectation, guillemets simples et arguments.
PLUSIEURS_NOMS = ('t = pd.read_csv("titanic.csv")\nif True:\n    v = pd.read_csv(\'ventes.csv\', parse_dates=["date"])\n'
                  't = pd.read_csv("titanic.csv")\nprint(pd.read_csv("titanic.csv").shape)')


def _guillemets(noms: list[str]) -> str:
    return " et ".join(f"« {n} »" for n in noms)


def _attendue(code: str, titre: str) -> str:
    """Texte exact de la cellule ajoutée au carnet pour l'exemple `code` du cours `titre` (R-CO-15)."""
    lignes = [f"# Exemple du cours « {titre} » : adaptez les noms de colonnes à votre fichier"]
    fichiers = list(dict.fromkeys(m.group(2) + ".csv" for m in FICHIER_DU_COURS.finditer(code)))
    if len(fichiers) == 1:
        lignes.append(f"# {_guillemets(fichiers)} (fichier du cours) est remplacé par CHEMIN, le fichier de votre mission")
    elif fichiers:
        lignes.append(f"# {_guillemets(fichiers)} (fichiers du cours) sont remplacés par CHEMIN, le fichier de votre "
                      "mission")
    substitue = FICHIER_DU_COURS.sub("CHEMIN", code)
    noms = list(dict.fromkeys(m.group(1) for m in AFFECTATION.finditer(substitue)))
    if noms:
        lignes.append(f"# Attention : exécutée, cette cellule remplace {_guillemets(noms)} par le fichier de votre "
                      "mission tel qu'il est, avant nettoyage.")
    lignes.append(substitue.strip("\n"))
    return "\n".join(lignes)


def _ecart(copie: str, attendue: str) -> str | None:
    """`None` si la cellule copiée est le texte attendu (fins de ligne vides ignorées), sinon les deux textes."""
    if copie.rstrip() == attendue.rstrip():
        return None
    return f"--- attendue ---\n{attendue}\n--- copiée ---\n{copie}"


def test_rco15_ligne_attention_exacte_sur_toutes_les_cellules_qui_lisent_un_fichier(jeu, page, partie):
    """R-CO-15 (3), contrôle de toutes les cellules du même genre : chacune des cellules des 20 cours qui lit un
    fichier du cours, copiée depuis le panneau de la mission, est exactement `_attendue` : en-tête, fichier remplacé,
    ligne « Attention » nommant la variable lue (`df`, `t`, `titanic`, `v`, `charges`…), code substitué."""
    lien = _mission(page, jeu, partie)
    cible = _servir_a_la_place_de_lire(page)
    a_copier = [(cid, k, cel.code) for cid in IDS for k, cel in enumerate(lire_cours(cid).cellules)
                if FICHIER_DU_COURS.search(cel.code)]
    attendues = {(cid, k): _attendue(code, TITRES[cid]) for cid, k, code in a_copier}
    assert len(a_copier) >= 21, f"témoin : {len(a_copier)} cellules lisent un fichier du cours (21 attendues)"
    assert sum("# Attention :" in t for t in attendues.values()) >= 20, "témoin : la règle ne trouve plus de nom lu"
    defauts = []
    for cid in dict.fromkeys(c for c, _, _ in a_copier):
        cible[0] = cid
        panneau = _panneau(page, lien, cid)
        for _, k, code in (x for x in a_copier if x[0] == cid):
            affiche, copie, _ = _copier(page, panneau, k)
            if affiche.strip() != code.strip():
                defauts.append(f"{cid}[{k}] : témoin, la cellule du panneau n'est pas celle du cours")
            elif (ecart := _ecart(copie, attendues[(cid, k)])):
                defauts.append(f"{cid}[{k}] :\n{ecart}")
    assert not defauts, f"{len(defauts)} cellule(s) sur {len(a_copier)} :\n" + "\n".join(defauts)


def test_rco15_plusieurs_noms_lus_une_seule_ligne_attention(jeu, page, partie):
    """R-CO-15 (2, 3) : une cellule qui lit deux fichiers du cours dans `t` (deux fois) et `v` (ligne indentée), plus
    une lecture sans affectation, donne une ligne de fichiers au pluriel et une seule ligne « Attention » qui cite
    « t » et « v », dans l'ordre, sans doublon. Le cours `lire` est servi avec cette cellule à la place de sa lecture."""
    def servir(route):
        reponse = route.fetch()
        corps = reponse.json()
        assert LECTURE_DE_LIRE in corps["texte"], "témoin : la lecture du cours `lire` a changé"
        corps["texte"] = corps["texte"].replace(LECTURE_DE_LIRE, PLUSIEURS_NOMS, 1)
        route.fulfill(response=reponse, json=corps)

    lien = _mission(page, jeu, partie)
    page.route(re.compile(r".*/api/cours/lire(\?.*)?$"), servir)
    code = lire_cours("lire").cellules[0].code.replace(LECTURE_DE_LIRE, PLUSIEURS_NOMS, 1)
    attendue = _attendue(code, TITRES["lire"])
    assert ("« titanic.csv » et « ventes.csv » (fichiers du cours) sont remplacés" in attendue
            and "remplace « t » et « v » par" in attendue), f"témoin : règle du test\n{attendue}"
    panneau = _panneau(page, lien, "lire")
    affiche, copie, _ = _copier(page, panneau, 0)
    assert affiche.strip() == code.strip(), "témoin : le cours servi n'a pas la cellule de synthèse"
    ecart = _ecart(copie, attendue)
    assert ecart is None, ecart
    assert _message(page) == M_CO_05_A


def test_rco15_lecture_remplacee_message_m_co_05_a_exact(jeu, page, partie):
    """M-CO-05 a : la copie de la lecture de « Ouvrir et parcourir un tableau » confirme par le texte exact de la
    spécification (fichier remplacé par CHEMIN)."""
    lien = _mission(page, jeu, partie)
    panneau = _panneau(page, lien, "lire")
    _copier(page, panneau, 0)
    assert _message(page) == M_CO_05_A


def test_rco15_sans_lecture_remplacee_aucune_ligne_attention_et_m_co_05_b(jeu, page, partie):
    """R-CO-15 (3), M-CO-05 b : une cellule qui ne lit aucun fichier (`lire`, cellule 2) et la relecture de
    `fumeurs.csv` (`resumer`) sont copiées sous la seule ligne d'en-tête, sans ligne de fichier ni « Attention » ;
    la confirmation de la cellule sans fichier est exactement M-CO-05 b."""
    lien = _mission(page, jeu, partie)
    code = lire_cours("lire").cellules[2].code
    assert "read_" not in code, "témoin : la cellule 2 de `lire` lit un fichier"
    panneau = _panneau(page, lien, "lire")
    _, copie, _ = _copier(page, panneau, 2)
    assert (ecart := _ecart(copie, _attendue(code, TITRES["lire"]))) is None, ecart
    assert _message(page) == M_CO_05_B

    cours = lire_cours("resumer").cellules
    k = next(i for i, c in enumerate(cours) if 'read_csv("fumeurs.csv")' in c.code)
    assert not FICHIER_DU_COURS.search(cours[k].code), "témoin : la relecture de fumeurs.csv lit aussi un fichier du cours"
    cible =_servir_a_la_place_de_lire(page)
    cible[0] = "resumer"
    panneau = _panneau(page, lien, "resumer")
    _, copie, _ = _copier(page, panneau, k)
    assert (ecart := _ecart(copie, _attendue(cours[k].code, TITRES["resumer"]))) is None, ecart
    assert "Attention" not in copie
