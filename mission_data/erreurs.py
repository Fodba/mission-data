"""Catalogue des erreurs et des avertissements expliqués au joueur (EF-17, `docs/specs/erreurs-expliquees.md`).

Ce module ne contient que des données et leur choix : pour une exception Python ou un avertissement, il rend les
textes du catalogue (`titre`, `quoi`, `pourquoi`, `que_faire`), le lien de cours et l'identifiant de la fiche du guide
des erreurs (R-ER-02, R-ER-07, R-ER-11, R-ER-12). Rien n'est du HTML : le client échappe et met en forme (R-ER-09).
Un terme du lexique du joueur est marqué comme dans un cours, `[[terme]]` ou `[[terme|forme affichée]]`, à sa première
occurrence dans une entrée et seulement quand il y a le sens du lexique (la « clé » d'un dictionnaire n'est pas la clé
d'une fusion) : la page l'affiche souligné, avec la définition en infobulle (R-ER-04, R-CO-07).

Le catalogue est écrit une seule fois (`ENTREES`) ; le guide des erreurs (R-ER-10, `guide()`) en est calculé, avec
l'exemple de code fautif de chaque entrée : aucun texte en double. Une explication ne donne jamais la solution d'une
mission (R-ER-05) : seulement une commande de diagnostic, une syntaxe générale ou un nom existant.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

DISPONIBLES = ["pandas", "numpy", "matplotlib", "seaborn", "scipy", "sklearn", "statsmodels", "xgboost", "lightgbm",
               "imblearn", "joblib"]
"""Bibliothèques que le noyau peut importer (liste donnée par `ModuleNotFoundError`)."""

LONGUEUR_MAX_VALEUR = 60
"""Une valeur du joueur (nom de colonne, texte non converti) citée dans une explication est coupée à cette longueur."""

# Message M-NO-05, 07, 10, 15 : le texte « Que faire » des erreurs du bac à sable (spec noyau.md). Ces textes sont
# recherchés tels quels par les tests du bac : ils restent d'un seul tenant dans `que_faire`.
M_NO_05 = ("Le bac à sable n'autorise pas le noyau à lancer d'autres programmes (ni `subprocess`, ni `multiprocessing`, "
           "ni `backend=\"loky\"`). `n_jobs` fonctionne quand même, par fils, quand le calcul est lancé directement "
           "dans la cellule.")
M_NO_07 = ("Le noyau n'écrit que dans le dossier de travail de la partie. Utilisez un chemin relatif, par exemple "
           "`modeles/modele.joblib`.")
M_NO_10 = ("Le bac à sable ne lit que les fichiers de la partie. Pour utiliser un autre fichier, ajoutez-le avec "
           "« Ajouter un fichier… » (panneau Fichiers de la partie), puis lisez-le avec "
           "`pd.read_csv(FICHIERS / \"nom.csv\")`.")
M_NO_15 = ("Le bac à sable bloque les connexions du noyau vers Internet. Téléchargez le fichier avec votre navigateur, "
           "puis ajoutez-le avec « Ajouter un fichier… ».")

# ---------------------------------------------------------------------------
# Le catalogue
# ---------------------------------------------------------------------------
# Une entrée : titre, quoi (Ce qui s'est passé), pourquoi (Pourquoi c'est arrivé), que_faire (Comment avancer), cours
# (section du cours ou thème, None si le catalogue n'en donne pas), exemple (code fautif du guide) et valeurs (de quoi
# remplir les `{champs}` pour l'exemple du guide). Les `{champs}` sont remplis par `_remplir`.
ENTREES: dict[str, dict] = {
    "colonne": {
        "titre": "Colonne introuvable",
        "quoi": "Le tableau `{df}` n'a pas de colonne `{cle}`.",
        "pourquoi": "Les noms de colonnes tiennent compte des majuscules, des accents et des espaces : `Age` et `age` "
                    "sont deux noms différents.",
        "que_faire": "Affichez les noms exacts avec `{df}.columns`, puis recopiez le bon tel quel.",
        "cours": "pd.selection",
        "exemple": 'df = pd.DataFrame({"age": [31, 45]})\ndf["Age"]',
        "valeurs": {"df": "df", "cle": "Age"},
    },
    "cle": {
        "titre": "Clé introuvable",
        "quoi": "La clé `{cle}` n'existe pas dans l'objet consulté (dictionnaire, index…).",
        "pourquoi": "Une clé s'écrit exactement comme à la création de l'objet : majuscules, accents et espaces "
                    "comptent.",
        "que_faire": "Affichez les clés disponibles (`.keys()` pour un dictionnaire, `.index` pour un tableau) et "
                     "comparez.",
        "cours": "T02",
        "exemple": 'tarifs = {"Lyon": 12}\ntarifs["Paris"]',
        "valeurs": {"cle": "Paris"},
    },
    "bibliotheque": {
        "titre": "Bibliothèque non chargée",
        "quoi": "`{nom}` n'est pas défini.",
        "pourquoi": "Le noyau a redémarré, ou la cellule qui importe `{nom}` n'a pas été exécutée.",
        "que_faire": "Exécutez la cellule d'import (par exemple `import pandas as pd`), puis relancez celle-ci.",
        "cours": None,
        "exemple": "df = pd.DataFrame({\"age\": [31]})   # sans `import pandas as pd` avant",
        "valeurs": {"nom": "pd"},
    },
    "nom": {
        "titre": "Nom inconnu",
        "quoi": "La variable `{nom}` n'existe pas.",
        "pourquoi": "La cellule qui la crée n'a pas été exécutée, ou son nom est mal écrit.",
        "que_faire": "Exécutez les cellules du haut, puis comparez l'orthographe avec le panneau Variables.",
        "cours": None,
        "exemple": "prix_moyen = 12.5\nprint(prix_moyn)",
        "valeurs": {"nom": "prix_moyn"},
    },
    "attribut-colonne": {
        "titre": "Colonne écrite comme un attribut",
        "quoi": "`{df}` n'a pas d'attribut `{nom}` ; la colonne la plus proche est `{colonne}`.",
        "pourquoi": "L'écriture `df.nom` ne trouve une colonne que si le nom est exactement le même, majuscules, "
                    "accents et espaces compris.",
        "que_faire": "Écrivez `{df}[\"{colonne}\"]` ; affichez les noms exacts avec `{df}.columns`.",
        "cours": "pd.selection",
        "exemple": 'df = pd.DataFrame({"Age": [30, 40]})\ndf.age',
        "valeurs": {"df": "df", "nom": "age", "colonne": "Age"},
    },
    "methode": {
        "titre": "Méthode inconnue",
        "quoi": "Un objet `{type}` n'a pas de méthode ni d'attribut `{nom}`.",
        "pourquoi": "Faute de frappe, méthode d'un autre type d'objet, ou méthode retirée dans cette version de la "
                    "bibliothèque.",
        "que_faire": "Comparez avec les noms proposés ; `type(objet)` dit de quel type est l'objet.",
        "cours": None,
        "exemple": 'df = pd.DataFrame({"age": [31, 45]})\ndf.sortvalues("age")',
        "valeurs": {"type": "DataFrame", "nom": "sortvalues"},
    },
    "none": {
        "titre": "Résultat vide",
        "quoi": "La ligne précédente n'a rien renvoyé (`None`) : vous appelez `{nom}` sur du vide.",
        "pourquoi": "Une méthode appelée avec `inplace=True`, ou une fonction sans `return`, agit sur place et ne "
                    "renvoie rien.",
        "que_faire": "Retirez `inplace=True` et gardez le résultat dans une variable.",
        "cours": "T04",
        "exemple": 'propre = df.dropna(inplace=True)\npropre.head()',
        "valeurs": {"nom": "head"},
    },
    "texte-nombre": {
        "titre": "Calcul sur du texte",
        "quoi": "Un calcul mélange du texte et un nombre.",
        "pourquoi": "La colonne contient des nombres stockés comme du texte (type `object`).",
        "que_faire": "Regardez les types avec `df.dtypes`, puis convertissez la colonne avant de calculer.",
        "cours": "pd.types",
        "exemple": 'df = pd.DataFrame({"prix": ["12", "15"]})\ndf["prix"] + 1',
        "valeurs": {},
    },
    "conversion-pandas": {
        "titre": "Texte dans une colonne de nombres",
        "quoi": "La valeur `{valeur}` n'est pas un nombre.",
        "pourquoi": "Une virgule décimale, un espace ou une unité (`12,5 €`) empêche la conversion en nombre.",
        "que_faire": "Repérez les valeurs fautives (`df[\"colonne\"].unique()`), puis nettoyez-les avant de convertir.",
        "cours": "pd.types",
        "exemple": 'df = pd.DataFrame({"prix": ["12,5", "15"]})\ndf["prix"].astype(float)',
        "valeurs": {"valeur": "12,5"},
    },
    "conversion-sklearn": {
        "titre": "Le modèle reçoit du texte",
        "quoi": "Le modèle a reçu la valeur `{valeur}`, du texte, là où il attend un nombre.",
        "pourquoi": "Un modèle ne calcule que sur des nombres ; une colonne de catégories est restée en texte.",
        "que_faire": "Repérez les colonnes de texte avec `X.dtypes`, puis encodez les catégories en nombres.",
        "cours": "prep.encodage",
        "exemple": 'X = pd.DataFrame({"ville": ["Lyon", "Nantes", "Lyon"]})\nLinearRegression().fit(X, [1, 2, 3])',
        "valeurs": {"valeur": "Lyon"},
    },
    "nan": {
        "titre": "Cases vides dans les données du modèle",
        "quoi": "Les données données au modèle contiennent des cases vides (`NaN`).",
        "pourquoi": "Le modèle refuse les [[valeur manquante|valeurs manquantes]].",
        "que_faire": "Comptez-les avec `X.isna().sum()`, puis complétez-les ou retirez les lignes concernées.",
        "cours": "prep.imputation",
        "exemple": "LinearRegression().fit([[1.0], [np.nan], [3.0]], [1, 2, 3])",
        "valeurs": {},
    },
    "longueurs-x-y": {
        "titre": "X et y n'ont pas la même longueur",
        "quoi": "`X` et `y` n'ont pas le même nombre de lignes.",
        "pourquoi": "Les lignes de `X` et de `y` ne se correspondent plus, souvent parce qu'un seul des deux a été "
                    "filtré.",
        "que_faire": "Comparez `len(X)` et `len(y)`.",
        "cours": "prep.decoupage",
        "exemple": "LinearRegression().fit([[1], [2], [3]], [1, 2])",
        "valeurs": {},
    },
    "cible-continue": {
        "titre": "Cible numérique pour une classification",
        "quoi": "Un modèle de classification a reçu une [[cible]] faite de nombres qui varient en continu.",
        "pourquoi": "Un modèle de classification attend des catégories, pas un nombre continu.",
        "que_faire": "Vérifiez la cible avec `y.unique()`, ou choisissez un modèle de régression.",
        "cours": "T12",
        "exemple": "LogisticRegression().fit([[1], [2], [3]], [0.5, 1.7, 2.9])",
        "valeurs": {},
    },
    "longueur-colonne": {
        "titre": "Longueurs différentes",
        "quoi": "La colonne ajoutée n'a pas autant de valeurs que le tableau a de lignes.",
        "pourquoi": "Chaque ligne du tableau reçoit une valeur : il en faut exactement autant.",
        "que_faire": "Comparez `len(valeurs)` et `len(df)`.",
        "cours": "T05",
        "exemple": 'df = pd.DataFrame({"age": [31, 45, 52]})\ndf["ville"] = ["Lyon", "Nantes"]',
        "valeurs": {},
    },
    "parentheses": {
        "titre": "Parenthèses en trop",
        "quoi": "Vous appelez avec `()` une valeur de type `{type}`, qui n'est pas une fonction.",
        "pourquoi": "Certains noms désignent une valeur (`df.shape`), d'autres une fonction (`df.head()`) : seules les "
                    "fonctions prennent des parenthèses.",
        "que_faire": "Retirez les parenthèses.",
        "cours": "T02",
        "exemple": 'df = pd.DataFrame({"age": [31, 45]})\ndf.shape()',
        "valeurs": {"type": "tuple"},
    },
    "option": {
        "titre": "Option inconnue",
        "quoi": "La fonction n'a pas d'option `{nom}`.",
        "pourquoi": "L'option est mal écrite, ou n'existe pas dans cette version de la bibliothèque.",
        "que_faire": "Vérifiez l'orthographe ; `help(fonction)` liste les options.",
        "cours": None,
        "exemple": 'df.sort_values("age", reverse=True)',
        "valeurs": {"nom": "reverse"},
    },
    "position": {
        "titre": "Position hors limites",
        "quoi": "Cette position n'existe pas dans la liste ou le tableau.",
        "pourquoi": "Les positions commencent à 0 : une liste de 3 éléments va de la position 0 à la position 2.",
        "que_faire": "Comparez la position demandée avec `len(...)`.",
        "cours": "T03",
        "exemple": "valeurs = [3, 5, 8]\nvaleurs[3]",
        "valeurs": {},
    },
    "zero": {
        "titre": "Division par zéro",
        "quoi": "Un calcul divise par zéro.",
        "pourquoi": "Un dénominateur vaut 0 : un effectif ou un total est vide.",
        "que_faire": "Vérifiez les effectifs ou les totaux avant de diviser.",
        "cours": None,
        "exemple": "total = 0\n12 / total",
        "valeurs": {},
    },
    "non-entraine": {
        "titre": "Modèle pas encore entraîné",
        "quoi": "Vous demandez une prédiction à un modèle qui n'a encore rien appris.",
        "pourquoi": "Un modèle ne prédit qu'après `fit`, qui l'entraîne sur des données.",
        "que_faire": "Appelez `modele.fit(X_train, y_train)` avant `predict`.",
        "cours": "T10",
        "exemple": "LinearRegression().predict([[1.0]])",
        "valeurs": {},
    },
    "fichier": {
        "titre": "Fichier introuvable",
        "quoi": "Le chemin demandé ne mène à aucun fichier de la partie.",
        "pourquoi": "Le jeu cherche dans le dossier de la partie, pas ailleurs sur l'ordinateur.",
        "que_faire": "`CHEMIN` désigne le fichier du dossier client ; `FICHIERS / \"nom.csv\"` un fichier que vous "
                     "avez ajouté.",
        "cours": None,
        "exemple": 'pd.read_csv("ventes_2023.csv")',
        "valeurs": {},
    },
    "lecture-refusee": {
        "titre": "Fichier hors du bac à sable",
        "quoi": "Le noyau a voulu lire un fichier qui n'est pas dans la partie.",
        "pourquoi": "Le bac à sable protège vos fichiers personnels : le noyau ne lit ni votre dossier personnel ni "
                    "vos autres parties ; un fichier à lire doit d'abord être copié dans la partie.",
        "que_faire": M_NO_10,
        "cours": None,
        "exemple": 'pd.read_csv("C:/Users/moi/Documents/clients.csv")',
        "valeurs": {},
    },
    "ecriture-refusee": {
        "titre": "Écriture hors du dossier de travail",
        "quoi": "Le noyau a voulu écrire un fichier en dehors du dossier de travail de la partie.",
        "pourquoi": "Le bac à sable protège vos fichiers personnels : le noyau n'écrit que dans son dossier de "
                    "travail.",
        "que_faire": M_NO_07,
        "cours": None,
        "exemple": 'df.to_csv("C:/Users/moi/Documents/sortie.csv")',
        "valeurs": {},
    },
    "programme-refuse": {
        "titre": "Programme refusé par le bac à sable",
        "quoi": "Le noyau a voulu lancer un autre programme, ce que le bac à sable refuse.",
        "pourquoi": "Un programme lancé depuis le noyau sortirait du bac à sable (il pourrait se connecter à Internet "
                    "ou agir hors de la partie) ; les calculs parallèles de scikit-learn, [[XGBoost]] et LightGBM "
                    "passent par des fils, qui restent dans le noyau ; un fil que vous créez vous-même ne reçoit pas ce "
                    "réglage.",
        "que_faire": M_NO_05,
        "cours": None,
        "exemple": 'import subprocess\nsubprocess.run(["notepad"])',
        "valeurs": {},
    },
    "connexion-bloquee": {
        "titre": "Connexion bloquée par le bac à sable",
        "quoi": "Le noyau a voulu se connecter à Internet, ce que le bac à sable bloque.",
        "pourquoi": "Le bac à sable bloque les connexions directes du code exécuté, pour qu'il ne puisse pas envoyer "
                    "vos données ni télécharger un programme sans vous.",
        "que_faire": M_NO_15,
        "cours": None,
        "exemple": 'import urllib.request\nurllib.request.urlopen("https://exemple.fr/clients.csv")',
        "valeurs": {},
    },
    "module": {
        "titre": "Bibliothèque non disponible",
        "quoi": "La bibliothèque `{nom}` n'est pas dans le jeu.",
        "pourquoi": "On ne peut pas installer de bibliothèque depuis le jeu (bac à sable). Disponibles : "
                    + ", ".join(f"`{b}`" for b in DISPONIBLES) + ".",
        "que_faire": "Utilisez une des bibliothèques disponibles.",
        "cours": None,
        "exemple": "import pyspark",
        "valeurs": {"nom": "pyspark"},
    },
    "syntaxe": {
        "titre": "Erreur d'écriture",
        "quoi": "Python ne comprend pas la ligne {ligne}.",
        "pourquoi": "{explication}",
        "que_faire": "Relisez cette ligne et la précédente : une parenthèse ou un guillemet oublié plus haut se "
                     "signale souvent plus bas.",
        "cours": None,
        "exemple": 'print("total"',
        "valeurs": {"ligne": "1", "explication": "Une parenthèse, un crochet ou une accolade ouverte n'est jamais "
                                                 "fermée."},
    },
    "inconnue": {
        "titre": "Erreur Python : {type}",
        "quoi": "La cellule s'est arrêtée sur une erreur `{type}`{ou_ligne}.",
        "pourquoi": "Cette erreur ne figure pas parmi les cas que le jeu sait expliquer. Python en donne la raison "
                    "dans la dernière ligne de son message, repliée sous ce bloc.",
        "que_faire": "Lisez la dernière ligne du message de Python ; affichez les variables utilisées sur la ligne en "
                     "cause avec `print` ; découpez la cellule en plusieurs pour isoler l'étape qui échoue.",
        "cours": None,
        "exemple": 'class ErreurMaison(Exception):\n    pass\nraise ErreurMaison("stock négatif")',
        "valeurs": {"type": "ErreurMaison", "ou_ligne": ""},
    },
    # -- avertissements (la cellule a réussi) ---------------------------------------------------------------------
    "copie": {
        "titre": "Modification d'une copie",
        "quoi": "Vous modifiez peut-être une copie d'un extrait, pas le tableau d'origine.",
        "pourquoi": "Après un filtre, [[pandas]] ne sait pas si l'extrait est une vue ou une copie : la modification "
                    "peut se perdre. Le calcul a eu lieu, mais le tableau d'origine n'a peut-être pas changé.",
        "que_faire": "Utilisez `.loc[...]` pour modifier le tableau d'origine, ou `.copy()` pour travailler sur une "
                     "copie assumée.",
        "cours": "pd.selection",
        "exemple": 'extrait = df[df["age"] > 40]\nextrait["age"] = 0',
        "valeurs": {},
        "avertissement": True,
    },
    "convergence": {
        "titre": "Le modèle n'a pas fini d'apprendre",
        "quoi": "L'apprentissage s'est arrêté avant d'être stable : les résultats du modèle sont à prendre avec "
                "précaution.",
        "pourquoi": "Les données sont à des échelles très différentes, ou le nombre d'itérations autorisé est trop "
                    "petit.",
        "que_faire": "Mettez les variables à l'échelle, ou augmentez `max_iter`.",
        "cours": "prep.echelle",
        "exemple": "LogisticRegression(max_iter=1).fit(X, y)",
        "valeurs": {},
        "avertissement": True,
    },
    "futur": {
        "titre": "Écriture appelée à changer",
        "quoi": "Le code marche aujourd'hui, mais une version future de la bibliothèque l'écrira autrement.",
        "pourquoi": "Les bibliothèques font évoluer leurs noms et leurs réglages ; elles préviennent avant de retirer "
                    "l'ancienne écriture.",
        "que_faire": "Rien d'urgent : ce n'est pas une erreur. Le message de Python indique la nouvelle écriture.",
        "cours": None,
        "exemple": 'warnings.warn("ancienne écriture", FutureWarning)',
        "valeurs": {},
        "avertissement": True,
    },
    "mesure": {
        "titre": "Mesure incalculable",
        "quoi": "Une mesure n'a pas pu être calculée : elle vaut 0 par convention.",
        "pourquoi": "Une classe n'est jamais prédite, donc la [[précision]] de cette classe n'a pas de sens.",
        "que_faire": "Regardez la [[matrice de confusion]] pour voir quelles classes ne sont jamais prédites.",
        "cours": "clf.confusion",
        "exemple": "precision_score([0, 1, 1], [0, 0, 0])",
        "valeurs": {},
        "avertissement": True,
    },
    "calcul": {
        "titre": "Calcul sans résultat",
        "quoi": "Une division par zéro ou une case vide a produit `nan` ou `inf` dans le calcul.",
        "pourquoi": "Python ne s'arrête pas sur ce calcul, mais le résultat n'est pas un nombre utilisable.",
        "que_faire": "Cherchez les zéros et les cases vides dans les données utilisées par le calcul.",
        "cours": "T04",
        "exemple": "np.array([1.0, 2.0]) / np.array([0.0, 1.0])",
        "valeurs": {},
        "avertissement": True,
    },
    "avertissement-inconnu": {
        "titre": "Avertissement de Python : {categorie}",
        "quoi": "Python signale un point à surveiller, mais la cellule a réussi.",
        "pourquoi": "Ce n'est pas une erreur : rien n'est bloqué, ce message est une mise en garde de la "
                    "bibliothèque.",
        "que_faire": "Lisez le message de Python ci-dessous ; si vous ne comprenez pas de quoi il parle, vous pouvez "
                     "continuer.",
        "cours": None,
        "exemple": 'warnings.warn("attention")',
        "valeurs": {"categorie": "UserWarning"},
        "avertissement": True,
    },
}


def _coupe(valeur) -> str:
    """Valeur du joueur citée dans un texte : en une ligne, coupée à `LONGUEUR_MAX_VALEUR`."""
    texte = " ".join(str(valeur).split())
    return texte if len(texte) <= LONGUEUR_MAX_VALEUR else texte[:LONGUEUR_MAX_VALEUR - 1] + "…"


def _remplir(ident: str, **valeurs) -> dict:
    """Textes de l'entrée `ident`, `{champs}` remplis ; un champ non fourni reste tel quel (jamais d'exception)."""
    entree = ENTREES[ident]

    class _Sur(dict):
        def __missing__(self, cle):
            return "{" + cle + "}"

    sures = _Sur({k: _coupe(v) for k, v in valeurs.items()})
    textes = {c: entree[c].format_map(sures) for c in ("titre", "quoi", "pourquoi", "que_faire")}
    return {**textes, "cours": entree["cours"], "guide": ident}


# ---------------------------------------------------------------------------
# Noms proches
# ---------------------------------------------------------------------------
def _simple(nom: str) -> str:
    """Nom comparé sans casse, accents, espaces ni `_` (R-ER-13 : `Age`, `age`, `A ge` et `a_ge` se valent)."""
    sans_accent = unicodedata.normalize("NFKD", str(nom)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\s_]+", "", sans_accent).casefold()


def noms_proches(nom: str, candidats: list[str], n: int = 3) -> list[str]:
    """Noms existants proches de `nom` : d'abord ceux qui s'écrivent pareil à la casse, aux accents, aux espaces et
    aux `_` près, puis les plus ressemblants. Trois au plus. Un nom proposé existe : jamais d'invention (R-ER-05)."""
    meme = [c for c in candidats if _simple(c) == _simple(nom) and c != nom]
    simples = {_simple(c): c for c in candidats if c != nom and c not in meme}
    proches = [simples[s] for s in difflib.get_close_matches(_simple(nom), list(simples), n=n, cutoff=0.75)]
    return (meme + proches)[:n]


