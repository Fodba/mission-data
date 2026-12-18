"""Rendu des sorties du joueur : nombres lisibles, objets structurés, erreurs expliquées."""
import numpy as np
import pandas as pd
import pytest

from mission_data import rendu as R


@pytest.mark.parametrize("valeur, attendu", [
    (1364, "1 364"),
    (np.int64(1364), "1 364"),
    (39.142636854279104, "39,14"),
    (np.float64(0.5602320468270996), "0,5602"),
    (13255.312182, "13 255,31"),
    (-2.5, "−2,50"),
    (0.0, "0"),
    (3.0, "3,0"),
    (0.000123456, "1,235 × 10⁻⁴"),
    (12345678.9, "1,235 × 10⁷"),
    (float("nan"), "NaN"),
    (True, "True"),
])
def test_nombre_lisible(valeur, attendu):
    assert R.nombre_lisible(valeur).replace("\u202f", " ") == attendu


def test_valeur_exacte_gardee():
    v = R.decrire(np.float64(0.5602320468270996))
    assert v["genre"] == "nombre" and v["texte"] == "0,5602" and v["exact"] == "0.5602320468270996"


def test_dictionnaire_de_nombres():
    v = R.decrire({"moyenne": np.float64(39.1426), "n": np.int64(1364)})
    assert v["genre"] == "dict"
    assert [l["cle"] for l in v["lignes"]] == ["'moyenne'", "'n'"]
    assert v["lignes"][0]["valeur"]["texte"] == "39,14"


def test_dataframe_en_tableau_formate():
    df = pd.DataFrame({"age": [19.0, np.nan], "ville": ["Lyon", "Annecy"]})
    v = R.decrire(df)
    assert v["genre"] == "tableau" and v["forme"] == [2, 2]
    assert "19,0" in v["html"] and "manquant" in v["html"] and "Lyon" in v["html"]


def test_series_garde_son_nom():
    v = R.decrire(pd.Series([1.5, 2.25], index=["a", "b"], name="charges"))
    assert v["genre"] == "tableau" and v["titre"] == "Series « charges »" and v["forme"] == [2]


def test_grand_tableau_tronque_avec_mention():
    v = R.decrire(pd.DataFrame({"x": range(500)}))
    assert v["forme"] == [500, 1] and v["tronque"] and v["html"].count("<tr") < 60


def test_tableau_numpy():
    v = R.decrire(np.linspace(0, 1, 12))
    assert v["genre"] == "tableau" and v["titre"] == "ndarray float64" and v["forme"] == [12]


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
        e = R.expliquer_erreur(exc, {"df": df})
    assert "charge" in e["explication"] and "charges" in e["explication"]


def test_erreur_nom_inconnu_expliquee():
    try:
        exec("df_brut2.head()", {})
    except NameError as exc:
        e = R.expliquer_erreur(exc, {"df_brut": 1})
    assert "df_brut2" in e["explication"] and "df_brut" in e["explication"]
