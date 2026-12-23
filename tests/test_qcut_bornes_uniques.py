"""Groupes de même effectif : seulement sur une variable qui s'y prête (T36).

Exigences : docs/specs/missions.md, R-MI-03 (variable de `s1.groupby` et de `s1.pivot`, raisons d'indisponibilité,
cas limites), R-MI-04 (réponse fausse de `at.tranches`), critères A-MI-03 à A-MI-07.

Défaut d'origine : quand une valeur se répète trop, deux limites de `pd.qcut` sont égales et le code officiel lève
« Bin edges must be unique ». Les fichiers sont fabriqués : `achats` est la variable la plus liée à la cible et porte
la valeur répétée ; `visites`, deuxième, et `age`, presque sans lien, n'ont pas de répétition gênante.

La variable employée se lit dans les codes de la mission (`pd.qcut(df[…], n)`), jamais dans une fonction interne :
le nom des fonctions reste au choix du code. Le banc ne signale pas une réponse fausse qui lève une exception
(`tests/banc.py`, `essayer`) : A-MI-04 et A-MI-06 sont donc prouvés ici.
"""
from __future__ import annotations

import ast

import numpy as np
import pandas as pd
import pytest

from mission_data.contexte import Contexte
from mission_data.missions import PAR_ID
from mission_data.missions.outils import variable_continue
from mission_data.session import nouveau_noyau, preparer_mission

from .banc import CIBLES, JEUX
from .test_groupby_quartiles import SANS_CATEGORIE, morceaux_de_code

GROUPBY, PIVOT, TRANCHES = PAR_ID["s1.groupby"], PAR_ID["s1.pivot"], PAR_ID["at.tranches"]
N_GROUPES = {"s1.groupby": 4, "s1.pivot": 3}
REFUS_VALEURS = {
    "s1.groupby": "a les bonnes étiquettes, mais des valeurs fausses pour",
    "s1.pivot": "a les bonnes lignes et colonnes, mais pas les bonnes valeurs",
    "at.tranches": "a les bonnes étiquettes, mais des valeurs fausses pour",
}
RAISON_GROUPBY = ("aucune variable catégorielle, et aucune variable numérique ne se découpe en quatre groupes de même "
                  "effectif (trop de valeurs identiques)")
RAISON_PIVOT = "aucune variable numérique ne se découpe en trois groupes de même effectif (trop de valeurs identiques)"
LIGNES = 600


# --- Fichiers fabriqués ------------------------------------------------------------------------------
def repetee(rng, part: float, place: str, n: int = LIGNES) -> np.ndarray:
    """Variable continue dont la part `part` des lignes a la même valeur, au minimum, au maximum ou au milieu."""
    k = round(n * part)
    if place == "minimum":
        x = np.r_[np.zeros(k), rng.uniform(1, 100, n - k)]
    elif place == "maximum":
        x = np.r_[np.full(k, 100.0), rng.uniform(0, 99, n - k)]
    else:
        bas = (n - k) // 2
        x = np.r_[rng.uniform(0, 45, bas), np.full(k, 50.0), rng.uniform(55, 100, n - k - bas)]
    return rng.permutation(x.round(1))


def fichier(part: float, place: str = "minimum", categorie: bool = False) -> pd.DataFrame:
    """`achats` (répétée) très liée à `depense`, puis `visites`, puis `age` ; `region` si `categorie`."""
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"age": rng.normal(40, 9, LIGNES).round(1), "visites": rng.normal(60, 9, LIGNES).round(1),
                       "achats": repetee(rng, part, place)})
    df["depense"] = (3 * df["achats"] + 3 * df["visites"] + rng.normal(0, 20, LIGNES)).round(2)
    if categorie:
        df["region"] = rng.choice(["nord", "sud", "ouest"], LIGNES)
    return df


def contexte(df: pd.DataFrame, dossier, cible: str = "depense") -> Contexte:
    dossier.mkdir(parents=True, exist_ok=True)
    df.to_csv(dossier / "source.csv", index=False)
    return Contexte(dossier / "source.csv", cible, dossier / "partie")


