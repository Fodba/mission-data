"""Mission `s1.groupby` sur un fichier sans variable catégorielle : quartiles nommés Q1 à Q4 (T35).

Exigences : docs/specs/missions.md, R-MI-01, R-MI-02 (textes et cas limites) et A-MI-01 ; R-NO-10 et M-NO-06
(docs/specs/noyau.md) inchangées ; R-SEC-08 (nom de colonne inséré par `repr()`).

Les réponses sont jouées dans le vrai noyau, comme au banc (`tests/banc.py`), sur les trois jeux sans variable
catégorielle. Un seul noyau à la fois : la fixture `partie` arrête celui d'un jeu avant de démarrer le suivant.
"""
from __future__ import annotations

import ast
import re

import pandas as pd
import pytest

from mission_data.contexte import Contexte
from mission_data.missions import PAR_ID, TOUTES
from mission_data.missions.outils import nom_statistique, variable_continue
from mission_data.noyau import ObjetNonTransmis
from mission_data.session import nouveau_noyau, preparer_mission

from .banc import CIBLES, JEUX

MISSION = PAR_ID["s1.groupby"]
SANS_CATEGORIE = ["diabete", "vins", "tumeurs"]
QUARTILES = ["Q1", "Q2", "Q3", "Q4"]
VALEURS_FAUSSES = "a les bonnes étiquettes, mais des valeurs fausses pour"


@pytest.fixture(scope="module", params=SANS_CATEGORIE)
def partie(request, tmp_path_factory):
    """Contexte et noyau démarré d'un jeu sans variable catégorielle."""
    jeu = request.param
    ctx = Contexte(JEUX / f"{jeu}.csv", CIBLES[jeu], tmp_path_factory.mktemp(jeu))
    assert not MISSION.avec_cat(ctx), f"{jeu} a une variable catégorielle : il ne prouve plus rien ici"
    noyau = nouveau_noyau(ctx)
    yield ctx, noyau
    noyau.arreter()


def jouer(partie, reponse: str):
    """Verdict de la mission pour ce code, sans rien garder de la réponse précédente."""
    ctx, noyau = partie
    preparer_mission(MISSION, ctx, noyau)
    res = noyau.executer("for _nom in ('tableau', 'reponse'):\n    globals().pop(_nom, None)\n" + reponse)
    assert res["ok"], res["erreur"]
    return MISSION.verifier(ctx, noyau)


def code_quartiles(ctx, labels: str = "['Q1', 'Q2', 'Q3', 'Q4']") -> str:
    """Réponse du joueur, écrite d'après l'énoncé et non reprise de la solution officielle."""
    return (f"groupes = pd.qcut(df[{variable_continue(ctx)!r}], 4, labels={labels})\n"
            f"tableau = {MISSION.code_y(ctx)}.groupby(groupes, observed=True).mean()\n"
            "reponse = tableau.max() - tableau.min()\n")


def morceaux_de_code(texte: str) -> list[str]:
    """Codes affichés entre accents graves dans un texte du jeu."""
    return re.findall(r"`([^`]+)`", texte)


# --- A-MI-01 : solution, indice, réponse fausse --------------------------------------------------
def test_rmi02_solution_acceptee_et_nommee_q1_a_q4(partie):
    """A-MI-01, R-MI-01 : la solution officielle passe, et son `tableau` porte Q1 à Q4 dans l'ordre."""
    ctx, noyau = partie
    v = jouer(partie, MISSION.solution(ctx))
    assert v.ok, v.message
    assert [str(k) for k in noyau.obtenir("tableau").index] == QUARTILES


def test_rmi02_code_de_l_indice_2_accepte_tel_qu_affiche(partie):
    """A-MI-01 : le joueur qui recopie les deux codes de l'indice 2 réussit."""
    ctx, _ = partie
    codes = morceaux_de_code(MISSION.indices(ctx)[1])
    assert len(codes) == 2, codes
    v = jouer(partie, "\n".join(codes))
    assert v.ok, v.message


