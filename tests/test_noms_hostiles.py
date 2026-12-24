"""R-SEC-08 : un nom de colonne ou une modalité du CSV n'entre dans du code Python que par `repr()` (T33).

Exigence : docs/securite/menaces.md, R-SEC-08 (menace M-07). Deux preuves :

- **sans noyau**, sur les sept jeux du banc dont chaque colonne et chaque modalité de texte porte un suffixe piégé
  (apostrophe, guillemets, accolades, retour à la ligne, barre oblique inverse) : tout code que le jeu écrit pour le
  joueur (solution, réponse fausse, cellule proposée, code cité dans un énoncé, une consigne, un formulaire ou un
  indice) s'analyse, et le repère n'y paraît que dans des chaînes ;
- **dans le vrai noyau**, par le banc : les deux missions de graphiques sur une colonne « prix d'achat ».
"""
from __future__ import annotations

import ast
import re

import pandas as pd
import pytest

from mission_data import donnees as D
from mission_data.contexte import Contexte
from mission_data.missions import PAR_ID, TOUTES

from . import banc as B

REPERE = "zzmark"
SUFFIXE = f" l'a \"b\" {{{REPERE}}}\n{REPERE} = 1 #\\"
"""Hors d'une chaîne, ce suffixe casse la syntaxe ou fait paraître le repère comme un nom Python."""
GRAPHIQUES = ["s1.graph_distribution", "s1.graph_relation"]


# --- Le contrôle -------------------------------------------------------------------------------------
def defaut_du_code(texte: str) -> str | None:
    """Ce qui ne va pas dans ce code produit par le jeu : non analysable, ou repère hors d'une chaîne."""
    try:
        arbre = ast.parse(texte)
    except SyntaxError as e:
        lignes = texte.splitlines()
        return f"non analysable, ligne {e.lineno} : {lignes[(e.lineno or 1) - 1] if lignes else ''!r}"
    for n in ast.walk(arbre):
        if isinstance(n, ast.Constant):
            continue
        for _, valeur in ast.iter_fields(n):  # noms, attributs, arguments nommés, imports…
            if isinstance(valeur, str) and REPERE in valeur:
                return f"repère hors d'une chaîne : {ast.unparse(n)!r}"
    return None


def codes_cites(texte: str, noms: list[str]) -> list[str]:
    """Codes à recopier cités entre accents graves dans un texte affiché, quand ils portent le repère.

    Un nom cité seul, ou une notation (« `Survived = 1` », « `age²` »), s'affiche tel quel : ce n'est pas du code. Un
    code se reconnaît à ses parenthèses ou à ses crochets, une fois les noms du fichier retirés.
    """
    codes = []
    for morceau in re.findall(r"`([^`]+)`", texte):
        reste = morceau
        for nom in noms:
            reste = reste.replace(nom, "")
        if REPERE in morceau and re.search(r"[(\[]", reste):
            codes.append(morceau)
    return codes


def textes(valeur) -> list[str]:
    """Toutes les chaînes d'une description de mission (énoncé, consigne, formulaire imbriqué)."""
    if isinstance(valeur, str):
        return [valeur]
    if isinstance(valeur, dict):
        return [t for v in valeur.values() for t in textes(v)]
    return [t for v in valeur for t in textes(v)] if isinstance(valeur, (list, tuple)) else []


@pytest.mark.parametrize("fautif", [
    "ax.set(title='Distribution de {nom}')", "df['{nom}']", "df.{nom}", "x = 1  # {nom}", "f'''{nom}'''",
])
def test_rsec08_le_controle_voit_un_nom_insere_sans_repr(fautif):
    """Témoin : chaque façon d'insérer le nom brut est vue ; la même valeur par `repr()` passe."""
    nom = "prix" + SUFFIXE
    assert defaut_du_code(fautif.replace("{nom}", nom))
    assert defaut_du_code(f"df[{nom!r}].plot(title={'Distribution de ' + nom!r})") is None


def test_rsec08_le_controle_trouve_le_code_dans_un_texte():
    """Témoin : le code cité est retenu, le nom seul et la notation ne le sont pas."""
    nom = "prix" + SUFFIXE
    texte = f"Prenez `{nom}` (`{nom} = 1`), puis `df['{nom}']` ou `df[{nom!r}].mean()`."
    codes = codes_cites(texte, [nom])
    assert len(codes) == 2
    assert [defaut_du_code(c) is None for c in codes] == [False, True]


