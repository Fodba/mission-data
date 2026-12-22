"""T16 : erreurs Python du joueur expliquées (spec `docs/specs/erreurs-expliquees.md` §1, A-ER-01 à A-ER-03).

Chaque ligne du catalogue est provoquée par une cellule témoin, exécutée par l'API (`POST /api/parties/{pid}/executer`,
noyau réel, comme la page). La ligne fautive est toujours la dernière de la cellule.

Contrat de données fixé par ces tests (R-ER-02, R-ER-09), dans `res["erreur"]` :
- `titre` : titre du catalogue ; `quoi` (Ce qui s'est passé), `pourquoi` (Pourquoi c'est arrivé), `que_faire`
  (Comment avancer) : textes non vides, sans HTML ; `ligne` : numéro de la ligne du joueur ;
- `cours` : identifiant de la section de cours (colonne « Cours » du catalogue) quand elle est donnée, sinon absent
  ou `None` ; `objet` : l'objet en cause, cité dans `quoi` ; `suggestions` : noms proches ;
- `bibliotheque` : bibliothèque qui a levé l'erreur (R-ER-03) ;
- aucun chemin de fichier dans le bloc (A-ER-02 : ni `site-packages`, ni `C:\\`).
Avertissements (R-ER-06) : élément `{"type": "avertissement", "titre": …, "nombre": …}` des sorties, cellule réussie.
Les lignes `PermissionError` et `WinError 367` (bac à sable) sont prouvées par les tests du bac (T12 : M-NO-05,
M-NO-07, M-NO-10) ; `WinError 10013` (M-NO-15) est simulée ici (`URLError` qui enveloppe l'`OSError` du refus), le
pare-feu du noyau n'étant pas encore posé.

Ajouts de la revue (après le contrat D-46 de Concepto) : contrat complet de R-ER-11 et R-ER-12 (A-ER-09) sur chaque
cellule témoin, cellules témoins de R-ER-13, guide des erreurs (R-ER-10), `KeyError` d'un tableau local à une fonction.
"""
from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

from .conftest import client_securise

RACINE = Path(__file__).resolve().parents[1]
CHAMPS = ("quoi", "pourquoi", "que_faire")