def contexte_ordonne(df: pd.DataFrame, dossier, cible: str = "depense") -> Contexte:
    """Contexte dont `achats` puis `visites` sont bien les variables les plus liées à la cible."""
    ctx = contexte(df, dossier, cible)
    assert list(ctx.liens_numeriques().index) == ["achats", "visites", "age"], "le fichier ne prouve plus rien"
    return ctx


# --- Lecture des missions ----------------------------------------------------------------------------
def decoupable(ctx: Contexte, v: str, n: int) -> bool:
    """Ce que dit pandas lui-même : `qcut` refuse des limites égales."""
    try:
        pd.qcut(ctx.propre[v], n)
    except ValueError:
        return False
    return True


def code_indice_2(mission, ctx) -> str:
    """Codes de l'indice 2, tels qu'affichés, dans l'ordre."""
    return "\n".join(morceaux_de_code(mission.indices(ctx)[1]))


def decoupages(texte: str) -> list[tuple[str, int]]:
    """(variable, nombre de groupes) de chaque `pd.qcut(df[variable], n, …)` de ce code."""
    return [(n.args[0].slice.value, n.args[1].value) for n in ast.walk(ast.parse(texte))
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "qcut"]


def verifier_variable(mission, ctx, attendue: str) -> None:
    """Énoncé, indice 2, solution et réponse fausse découpent tous `attendue`, sans fusion de tranches ni rang."""
    assert mission.disponible(ctx) is None
    codes = {"indice 2": code_indice_2(mission, ctx), "solution": mission.solution(ctx), "fausse": mission.fausse(ctx)}
    trouves = {nom: decoupages(c) for nom, c in codes.items()}
    assert trouves == {nom: [(attendue, N_GROUPES[mission.id])] for nom in codes}
    assert f"découpe `{attendue}`" in mission.enonce(ctx).replace("Découpez", "découpe")
    assert not [nom for nom, c in codes.items() if "duplicates" in c or "rank" in c]


class NoyauLocal:
    """Exécute une réponse sur place : essaie la vérification sur beaucoup de fichiers sans démarrer de noyau."""

    def __init__(self, mission, ctx, reponse: str):
        self.variables = {"pd": pd, "np": np}
        self.variables |= {nom: valeur.copy() for nom, (valeur, _) in mission.fournies(ctx).items()}
        exec(reponse, self.variables)

    def obtenir(self, nom: str):
        return self.variables[nom]


# --- A-MI-03 : choix de la variable, sans noyau --------------------------------------------------------
CAS_LIMITES = [
    # part, place, variable de s1.groupby (n = 4), variable de s1.pivot (n = 3)
    (0.30, "minimum", "visites", "achats"),
    (0.30, "maximum", "visites", "achats"),
    (0.40, "minimum", "visites", "visites"),
    (0.40, "maximum", "visites", "visites"),
    (0.40, "milieu", "achats", "visites"),
    (0.60, "milieu", "visites", "visites"),
]
CHOIX = [pytest.param(part, place, mission, attendue, id=f"{part:.0%}-{place}-{mission.id}")
         for part, place, v4, v3 in CAS_LIMITES for mission, attendue in ((GROUPBY, v4), (PIVOT, v3))]


@pytest.mark.parametrize("part, place, mission, attendue", CHOIX)
def test_rmi03_variable_nommee_partout(part, place, mission, attendue, tmp_path):
    """A-MI-03 : tableau des cas limites ; la variable attendue est la même dans tous les textes et codes."""
    ctx = contexte_ordonne(fichier(part, place), tmp_path)
    n = N_GROUPES[mission.id]
    assert decoupable(ctx, "achats", n) == (attendue == "achats") and decoupable(ctx, "visites", n)
    verifier_variable(mission, ctx, attendue)


@pytest.mark.parametrize("part, place, mission, attendue", CHOIX)
def test_rmi03_verification_suit_la_meme_variable(part, place, mission, attendue, tmp_path):
    """R-MI-03 : sur chaque cas limite, la vérification accepte la solution et refuse la réponse fausse."""
    ctx = contexte_ordonne(fichier(part, place), tmp_path)
    v = mission.verifier(ctx, NoyauLocal(mission, ctx, mission.solution(ctx)))
    assert v.ok, v.message
    v = mission.verifier(ctx, NoyauLocal(mission, ctx, mission.fausse(ctx)))
    assert not v.ok and REFUS_VALEURS[mission.id] in v.message