# --- Toutes les missions, sans noyau -------------------------------------------------------------------
@pytest.fixture(scope="module", params=list(B.CIBLES))
def hostile(request, tmp_path_factory):
    """Contexte d'un jeu du banc dont les colonnes et les modalités de texte portent le suffixe piégé."""
    jeu = request.param
    dossier = tmp_path_factory.mktemp(jeu)
    df, _ = D.lire_csv(B.JEUX / f"{jeu}.csv")
    for c in df.columns:
        if "date" not in c.lower() and not pd.api.types.is_numeric_dtype(df[c]):
            df[c] = df[c].map(lambda v: v + SUFFIXE if isinstance(v, str) else v)
    df.rename(columns=lambda c: c + SUFFIXE).to_csv(dossier / "source.csv", index=False)
    ctx = Contexte(dossier / "source.csv", B.CIBLES[jeu] + SUFFIXE, dossier / "partie")
    assert all(c.endswith(SUFFIXE) for c in ctx.propre.columns), "le suffixe s'est perdu à la lecture"
    return ctx


def jouables(ctx) -> list:
    """Missions jouables sur ce fichier."""
    return [m for m in TOUTES if m.disponible(ctx) is None]


def test_rsec08_solution_fausse_et_cellule_proposee(hostile):
    """R-SEC-08 : tout code de mission s'analyse, et les noms du fichier n'y sont que dans des chaînes."""
    missions = [m for m in jouables(hostile) if m.type == "code"]
    assert {m.id for m in missions} >= set(GRAPHIQUES)
    defauts = {}
    for m in missions:
        for role in ("solution", "fausse", "cellule_initiale"):
            defaut = defaut_du_code(getattr(m, role)(hostile) or "")
            if defaut:
                defauts[f"{m.id} {role}"] = defaut
    assert not defauts


def test_rsec08_codes_cites_dans_les_textes(hostile):
    """R-SEC-08 : un code cité dans l'énoncé, la consigne, le formulaire ou un indice se recopie sans erreur."""
    noms = list(hostile.propre.columns)
    if hostile.annexe:
        noms.insert(0, hostile.annexe.cible)  # plus long que la colonne dont il dérive : retiré d'abord
    defauts, vus = {}, 0
    for m in jouables(hostile):
        description = {k: v for k, v in m.description(hostile, {}).items() if k != "cellule_initiale"}
        for texte in textes(description) + m.indices(hostile):
            for c in codes_cites(texte, noms):
                vus += 1
                defaut = defaut_du_code(c)
                if defaut:
                    defauts[f"{m.id} : {c}"] = defaut
    assert vus, "aucun code cité trouvé : le contrôle ne prouve plus rien"
    assert not defauts


def test_rsec08_titres_des_graphiques_gardent_le_nom_exact(hostile):
    """R-SEC-08 : les titres officiels disent toujours la même chose, avec le nom du fichier tel quel."""
    ctx = hostile
    x, y, _ = PAR_ID["s1.graph_relation"]._xy_hue(ctx)
    g = PAR_ID["s1.graph_distribution"].groupe(ctx)
    if ctx.regression:
        distribution = [f"Distribution de {ctx.cible}", f"{ctx.cible} selon {g}" if g else f"Dispersion de {ctx.cible}"]
    else:
        distribution = ["Effectif par classe", f"{ctx.colonne_la_plus_liee()} selon la classe"]
    attendus = {"s1.graph_distribution": distribution,
                "s1.graph_relation": [f"{y} selon {x}", "Corrélations entre variables numériques"]}
    for id_, titres in attendus.items():
        arbre = ast.parse(PAR_ID[id_].solution(ctx))
        assert [k.value.value for n in ast.walk(arbre) if isinstance(n, ast.Call)
                for k in n.keywords if k.arg == "title"] == titres


# --- Les deux missions de graphiques, dans le vrai noyau -------------------------------------------------
@pytest.mark.parametrize("jeu, colonnes, cible", [
    ("assurance", {"charges": "prix d'achat", "smoker": "fumeur d'\"habitude\""}, "prix d'achat"),
    ("titanic", {"Fare": "prix d'achat", "Pclass": "classe d'embarquement", "Age": "l'âge"}, "Survived"),
], ids=["regression", "classification"])
def test_rsec08_banc_des_graphiques_sur_prix_d_achat(jeu, colonnes, cible, tmp_path, monkeypatch, capsys):
    """R-SEC-08 : au banc, la solution des deux missions passe et leur réponse fausse échoue."""
    df, _ = D.lire_csv(B.JEUX / f"{jeu}.csv")
    assert set(colonnes) <= set(df.columns)
    df.rename(columns=colonnes).to_csv(tmp_path / "achats.csv", index=False)
    monkeypatch.setattr(B, "JEUX", tmp_path)
    monkeypatch.setitem(B.CIBLES, "achats", cible)
    echecs = B.banc("achats", GRAPHIQUES, tmp_path / "partie")
    assert "2 missions jouées, 0 indisponibles" in capsys.readouterr().out
    assert not echecs, "\n".join(echecs)