# ---------------------------------------------------------------------------
# Choix de l'entrée pour une exception
# ---------------------------------------------------------------------------
def _dataframe_de(obj, espace: dict) -> str | None:
    """Nom, dans l'espace du joueur, du tableau `obj` (identité), pour le citer dans l'explication."""
    for nom, valeur in espace.items():
        if valeur is obj and not nom.startswith("_"):
            return nom
    return None


def _tableaux(espace: dict) -> dict[str, list[str]]:
    """Colonnes de chaque `DataFrame` de l'espace du joueur."""
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover
        return {}
    return {n: [str(c) for c in v.columns] for n, v in espace.items()
            if not n.startswith("_") and isinstance(v, pd.DataFrame)}


def _tableau_concerne(cle: str, tableaux: dict[str, list[str]], code: str) -> str | None:
    """Le tableau le plus probablement visé : celui que nomme la ligne fautive, sinon celui dont les colonnes sont les
    plus proches de `cle`."""
    for nom in sorted(tableaux, key=len, reverse=True):
        if re.search(rf"\b{re.escape(nom)}\s*(\[|\.loc|\.)", code or ""):
            return nom
    meilleurs = [(max((difflib.SequenceMatcher(None, _simple(cle), _simple(c)).ratio() for c in cs), default=0), n)
                 for n, cs in tableaux.items()]
    return max(meilleurs)[1] if meilleurs else None