@pytest.mark.parametrize("mission", [GROUPBY, PIVOT], ids=lambda m: m.id)
def test_rmi03_en_classification_aussi(mission, tmp_path):
    """A-MI-03 avec une cible à deux classes : l'ordre des liens suit un autre calcul que la corrélation."""
    df = fichier(0.40)
    df["depense"] = np.where(df["depense"] > df["depense"].median(), "forte", "faible")
    ctx = contexte_ordonne(df, tmp_path)
    assert not ctx.regression
    verifier_variable(mission, ctx, "visites")
    v = mission.verifier(ctx, NoyauLocal(mission, ctx, mission.solution(ctx)))
    assert v.ok, v.message


def test_rmi03_limites_calculees_sur_les_donnees_nettoyees(tmp_path):
    """R-MI-03 : des lignes en double gonflent les zéros du fichier ; une fois retirées, `achats` se découpe en 4."""
    df = fichier(0.22)
    copies = pd.concat([df[df["achats"] == 0].head(1)] * 80)
    ctx = contexte_ordonne(pd.concat([df, copies], ignore_index=True), tmp_path)
    assert (ctx.base["achats"] == 0).mean() > 0.28 and decoupable(ctx, "achats", 4)
    verifier_variable(GROUPBY, ctx, "achats")


# --- A-MI-05 : raisons d'indisponibilité ---------------------------------------------------------------
def fichier_sans_decoupe(part: float, categorie: bool = False) -> pd.DataFrame:
    """Toutes les variables continues ont `part` de zéros. `enfants` a des limites différentes, mais 8 valeurs
    seulement : elle n'est pas continue, donc pas découpable."""
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"achats": repetee(rng, part, "minimum"), "retours": repetee(rng, part, "minimum"),
                       "enfants": rng.integers(1, 9, LIGNES)})
    df["depense"] = (3 * df["achats"] + df["retours"] + rng.normal(0, 20, LIGNES)).round(2)
    if categorie:
        df["region"] = rng.choice(["nord", "sud", "ouest"], LIGNES)
    return df


def test_rmi03_aucune_variable_decoupable_raisons_exactes(tmp_path):
    """A-MI-05 : à 40 % de zéros partout, les deux missions disent pourquoi ; l'atelier reste jouable (R-MI-04)."""
    ctx = contexte(fichier_sans_decoupe(0.40), tmp_path)
    assert decoupable(ctx, "enfants", 4) and not ctx.cat
    assert GROUPBY.disponible(ctx) == RAISON_GROUPBY
    assert PIVOT.disponible(ctx) == RAISON_PIVOT
    assert PAR_ID["at.selection"].disponible(ctx) is None
    assert TRANCHES.disponible(ctx) is None


def test_rmi03_indisponibilite_propre_a_chaque_mission(tmp_path):
    """R-MI-03 : à 30 % de zéros partout, seule la découpe en quatre est impossible."""
    ctx = contexte(fichier_sans_decoupe(0.30), tmp_path)
    assert GROUPBY.disponible(ctx) == RAISON_GROUPBY
    verifier_variable(PIVOT, ctx, "achats")


def test_rmi03_avec_categorie_seul_le_pivot_devient_indisponible(tmp_path):
    """R-MI-03 : `s1.groupby` travaille alors sur la catégorie ; `s1.pivot` a toujours besoin de tranches."""
    ctx = contexte(fichier_sans_decoupe(0.40, categorie=True), tmp_path)
    assert GROUPBY.disponible(ctx) is None and "qcut" not in GROUPBY.solution(ctx)
    assert PIVOT.disponible(ctx) == RAISON_PIVOT


def test_rmi03_sans_variable_continue_raisons_inchangees(tmp_path):
    """R-MI-03, tableau des raisons : sans aucune variable continue, les textes actuels restent."""
    ctx = contexte(fichier_sans_decoupe(0.40)[["enfants", "depense"]], tmp_path)
    assert GROUPBY.disponible(ctx) == "ni variable catégorielle ni numérique continue"
    assert PIVOT.disponible(ctx) == "aucune variable numérique pour faire des tranches"


