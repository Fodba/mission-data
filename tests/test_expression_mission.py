"""M-NO-06, variante « expression de la mission » (R-NO-11, D-43, A-NO-17).

Exigences : docs/specs/noyau.md (R-NO-10, R-NO-11, M-NO-06, A-NO-17), docs/securite/menaces.md (R-SEC-12).

Contrat fixé par ces tests pour le code (T11) :
- Quand le résultat de `Noyau.evaluer(expr, …)` sort de la liste d'échange (R-NO-10), quelle qu'en soit la raison
  (objet du joueur, tableau NumPy de type objet, dictionnaire à clé refusée, refus plus profond), `ObjetNonTransmis`
  porte M-NO-06 variante « expression de la mission » : le texte ne contient ni l'expression, ni ses noms internes
  (`_chemin`, `_X`, `_df`, `_r`, `_c`, `X_essai`), ni `joblib`, ni `__import__`, ni le nom de la classe refusée.
- Sous-variante choisie par la racine de l'expression (analyse syntaxique, `ast`) : appel d'un nom simple qui ne
  commence pas par `_` (`psi(_r, _c)`, `controler(_df)`, `ajouter_variables(X_essai.copy())`) → sous-variante
  **fonction**, {fonction} = ce nom ; tout le reste (`pipeline.predict(_X).tolist()`,
  `__import__('joblib').load(_chemin).predict(_X).tolist()`, appel d'un nom en `_…`) → sous-variante **modèle**.
- `Noyau.obtenir(nom)` garde les variantes déjà en service (cas général, tableau objet, clé refusée) avec le nom
  de la variable (témoins).
- Soumission (`Partie.soumettre`) : `ok: false`, `message` = la sous-variante mot pour mot, essais, statut et score
  inchangés, pour les vérifications de production.py (`prod.psi`, `prod.tests`), semaine2.py (`s2.variables`) et
  semaine3.py (`s3.pipeline`, `s3.sauvegarde`).
"""
from __future__ import annotations

import pandas as pd
import pytest

import mission_data.noyau as N

from .test_noyau_echange import M_NO_06, creer_partie, nouveau

M_NO_06_FONCTION = ("Votre fonction « {fonction} » a rendu un résultat que le jeu ne relit pas. Faites-lui rendre un "
                    "nombre, un texte, une liste, un tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas "
                    "compté.")
M_NO_06_MODELE = ("La mission n'a pas pu utiliser le modèle que vous avez préparé : ses prédictions ne sont pas des "
                  "valeurs que le jeu sait relire. Vérifiez que le modèle est bien entraîné (`.fit(...)`) et enregistré "
                  "comme le demande l'énoncé ; un modèle scikit-learn ordinaire convient. Cet essai n'est pas compté.")
INTERDITS = ("_chemin", "_X", "_df", "_r", "_c", "X_essai", "joblib", "__import__", "Objet", "Bizarre", "dtype",
             "ndarray", "predict", ".tolist")
"""Rien de l'expression ni du type ne doit paraître dans le message (A-NO-17)."""

OBJET = "class Objet:\n    pass\n"
PIPELINE_OBJETS = OBJET + """
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

class Bizarre(ClassifierMixin, BaseEstimator):
    def __init__(self, ct=None):
        self.ct = ct

    def fit(self, X, y):
        self.classes_ = np.array([0, 1])
        return self

    def predict(self, X):
        return np.array([Objet() for _ in range(len(X))], dtype=object)

pipeline = Pipeline([("m", Bizarre(ct=ColumnTransformer([])))])
pipeline.fit(pd.DataFrame({"a": [1.0, 2.0]}), [0, 1])
"""
"""Pipeline entraîné, avec un `ColumnTransformer` dans ses paramètres, dont `predict` rend des objets du joueur."""
MODELE_OBJETS = """
import joblib, operator, os, types
os.makedirs("modeles", exist_ok=True)
joblib.dump(types.SimpleNamespace(predict=operator.attrgetter("dtypes")), "modeles/modele.joblib")
"""
"""Modèle enregistré qui se recharge (bibliothèque standard seulement) ; `predict(X).tolist()` rend des `dtype`."""


@pytest.fixture(scope="module")
def noyau(tmp_path_factory):
    n = nouveau(tmp_path_factory.mktemp("noyau"))
    assert n.executer("import pandas as pd\nimport numpy as np\n" + OBJET)["ok"]
    yield n
    n.arreter()


def refus_evaluer(noyau, cellule: str, expr: str, **injections) -> str:
    """Texte de l'`ObjetNonTransmis` levé par `evaluer(expr)` après la cellule du joueur."""
    res = noyau.executer(cellule)
    assert res["ok"], res["erreur"]
    with pytest.raises(N.ObjetNonTransmis) as exc:
        noyau.evaluer(expr, **injections)
    return str(exc.value)


def sans_fuite(texte: str, expr: str) -> None:
    assert expr not in texte, texte
    fuites = [mot for mot in INTERDITS if mot in texte]
    assert not fuites, (fuites, texte)