RETIREES = {("DataFrame", "append"): "pd.concat", ("DataFrame", "iteritems"): "items",
            ("Series", "iteritems"): "items", ("Series", "append"): "pd.concat"}
"""Méthodes retirées des versions récentes de pandas et leur remplaçante (nom existant, pas du code corrigé)."""

_COLONNE_SANS_TABLEAU = {
    "quoi": "Le tableau que vous interrogez n'a pas de colonne `{cle}`.",
    "que_faire": "Affichez les noms exacts avec `.columns` sur ce tableau, puis recopiez le bon tel quel.",
}
"""Textes de « Colonne introuvable » quand aucun tableau n'est nommable (tableau local à une fonction) ; `{cle}` est
rempli par `expliquer`."""

_OPERANDES_TEXTE =re.compile(r"can only concatenate str|unsupported operand type\(s\) for .*'str'|"
                              r"ufunc '.*' did not contain a loop with signature matching types .*<U|"
                              r"must be str, not|cannot be applied to .* strings")


def expliquer(exc: BaseException, message: str, espace: dict, code: str = "", bibliotheque: str | None = None,
              via_sklearn: bool = False, nature: str | None = None) -> dict:
    """Explication catalogue d'une erreur de cellule (R-ER-02, R-ER-11).

    `message` est le texte d'origine de l'exception (lu par l'appelant, jamais renvoyé tel quel ici) ; `bibliotheque` :
    la bibliothèque qui a levé l'erreur (R-ER-03), `None` si c'est la cellule ; `via_sklearn` : un appel de
    scikit-learn figure dans la pile ; `nature` : ce que le bac à sable a refusé (« processus », « ecriture »,
    « lecture », « reseau », valeurs de `preambule_noyau.nature_refus`). Rend `titre`, `quoi`, `pourquoi`, `que_faire`, `cours`, `guide`, `objet`,
    `suggestions`, `colonnes` et `df`.
    """
    nom_type = type(exc).__name__
    sortie = {"objet": None, "suggestions": [], "colonnes": None, "df": None}
    if nature in _NATURES_BAC:
        return {**_remplir(_NATURES_BAC[nature]), **sortie}

    if isinstance(exc, KeyError) and exc.args:
        cle = exc.args[0]
        tableaux = _tableaux(espace)
        if isinstance(cle, str) and not tableaux and bibliotheque == "pandas":
            # Tableau local à une fonction du joueur : aucun nom de tableau connu, on n'en invente pas.
            textes = {c: t.format(cle=_coupe(cle)) for c, t in _COLONNE_SANS_TABLEAU.items()}
            return {**_remplir("colonne", cle=cle), **textes, **sortie, "objet": repr(cle)}
        if isinstance(cle, str) and tableaux and bibliotheque == "pandas":
            df = _tableau_concerne(cle, tableaux, code)
            return {**_remplir("colonne", df=df, cle=cle),
                    "objet": repr(cle), "suggestions": noms_proches(cle, tableaux[df]),
                    "colonnes": tableaux[df], "df": df}
        return {**_remplir("cle", cle=cle), **sortie, "objet": repr(cle)}
    if isinstance(exc, NameError):
        nom = getattr(exc, "name", None) or (re.findall(r"'([^']+)'", message) or [""])[0]
        if nom in ("pd", "np", "plt", "sns"):
            return {**_remplir("bibliotheque", nom=nom), **sortie, "objet": nom}
        import types
        connus = [n for n, v in espace.items() if not n.startswith("_") and not isinstance(v, types.ModuleType)]
        return {**_remplir("nom", nom=nom), **sortie, "objet": nom, "suggestions": noms_proches(nom, connus)}
    if isinstance(exc, ModuleNotFoundError):
        nom = getattr(exc, "name", None) or ""
        return {**_remplir("module", nom=nom), **sortie, "objet": nom}
    if nom_type == "NotFittedError":  # avant `AttributeError` et `ValueError`, dont elle dérive
        return {**_remplir("non-entraine"), **sortie}
    if isinstance(exc, AttributeError):
        return _attribut(exc, message, espace)
    if isinstance(exc, FileNotFoundError):
        return {**_remplir("fichier"), **sortie}
    if isinstance(exc, ZeroDivisionError):
        return {**_remplir("zero"), **sortie}
    if isinstance(exc, IndexError):
        return {**_remplir("position"), **sortie}
    if isinstance(exc, TypeError):
        m = re.search(r"'([^']+)' object is not callable", message)
        if m:
            return {**_remplir("parentheses", type=m.group(1)), **sortie}
        m = re.search(r"unexpected keyword argument '([^']+)'", message)
        if m:
            return {**_remplir("option", nom=m.group(1)), **sortie, "objet": m.group(1)}
        if _OPERANDES_TEXTE.search(message):
            return {**_remplir("texte-nombre"), **sortie}
    if isinstance(exc, ValueError):
        m = re.search(r"could not convert string to float: ['\"]?([^'\"]*)['\"]?$", message.strip())
        if m:
            ident = "conversion-sklearn" if via_sklearn else "conversion-pandas"
            return {**_remplir(ident, valeur=m.group(1)), **sortie, "objet": m.group(1) or None}
        if re.search(r"contains NaN|contains infinity or a value too large|Input .* contains NaN", message):
            return {**_remplir("nan"), **sortie}
        if "inconsistent numbers of samples" in message:
            return {**_remplir("longueurs-x-y"), **sortie}
        if "Unknown label type" in message:
            return {**_remplir("cible-continue"), **sortie}
        if re.search(r"Length of values .* does not match length of index", message):
            return {**_remplir("longueur-colonne"), **sortie}
    return {**inconnue(nom_type), **sortie}