# --- R-MI-04 : l'atelier, sans noyau -------------------------------------------------------------------
@pytest.mark.parametrize("part", [0.0, 0.30, 0.40], ids="{:.0%}".format)
def test_rmi04_seule_la_reponse_fausse_de_tranches_s_adapte(part, tmp_path):
    """R-MI-04 : `at.tranches` et `at.selection` gardent `achats` ; la réponse fausse n'emploie `qcut` que s'il passe."""
    ctx = contexte_ordonne(fichier(part), tmp_path)
    solution = TRANCHES.solution(ctx)
    assert "`achats`" in TRANCHES.enonce(ctx) and "pd.cut(df['achats'], bins=bornes" in solution
    assert "`achats`" in PAR_ID["at.selection"].enonce(ctx)
    if part == 0:
        assert decoupages(TRANCHES.fausse(ctx)) == [("achats", 4)]
    else:
        assert TRANCHES.fausse(ctx) == solution.replace(".mean()", ".sum()")


# --- A-MI-04 et A-MI-06 : dans le vrai noyau -----------------------------------------------------------
FICHIERS = {"30%": (0.30, False), "40%": (0.40, False), "40%-categorie": (0.40, True)}
JOUEES = [pytest.param(nom, mission, id=f"{nom}-{mission.id}") for nom in FICHIERS
          for mission in ((PIVOT,) if nom == "40%-categorie" else (GROUPBY, PIVOT, TRANCHES))]


@pytest.fixture(scope="module")
def partie(request, tmp_path_factory):
    """Contexte et noyau démarré d'un des fichiers à zéros ; un seul noyau à la fois."""
    part, categorie = FICHIERS[request.param]
    ctx = contexte_ordonne(fichier(part, categorie=categorie), tmp_path_factory.mktemp("zeros"))
    assert bool(ctx.cat) == categorie
    noyau = nouveau_noyau(ctx)
    yield ctx, noyau
    noyau.arreter()


def jouer(partie, mission, reponse: str):
    """Verdict de la mission pour ce code, qui doit s'exécuter sans erreur."""
    ctx, noyau = partie
    preparer_mission(mission, ctx, noyau)
    res = noyau.executer("for _nom in ('tableau', 'reponse'):\n    globals().pop(_nom, None)\n" + reponse)
    assert res["ok"], res["erreur"]
    return mission.verifier(ctx, noyau)


@pytest.mark.parametrize("partie, mission", JOUEES, indirect=["partie"])
def test_rmi03_rmi04_solution_et_indice_acceptes_dans_le_noyau(partie, mission):
    """A-MI-04, A-MI-06 : la solution officielle et le code de l'indice 2, recopié tel qu'affiché, réussissent."""
    for reponse in (mission.solution(partie[0]), code_indice_2(mission, partie[0])):
        v = jouer(partie, mission, reponse)
        assert v.ok, v.message


@pytest.mark.parametrize("partie, mission", JOUEES, indirect=["partie"])
def test_rmi03_rmi04_reponse_fausse_executee_puis_refusee(partie, mission):
    """A-MI-04, A-MI-06 : la réponse fausse s'exécute sans erreur ; seules ses valeurs la font refuser."""
    v = jouer(partie, mission, mission.fausse(partie[0]))
    assert not v.ok
    assert REFUS_VALEURS[mission.id] in v.message


# --- A-MI-07 : rien ne change sur les 7 jeux -------------------------------------------------------------
@pytest.mark.parametrize("jeu", list(CIBLES))
def test_rmi03_les_sept_jeux_gardent_leur_variable(jeu, tmp_path):
    """A-MI-07 : `variable_continue` reste la variable de `s1.pivot`, et de `s1.groupby` sans catégorie ; la réponse
    fausse de `at.tranches` garde `qcut` là où il passe (R-MI-04)."""
    ctx = Contexte(JEUX / f"{jeu}.csv", CIBLES[jeu], tmp_path / "partie")
    v = variable_continue(ctx)
    verifier_variable(PIVOT, ctx, v)
    assert GROUPBY.avec_cat(ctx) == (jeu not in SANS_CATEGORIE)
    if jeu in SANS_CATEGORIE:
        verifier_variable(GROUPBY, ctx, v)
    assert decoupages(TRANCHES.fausse(ctx)) == ([(v, 4)] if decoupable(ctx, v, 4) else [])