def test_rmi02_reponse_fausse_refusee_pour_ses_valeurs(partie):
    """A-MI-01 : la réponse fausse a les bonnes étiquettes ; seules ses valeurs la font refuser."""
    ctx, _ = partie
    v = jouer(partie, MISSION.fausse(ctx))
    assert not v.ok
    assert VALEURS_FAUSSES in v.message


# --- R-MI-02 : textes exacts -----------------------------------------------------------------------
def test_rmi02_enonce_et_consigne_exacts(partie):
    ctx, _ = partie
    assert MISSION.enonce(ctx) == (
        f"Ce fichier n'a pas de variable catégorielle. Découpez `{variable_continue(ctx)}` en quatre groupes de même "
        "effectif (quartiles) avec `pd.qcut`, et nommez-les `Q1` (valeurs les plus basses) à `Q4` (valeurs les plus "
        f"hautes). Puis calculez {nom_statistique(ctx)} dans chaque groupe.\n\n"
        "Donnez l'écart entre le plus grand et le plus petit de ces quatre résultats.")
    assert MISSION.consigne(ctx) == ("`tableau` : la Series groupe (`Q1` à `Q4`) → valeur ; "
                                     "`reponse` : max − min de ce tableau.")


def test_rmi02_indices_solution_et_fausse_exacts(partie):
    ctx, _ = partie
    decoupe = f"pd.qcut(df[{variable_continue(ctx)!r}], 4, labels=['Q1', 'Q2', 'Q3', 'Q4'])"
    tableau = f"tableau = {MISSION.code_y(ctx)}.groupby({decoupe}, observed=True).mean()"
    ecart = "reponse = tableau.max() - tableau.min()"
    assert MISSION.indices(ctx) == [
        "`pd.qcut(série, 4, labels=[...])` découpe en quartiles et leur donne un nom.",
        f"`{tableau}` ; `{ecart}`"]
    assert MISSION.solution(ctx) == f"{tableau}\n{ecart}"
    assert MISSION.fausse(ctx) == f"{tableau.replace('.mean()', '.sum()')}\n{ecart}"


# --- R-MI-02 : cas limites -------------------------------------------------------------------------
def test_rmi02_ordre_et_casse_des_etiquettes_libres(partie):
    ctx, _ = partie
    v = jouer(partie, code_quartiles(ctx, "['q1', 'q2', 'q3', 'q4']") + "tableau = tableau.iloc[::-1]")
    assert v.ok, v.message


def test_rmi02_etiquettes_a_l_envers_refusees_pour_leurs_valeurs(partie):
    ctx, _ = partie
    v = jouer(partie, code_quartiles(ctx, "['Q4', 'Q3', 'Q2', 'Q1']"))
    assert not v.ok
    assert VALEURS_FAUSSES in v.message


@pytest.mark.parametrize("labels, suite, en_trop", [
    ("['T1', 'T2', 'T3', 'T4']", "", "t1, t2, t3, t4"),
    ("False", "", "0, 1, 2, 3"),
    ("None", "tableau.index = tableau.index.astype(str)", None),
], ids=["T1-T4", "0-3", "intervalles-en-texte"])
def test_rmi02_autres_etiquettes_refusees_et_citees(partie, labels, suite, en_trop):
    """`en_trop` None : les intervalles changent d'un jeu à l'autre, on les relit dans le noyau."""
    ctx, noyau = partie
    v = jouer(partie, code_quartiles(ctx, labels) + suite)
    if en_trop is None:
        en_trop = ", ".join(sorted(str(k) for k in noyau.obtenir("tableau").index))
    assert not v.ok
    assert f"(absentes : q1, q2, q3, q4 ; en trop : {en_trop})" in v.message


def test_rmi02_bon_tableau_mais_ecart_faux_refuse(partie):
    ctx, _ = partie
    v = jouer(partie, code_quartiles(ctx) + "reponse = reponse + 1")
    assert not v.ok
    assert "étiquettes" not in v.message


def test_rno10_quartiles_sans_etiquettes_toujours_non_transmis(partie):
    """R-NO-10 inchangée : un index d'intervalles donne M-NO-06 (essai non compté), pas un verdict."""
    ctx, _ = partie
    with pytest.raises(ObjetNonTransmis) as e:
        jouer(partie, code_quartiles(ctx, "None"))
    assert e.value.nom == "tableau"