# (cas, code, titre, objet cité dans `quoi`, cours, suggestion attendue, bibliothèque)
CATALOGUE = [
    ("colonne", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45], "ville": ["Lyon", "Nantes"]})\ndf["Age"]',
     "Colonne introuvable", "Age", "pd.selection", "age", None),
    ("cle", 'import pandas as pd\ndf = pd.DataFrame({"age": [31]})\ntarifs = {"Lyon": 12}\ntarifs["Paris"]',
     "Clé introuvable", "Paris", None, None, None),
    ("bibliotheque", "import seaborn as sns\ndel sns\nsns.set_theme()",
     "Bibliothèque non chargée", "sns", None, None, None),
    ("nom", "prix_moyen = 12.5\nprint(prix_moyn)", "Nom inconnu", "prix_moyn", None, "prix_moyen", None),
    ("methode", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45]})\ndf.sortvalues("age")',
     "Méthode inconnue", "sortvalues", None, "sort_values", None),
    ("none", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, None]})\npropre = df.dropna(inplace=True)\npropre.head()',
     "Résultat vide", None, None, None, None),
    ("texte-nombre", 'import pandas as pd\ndf = pd.DataFrame({"prix": ["12", "15"]})\ndf["prix"] + 1',
     "Calcul sur du texte", None, "pd.types", None, None),
    ("conversion-pandas", 'import pandas as pd\ndf = pd.DataFrame({"prix": ["12,5", "15"]})\ndf["prix"].astype(float)',
     "Texte dans une colonne de nombres", "12,5", "pd.types", None, "pandas"),
    ("conversion-sklearn", 'import pandas as pd\nfrom sklearn.linear_model import LinearRegression\n'
                           'X = pd.DataFrame({"ville": ["Lyon", "Nantes", "Lyon"]})\nLinearRegression().fit(X, [1, 2, 3])',
     "Le modèle reçoit du texte", None, "prep.encodage", None, "sklearn"),
    ("nan", "import numpy as np\nfrom sklearn.linear_model import LinearRegression\n"
            "LinearRegression().fit([[1.0], [np.nan], [3.0]], [1, 2, 3])",
     "Cases vides dans les données du modèle", None, "prep.imputation", None, "sklearn"),
    ("longueurs-x-y", "from sklearn.linear_model import LinearRegression\nLinearRegression().fit([[1], [2], [3]], [1, 2])",
     "X et y n'ont pas la même longueur", None, "prep.decoupage", None, "sklearn"),
    ("cible-continue", "from sklearn.linear_model import LogisticRegression\n"
                       "LogisticRegression().fit([[1], [2], [3]], [0.5, 1.7, 2.9])",
     "Cible numérique pour une classification", None, None, None, "sklearn"),
    ("longueur-colonne", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45, 52]})\ndf["ville"] = ["Lyon", "Nantes"]',
     "Longueurs différentes", None, None, None, "pandas"),
    ("parentheses", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45]})\ndf.shape()',
     "Parenthèses en trop", None, None, None, None),
    ("option", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45]})\ndf.sort_values("age", reverse=True)',
     "Option inconnue", "reverse", None, None, None),
    ("position", "valeurs = [3, 5, 8]\nvaleurs[3]", "Position hors limites", None, None, None, None),
    ("zero", "total = 0\n12 / total", "Division par zéro", None, None, None, None),
    ("non-entraine", "from sklearn.linear_model import LinearRegression\nLinearRegression().predict([[1.0]])",
     "Modèle pas encore entraîné", None, None, None, "sklearn"),
    ("fichier", 'import pandas as pd\npd.read_csv("ventes_2023.csv")', "Fichier introuvable", None, None, None, None),
    ("module", "import pyspark", "Bibliothèque non disponible", "pyspark", None, None, None),
    ("syntaxe", 'print("total"', "Erreur d'écriture", None, None, None, None),
    ("indentation", "if True:\nprint(1)", "Erreur d'écriture", None, None, None, None),
    ("inconnue", 'class ErreurMaison(Exception):\n    pass\nraise ErreurMaison("stock négatif")',
     "Erreur Python : ErreurMaison", None, None, None, None),
    # R-ER-08, M-NO-15 : connexion refusée par le pare-feu (`WinError 10013`), enveloppée par `urllib` (simulée)
    ("connexion-bloquee", 'import urllib.error\nraise urllib.error.URLError(OSError(None, "refus", None, 10013))',
     "Connexion bloquée par le bac à sable", None, None, None, None),
]
M_NO_15 = "Le bac à sable bloque les connexions du noyau vers Internet."

# (cas, code, titre)
AVERTISSEMENTS = [
    ("copie", 'import pandas as pd\ndf = pd.DataFrame({"age": [31, 45, 52]})\nextrait = df[df["age"] > 40]\n'
              'extrait["age"] = 0', "Modification d'une copie"),
    ("convergence", "from sklearn.linear_model import LogisticRegression\n"
                    "LogisticRegression(max_iter=1).fit([[0.0], [1.0], [2.0], [3.0]], [0, 0, 1, 1])",
     "Le modèle n'a pas fini d'apprendre"),
    ("futur", 'import warnings\nwarnings.warn("ancienne écriture", FutureWarning)', "Écriture appelée à changer"),
    ("mesure", "from sklearn.metrics import precision_score\nprecision_score([0, 1, 1], [0, 0, 0])",
     "Mesure incalculable"),
    ("calcul", "import numpy as np\nnp.array([1.0, 2.0]) / np.array([0.0, 1.0])", "Calcul sans résultat"),
    # R-ER-12 : avertissement absent du catalogue
    ("avertissement-inconnu", 'import warnings\nwarnings.warn("attention")', "Avertissement de Python : UserWarning"),
]

