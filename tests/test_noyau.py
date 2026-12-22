import pandas as pd
import pytest

from mission_data.noyau import ABSENT, ErreurNoyau, Noyau


@pytest.fixture(scope="module")
def noyau(tmp_path_factory):
    # Un noyau a toujours un dossier de travail (R-SEC-18, T12) : sans lui, il est refusé.
    n = Noyau("import pandas as pd\nimport numpy as np", dossier_travail=tmp_path_factory.mktemp("noyau") / "travail")
    n.demarrer()
    yield n
    n.arreter()


def test_variables_gardees_entre_cellules(noyau):
    assert noyau.executer("a = 21")["ok"]
    res = noyau.executer("a * 2")
    assert res["resultat"]["genre"] == "nombre" and res["resultat"]["exact"] == "42"


def test_sortie_et_erreur_localisee(noyau):
    res = noyau.executer("print('bonjour')\nx = 1\n1 / 0")
    assert res["stdout"] == "bonjour\n"
    assert not res["ok"]
    assert res["erreur"]["type"] == "ZeroDivisionError"
    assert res["erreur"]["ligne"] == 3


def test_erreur_de_syntaxe(noyau):
    res = noyau.executer("def f(:\n  pass")
    assert res["erreur"]["type"] == "SyntaxError"


def test_dataframe_rendu_en_html_et_transmis(noyau):
    res = noyau.executer("df = pd.DataFrame({'x': [1, 2]})\ndf")
    assert res["resultat"]["genre"] == "tableau" and res["resultat"]["forme"] == [2, 1]
    assert isinstance(noyau.obtenir("df"), pd.DataFrame)
    assert noyau.obtenir("inexistante") is ABSENT


def test_sorties_typees_dans_l_ordre(noyau):
    res = noyau.executer("import warnings\nprint('n =', 1364)\nprint(pd.Series([1.5], name='s'))\n"
                         "warnings.warn('attention')\nprint('fin')")
    assert [s["type"] for s in res["sorties"]] == ["ligne", "objet", "avertissement", "texte"]
    assert res["sorties"][2]["message"] == "attention"


def test_erreur_expliquee_sans_details_de_bibliotheque(noyau):
    noyau.executer("df = pd.DataFrame({'charges': [1]})")
    res = noyau.executer("df['charge'].mean()")
    e = res["erreur"]
    assert e["titre"] == "Colonne introuvable" and e["suggestions"] == ["charges"]
    assert e["bibliotheque"] == "pandas" and e["lignes"] == [{"ligne": 1, "code": "df['charge'].mean()"}]


def test_injection_et_evaluation(noyau):
    noyau.injecter(b=pd.Series([1, 2, 3]))
    assert noyau.evaluer("b.sum() + c", c=10) == 16
    with pytest.raises(ErreurNoyau):
        noyau.evaluer("1 / 0")


def test_sortie_c_ne_casse_pas_le_protocole(noyau):
    res = noyau.executer("import os\nos.write(1, b'bruit sur le descripteur 1\\n')\n'fin'")
    assert res["ok"] and res["resultat"] == {"genre": "chaine", "texte": "fin"}


def test_figure_capturee_et_decrite(noyau):
    res = noyau.executer("import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.hist([1, 2, 2, 3])\nax.set_title('T')")
    assert len(res["figures"]) == 1
    figs = noyau.figures()
    assert figs[0]["axes"][0]["titre"] == "T"
    # une cellule sans figure ne fait pas oublier la dernière figure
    noyau.executer("z = 3")
    assert noyau.figures()[0]["axes"][0]["titre"] == "T"


def test_delai_depasse_redemarre_le_noyau(tmp_path):
    n = Noyau("PRET = True", dossier_travail=tmp_path / "travail")
    n.demarrer()
    try:
        n.executer("v = 5")
        res = n.executer("import time\ntime.sleep(10)", delai=1)
        assert not res["ok"] and res.get("redemarre")
        assert n.obtenir("v") is ABSENT  # variables perdues
        assert n.obtenir("PRET") is True  # préambule rejoué
    finally:
        n.arreter()