# ---------------------------------------------------------------------------
# R-NO-11 / A-NO-17 : sous-variante « fonction » (appel d'un nom simple du joueur)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cellule, expr, fonction, injections", [
    ("def psi(reference, courant, n_bins=10):\n    return Objet()", "psi(_r, _c)", "psi",
     {"_r": [1.0, 2.0], "_c": [1.5, 2.5]}),                                                   # production.py:359
    ("def controler(df):\n    return Objet()", "controler(_df)", "controler",
     {"_df": [[1, 2]]}),                                                                       # production.py:578
    ("def ajouter_variables(X):\n    return Objet()", "ajouter_variables(X_essai.copy())", "ajouter_variables",
     {"X_essai": [1, 2]}),                                                                     # semaine2.py:1405
], ids=["psi", "controler", "ajouter_variables"])
def test_rno11_fonction_du_joueur_sous_variante_fonction(noyau, cellule, expr, fonction, injections):
    texte = refus_evaluer(noyau, cellule, expr, **injections)
    assert texte == M_NO_06_FONCTION.format(fonction=fonction), texte
    sans_fuite(texte, expr)


@pytest.mark.parametrize("retour", [
    "np.array(['a', 'b'], dtype=object)",
    "{None: 1}",
    "[Objet()]",
], ids=["tableau-objet", "cle-refusee", "refus-profond"])
def test_rno11_fonction_toute_raison_de_refus_meme_sous_variante(noyau, retour):
    """Les variantes « tableau objet » et « clé refusée » citent {nom} : avec une expression, elles la feraient
    paraître. Tout refus d'`evaluer` prend la variante « expression de la mission »."""
    texte = refus_evaluer(noyau, f"def controler(df):\n    return {retour}", "controler(_df)", _df=[[1]])
    assert texte == M_NO_06_FONCTION.format(fonction="controler"), texte
    sans_fuite(texte, "controler(_df)")


# ---------------------------------------------------------------------------
# R-NO-11 / A-NO-17 : sous-variante « modèle » (tout ce qui n'est pas l'appel d'un nom simple du joueur)
# ---------------------------------------------------------------------------
def test_rno11_predictions_du_pipeline_sous_variante_modele(noyau):
    expr = "pipeline.predict(_X).tolist()"                                                    # semaine3.py:168
    texte = refus_evaluer(noyau, PIPELINE_OBJETS, expr, _X=[[1.0], [2.0]])
    assert texte == M_NO_06_MODELE, texte
    sans_fuite(texte, expr)


def test_rno11_modele_recharge_par_joblib_sous_variante_modele(noyau):
    expr = "__import__('joblib').load(_chemin).predict(_X).tolist()"                          # semaine3.py:1197
    texte = refus_evaluer(noyau, MODELE_OBJETS, expr, _chemin="modeles/modele.joblib",
                           _X=pd.DataFrame({"a": [1.0], "b": ["x"]}))
    assert texte == M_NO_06_MODELE, texte
    sans_fuite(texte, expr)


def test_rno11_appel_d_un_nom_interne_sous_variante_modele(noyau):
    """Un nom en `_` est un nom injecté par la mission, pas une fonction du joueur : sous-variante modèle."""
    texte = refus_evaluer(noyau, "def _fabrique(x):\n    return Objet()", "_fabrique(_X)", _X=1)
    assert texte == M_NO_06_MODELE, texte


# ---------------------------------------------------------------------------
# Témoins : `obtenir` garde le nom de la variable et les variantes déjà en service
# ---------------------------------------------------------------------------
def test_temoin_obtenir_garde_le_cas_general_avec_le_nom(noyau):
    assert noyau.executer("reponse = Objet()")["ok"]
    with pytest.raises(N.ObjetNonTransmis) as exc:
        noyau.obtenir("reponse")
    assert str(exc.value) == M_NO_06.format(nom="reponse", type="Objet")


# ---------------------------------------------------------------------------
# A-NO-17 : par la soumission, message mot pour mot, essais, statut et score inchangés
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mid, cellule, attendu", [
    ("prod.psi", OBJET + "def psi(reference, courant, n_bins=10):\n    return Objet()",
     M_NO_06_FONCTION.format(fonction="psi")),
    ("prod.tests", OBJET + "def controler(df):\n    return Objet()",
     M_NO_06_FONCTION.format(fonction="controler")),
    ("s2.variables", OBJET + "def ajouter_variables(X):\n    return Objet()",
     M_NO_06_FONCTION.format(fonction="ajouter_variables")),
    ("s3.pipeline", PIPELINE_OBJETS, M_NO_06_MODELE),
    ("s3.sauvegarde", MODELE_OBJETS, M_NO_06_MODELE),
], ids=["prod.psi", "prod.tests", "s2.variables", "s3.pipeline", "s3.sauvegarde"])
def test_ano17_soumission_message_exact_essai_non_compte(client, serveur, mid, cellule, attendu):
    p = creer_partie(serveur)
    base = f"/api/parties/{p.id}"
    assert client.get(f"{base}/missions/{mid}").status_code == 200
    # témoin : sans rien de défini, l'échec compte un essai
    premier = client.post(f"{base}/missions/{mid}/soumettre", json={}).json()
    assert premier["ok"] is False and premier["suivi"]["essais"] == 1, premier
    res = client.post(f"{base}/executer", json={"code": "import pandas as pd\nimport numpy as np\n" + cellule}).json()
    assert res["ok"], res["erreur"]
    r = client.post(f"{base}/missions/{mid}/soumettre", json={})
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["ok"] is False
    assert corps["message"].strip() == attendu, corps["message"]
    sans_fuite(corps["message"], "_X)")
    suivi = corps["suivi"]
    assert (suivi["essais"], suivi["statut"], suivi["score"]) == (1, premier["suivi"]["statut"],
                                                                  premier["suivi"]["score"]), suivi