CONTRAT_ERREUR = ("type", "titre", "quoi", "pourquoi", "que_faire", "cours", "guide", "objet", "suggestions", "ligne",
                  "lignes", "bibliotheque", "message", "trace", "colonnes", "df", "internes")
"""R-ER-11 : champs de l'erreur de cellule, tous présents (`null` ou `[]` sans valeur, jamais absents)."""
CONTRAT_AVERTISSEMENT = ("categorie", "message", "nombre", "ligne", "technique", "titre", "quoi", "pourquoi",
                         "que_faire", "cours", "guide")
"""R-ER-12 : champs d'un avertissement."""


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    """Un serveur, une partie sur titanic et son noyau, partagés par les cellules témoins du module."""
    mp = pytest.MonkeyPatch()
    mp.setenv("MISSION_DATA_SAUVEGARDES", str(tmp_path_factory.mktemp("sauvegardes")))
    import mission_data.partie as P
    import mission_data.serveur as S
    importlib.reload(P)
    importlib.reload(S)
    try:
        with client_securise(S) as c:
            ex = [e["chemin"] for e in c.get("/api/accueil").json()["exemples"] if e["nom"] == "titanic"][0]
            r = c.post("/api/parties", json={"chemin": ex, "cible": "Survived"})
            assert r.status_code == 200, r.text[:300]
            yield c, r.json()["id"]
    finally:
        S.registre.fermer_tout()
        mp.undo()


def executer(session, code: str) -> dict:
    c, pid = session
    r = c.post(f"/api/parties/{pid}/executer", json={"code": code})
    assert r.status_code == 200, r.text[:300]
    return r.json()


@pytest.fixture(scope="module")
def fiches(session):
    """Fiches du guide des erreurs (R-ER-10), par identifiant."""
    c, _ = session
    r = c.get("/api/guide-erreurs")
    assert r.status_code == 200, r.text[:300]
    return {f["id"]: f for f in r.json()["fiches"]}


def assert_contrat(element: dict, champs: tuple[str, ...], fiches: dict, quoi: str) -> None:
    """A-ER-09 : tous les champs du contrat, trois textes non vides, `guide` désigne une fiche du guide, `cours` est
    un identifiant ou `null`, `explication` a disparu (D-46)."""
    manquants = [c for c in champs if c not in element]
    assert not manquants, f"A-ER-09, {quoi} : champs absents {manquants}"
    assert "explication" not in element, f"D-46, {quoi} : le champ `explication` doit disparaître"
    for champ in CHAMPS:
        assert isinstance(element[champ], str) and element[champ].strip(), f"A-ER-09, {quoi} : `{champ}` vide"
    assert element["guide"] in fiches, f"R-ER-10, {quoi} : `guide` {element['guide']!r} sans fiche du guide"
    assert element["cours"] is None or isinstance(element["cours"], str) and element["cours"], \
        f"R-ER-11, {quoi} : `cours` {element['cours']!r}"


def _chaines(valeur):
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from _chaines(v)
    elif isinstance(valeur, (list, tuple)):
        for v in valeur:
            yield from _chaines(v)


