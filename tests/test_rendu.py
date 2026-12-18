"""Rendu des sorties du joueur : nombres lisibles, objets structurés, erreurs expliquées."""
import numpy as np
import pandas as pd
import pytest

from mission_data import rendu as R


@pytest.mark.parametrize("valeur, attendu", [
    (1364, "1 364"),
    (np.int64(1364), "1 364"),
    (39.142636854279104, "39.14"),
    (np.float64(0.5602320468270996), "0.56"),
    (0.0909090909, "0.0909"),
    (13255.312182, "13 255.31"),
    (-2.5, "−2.50"),
    (0.0, "0"),
    (1297.0, "1 297"),
    (0.000123456, "0.000123"),
    (0.0000123456, "1.23 × 10⁻⁵"),
    (12345678.9, "12 345 678.90"),
    (1.5e13, "1.5 × 10¹³"),
    (float("nan"), "NaN"),
    (float("-inf"), "−∞"),
    (True, "True"),
])
def test_nombre_lisible(valeur, attendu):
    assert R.nombre_lisible(valeur).replace("\u202f", " ") == attendu


def test_valeur_exacte_gardee():
    v = R.decrire(np.float64(0.5602320468270996))
    assert v["genre"] == "nombre" and v["texte"] == "0.56" and v["exact"] == "0.5602320468270996"


def test_dictionnaire_de_nombres():
    v = R.decrire({"moyenne": np.float64(39.1426), "n": np.int64(1364)})
    assert v["genre"] == "dict"
    assert [l["cle"] for l in v["lignes"]] == ["moyenne", "n"]
    assert v["lignes"][0]["valeur"]["texte"] == "39.14"


def test_dataframe_en_tableau_formate():
    df = pd.DataFrame({"age": [19.0, np.nan], "ville": ["Lyon", "Annecy"]})
    v = R.decrire(df)
    assert v["genre"] == "tableau" and v["forme"] == [2, 2]
    assert ">19<" in v["html"] and "so-nan" in v["html"] and "Lyon" in v["html"]


def test_series_garde_son_nom():
    v = R.decrire(pd.Series([1.5, 2.25], index=["a", "b"], name="charges"))
    assert v["sorte"] == "Series" and v["nom"] == "charges" and v["forme"] == [2] and v["dtype"] == "float64"


def test_grand_tableau_tronque_avec_mention():
    v = R.decrire(pd.DataFrame({"x": range(500)}))
    assert v["forme"] == [500, 1] and v["coupe"] == 490 and v["html"].count("<tr") == 12


def test_tableau_numpy():
    v = R.decrire(np.linspace(0, 1, 12))
    assert v["genre"] == "array" and v["dtype"] == "float64" and v["forme"] == [12]
    assert v["elements"][1]["texte"] == "0.0909"


def test_print_capture_dans_l_ordre():
    sorties = R.Sorties()
    p = sorties.print
    p("Nombre de lignes :", 1364)
    p(pd.Series([1, 2], name="s"))
    sorties.ecrire_texte("écrit directement\n")
    p("fin")
    items = sorties.terminer()
    assert [i["type"] for i in items] == ["ligne", "objet", "texte"]
    assert items[0]["segments"][1]["texte"] == "1\u202f364"
    assert items[2]["contenu"] == "écrit directement\nfin\n"


def test_print_vers_un_fichier_non_capture(tmp_path):
    sorties = R.Sorties()
    with open(tmp_path / "f.txt", "w", encoding="utf-8") as f:
        sorties.print("dans le fichier", file=f)
    assert sorties.terminer() == []
    assert (tmp_path / "f.txt").read_text(encoding="utf-8") == "dans le fichier\n"


def test_erreur_colonne_inexistante_expliquee():
    df = pd.DataFrame({"charges": [1], "age": [2]})
    try:
        df["charge"]
    except KeyError as exc:
        e = R.expliquer_erreur(exc, {"df": df}, "df['charge']")
    assert e["titre"] == "Colonne introuvable" and e["objet"] == "'charge'" and e["df"] == "df"
    assert e["suggestions"] == ["charges"] and e["colonnes"] == ["charges", "age"]


def test_erreur_nom_inconnu_expliquee():
    try:
        exec("df_brut2.head()", {})
    except NameError as exc:
        e = R.expliquer_erreur(exc, {"df_brut": 1})
    assert e["objet"] == "df_brut2" and e["suggestions"] == ["df_brut"]


def test_avertissements_dedoublonnes_avec_ligne():
    s = R.Sorties()
    for _ in range(3):
        s.avertissement("attention", UserWarning, "<cellule-4>", 2)
    s.avertissement("obsolète", FutureWarning, "C:/x/site-packages/pandas/core.py", 10)
    items = s.terminer()
    assert items[0]["nombre"] == 3 and items[0]["ligne"] == 2 and not items[0]["technique"]
    assert items[1]["technique"] and items[1]["ligne"] is None


def test_series_de_comptage_avec_barres():
    v = R.decrire(pd.Series([68, 0], index=pd.Index([18, 19], name="age"), name="count"))
    assert "num proportion" in v["html"] and "proportion zero" in v["html"] and ">age<" in v["html"]


def test_decompte_de_manquants_sans_barres():
    df = pd.DataFrame({"age": [1, None], "sexe": ["a", "b"]})
    v = R.decrire(df.isna().sum())
    assert "proportion" not in v["html"] and "num zero" in v["html"]


def test_types_des_colonnes_colores():
    df = pd.DataFrame({"age": [1.5], "sexe": ["a"]})
    v = R.decrire(df.dtypes)
    assert v["dtype"] == "types des colonnes"
    assert "dt-num" in v["html"] and "dt-txt" in v["html"]