def inconnue(nom_type: str, ligne: int | None = None) -> dict:
    """Bloc générique d'une erreur hors catalogue (R-ER-07), avec le lien vers le guide des erreurs."""
    return _remplir("inconnue", type=nom_type, ou_ligne=f", ligne {ligne}" if ligne else "")


_NATURES_BAC = {"processus": "programme-refuse", "ecriture": "ecriture-refusee", "lecture": "lecture-refusee",
                "reseau": "connexion-bloquee"}


def _attribut(exc: AttributeError, message: str, espace: dict) -> dict:
    """`AttributeError` : résultat vide, colonne écrite comme un attribut (R-ER-13, prioritaire) ou méthode inconnue."""
    sortie = {"objet": None, "suggestions": [], "colonnes": None, "df": None}
    nom = getattr(exc, "name", None) or (re.findall(r"attribute '([^']+)'", message) or [""])[0]
    obj = getattr(exc, "obj", None)
    if "'NoneType' object" in message:
        return {**_remplir("none", nom=nom), **sortie, "objet": nom or None}
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover
        pd = None
    if pd is not None and isinstance(obj, pd.DataFrame) and nom:
        colonnes = [str(c) for c in obj.columns]
        df = _dataframe_de(obj, espace) or "le tableau"
        proche = noms_proches(nom, colonnes, 1)
        if proche and _simple(proche[0]) == _simple(nom):
            return {**_remplir("attribut-colonne", df=df, nom=nom, colonne=proche[0]), **sortie, "objet": nom,
                    "suggestions": proche, "colonnes": colonnes, "df": df if df != "le tableau" else None}
        for autre, cols in _tableaux(espace).items():
            if nom in cols and autre != df:
                texte = _remplir("attribut-colonne", df=df, nom=nom, colonne=nom)
                texte["quoi"] = f"`{_coupe(nom)}` est une colonne de `{autre}`, pas de `{_coupe(df)}`."
                texte["que_faire"] = (f"Écrivez `{autre}[\"{_coupe(nom)}\"]`, ou vérifiez avec `{_coupe(df)}.columns` "
                                      "si la colonne a été retirée.")
                return {**texte, **sortie, "objet": nom, "colonnes": colonnes}
    type_obj = type(obj).__name__ if obj is not None else (re.findall(r"'([^']+)' object", message) or ["objet"])[0]
    texte = _remplir("methode", type=type_obj, nom=nom)
    remplacante = RETIREES.get((type_obj, nom))
    if remplacante:
        texte["pourquoi"] += f" Ici, `{_coupe(nom)}` a été remplacée par `{remplacante}`."
    publics = [a for a in dir(obj) if not a.startswith("_")] if obj is not None else []
    suggestions = noms_proches(nom, publics)
    if remplacante and remplacante not in suggestions:
        suggestions = (suggestions + [remplacante])[:3]
    return {**texte, **sortie, "objet": nom or None, "suggestions": suggestions}