@pytest.mark.parametrize("cas,code,titre,objet,cours,suggestion,biblio", CATALOGUE, ids=[c[0] for c in CATALOGUE])
def test_a_er_01_catalogue(session, fiches, cas, code, titre, objet, cours, suggestion, biblio):
    """A-ER-01 (R-ER-02, R-ER-07 pour `inconnue`) : titre, trois textes, ligne en cause, lien de cours ; A-ER-09 :
    contrat complet de R-ER-11, fiche du guide au même titre que le bloc (R-ER-10)."""
    res = executer(session, code)
    assert not res["ok"], f"{cas} : la cellule témoin devait échouer"
    e = res["erreur"]
    assert_contrat(e, CONTRAT_ERREUR, fiches, cas)
    assert isinstance(e["suggestions"], list) and len(e["suggestions"]) <= 3, f"R-ER-11, {cas} : {e['suggestions']!r}"
    assert isinstance(e["lignes"], list) and e["lignes"], f"R-ER-11, {cas} : `lignes` vide"
    if cas != "inconnue":
        assert fiches[e["guide"]]["titre"] == e["titre"], f"R-ER-10, {cas} : la fiche du guide n'a pas le titre du bloc"
    if cas == "connexion-bloquee":
        assert M_NO_15 in e["que_faire"], f"M-NO-15 absent : {e['que_faire']!r}"
    assert e.get("titre") == titre, f"{cas} : titre {e.get('titre')!r}, attendu {titre!r}"
    for champ in CHAMPS:
        v = e.get(champ)
        assert isinstance(v, str) and v.strip(), f"R-ER-02, {cas} : `{champ}` vide ou absent ({v!r})"
        assert not re.search(r"<[a-zA-Z/!]", v), f"R-ER-09, {cas} : HTML dans `{champ}` : {v!r}"
    assert e.get("ligne") == code.count("\n") + 1, f"{cas} : ligne en cause {e.get('ligne')!r}"
    if objet:
        assert objet in e["quoi"], f"R-ER-02, {cas} : `quoi` ne cite pas {objet!r} : {e['quoi']!r}"
    if cours:
        assert e.get("cours") == cours, f"{cas} : cours {e.get('cours')!r}, attendu {cours!r}"
    if suggestion:
        assert suggestion in (e.get("suggestions") or []), f"{cas} : suggestions {e.get('suggestions')!r}"
    if biblio:
        assert e.get("bibliotheque") == biblio, f"R-ER-03, {cas} : bibliothèque {e.get('bibliotheque')!r}"
    tout = "\n".join(_chaines(e))
    for motif in ("site-packages", "C:\\", str(Path.home())):
        assert motif not in tout, f"A-ER-02, {cas} : « {motif} » dans le bloc d'erreur"


def test_a_er_03_erreur_inconnue_methode_generique(session):
    """A-ER-03, R-ER-07 : erreur hors catalogue : la méthode générique (dernière ligne du message, variables
    utilisées, découper la cellule) et le lien vers le guide des erreurs."""
    res = executer(session, 'class ErreurStock(Exception):\n    pass\nraise ErreurStock("rupture")')
    e = res["erreur"]
    assert e.get("titre") == "Erreur Python : ErreurStock"
    texte = " ".join(str(e.get(c) or "") for c in CHAMPS).lower()
    for idee in ("dernière ligne", "variable", "découp"):
        assert idee in texte, f"R-ER-07 : méthode générique sans « {idee} » : {texte!r}"
    assert e.get("guide"), f"R-ER-07 : pas de lien vers le guide des erreurs (`guide`) : {e!r}"


@pytest.mark.parametrize("cas,code,titre", AVERTISSEMENTS, ids=[a[0] for a in AVERTISSEMENTS])
def test_r_er_06_avertissements(session, fiches, cas, code, titre):
    """R-ER-06 : la cellule réussit, l'avertissement porte son titre du catalogue et ses deux textes courts ; A-ER-09 :
    contrat de R-ER-12."""
    res = executer(session, code)
    assert res["ok"], f"{cas} : la cellule témoin devait réussir : {res.get('erreur')}"
    avert = [s for s in res.get("sorties") or [] if s.get("type") == "avertissement"]
    assert avert, f"{cas} : aucun avertissement relevé"
    assert avert[0].get("titre") == titre, f"{cas} : titre {avert[0].get('titre')!r}, attendu {titre!r}"
    assert_contrat(avert[0], CONTRAT_AVERTISSEMENT, fiches, cas)
    assert avert[0]["nombre"] >= 1, f"R-ER-12, {cas} : nombre {avert[0]['nombre']!r}"
    for champ in ("quoi", "pourquoi"):
        assert (avert[0].get(champ) or "").strip(), f"R-ER-06, {cas} : `{champ}` vide (ce que ça veut dire, s'en soucier)"