# --- Ce qui ne change pas --------------------------------------------------------------------------
def test_rmi02_avec_variable_categorielle_rien_ne_change(tmp_path):
    """R-MI-02, dernière phrase : consigne inchangée, aucun quartile dans les textes ni les codes (`titanic`)."""
    ctx = Contexte(JEUX / "titanic.csv", CIBLES["titanic"], tmp_path / "partie")
    assert MISSION.avec_cat(ctx)
    assert MISSION.consigne(ctx) == "`reponse` : le nom de la variable ; `tableau` : la Series modalité → valeur."
    textes = [MISSION.enonce(ctx), *MISSION.indices(ctx), MISSION.solution(ctx), MISSION.fausse(ctx)]
    assert MISSION.enonce(ctx).startswith("Le client veut savoir quels profils se distinguent. ")
    assert not [t for t in textes if "qcut" in t or "Q1" in t]


def test_rsec08_nom_de_colonne_avec_guillemets_insere_par_repr(tmp_path):
    """R-SEC-08 : une apostrophe et des guillemets dans le nom de la variable ne cassent ni n'ouvrent le code."""
    ctx = Contexte(JEUX / "diabete.csv", CIBLES["diabete"], tmp_path / "origine")
    nom = "taux d'\"insuline\""
    source = tmp_path / "guillemets.csv"
    pd.read_csv(JEUX / "diabete.csv").rename(columns={variable_continue(ctx): nom}).to_csv(source, index=False)
    ctx = Contexte(source, CIBLES["diabete"], tmp_path / "partie")
    assert variable_continue(ctx) == nom
    for texte in (MISSION.solution(ctx), MISSION.fausse(ctx), "\n".join(morceaux_de_code(MISSION.indices(ctx)[1]))):
        assert nom in [n.value for n in ast.walk(ast.parse(texte)) if isinstance(n, ast.Constant)]


# --- R-MI-01 : contrôle sur toutes les missions ------------------------------------------------------
def decoupages_sans_etiquettes(texte: str) -> list[str]:
    """Appels à `cut` ou `qcut` de ce code qui ne donnent pas d'étiquettes (`labels` absent, None ou booléen)."""
    fautifs = []
    for n in ast.walk(ast.parse(texte)):
        if not (isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("cut", "qcut")):
            continue
        labels = next((k.value for k in n.keywords if k.arg == "labels"), None)
        if labels is None or (isinstance(labels, ast.Constant) and not isinstance(labels.value, str)):
            fautifs.append(ast.unparse(n))
    return fautifs


def test_rmi01_le_controle_voit_un_decoupage_sans_etiquettes():
    """Témoin du contrôle ci-dessous : il voit les trois formes fautives et laisse passer les bonnes."""
    assert len(decoupages_sans_etiquettes("pd.qcut(s, 4)\npd.cut(s, 3, labels=False)\npd.cut(s, 3, labels=None)")) == 3
    assert not decoupages_sans_etiquettes("pd.qcut(s, 2, labels=['a', 'b'])\npd.cut(s, b, labels=[f'T{i}' for i in r])")


@pytest.mark.parametrize("jeu", list(CIBLES))
def test_rmi01_tout_decoupage_en_tranches_porte_des_etiquettes(jeu, tmp_path):
    """R-MI-01 : solution, réponse fausse et codes des indices de toutes les missions jouables sur ce jeu."""
    ctx = Contexte(JEUX / f"{jeu}.csv", CIBLES[jeu], tmp_path / "partie")
    fautifs = {}
    for m in TOUTES:
        if m.type != "code" or m.disponible(ctx) is not None:
            continue
        codes = [m.solution(ctx), m.fausse(ctx) or ""]
        codes += [c for texte in m.indices(ctx) for c in morceaux_de_code(texte) if "cut(" in c]
        trouves = [f for c in codes if "cut(" in c for f in decoupages_sans_etiquettes(c)]
        if trouves:
            fautifs[m.id] = trouves
    assert not fautifs