def syntaxe(message: str, explication: str | None, ligne: int | None) -> dict:
    """Bloc d'une erreur d'écriture (`SyntaxError`, `IndentationError`) : `explication` vient de `rendu.expliquer_syntaxe`."""
    texte = _remplir("syntaxe", ligne=ligne if ligne else "", explication=explication or
                     "L'écriture de cette ligne ne respecte pas les règles de Python.")
    return {**texte, "objet": None, "suggestions": [], "colonnes": None, "df": None}


# ---------------------------------------------------------------------------
# Avertissements
# ---------------------------------------------------------------------------
def expliquer_avertissement(categorie: str, message: str) -> dict:
    """Explication d'un avertissement (R-ER-06, R-ER-12) : `titre`, `quoi`, `pourquoi`, `que_faire`, `cours`, `guide`.

    Hors catalogue : titre « Avertissement de Python : {categorie} » et textes génériques (la cellule a réussi)."""
    ident = {"SettingWithCopyWarning": "copie", "ConvergenceWarning": "convergence", "FutureWarning": "futur",
             "DeprecationWarning": "futur", "PendingDeprecationWarning": "futur",
             "UndefinedMetricWarning": "mesure", "RuntimeWarning": "calcul"}.get(categorie)
    if ident is None:
        return _remplir("avertissement-inconnu", categorie=categorie)
    return _remplir(ident)