def test_r_er_06_avertissements_identiques_regroupes(session):
    """R-ER-06 : douze avertissements identiques d'une cellule : un seul bloc, « ×12 »."""
    res = executer(session, 'import warnings\nfor i in range(12):\n    warnings.warn("ancienne écriture", FutureWarning)')
    avert = [s for s in res.get("sorties") or [] if s.get("type") == "avertissement"]
    assert len(avert) == 1 and avert[0].get("nombre") == 12, f"R-ER-06 : {avert}"


def test_r_er_13_colonne_ecrite_comme_un_attribut(session):
    """R-ER-13, cellule témoin 1 : `df.age` sur une colonne `Age` : « Colonne écrite comme un attribut », objet `age`,
    `Age` proposé (et non « Méthode inconnue »)."""
    e = executer(session, 'import pandas as pd\ndf = pd.DataFrame({"Age": [30, 40]})\ndf.age')["erreur"]
    assert e["titre"] == "Colonne écrite comme un attribut", f"R-ER-13 : titre {e['titre']!r}"
    assert e["objet"] == "age" and "Age" in e["suggestions"], f"R-ER-13 : objet {e['objet']!r}, {e['suggestions']!r}"
    assert e["ligne"] == 3, e["ligne"]


def test_r_er_13_colonne_d_un_autre_tableau(session):
    """R-ER-13, cellule témoin 2 : `df.prix` où `prix` est une colonne de `ventes`, retirée de `df` : `quoi` cite
    `ventes`."""
    code = ('import pandas as pd\nventes = pd.DataFrame({"prix": [1]})\ndf = ventes.drop(columns="prix")\n'
            'df.prix')
    e = executer(session, code)["erreur"]
    assert e["titre"] == "Colonne écrite comme un attribut", f"R-ER-13 : titre {e['titre']!r}"
    assert "ventes" in e["quoi"], f"R-ER-13 : `quoi` ne cite pas `ventes` : {e['quoi']!r}"


def test_colonne_introuvable_dans_un_tableau_local(session):
    """Catalogue, ligne « KeyError sur un DataFrame » : le tableau est local à une fonction du joueur (cas des missions
    à fonctions, R-ER-17), aucun tableau dans l'espace : « Colonne introuvable » citant `Age`, ligne de la fonction,
    sans tableau inventé (`None`)."""
    code = ('import pandas as pd\n'
            'for _n in [n for n, v in list(globals().items()) if isinstance(v, pd.DataFrame)]:\n'
            '    del globals()[_n]\n'
            'def age_moyen():\n'
            '    t = pd.DataFrame({"age": [31, 45]})\n'
            '    return t["Age"].mean()\n'
            'age_moyen()')
    e = executer(session, code)["erreur"]
    assert e["titre"] == "Colonne introuvable", f"titre {e['titre']!r} (attendu « Colonne introuvable »)"
    assert "Age" in e["quoi"] and "None" not in e["quoi"], f"`quoi` : {e['quoi']!r}"
    assert e["ligne"] == 6, f"ligne en cause {e['ligne']!r}"


def test_r_er_10_guide_une_fiche_par_ligne_du_catalogue(fiches):
    """R-ER-10 : une fiche par ligne du catalogue (31 lignes, plus le bloc générique de R-ER-07 et l'avertissement hors
    catalogue de R-ER-12) : exemple de code, titre et trois textes non vides, sans HTML."""
    assert len(fiches) == 33, f"R-ER-10 : {len(fiches)} fiches, attendu 33 : {sorted(fiches)}"
    for ident, f in fiches.items():
        assert isinstance(f.get("exemple"), str) and f["exemple"].strip(), f"R-ER-10, {ident} : exemple vide"
        assert isinstance(f.get("avertissement"), bool), f"R-ER-10, {ident} : `avertissement` {f.get('avertissement')!r}"
        for champ in ("titre", *CHAMPS):
            v = f.get(champ)
            assert isinstance(v, str) and v.strip(), f"R-ER-10, {ident} : `{champ}` vide"
            assert not re.search(r"<[a-zA-Z/!]", v), f"R-ER-09, {ident} : HTML dans `{champ}`"