# ---------------------------------------------------------------------------
# Erreurs du noyau lui-même (R-ER-08)
# ---------------------------------------------------------------------------
_SITUATIONS_NOYAU = [
    ("Le calcul a dépassé la mémoire", "Mémoire insuffisante",
     "Le bac à sable réserve une quantité de mémoire au noyau pour que votre ordinateur reste utilisable.",
     "Vos cellules sont conservées : travaillez sur moins de lignes ou de colonnes, puis relancez la cellule."),
    ("Le bac à sable du noyau n'existe que sous Windows", "Bac à sable indisponible",
     "Votre code s'exécute dans un bac à sable qui protège votre ordinateur ; sans lui, le jeu préfère ne rien "
     "exécuter.", "Le reste du jeu reste disponible ; utilisez un ordinateur sous Windows pour les cellules."),
    ("Le bac à sable du noyau n'a pas pu être mis en place", "Bac à sable impossible à mettre en place",
     "Votre code s'exécute dans un bac à sable qui protège votre ordinateur ; sans lui, le jeu préfère ne rien "
     "exécuter.", "Réessayez ; si le problème persiste, relancez le jeu."),
    ("Le dossier du jeu est sur un disque", "Disque incompatible avec le bac à sable",
     "Le bac à sable s'appuie sur les droits d'accès de Windows, que ces disques ne conservent pas.",
     "Copiez le dossier du jeu sur le disque de l'ordinateur, puis relancez `lancer.bat`."),
    ("Le noyau a renvoyé une réponse trop volumineuse", "Réponse du noyau refusée",
     "Une réponse trop grosse ou mal formée pourrait ralentir ou bloquer le jeu : le noyau est redémarré pour "
     "protéger la partie.", "Vos cellules sont conservées : relancez la cellule, avec moins de données affichées."),
    ("délai de", "Délai dépassé",
     "Un calcul trop long (boucle sans fin, grille de réglages trop grande, fichier très gros) bloquerait le jeu.",
     "Travaillez sur un échantillon (`df.sample(5000)`) ou réduisez la grille, puis relancez la cellule."),
]


def situation_noyau(message: str) -> tuple[str, str, str]:
    """Titre, « Pourquoi » et « Que faire » d'une erreur du noyau lui-même, d'après son texte (M-NO-01, 02, 04, 08, 16
    et délai dépassé). Autre : le noyau n'a pas répondu."""
    for debut, titre, pourquoi, que_faire in _SITUATIONS_NOYAU:
        if message.startswith(debut):
            return titre, pourquoi, que_faire
    return ("Le noyau n'a pas pu exécuter la cellule",
            "Le processus Python qui exécute votre code s'est arrêté ou n'a pas répondu.",
            "Relancez le noyau avec le bouton « Redémarrer », puis exécutez de nouveau vos cellules.")


# ---------------------------------------------------------------------------
# Guide des erreurs (R-ER-10)
# ---------------------------------------------------------------------------
def guide() -> list[dict]:
    """Une fiche par entrée du catalogue, calculée depuis `ENTREES` : exemple de code fautif, bloc tel que le joueur
    le voit (`titre`, `quoi`, `pourquoi`, `que_faire`, `cours`), et si c'est un avertissement."""
    fiches = []
    for ident, entree in ENTREES.items():
        texte = _remplir(ident, **entree["valeurs"])
        fiches.append({"id": ident, "avertissement": bool(entree.get("avertissement")), "exemple": entree["exemple"],
                       **{c: texte[c] for c in ("titre", "quoi", "pourquoi", "que_faire", "cours")}})
    return fiches
