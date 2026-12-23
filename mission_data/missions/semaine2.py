"""Semaine 2 : préparation des données et premier modèle (brief S2, notebooks 004, 005, 006)."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from ..noyau import ObjetNonTransmis
from ..verif import (Verdict, comparer_dict_nombres, comparer_ensemble, comparer_nombre, comparer_series,
                     comparer_tableau, comparer_texte, erreur_de, normaliser_texte, nombre, proche, titre_erreur)
from .base import Mission, code, fonction_definie, lire_ou_echec, objet_absent, q_choix, q_lignes, q_nombre
from .outils import classe_reference, fmt, liste_code
from .semaine1 import _axes_utiles, _etiquetes, noter_questions

S = "s2"


# ---------------------------------------------------------------------------
# Références intermédiaires (mêmes choix que les solutions officielles)
# ---------------------------------------------------------------------------
def ref_impute(ctx):
    if "impute" not in ctx.cache:
        X_train, X_test, _, _ = ctx.decoupage
        tr, te = X_train.copy(), X_test.copy()
        for c in ctx.num:
            m = X_train[c].median()
            tr[c], te[c] = tr[c].fillna(m), te[c].fillna(m)
        for c in ctx.cat:
            m = X_train[c].mode()[0]
            tr[c], te[c] = tr[c].fillna(m), te[c].fillna(m)
        ctx.cache["impute"] = (tr, te)
    return ctx.cache["impute"]


def ref_encode(ctx):
    if "encode" not in ctx.cache:
        tr, te = ref_impute(ctx)
        a, b = tr[ctx.num].astype(float), te[ctx.num].astype(float)
        if ctx.cat:
            enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(tr[ctx.cat])
            noms = list(enc.get_feature_names_out(ctx.cat))
            a = pd.concat([a, pd.DataFrame(enc.transform(tr[ctx.cat]), index=tr.index, columns=noms)], axis=1)
            b = pd.concat([b, pd.DataFrame(enc.transform(te[ctx.cat]), index=te.index, columns=noms)], axis=1)
        ctx.cache["encode"] = (a, b)
    return ctx.cache["encode"]


def code_y_def(ctx) -> str:
    return ctx.code_y("df")


def cle_metrique(ctx) -> str:
    return ctx.metrique()["cle"]


def noms_mesures(ctx) -> list[str]:
    return ["mae", "rmse", "r2"] if ctx.regression else ["exactitude", cle_metrique(ctx)]


def code_mesures(ctx, y: str, p: str) -> str:
    """Code qui calcule le dictionnaire de mesures, tel que l'écrirait le joueur."""
    if ctx.regression:
        return (f"{{'mae': mean_absolute_error({y}, {p}), 'rmse': np.sqrt(mean_squared_error({y}, {p})), "
                f"'r2': r2_score({y}, {p})}}")
    moy = "" if ctx.tache.binaire else ", average='macro'"
    return f"{{'exactitude': accuracy_score({y}, {p}), {cle_metrique(ctx)!r}: f1_score({y}, {p}{moy})}}"


def import_mesures(ctx) -> str:
    if ctx.regression:
        return "from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score"
    return "from sklearn.metrics import accuracy_score, f1_score"


def consigne_mesures(ctx) -> str:
    if ctx.regression:
        return "`reponse = {'mae': …, 'rmse': …, 'r2': …}`, mesurés sur le **test**."
    moy = "" if ctx.tache.binaire else " (F1 moyenné par classe, `average='macro'`)"
    return f"`reponse = {{'exactitude': …, {cle_metrique(ctx)!r}: …}}`{moy}, mesurés sur le **test**."


def fournir_decoupage(ctx) -> dict:
    X_train, X_test, y_train, y_test = ctx.decoupage
    return {"X_train": (X_train, "variables du train (brutes)"), "X_test": (X_test, "variables du test (brutes)"),
            "y_train": (y_train, "cible du train"), "y_test": (y_test, "cible du test")}


def fournir_prepare(ctx) -> dict:
    p = ctx.prepare
    _, _, y_train, y_test = ctx.decoupage
    return {"X_train_prep": (p["X_train_prep"], "train préparé : imputé, one-hot (drop='first'), standardisé"),
            "X_test_prep": (p["X_test_prep"], "test préparé avec les paramètres appris sur le train"),
            "y_train": (y_train, "cible du train"), "y_test": (y_test, "cible du test")}


# ---------------------------------------------------------------------------
ROLES = ["Variable explicative", "Cible", "À écarter"]


class Roles(Mission):
    id, chapitre, titre = "s2.roles", S, "Qui sert à quoi ?"
    competences = ("prep.roles",)
    type = "decision"

    def attendu(self, ctx):
        res = {}
        for c in ctx.propre.columns:
            if c == ctx.cible:
                res[c] = "Cible"
            elif c in ctx.exclues:
                res[c] = "À écarter"
            elif c in ctx.colonnes:
                res[c] = "Variable explicative"
        return res

    def enonce(self, ctx):
        return ("Avant de modéliser, décidez du rôle de chaque colonne. Une colonne qui ne porte aucune "
                "information sur le phénomène (un numéro, un texte unique par ligne, une valeur constante), ou qui "
                "contient déjà la réponse, doit être écartée.\n\n"
                "Aidez-vous de `df.nunique()` et de ce que vous avez vu en semaine 1.")

    def formulaire(self, ctx, resultats=None):
        return [q_lignes("roles", "Rôle de chaque colonne", list(self.attendu(ctx)), ROLES)]

    def solution(self, ctx):
        return {"roles": self.attendu(ctx)}

    def fausse(self, ctx):
        return {"roles": {c: "Variable explicative" for c in self.attendu(ctx)}}

    def verifier_decision(self, ctx, reponses, resultats=None):
        donne = reponses.get("roles") or {}
        details, ok = [], True
        raisons = {p["colonne"]: p["raison"] for p in ctx.pieges}
        for c, bon in self.attendu(ctx).items():
            r = donne.get(c)
            juste = r == bon
            ok &= juste
            if juste:
                details.append(f"✓ `{c}` : {bon.lower()}" + (f" ({raisons[c]})" if c in raisons else ""))
            elif r is None:
                details.append(f"✗ `{c}` : pas de rôle choisi")
            else:
                details.append(f"✗ `{c}` : pas « {r} »")
        if ok:
            return Verdict.reussite(f"{len(ctx.colonnes)} variables explicatives retenues.", details,
                                    resultat={"explicatives": ctx.colonnes, "ecartees": ctx.exclues})
        return Verdict.echec("Certains rôles ne conviennent pas.", details)

    def bilan(self, ctx):
        if ctx.exclues:
            return ("Une colonne identifiant peut sembler prédictive sur le train (le modèle « apprend par cœur » "
                    "les numéros) et ne rien valoir sur de nouveaux clients. En cas de doute : est-ce que cette "
                    "information existera, avec le même sens, au moment de prédire ?")
        return ("Ici toutes les colonnes sont utilisables. La question à se poser pour chacune : cette information "
                "sera-t-elle connue au moment de prédire ? Sinon, c'est une fuite.")


# ---------------------------------------------------------------------------
class Decoupage(Mission):
    id, chapitre, titre = "s2.decoupage", S, "Mettre le test sous clé"
    competences = ("prep.decoupage",)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées"),
                "colonnes": (list(ctx.colonnes), "les variables explicatives retenues")}

    def enonce(self, ctx):
        y = code_y_def(ctx)
        strat = ("" if ctx.regression else
                 " Le découpage doit garder **la même proportion de chaque classe** dans les deux jeux.")
        return ("Le jeu de test sert à une seule chose : mesurer, à la fin, l'erreur sur des données que le modèle "
                "n'a jamais vues. On le met de côté **avant** toute préparation.\n\n"
                f"Construisez `X = df[colonnes]` et `y = {y}`, puis découpez-les : **20 % en test**, "
                f"graine **42**.{strat}")

    def consigne(self, ctx):
        return "`X_train`, `X_test`, `y_train`, `y_test`"

    def indices(self, ctx):
        s = "" if ctx.regression else ", stratify=y"
        return ["`train_test_split` (dans `sklearn.model_selection`) prend `test_size` et `random_state`"
                + ("" if ctx.regression else ", et `stratify` pour garder les proportions") + ".",
                f"`X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42{s})`"]

    def solution(self, ctx):
        s = "" if ctx.regression else ", stratify=y"
        return code("from sklearn.model_selection import train_test_split", "X = df[colonnes]",
                    f"y = {code_y_def(ctx)}",
                    f"X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42{s})")

    def fausse(self, ctx):
        return self.solution(ctx).replace("random_state=42", "random_state=0")

    def verifier(self, ctx, noyau):
        ref = ctx.decoupage
        noms = ["X_train", "X_test", "y_train", "y_test"]
        vals = {}
        for n in noms:
            v, err = lire_ou_echec(noyau, n)
            if err:
                return err
            vals[n] = v
        if not isinstance(vals["X_train"], pd.DataFrame):
            return Verdict.echec("`X_train` doit rester un DataFrame (gardez les noms de colonnes).")
        if len(vals["X_test"]) != len(ref[1]):
            return Verdict.echec(f"Le test a {len(vals['X_test'])} lignes au lieu de {len(ref[1])} : vérifiez `test_size`.")
        if [normaliser_texte(c) for c in vals["X_train"].columns] != [normaliser_texte(c) for c in ctx.colonnes]:
            return Verdict.echec("`X` doit contenir exactement les colonnes de `colonnes`, sans la cible.")
        if set(vals["X_test"].index) != set(ref[1].index):
            if not ctx.regression:
                return Verdict.echec("Ce ne sont pas les mêmes lignes de test que la référence. Avez-vous fixé "
                                     "`random_state=42` **et** stratifié sur `y` ?")
            return Verdict.echec("Ce ne sont pas les mêmes lignes de test que la référence : fixez `random_state=42`.")
        yt = vals["y_train"]
        if not isinstance(yt, pd.Series) or not np.array_equal(np.asarray(yt.loc[ref[2].index]), np.asarray(ref[2])):
            return Verdict.echec(f"`y_train` ne correspond pas à `{code_y_def(ctx)}` sur les lignes du train.")
        return Verdict.reussite(f"Train : {len(ref[0])} lignes ; test : {len(ref[1])} lignes, mis de côté.")

    def bilan(self, ctx):
        return ("La graine rend le découpage reproductible : un collègue qui relance le code obtient les mêmes "
                "chiffres. Dès maintenant, `X_test` ne sert plus qu'à la mesure finale : toute décision prise en le "
                "regardant rendrait la mesure trop optimiste.")


# ---------------------------------------------------------------------------
class Metriques(Mission):
    id, chapitre, titre = "s2.metriques", S, "Les métriques, à la main"
    competences = ("reg.metriques", "np.vectorisation")

    def competences_pour(self, ctx):
        return ("reg.metriques", "np.vectorisation") if ctx.regression else ("clf.metriques", "np.vectorisation")

    def enonce(self, ctx):
        if ctx.regression:
            return ("Le client comprendra une erreur en unités de la cible ; vous devez savoir exactement ce que "
                    "chaque métrique calcule. Écrivez, **avec NumPy uniquement**, trois fonctions qui prennent "
                    "deux tableaux (valeurs vraies, prédictions) :\n\n"
                    "- `mae(y, p)` : erreur absolue moyenne ;\n"
                    "- `rmse(y, p)` : racine de l'erreur quadratique moyenne ;\n"
                    "- `r2(y, p)` : 1 − (somme des carrés des erreurs) / (somme des carrés des écarts à la moyenne).")
        return ("Écrivez, **avec NumPy uniquement**, quatre fonctions pour une classification binaire (classes 0 et 1, "
                "la classe positive est 1). Elles prennent deux tableaux (valeurs vraies, prédictions) :\n\n"
                "- `exactitude(y, p)` : part de prédictions justes ;\n"
                "- `precision(y, p)` : parmi les prédits positifs, part de vrais positifs ;\n"
                "- `rappel(y, p)` : parmi les vrais positifs, part détectée ;\n"
                "- `f1(y, p)` : moyenne harmonique de la précision et du rappel.")

    def consigne(self, ctx):
        return "Les fonctions sont testées sur des cas tirés au hasard, contre scikit-learn."

    def cellule_initiale(self, ctx):
        if ctx.regression:
            return code("def mae(y, p):", "    y, p = np.asarray(y, float), np.asarray(p, float)", "    ...", "",
                        "def rmse(y, p):", "    ...", "", "def r2(y, p):", "    ...")
        return code("def exactitude(y, p):", "    y, p = np.asarray(y), np.asarray(p)", "    ...", "",
                    "def precision(y, p):", "    ...", "", "def rappel(y, p):", "    ...", "", "def f1(y, p):", "    ...")

    def indices(self, ctx):
        if ctx.regression:
            return ["Tout se fait en une ligne par fonction : `np.abs`, `np.mean`, `np.sqrt`, `np.sum`, sur `y - p`.",
                    "`mae` : `np.mean(np.abs(y - p))` ; `rmse` : `np.sqrt(np.mean((y - p) ** 2))` ; "
                    "`r2` : `1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)`"]
        return ["Comptez les vrais positifs avec un masque : `np.sum((y == 1) & (p == 1))`.",
                "`vp = np.sum((y == 1) & (p == 1))` ; précision = `vp / np.sum(p == 1)` ; rappel = `vp / np.sum(y == 1)` ; "
                "f1 = `2 * pr * ra / (pr + ra)`"]

    def solution(self, ctx):
        if ctx.regression:
            return code("def mae(y, p):", "    y, p = np.asarray(y, float), np.asarray(p, float)",
                        "    return np.mean(np.abs(y - p))", "",
                        "def rmse(y, p):", "    y, p = np.asarray(y, float), np.asarray(p, float)",
                        "    return np.sqrt(np.mean((y - p) ** 2))", "",
                        "def r2(y, p):", "    y, p = np.asarray(y, float), np.asarray(p, float)",
                        "    return 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)")
        return code("def exactitude(y, p):", "    y, p = np.asarray(y), np.asarray(p)", "    return np.mean(y == p)", "",
                    "def precision(y, p):", "    y, p = np.asarray(y), np.asarray(p)",
                    "    return np.sum((y == 1) & (p == 1)) / np.sum(p == 1)", "",
                    "def rappel(y, p):", "    y, p = np.asarray(y), np.asarray(p)",
                    "    return np.sum((y == 1) & (p == 1)) / np.sum(y == 1)", "",
                    "def f1(y, p):", "    pr, ra = precision(y, p), rappel(y, p)", "    return 2 * pr * ra / (pr + ra)")

    def fausse(self, ctx):
        s = self.solution(ctx)
        if ctx.regression:
            return s.replace("np.sqrt(np.mean((y - p) ** 2))", "np.mean((y - p) ** 2)")
        return s.replace("/ np.sum(p == 1)", "/ np.sum(y == 1)")

    def cas(self, ctx):
        rng = np.random.default_rng(3)
        if ctx.regression:
            res = []
            for n in (8, 50, 200):
                y = rng.normal(100, 30, n).round(2)
                res.append((y.tolist(), (y + rng.normal(0, 15, n)).round(2).tolist()))
            return res
        res = []
        for n in (10, 60, 300):
            y = rng.integers(0, 2, n)
            p = np.where(rng.random(n) < 0.75, y, 1 - y)
            p[0], y[0] = 1, 1  # au moins un vrai positif
            res.append((y.tolist(), p.tolist()))
        return res

    def verifier(self, ctx, noyau):
        from sklearn import metrics as M
        noms = ["mae", "rmse", "r2"] if ctx.regression else ["exactitude", "precision", "rappel", "f1"]
        refs = {"mae": M.mean_absolute_error, "rmse": lambda y, p: np.sqrt(M.mean_squared_error(y, p)),
                "r2": M.r2_score, "exactitude": M.accuracy_score, "precision": M.precision_score,
                "rappel": M.recall_score, "f1": M.f1_score}
        details, ok, premiere_erreur = [], True, None
        for nom in noms:
            if not fonction_definie(noyau, nom):
                details.append(f"✗ `{nom}` n'est pas définie")
                ok = False
                continue
            try:
                obtenus = noyau.evaluer(f"[float({nom}(np.array(a), np.array(b))) for a, b in CAS]", CAS=self.cas(ctx))
            except ObjetNonTransmis:
                raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
            except Exception as exc:
                erreur = erreur_de(exc)
                premiere_erreur = premiere_erreur or erreur
                details.append(f"✗ `{nom}` lève une erreur : {titre_erreur(erreur)}")
                ok = False
                continue
            attendus = [float(refs[nom](np.array(a), np.array(b))) for a, b in self.cas(ctx)]
            juste = all(o is not None and proche(o, a, 1e-6, 1e-9) for o, a in zip(obtenus, attendus))
            details.append(("✓ " if juste else "✗ ") + f"`{nom}`" + (" correcte" if juste else
                           " : résultat différent de scikit-learn"))
            ok &= juste
        if ok:
            return Verdict.reussite("Vos fonctions donnent les mêmes résultats que scikit-learn.", details)
        return Verdict.echec("Certaines fonctions ne calculent pas la bonne chose.", details, premiere_erreur)

    def bilan(self, ctx):
        if ctx.regression:
            return ("La MAE se lit directement en unités de la cible : c'est la métrique à donner au client. La RMSE "
                    "pénalise davantage les grosses erreurs : si elle est bien plus grande que la MAE, quelques cas "
                    "sont très mal prédits. Le R² compare au modèle qui prédirait toujours la moyenne.")
        return ("Précision : « quand le modèle dit oui, a-t-il raison ? ». Rappel : « parmi les vrais oui, combien "
                "en trouve-t-il ? ». Le F1 les équilibre. Quand la classe positive est rare, l'exactitude peut être "
                "excellente pour un modèle qui ne trouve aucun positif.")


# ---------------------------------------------------------------------------
class Imputation(Mission):
    id, chapitre, titre = "s2.imputation", S, "Boucher les trous sans tricher"
    competences = ("prep.imputation", "pipe.fuite")

    def colonnes_trouees(self, ctx):
        X_train, X_test, _, _ = ctx.decoupage
        return [c for c in ctx.colonnes if X_train[c].isna().any() or X_test[c].isna().any()]

    def disponible(self, ctx):
        return None if self.colonnes_trouees(ctx) else "aucune variable explicative n'a de valeur manquante"

    def fournies(self, ctx):
        X_train, X_test, _, _ = ctx.decoupage
        return {"X_train": (X_train, "variables du train, avec leurs trous"),
                "X_test": (X_test, "variables du test, avec leurs trous"),
                "colonnes_num": (list(ctx.num), "variables numériques"),
                "colonnes_cat": (list(ctx.cat), "variables catégorielles")}

    def enonce(self, ctx):
        trous = ", ".join(f"`{c}`" for c in self.colonnes_trouees(ctx))
        return (f"Des valeurs manquent dans {trous}. Stratégie retenue :\n\n"
                "- variables numériques : la **médiane** ;\n"
                "- variables catégorielles : la **modalité la plus fréquente**.\n\n"
                "Point crucial : ces valeurs de remplacement doivent être **calculées sur le train uniquement**, "
                "puis appliquées au train et au test.")

    def consigne(self, ctx):
        return "`X_train_imp`, `X_test_imp` : copies sans valeur manquante."

    def indices(self, ctx):
        return ["Calculez les valeurs de remplacement sur `X_train` (`median()`, `mode()[0]`), puis `fillna` sur "
                "chacun des deux jeux. Ou `SimpleImputer`, en appelant `fit` sur le train seulement.",
                "`X_train_imp, X_test_imp = X_train.copy(), X_test.copy()` ; pour chaque colonne numérique `c` : "
                "`m = X_train[c].median()`, puis `X_train_imp[c] = X_train_imp[c].fillna(m)` et pareil pour "
                "`X_test_imp`. Pour les catégorielles, `m = X_train[c].mode()[0]`."]

    def solution(self, ctx):
        return code("X_train_imp, X_test_imp = X_train.copy(), X_test.copy()",
                    "for c in colonnes_num:", "    m = X_train[c].median()",
                    "    X_train_imp[c] = X_train_imp[c].fillna(m)", "    X_test_imp[c] = X_test_imp[c].fillna(m)",
                    "for c in colonnes_cat:", "    m = X_train[c].mode()[0]",
                    "    X_train_imp[c] = X_train_imp[c].fillna(m)", "    X_test_imp[c] = X_test_imp[c].fillna(m)")

    def fausse(self, ctx):
        return code("X_train_imp = X_train.fillna(X_train.median(numeric_only=True))",
                    "X_test_imp = X_test.fillna(X_test.median(numeric_only=True))",
                    "for c in colonnes_cat:", "    X_train_imp[c] = X_train_imp[c].fillna(X_train[c].mode()[0])",
                    "    X_test_imp[c] = X_test_imp[c].fillna(X_test[c].mode()[0])")

    def verifier(self, ctx, noyau):
        a, err = lire_ou_echec(noyau, "X_train_imp")
        if err:
            return err
        b, err = lire_ou_echec(noyau, "X_test_imp")
        if err:
            return err
        ref_a, ref_b = ref_impute(ctx)
        X_train, X_test, _, _ = ctx.decoupage
        for nom, v, ref in (("X_train_imp", a, ref_a), ("X_test_imp", b, ref_b)):
            if not isinstance(v, pd.DataFrame) or v.shape != ref.shape:
                return Verdict.echec(f"`{nom}` doit être un DataFrame de forme {ref.shape} (mêmes lignes, mêmes colonnes).")
            if v[ctx.colonnes].isna().any().any():
                return Verdict.echec(f"`{nom}` contient encore des valeurs manquantes.")
        for c in self.colonnes_trouees(ctx):
            trous = X_test[c].isna()
            if not trous.any():
                continue
            mis = b.loc[trous[trous].index, c]
            attendu = ref_b.loc[trous[trous].index, c]
            if c in ctx.num:
                juste = np.allclose(mis.astype(float), attendu.astype(float))
                med_test = X_test[c].median()
                if not juste and np.allclose(mis.astype(float), med_test):
                    return Verdict.echec(f"Dans `X_test_imp`, les trous de `{c}` sont remplis avec la médiane **du "
                                         "test**. C'est une fuite : le test doit être traité avec ce qu'on a appris "
                                         "sur le train, comme le seraient de nouveaux clients.")
            else:
                juste = (mis.astype(str) == attendu.astype(str)).all()
            if not juste:
                return Verdict.echec(f"Les valeurs mises dans les trous de `{c}` (test) ne sont pas celles apprises sur le train.")
        for c in ctx.colonnes:
            if c in ctx.num and not np.allclose(a[c].astype(float), ref_a[c].astype(float)):
                return Verdict.echec(f"`X_train_imp[{c!r}]` n'a pas les valeurs attendues.")
        return Verdict.reussite("Imputation apprise sur le train, appliquée aux deux jeux.")

    def bilan(self, ctx):
        return ("Un nouveau client arrive seul : on ne connaît pas « la médiane du test ». Tout ce qui s'apprend "
                "(médiane, moyenne, écart-type, liste des catégories) s'apprend sur le train. En semaine 3, le "
                "`Pipeline` garantira cette règle automatiquement, même en validation croisée.")


# ---------------------------------------------------------------------------
class Encodage(Mission):
    id, chapitre, titre = "s2.encodage", S, "Des catégories aux nombres"
    competences = ("prep.encodage",)

    def disponible(self, ctx):
        return None if ctx.cat else "aucune variable catégorielle"

    def fournies(self, ctx):
        tr, te = ref_impute(ctx)
        return {"X_train_imp": (tr, "train imputé"), "X_test_imp": (te, "test imputé"),
                "colonnes_num": (list(ctx.num), "variables numériques"),
                "colonnes_cat": (list(ctx.cat), "variables catégorielles")}

    def enonce(self, ctx):
        cats = ", ".join(f"`{c}`" for c in ctx.cat)
        return (f"Un modèle linéaire ne sait multiplier que des nombres. Encodez {cats} en **one-hot** (une colonne "
                "0/1 par modalité), en gardant les variables numériques telles quelles.\n\n"
                "L'encodeur apprend la liste des modalités **sur le train** ; une modalité inconnue dans le test ne "
                "doit pas faire planter le code. Le train et le test doivent finir avec **exactement les mêmes "
                "colonnes**.")

    def consigne(self, ctx):
        return "`X_train_enc`, `X_test_enc` : uniquement des nombres, mêmes colonnes dans les deux jeux."

    def indices(self, ctx):
        return ["`OneHotEncoder(handle_unknown='ignore', sparse_output=False)` : `fit` sur le train, `transform` "
                "sur les deux. `get_feature_names_out()` donne les noms des nouvelles colonnes.",
                "`enc = OneHotEncoder(handle_unknown='ignore', sparse_output=False).fit(X_train_imp[colonnes_cat])` ; "
                "puis `pd.concat([X_train_imp[colonnes_num], pd.DataFrame(enc.transform(X_train_imp[colonnes_cat]), "
                "index=X_train_imp.index, columns=enc.get_feature_names_out())], axis=1)`, et de même pour le test."]

    def solution(self, ctx):
        return code("from sklearn.preprocessing import OneHotEncoder",
                    "enc = OneHotEncoder(handle_unknown='ignore', sparse_output=False).fit(X_train_imp[colonnes_cat])",
                    "def encoder(X):",
                    "    oh = pd.DataFrame(enc.transform(X[colonnes_cat]), index=X.index, columns=enc.get_feature_names_out())",
                    "    return pd.concat([X[colonnes_num], oh], axis=1)",
                    "X_train_enc, X_test_enc = encoder(X_train_imp), encoder(X_test_imp)")

    def fausse(self, ctx):
        return code("X_train_enc = X_train_imp.copy()", "X_test_enc = X_test_imp.copy()",
                    "for c in colonnes_cat:",
                    "    codes = {m: i for i, m in enumerate(sorted(X_train_imp[c].unique()))}",
                    "    X_train_enc[c] = X_train_enc[c].map(codes)", "    X_test_enc[c] = X_test_enc[c].map(codes).fillna(-1)")

    def verifier(self, ctx, noyau):
        a, err = lire_ou_echec(noyau, "X_train_enc")
        if err:
            return err
        b, err = lire_ou_echec(noyau, "X_test_enc")
        if err:
            return err
        tr, te = ref_impute(ctx)
        try:
            A, B = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        except (TypeError, ValueError):
            return Verdict.echec("Il reste du texte : toutes les colonnes doivent être numériques.")
        if A.ndim != 2 or A.shape[0] != len(tr) or B.shape[0] != len(te):
            return Verdict.echec("Le nombre de lignes a changé : l'encodage ne doit ni ajouter ni retirer de lignes.")
        if A.shape[1] != B.shape[1]:
            return Verdict.echec(f"Le train a {A.shape[1]} colonnes et le test {B.shape[1]} : le modèle ne pourra "
                                 "pas prédire. Encodez le test avec l'encodeur appris sur le train.")
        k = [tr[c].nunique() for c in ctx.cat]
        possibles = {len(ctx.num) + sum(k), len(ctx.num) + sum(x - 1 for x in k)}
        if A.shape[1] not in possibles:
            if A.shape[1] == len(ctx.num) + len(ctx.cat):
                return Verdict.echec("Une seule colonne par variable catégorielle : c'est un encodage par numéros "
                                     "(label encoding). Il invente un ordre entre les modalités ; il faut le one-hot.")
            return Verdict.echec(f"{A.shape[1]} colonnes : on en attend {' ou '.join(map(str, sorted(possibles)))} "
                                 "(variables numériques + une colonne par modalité, éventuellement moins une).")
        if np.isnan(A).any() or np.isnan(B).any():
            return Verdict.echec("Il reste des valeurs manquantes.")
        return Verdict.reussite(f"{A.shape[1]} colonnes numériques, identiques dans le train et le test.")

    def bilan(self, ctx):
        return ("Numéroter les modalités (0, 1, 2…) ferait croire au modèle que la modalité 2 vaut « deux fois » la "
                "1. Le one-hot évite cet ordre inventé. Avec `drop='first'`, on retire une colonne par variable : "
                "la modalité retirée devient la référence, et les coefficients se lisent par rapport à elle.")


# ---------------------------------------------------------------------------
class Echelle(Mission):
    id, chapitre, titre = "s2.echelle", S, "Mettre les variables à la même échelle"
    competences = ("prep.echelle", "pipe.fuite")

    def fournies(self, ctx):
        a, b = ref_encode(ctx)
        return {"X_train_enc": (a, "train imputé et encodé"), "X_test_enc": (b, "test imputé et encodé"),
                "colonnes_num": (list(ctx.num), "variables numériques d'origine")}

    def disponible(self, ctx):
        return None if ctx.num else "aucune variable numérique"

    def enonce(self, ctx):
        return ("Ridge et Lasso pénalisent la taille des coefficients : sans mise à l'échelle, une variable "
                "exprimée en grandes unités serait favorisée. Standardisez **les variables numériques d'origine** "
                "(`colonnes_num`) avec `StandardScaler`, appris sur le train. Les colonnes one-hot restent des 0/1.")

    def consigne(self, ctx):
        return "`X_train_sc`, `X_test_sc` : mêmes colonnes que `X_train_enc`, numériques standardisées."

    def indices(self, ctx):
        return ["`fit` sur `X_train_enc[colonnes_num]`, puis `transform` sur le train **et** le test.",
                "`sc = StandardScaler().fit(X_train_enc[colonnes_num])` ; `X_train_sc = X_train_enc.copy()` ; "
                "`X_train_sc[colonnes_num] = sc.transform(X_train_enc[colonnes_num])` ; idem pour le test."]

    def solution(self, ctx):
        return code("from sklearn.preprocessing import StandardScaler",
                    "sc = StandardScaler().fit(X_train_enc[colonnes_num])",
                    "X_train_sc, X_test_sc = X_train_enc.copy(), X_test_enc.copy()",
                    "X_train_sc[colonnes_num] = sc.transform(X_train_enc[colonnes_num])",
                    "X_test_sc[colonnes_num] = sc.transform(X_test_enc[colonnes_num])")

    def fausse(self, ctx):
        return code("from sklearn.preprocessing import StandardScaler",
                    "X_train_sc, X_test_sc = X_train_enc.copy(), X_test_enc.copy()",
                    "X_train_sc[colonnes_num] = StandardScaler().fit_transform(X_train_enc[colonnes_num])",
                    "X_test_sc[colonnes_num] = StandardScaler().fit_transform(X_test_enc[colonnes_num])")

    def verifier(self, ctx, noyau):
        a, err = lire_ou_echec(noyau, "X_train_sc")
        if err:
            return err
        b, err = lire_ou_echec(noyau, "X_test_sc")
        if err:
            return err
        A0, B0 = ref_encode(ctx)
        sc = StandardScaler().fit(A0[ctx.num])
        A, B = A0.copy(), B0.copy()
        A[ctx.num], B[ctx.num] = sc.transform(A0[ctx.num]), sc.transform(B0[ctx.num])
        r = comparer_tableau(a, A.to_numpy(float), "`X_train_sc`", rel=1e-5, abs_=1e-7)
        if not r.ok:
            try:
                ta = np.asarray(a, float)
                if ta.shape == A.shape and np.allclose(ta, StandardScaler().fit_transform(A0), atol=1e-7):
                    return Verdict.echec("Vous avez aussi standardisé les colonnes one-hot : seules les variables "
                                         "numériques d'origine doivent l'être.")
            except (TypeError, ValueError):
                pass
            return r
        r = comparer_tableau(b, B.to_numpy(float), "`X_test_sc`", rel=1e-5, abs_=1e-7)
        if not r.ok:
            try:
                tb = np.asarray(b, float)
                C = B0.copy()
                C[ctx.num] = StandardScaler().fit_transform(B0[ctx.num])
                if tb.shape == C.shape and np.allclose(tb, C.to_numpy(float), atol=1e-7):
                    return Verdict.echec("Le test est standardisé avec **sa propre** moyenne et son propre écart-type "
                                         "(`fit_transform` sur le test). Il faut réutiliser ceux du train : "
                                         "`transform` seulement.")
            except (TypeError, ValueError):
                pass
            return r
        moy_test = float(np.abs(B[ctx.num].mean()).max())
        return Verdict.reussite("Mise à l'échelle apprise sur le train.",
                                [f"✓ moyennes du test proches de 0 sans y être exactement (écart max {moy_test:.3f}) : normal"])

    def bilan(self, ctx):
        return ("Les moyennes du test ne valent pas exactement 0 : c'est le signe que l'échelle vient du train. "
                "Un test parfaitement centré trahirait une fuite.")


# ---------------------------------------------------------------------------
class Naif(Mission):
    id, chapitre, titre = "s2.naif", S, "Le modèle qui ne sait rien"
    competences = ("pipe.baseline",)

    def fournies(self, ctx):
        return fournir_decoupage(ctx)

    def modele(self, ctx):
        return DummyRegressor(strategy="mean") if ctx.regression else DummyClassifier(strategy="most_frequent")

    def code_modele(self, ctx):
        return "DummyRegressor(strategy='mean')" if ctx.regression else "DummyClassifier(strategy='most_frequent')"

    def attendu(self, ctx):
        X_train, X_test, y_train, y_test = ctx.decoupage
        m = self.modele(ctx).fit(X_train, y_train)
        return ctx.mesures(y_test, m.predict(X_test))

    def enonce(self, ctx):
        quoi = ("prédit toujours **la moyenne du train**" if ctx.regression
                else "prédit toujours **la classe la plus fréquente du train**")
        return (f"Avant d'annoncer qu'un modèle est bon, il faut un point de comparaison : le modèle naïf, qui {quoi}. "
                "Tout modèle sérieux doit faire nettement mieux.\n\nMesurez-le sur le test.")

    def consigne(self, ctx):
        return consigne_mesures(ctx)

    def indices(self, ctx):
        return [f"`sklearn.dummy` contient `{self.code_modele(ctx).split('(')[0]}`. Il s'entraîne comme un vrai modèle.",
                f"`m = {self.code_modele(ctx)}.fit(X_train, y_train)` ; `pred = m.predict(X_test)` ; puis les métriques."]

    def solution(self, ctx):
        imp = "from sklearn.dummy import DummyRegressor" if ctx.regression else "from sklearn.dummy import DummyClassifier"
        return code(imp, import_mesures(ctx), f"m = {self.code_modele(ctx)}.fit(X_train, y_train)",
                    "pred = m.predict(X_test)", f"reponse = {code_mesures(ctx, 'y_test', 'pred')}")

    def fausse(self, ctx):
        if not ctx.regression:  # erreur plausible : un naïf « au hasard » au lieu de la classe majoritaire
            return self.solution(ctx).replace("strategy='most_frequent'", "strategy='uniform', random_state=0")
        return self.solution(ctx).replace("pred = m.predict(X_test)", "pred = m.predict(X_train)").replace(
            "(y_test, pred", "(y_train, pred")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx))
        if r.ok:
            r.message = "Voilà le plancher : chaque modèle sera comparé à ces chiffres."
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        if ctx.regression:
            return (f"Le naïf se trompe en moyenne de {fmt(a['mae'])} et son R² est proche de 0 (un peu négatif, "
                    "car la moyenne vient du train, pas du test). Un R² de 0,8 ailleurs ne veut rien dire sans ce repère.")
        return (f"Le naïf obtient {fmt(100 * a['exactitude'], 1)} % d'exactitude sans rien comprendre aux données : "
                f"c'est le niveau à battre. Son F1 de {fmt(a[cle_metrique(ctx)], 2)} montre ce que l'exactitude cache.")


# ---------------------------------------------------------------------------
class Baseline(Mission):
    id, chapitre, titre = "s2.baseline", S, "Le premier vrai modèle"
    competences = ("reg.multiple", "reg.metriques")

    def competences_pour(self, ctx):
        return ("reg.multiple", "reg.metriques") if ctx.regression else ("clf.logistique", "clf.metriques")

    def fournies(self, ctx):
        return fournir_prepare(ctx)

    def enonce(self, ctx):
        nom = "une **régression linéaire**" if ctx.regression else "une **régression logistique** (`max_iter=2000`)"
        return (f"Les données sont prêtes. Entraînez {nom} sur le train préparé, rangez-la dans `modele`, et "
                "mesurez-la sur le test.")

    def consigne(self, ctx):
        return "`modele` (entraîné) ; " + consigne_mesures(ctx)

    def indices(self, ctx):
        return [f"`{ctx.code_modele_lineaire()}` ; `fit(X_train_prep, y_train)` ; `predict(X_test_prep)`.",
                f"`modele = {ctx.code_modele_lineaire()}.fit(X_train_prep, y_train)` ; `pred = modele.predict(X_test_prep)` ; "
                f"`reponse = {code_mesures(ctx, 'y_test', 'pred')}`"]

    def solution(self, ctx):
        imp = ("from sklearn.linear_model import LinearRegression" if ctx.regression
               else "from sklearn.linear_model import LogisticRegression")
        return code(imp, import_mesures(ctx), f"modele = {ctx.code_modele_lineaire()}.fit(X_train_prep, y_train)",
                    "pred = modele.predict(X_test_prep)", f"reponse = {code_mesures(ctx, 'y_test', 'pred')}")

    def fausse(self, ctx):
        if not ctx.regression:  # erreur plausible : les mesures viennent d'une copie, `modele` n'est pas entraîné
            return self.solution(ctx).replace(
                f"modele = {ctx.code_modele_lineaire()}.fit(X_train_prep, y_train)",
                f"modele = {ctx.code_modele_lineaire()}\ncopie = {ctx.code_modele_lineaire()}.fit(X_train_prep, y_train)"
            ).replace("pred = modele.predict", "pred = copie.predict")
        return self.solution(ctx).replace("pred = modele.predict(X_test_prep)", "pred = modele.predict(X_train_prep)").replace(
            "(y_test, pred", "(y_train, pred")

    def verifier(self, ctx, noyau):
        err = objet_absent(noyau, "modele")
        if err:
            return err
        if not noyau.evaluer("hasattr(modele, 'coef_')"):  # le modèle reste dans le noyau (R-NO-11)
            return Verdict.echec("`modele` doit être le modèle linéaire **entraîné** (après `fit`).")
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        attendu = ctx.baseline["test"]
        entr = ctx.baseline["train"]
        memes = all(proche(entr[k], attendu[k], 1e-3) for k in entr)
        if not memes and isinstance(v, dict) and all(proche(nombre(v.get(k)) or 0, entr[k], 1e-3) for k in entr if k in v):
            return Verdict.echec("Ces chiffres sont ceux du **train** : le modèle a déjà vu ces lignes, ils sont "
                                 "trop optimistes. Mesurez sur le test.")
        r = comparer_dict_nombres(v, attendu, rel=2e-3)
        if r.ok:
            n = ctx.metrique()
            r.message = f"{n['nom']} sur le test : {fmt(attendu[n['cle']], 3)}."
        return r

    def bilan(self, ctx):
        a = ctx.baseline["test"]
        naif = Naif().attendu(ctx)
        if ctx.regression:
            gain = (naif["mae"] - a["mae"]) / naif["mae"]
            return (f"L'erreur moyenne passe de {fmt(naif['mae'])} (naïf) à {fmt(a['mae'])} : {fmt(100 * gain, 0)} % "
                    f"de moins. R² = {fmt(a['r2'], 3)}. C'est la référence de la suite : chaque amélioration se "
                    "mesurera contre ce modèle.")
        cle = cle_metrique(ctx)
        return (f"F1 : {fmt(naif[cle], 2)} pour le naïf, {fmt(a[cle], 2)} pour la régression logistique. "
                "C'est la référence de la suite.")


# ---------------------------------------------------------------------------
class Coefficients(Mission):
    id, chapitre, titre = "s2.coefficients", S, "Lire les coefficients"
    competences = ("reg.coefficients",)

    def fournies(self, ctx):
        return {"modele": (ctx.baseline["modele"], "le modèle linéaire entraîné"),
                "noms_variables": (ctx.prepare["noms"], "noms des colonnes de X_train_prep, dans l'ordre")}

    def coefs(self, ctx) -> pd.Series:
        m = ctx.baseline["modele"]
        c = np.atleast_2d(m.coef_)
        ligne = 0
        if not ctx.regression and not ctx.tache.binaire:
            ligne = list(m.classes_).index(classe_reference(ctx))
        return pd.Series(c[ligne], index=ctx.prepare["noms"])

    def enonce(self, ctx):
        quoi = "" if ctx.regression or ctx.tache.binaire else f" (ligne de la classe `{classe_reference(ctx)}` dans `coef_`)"
        return ("Le client veut comprendre ce qui fait varier la prédiction. Les variables numériques étant "
                "standardisées, leurs coefficients sont comparables entre eux.\n\n"
                f"Construisez la Series `coefs` (nom de variable → coefficient){quoi}, et trouvez la variable dont "
                "le coefficient est **le plus grand en valeur absolue**.")

    def consigne(self, ctx):
        return "`coefs` : Series ; `reponse` : nom de la variable ; `effet` : son coefficient (avec son signe)."

    def ligne_code(self, ctx):
        if ctx.regression:
            return "modele.coef_"
        if ctx.tache.binaire:
            return "modele.coef_[0]"
        return f"modele.coef_[list(modele.classes_).index({classe_reference(ctx)!r})]"

    def indices(self, ctx):
        return ["`modele.coef_` contient les coefficients dans l'ordre des colonnes.",
                f"`coefs = pd.Series({self.ligne_code(ctx)}, index=noms_variables)` ; "
                "`reponse = coefs.abs().idxmax()` ; `effet = coefs[reponse]`"]

    def solution(self, ctx):
        return code(f"coefs = pd.Series({self.ligne_code(ctx)}, index=noms_variables)",
                    "reponse = coefs.abs().idxmax()", "effet = coefs[reponse]")

    def fausse(self, ctx):
        return code(f"coefs = pd.Series({self.ligne_code(ctx)}, index=noms_variables)",
                    "reponse = coefs.abs().idxmin()", "effet = coefs[reponse]")

    def verifier(self, ctx, noyau):
        c, err = lire_ou_echec(noyau, "coefs")
        if err:
            return err
        a = self.coefs(ctx)
        r = comparer_series(c, a, "`coefs`", rel=1e-4)
        if not r.ok:
            return r
        rep, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        best = a.abs().idxmax()
        if isinstance(rep, str) and normaliser_texte(rep) == normaliser_texte(a.idxmax()) and best != a.idxmax():
            return Verdict.echec("C'est le plus grand coefficient **positif**. Un coefficient très négatif pèse "
                                 "autant : comparez les valeurs absolues.")
        r = comparer_texte(rep, best, "la variable")
        if not r.ok:
            return r
        e, err = lire_ou_echec(noyau, "effet")
        if err:
            return err
        r = comparer_nombre(e, float(a[best]), "`effet`", rel=1e-4)
        if r.ok:
            r.message = f"`{best}` : coefficient {fmt(float(a[best]), 3)}."
            r.resultat = {"variable": best, "effet": float(a[best])}
        return r

    def bilan(self, ctx):
        a = self.coefs(ctx)
        best = a.abs().idxmax()
        if best in ctx.num:
            ecart = ctx.decoupage[0][best].std()
            lecture = (f"une hausse d'un écart-type de `{best}` (≈ {fmt(ecart)}) " +
                       (f"change la prédiction de {fmt(float(a[best]))}" if ctx.regression else
                        f"multiplie les chances (odds) par {fmt(float(np.exp(a[best])))}") +
                       ", **les autres variables restant égales**")
        else:
            lecture = (f"être dans la modalité `{best}` plutôt que dans la modalité de référence " +
                       (f"change la prédiction de {fmt(float(a[best]))}" if ctx.regression else
                        f"multiplie les chances (odds) par {fmt(float(np.exp(a[best])))}") +
                       ", **les autres variables restant égales**")
        return (f"Lecture pour le client : {lecture}. Un coefficient mesure une association dans les données, pas "
                "une cause.")


# ---------------------------------------------------------------------------
class Surapprentissage(Mission):
    id, chapitre, titre = "s2.surapprentissage", S, "Apprendre ou réciter ?"
    competences = ("pipe.surapprentissage", "clf.arbres")

    def fournies(self, ctx):
        return fournir_prepare(ctx)

    def attendu(self, ctx):
        p = ctx.prepare
        X_train, X_test, y_train, y_test = ctx.decoupage
        cle = ctx.metrique()["cle"]
        arbre = (DecisionTreeRegressor(random_state=42) if ctx.regression
                 else DecisionTreeClassifier(random_state=42)).fit(p["X_train_prep"], y_train)
        return {
            "lineaire_train": ctx.baseline["train"][cle], "lineaire_test": ctx.baseline["test"][cle],
            "arbre_train": ctx.mesures(y_train, arbre.predict(p["X_train_prep"]))[cle],
            "arbre_test": ctx.mesures(y_test, arbre.predict(p["X_test_prep"]))[cle],
        }

    def enonce(self, ctx):
        n = ctx.metrique()["nom"]
        arbre = "DecisionTreeRegressor" if ctx.regression else "DecisionTreeClassifier"
        return ("Un modèle peut « réciter » le train au lieu d'apprendre une règle générale. Le signe : un score "
                "excellent sur le train et nettement moins bon sur le test.\n\n"
                f"Comparez la {('régression linéaire' if ctx.regression else 'régression logistique')} et un "
                f"**arbre de décision sans limite de profondeur** (`{arbre}(random_state=42)`) : mesurez la "
                f"**{n}** de chacun sur le train et sur le test.")

    def consigne(self, ctx):
        return "`reponse = {'lineaire_train': …, 'lineaire_test': …, 'arbre_train': …, 'arbre_test': …}`"

    def code_metrique(self, ctx, y, p):
        if ctx.regression:
            return f"mean_absolute_error({y}, {p})"
        return f"f1_score({y}, {p}{'' if ctx.tache.binaire else ', average=' + repr('macro')})"

    def indices(self, ctx):
        return ["Entraînez les deux modèles sur `X_train_prep`, puis prédisez sur `X_train_prep` et `X_test_prep`.",
                "Pour chaque modèle `m` : `{'..._train': metrique(y_train, m.predict(X_train_prep)), "
                "'..._test': metrique(y_test, m.predict(X_test_prep))}`."]

    def solution(self, ctx):
        arbre = "DecisionTreeRegressor" if ctx.regression else "DecisionTreeClassifier"
        lin = "LinearRegression" if ctx.regression else "LogisticRegression"
        met = "mean_absolute_error" if ctx.regression else "f1_score"
        f = lambda y, p: self.code_metrique(ctx, y, p)
        return code(f"from sklearn.tree import {arbre}", f"from sklearn.linear_model import {lin}",
                    f"from sklearn.metrics import {met}",
                    f"lin = {ctx.code_modele_lineaire()}.fit(X_train_prep, y_train)",
                    f"arbre = {arbre}(random_state=42).fit(X_train_prep, y_train)",
                    "reponse = {",
                    f"    'lineaire_train': {f('y_train', 'lin.predict(X_train_prep)')},",
                    f"    'lineaire_test': {f('y_test', 'lin.predict(X_test_prep)')},",
                    f"    'arbre_train': {f('y_train', 'arbre.predict(X_train_prep)')},",
                    f"    'arbre_test': {f('y_test', 'arbre.predict(X_test_prep)')},", "}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("(random_state=42)", "(max_depth=3, random_state=42)")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            r.message = "Regardez l'écart entre train et test pour chaque modèle."
            r.resultat = self.attendu(ctx)
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        n = ctx.metrique()["nom"]
        return (f"L'arbre sans limite atteint {fmt(a['arbre_train'], 3)} de {n} sur le train : il a appris chaque "
                f"ligne par cœur. Sur le test : {fmt(a['arbre_test'], 3)}. La régression, plus simple, a un écart "
                f"train/test bien plus faible ({fmt(a['lineaire_train'], 3)} contre {fmt(a['lineaire_test'], 3)}). "
                "Limiter la profondeur, ou moyenner beaucoup d'arbres (forêt aléatoire, semaine 3), corrige cela.")


# ---------------------------------------------------------------------------
def segments_erreur(ctx):
    """Erreur (MAE) ou exactitude par modalité, sur le test, pour les groupes d'au moins 10 lignes."""
    X_train, X_test, y_train, y_test = ctx.decoupage
    pred = ctx.baseline["pred_test"]
    res = []
    for c in ctx.cat:
        for mod, idx in X_test.groupby(c).groups.items():
            if len(idx) < 10:
                continue
            if ctx.regression:
                val = float(np.abs(y_test.loc[idx] - pred.loc[idx]).mean())
            else:
                val = float((y_test.loc[idx] == pred.loc[idx]).mean())
            res.append((c, mod, val, len(idx)))
    return sorted(res, key=lambda r: -r[2] if ctx.regression else r[2])


class Erreurs(Mission):
    id, chapitre, titre = "s2.erreurs", S, "Là où le modèle se trompe"
    competences = ("reg.residus", "pd.groupby")

    def fournies(self, ctx):
        X_train, X_test, y_train, y_test = ctx.decoupage
        d = {"X_test": (X_test, "variables du test (brutes, lisibles)"), "y_test": (y_test, "cible du test"),
             "pred_test": (ctx.baseline["pred_test"], "prédictions du modèle de base sur le test")}
        if not ctx.regression:
            proba = ctx.baseline["modele"].predict_proba(ctx.prepare["X_test_prep"]).max(axis=1)
            d["confiance"] = (pd.Series(proba, index=X_test.index), "probabilité donnée à la classe prédite")
        return d

    def top5(self, ctx):
        X_train, X_test, y_train, y_test = ctx.decoupage
        pred = ctx.baseline["pred_test"]
        if ctx.regression:
            return list((y_test - pred).abs().nlargest(5).index)
        conf = pd.Series(ctx.baseline["modele"].predict_proba(ctx.prepare["X_test_prep"]).max(axis=1), index=X_test.index)
        return list(conf[pred != y_test].nlargest(5).index)

    def enonce(self, ctx):
        if ctx.regression:
            a = "les **5 lignes du test où l'erreur absolue est la plus grande** (leurs index)"
        else:
            a = ("les **5 erreurs les plus sûres d'elles** : lignes mal classées où `confiance` est la plus haute "
                 "(leurs index)")
        seg = ""
        if ctx.cat:
            crit = "l'erreur absolue moyenne est la plus forte" if ctx.regression else "l'exactitude est la plus basse"
            seg = (f"\n2. le **segment** (variable catégorielle, modalité) où {crit}, parmi les groupes d'au moins "
                   "10 lignes du test.")
        return ("Le brief demande une analyse des erreurs : où le modèle se trompe-t-il, et sur qui ?\n\n"
                f"Trouvez :\n\n1. {a} ;{seg}")

    def consigne(self, ctx):
        s = " ; `segment = (variable, modalite)`" if ctx.cat else ""
        return "`reponse` : liste de 5 index" + s + "."

    def indices(self, ctx):
        if ctx.regression:
            a = "`erreurs = (y_test - pred_test).abs()` ; `reponse = list(erreurs.nlargest(5).index)`"
        else:
            a = "`fausses = pred_test != y_test` ; `reponse = list(confiance[fausses].nlargest(5).index)`"
        b = ""
        if ctx.cat:
            b = (" Pour les segments : pour chaque variable `c`, `erreurs.groupby(X_test[c]).agg(['mean', 'size'])`"
                 if ctx.regression else
                 " Pour les segments : `(pred_test == y_test).groupby(X_test[c]).agg(['mean', 'size'])`")
        return ["`nlargest(5)` sur une Series donne les 5 plus grandes valeurs, avec leur index." + b, a]

    def solution(self, ctx):
        if ctx.regression:
            lignes = ["erreurs = (y_test - pred_test).abs()", "reponse = list(erreurs.nlargest(5).index)"]
            mesure, choix = "erreurs", "max"
        else:
            lignes = ["fausses = pred_test != y_test", "reponse = list(confiance[fausses].nlargest(5).index)",
                      "justes = (pred_test == y_test)"]
            mesure, choix = "justes", "min"
        if ctx.cat:
            lignes += ["candidats = []",
                       f"for c in {liste_code(ctx.cat)}:",
                       f"    t = {mesure}.groupby(X_test[c]).agg(['mean', 'size'])",
                       "    t = t[t['size'] >= 10]",
                       "    candidats += [(t.loc[m, 'mean'], c, m) for m in t.index]",
                       f"_, var, mod = {choix}(candidats)", "segment = (var, mod)"]
        return code(*lignes)

    def fausse(self, ctx):
        if ctx.regression:
            return code("erreurs = (y_test - pred_test).abs()", "reponse = list(erreurs.nsmallest(5).index)",
                        "segment = ('?', '?')")
        return code("reponse = list(confiance.nlargest(5).index)", "segment = ('?', '?')")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        attendu = self.top5(ctx)
        try:
            ok = {str(x) for x in v} == {str(x) for x in attendu}
        except TypeError:
            ok = False
        if not ok:
            return Verdict.echec("Ce ne sont pas les bonnes lignes"
                                 + (" : triez l'erreur **absolue** (une sous-estimation compte autant qu'une surestimation)."
                                    if ctx.regression else " : ne gardez que les lignes mal classées, triées par confiance."))
        res = {"pires": [str(x) for x in attendu]}
        if ctx.cat:
            s, err = lire_ou_echec(noyau, "segment")
            if err:
                return err
            segs = segments_erreur(ctx)
            if segs:
                var, mod, val, n = segs[0]
                if not isinstance(s, (tuple, list)) or len(s) != 2 or normaliser_texte(s[0]) != normaliser_texte(var) \
                        or normaliser_texte(s[1]) != normaliser_texte(mod):
                    return Verdict.echec("Les 5 lignes sont justes, mais pas le segment. Comparez toutes les modalités "
                                         "de toutes les variables catégorielles (groupes d'au moins 10 lignes).")
                res["segment"] = {"variable": var, "modalite": str(mod), "valeur": val, "taille": n}
        return Verdict.reussite("Analyse d'erreurs juste.", resultat=res)

    def bilan(self, ctx):
        segs = segments_erreur(ctx)
        txt = "Regardez ces 5 lignes dans `X_test` : ont-elles un point commun ? "
        if segs:
            var, mod, val, n = segs[0]
            mesure = (f"erreur moyenne de {fmt(val)}" if ctx.regression else f"exactitude de {fmt(100 * val, 1)} %")
            txt += (f"Le segment `{var} = {mod}` ({n} lignes) a une {mesure} : c'est là que le modèle est le moins "
                    "fiable, et c'est une limite à annoncer au client.")
        return txt


# ---------------------------------------------------------------------------
class GraphResidus(Mission):
    id, chapitre, titre = "s2.residus", S, "Le graphique des résidus"
    competences = ("reg.residus", "eda.storytelling")

    def disponible(self, ctx):
        return None if ctx.regression else "réservée à la régression (voir la mission annexe)"

    def fournies(self, ctx):
        _, _, _, y_test = ctx.decoupage
        return {"y_test": (y_test, "cible du test"), "pred_test": (ctx.baseline["pred_test"], "prédictions du test")}

    def enonce(self, ctx):
        return ("Les résidus (réel − prédit) disent si le modèle se trompe **au hasard** ou **de façon "
                "systématique**. Une figure à deux graphiques :\n\n"
                "1. un **nuage de points** des résidus en fonction de la prédiction, avec une **ligne horizontale "
                "à 0** ;\n2. un **histogramme** des résidus.\n\nTitres et axes nommés.")

    def consigne(self, ctx):
        return "Exécutez la cellule de la figure, puis soumettez."

    def indices(self, ctx):
        return ["`residus = y_test - pred_test` ; `axes[0].scatter(...)`, `axes[0].axhline(0)`, `axes[1].hist(...)`.",
                "N'oubliez pas `set(title=..., xlabel=..., ylabel=...)` sur les deux axes."]

    def solution(self, ctx):
        return code("residus = y_test - pred_test", "fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))",
                    "axes[0].scatter(pred_test, residus, s=12, alpha=0.6)", "axes[0].axhline(0, color='black', lw=1)",
                    "axes[0].set(title='Résidus selon la prédiction', xlabel='Prédiction', ylabel='Résidu (réel - prédit)')",
                    "axes[1].hist(residus, bins=40)",
                    "axes[1].set(title='Distribution des résidus', xlabel='Résidu', ylabel='Effectif')",
                    "plt.tight_layout()")

    def fausse(self, ctx):
        return code("residus = y_test - pred_test", "fig, ax = plt.subplots()", "ax.scatter(pred_test, residus)")

    def verifier(self, ctx, noyau):
        axes = _axes_utiles(noyau.figures())
        if not axes:
            return Verdict.echec("Aucune figure trouvée : exécutez la cellule, puis soumettez.")
        nuage = [a for a in axes if "PathCollection" in a["types_collections"]]
        hist = [a for a in axes if a["barres"] >= 5]
        details = [("✓ " if nuage else "✗ ") + "nuage des résidus", ("✓ " if hist else "✗ ") + "histogramme"]
        ligne = any(a["lignes"] >= 1 for a in nuage)
        details.append(("✓ " if ligne else "✗ ") + "ligne de référence à 0")
        sans = [a for a in nuage + hist if not _etiquetes(a)]
        details.append(("✓ " if not sans else "✗ ") + "titres et axes nommés")
        if nuage and hist and ligne and not sans:
            return Verdict.reussite("Figure des résidus complète.", details)
        return Verdict.echec("La figure ne répond pas encore à la demande.", details)

    def bilan(self, ctx):
        return ("Si les points forment une courbe ou un « entonnoir » (dispersion qui grandit avec la prédiction), "
                "le modèle se trompe de façon structurée : relation non linéaire, interaction manquante, ou variance "
                "non constante (hétéroscédasticité, à tester en semaine 3).")


class Confusion(Mission):
    id, chapitre, titre = "s2.confusion", S, "La matrice de confusion"
    competences = ("clf.confusion", "clf.metriques")

    def disponible(self, ctx):
        return None if not ctx.regression else "réservée à la classification (voir la mission annexe)"

    def fournies(self, ctx):
        _, _, _, y_test = ctx.decoupage
        return {"y_test": (y_test, "cible du test"), "pred_test": (ctx.baseline["pred_test"], "prédictions du test")}

    def enonce(self, ctx):
        return ("La matrice de confusion croise les classes réelles (lignes) et prédites (colonnes). Calculez-la "
                "avec scikit-learn, puis dites quelle classe réelle est **le plus souvent manquée** (la plus faible "
                "part de bonnes prédictions dans sa ligne).")

    def consigne(self, ctx):
        return "`matrice` : le tableau de `confusion_matrix(y_test, pred_test)` ; `reponse` : la classe la plus manquée."

    def attendu(self, ctx):
        from sklearn.metrics import confusion_matrix
        _, _, _, y_test = ctx.decoupage
        pred = ctx.baseline["pred_test"]
        labels = sorted(pd.unique(pd.concat([y_test, pred])), key=str)
        mat = confusion_matrix(y_test, pred, labels=labels)
        rappel = mat.diagonal() / mat.sum(axis=1)
        return mat, labels[int(np.argmin(rappel))]

    def indices(self, ctx):
        return ["`from sklearn.metrics import confusion_matrix`. La part de bonnes prédictions de chaque ligne est "
                "la diagonale divisée par la somme de la ligne.",
                "`matrice = confusion_matrix(y_test, pred_test)` ; `rappels = matrice.diagonal() / matrice.sum(axis=1)` ; "
                "`reponse = sorted(y_test.unique())[rappels.argmin()]`"]

    def solution(self, ctx):
        return code("from sklearn.metrics import confusion_matrix", "matrice = confusion_matrix(y_test, pred_test)",
                    "rappels = matrice.diagonal() / matrice.sum(axis=1)",
                    "reponse = sorted(pd.unique(pd.concat([y_test, pred_test])), key=str)[rappels.argmin()]")

    def fausse(self, ctx):
        return code("from sklearn.metrics import confusion_matrix", "matrice = confusion_matrix(pred_test, y_test)",
                    "reponse = None")

    def verifier(self, ctx, noyau):
        m, err = lire_ou_echec(noyau, "matrice")
        if err:
            return err
        mat, pire = self.attendu(ctx)
        r = comparer_tableau(m, mat.astype(float), "`matrice`")
        if not r.ok:
            try:
                if np.array_equal(np.asarray(m), mat.T):
                    return Verdict.echec("La matrice est transposée : `confusion_matrix(y_vrai, y_predit)`, vraies "
                                         "valeurs en premier.")
            except (TypeError, ValueError):
                pass
            return r
        rep, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        if normaliser_texte(rep) != normaliser_texte(pire):
            return Verdict.echec("La matrice est juste, mais ce n'est pas la classe la plus manquée.")
        return Verdict.reussite(f"La classe {pire} est la plus souvent manquée.", resultat={"pire": str(pire)})

    def bilan(self, ctx):
        mat, pire = self.attendu(ctx)
        return ("Chaque case hors diagonale est un type d'erreur, avec un coût métier différent : rater un cas "
                "positif (faux négatif) n'a pas le même prix qu'une fausse alerte (faux positif). C'est au client de "
                "dire lequel coûte le plus.")


# ---------------------------------------------------------------------------
class Regularisation(Mission):
    id, chapitre, titre = "s2.regularisation", S, "Ridge, Lasso : premier essai"
    competences = ("reg.regularisation",)

    def competences_pour(self, ctx):
        return ("reg.regularisation",) if ctx.regression else ("clf.logistique", "reg.regularisation")

    def fournies(self, ctx):
        return fournir_prepare(ctx)

    def modeles(self, ctx):
        if ctx.regression:
            return {"lineaire": LinearRegression(), "ridge": Ridge(alpha=1.0), "lasso": Lasso(alpha=1.0, max_iter=10000)}
        return {"l2": LogisticRegression(max_iter=2000),
                "l1": LogisticRegression(penalty="l1", solver="saga", max_iter=5000, random_state=42),
                "l2_forte": LogisticRegression(C=0.01, max_iter=2000)}

    def code_modeles(self, ctx):
        if ctx.regression:
            return ("{'lineaire': LinearRegression(), 'ridge': Ridge(alpha=1.0), "
                    "'lasso': Lasso(alpha=1.0, max_iter=10000)}")
        return ("{'l2': LogisticRegression(max_iter=2000), "
                "'l1': LogisticRegression(penalty='l1', solver='saga', max_iter=5000, random_state=42), "
                "'l2_forte': LogisticRegression(C=0.01, max_iter=2000)}")

    def attendu(self, ctx):
        X_train, X_test, y_train, y_test = ctx.decoupage
        p = ctx.prepare
        lignes, zeros = {}, {}
        for nom, m in self.modeles(ctx).items():
            m.fit(p["X_train_prep"], y_train)
            lignes[nom] = ctx.mesures(y_test, m.predict(p["X_test_prep"]))
            zeros[nom] = int(np.sum(np.isclose(np.atleast_2d(m.coef_), 0)))
        return pd.DataFrame(lignes).T, zeros

    def enonce(self, ctx):
        if ctx.regression:
            return ("Le brief propose de comparer, sans réglage poussé, la régression linéaire à ses versions "
                    "régularisées : **Ridge** (pénalité L2) et **Lasso** (pénalité L1, qui peut mettre des "
                    "coefficients à zéro). Valeur par défaut : `alpha=1.0`.\n\n"
                    "Construisez un tableau comparatif sur le test, et comptez les coefficients que Lasso a mis à zéro.")
        return ("La régression logistique est déjà régularisée (L2, `C=1`). Comparez trois versions : L2 par défaut, "
                "**L1** (qui peut mettre des coefficients à zéro) et **L2 forte** (`C=0.01` : plus `C` est petit, "
                "plus la pénalité est forte). Tableau comparatif sur le test, et nombre de coefficients à zéro en L1.")

    def consigne(self, ctx):
        cles = list(self.modeles(ctx))
        cols = noms_mesures(ctx)
        nul = "lasso" if ctx.regression else "l1"
        return (f"`tableau` : DataFrame, index {cles}, colonnes {cols} ; `zeros` : nombre de coefficients nuls de "
                f"« {nul} ».")

    def indices(self, ctx):
        return ["Une boucle sur un dictionnaire de modèles ; chaque tour ajoute une ligne de mesures ; "
                "`pd.DataFrame(lignes).T` met les modèles en lignes.",
                f"`modeles = {self.code_modeles(ctx)}` ; pour chaque nom, `fit`, `predict`, mesures ; "
                "`zeros = int(np.sum(np.isclose(modele.coef_, 0)))`."]

    def solution(self, ctx):
        imp = ("from sklearn.linear_model import LinearRegression, Ridge, Lasso" if ctx.regression
               else "from sklearn.linear_model import LogisticRegression")
        nul = "lasso" if ctx.regression else "l1"
        return code(imp, import_mesures(ctx), f"modeles = {self.code_modeles(ctx)}", "lignes = {}",
                    "for nom, m in modeles.items():", "    m.fit(X_train_prep, y_train)",
                    "    pred = m.predict(X_test_prep)", f"    lignes[nom] = {code_mesures(ctx, 'y_test', 'pred')}",
                    "tableau = pd.DataFrame(lignes).T",
                    f"zeros = int(np.sum(np.isclose(modeles[{nul!r}].coef_, 0)))")

    def fausse(self, ctx):
        s = self.solution(ctx)
        if ctx.regression:
            return s.replace("Ridge(alpha=1.0)", "Ridge(alpha=50.0)")
        return s.replace(", 'l2_forte': LogisticRegression(C=0.01, max_iter=2000)", "")

    def verifier(self, ctx, noyau):
        t, err = lire_ou_echec(noyau, "tableau")
        if err:
            return err
        attendu, zeros = self.attendu(ctx)
        if not isinstance(t, pd.DataFrame):
            return Verdict.echec("`tableau` doit être un DataFrame (modèles en lignes, mesures en colonnes).")
        if set(map(normaliser_texte, t.index)) != set(attendu.index) and set(map(normaliser_texte, t.columns)) == set(attendu.index):
            t = t.T
        t = t.rename(index=normaliser_texte, columns=normaliser_texte)
        if set(t.index) != set(attendu.index) or not set(attendu.columns) <= set(t.columns):
            return Verdict.echec(f"`tableau` doit avoir pour lignes {list(attendu.index)} et pour colonnes {list(attendu.columns)}.")
        faux = [f"{i}/{c}" for i in attendu.index for c in attendu.columns
                if not proche(float(t.loc[i, c]), float(attendu.loc[i, c]), 2e-3, 1e-6)]
        if faux:
            return Verdict.echec(f"Valeurs différentes de la référence pour : {', '.join(faux)}. Vérifiez les "
                                 "réglages (alpha, C) et que vous mesurez sur le test.")
        nul = "lasso" if ctx.regression else "l1"
        z, err = lire_ou_echec(noyau, "zeros")
        if err:
            return err
        r = comparer_nombre(z, zeros[nul], "`zeros`", rel=0, abs_=0.5)
        if r.ok:
            r.message = "Comparatif juste."
            r.resultat = {"tableau": attendu.round(5).to_dict(), "zeros": zeros[nul]}
        return r

    def bilan(self, ctx):
        attendu, zeros = self.attendu(ctx)
        n = ctx.metrique()
        col = n["cle"] if n["cle"] in attendu.columns else attendu.columns[0]
        etendue = attendu[col].max() - attendu[col].min()
        return (f"Écart entre les modèles sur la {n['nom']} : {fmt(etendue, 4)}. "
                "Avec beaucoup plus de lignes que de variables, la régularisation change souvent peu de chose : "
                "elle sert surtout quand les variables sont nombreuses ou très corrélées. Pour trancher, il faudra "
                "régler la pénalité par validation croisée, et comparer l'écart au bruit (semaine 3).")


# ---------------------------------------------------------------------------
def candidats_variables(ctx):
    """Variables simples à essayer : carrés, produits, numérique × modalité, sur les variables les plus liées."""
    X_train = ctx.decoupage[0]
    tete = [v for v in ctx.liens_numeriques().index if v in ctx.num][:4] or ctx.num[:4]
    res = []
    for a in tete:
        if X_train[a].nunique() > 3:
            res.append((f"{a}²", f"X[{a!r}] ** 2"))
    for a, b in itertools.combinations(tete, 2):
        res.append((f"{a} × {b}", f"X[{a!r}] * X[{b!r}]"))
    for c in ctx.cat[:3]:
        for m in X_train[c].value_counts().index[:6]:
            for a in tete:
                res.append((f"{a} × ({c} = {m})", f"X[{a!r}] * (X[{c!r}] == {m!r})"))
    return res[:60]


def score_cv(ctx, X: pd.DataFrame, y) -> float:
    num = [c for c in X.columns if c not in ctx.cat]
    prep = ctx.preparation(num=num, cat=ctx.cat)
    pipe = Pipeline([("prep", prep), ("modele", ctx.modele_lineaire())])
    s = cross_val_score(pipe, X, y, cv=ctx.plis(), scoring=ctx.metrique()["scoring"])
    return float(-s.mean() if ctx.metrique()["plus_petit"] else s.mean())


def gain(ctx, base: float, nouveau: float) -> float:
    """Gain relatif, positif si mieux."""
    if ctx.metrique()["plus_petit"]:
        return (base - nouveau) / base
    return (nouveau - base) / abs(base)


def recherche_variables(ctx) -> dict:
    """Meilleure variable simple, cherchée vite sur la matrice déjà préparée (sert à fixer l'objectif)."""
    if "variables" not in ctx.cache:
        _, _, y_train, _ = ctx.decoupage
        X_imp, _ = ref_impute(ctx)
        B = ctx.prepare["X_train_prep"].to_numpy(float)
        sc = ctx.metrique()["scoring"]

        def cv(M):
            s = cross_val_score(ctx.modele_lineaire(), M, y_train, cv=ctx.plis(), scoring=sc)
            return float(-s.mean() if ctx.metrique()["plus_petit"] else s.mean())

        base = cv(B)
        meilleur = (0.0, None, None)
        for nom, expr in candidats_variables(ctx):
            v = eval(expr, {"X": X_imp, "np": np}).astype(float).to_numpy()
            if v.std() == 0:
                continue
            g = gain(ctx, base, cv(np.column_stack([B, (v - v.mean()) / v.std()])))
            if g > meilleur[0]:
                meilleur = (g, nom, expr)
        X_train = ctx.decoupage[0]
        base_reelle = score_cv(ctx, X_train, y_train)
        reel = 0.0
        if meilleur[2]:
            X = X_train.copy()
            X["_nouvelle"] = eval(meilleur[2], {"X": X_train, "np": np}).astype(float)
            reel = gain(ctx, base_reelle, score_cv(ctx, X, y_train))
        # l'objectif vient du gain mesuré avec le vrai pipeline, pas de la recherche rapide
        ctx.cache["variables"] = {"base": base_reelle, "gain": reel, "nom": meilleur[1], "expr": meilleur[2],
                                  "seuil": round(max(0.5 * reel, 0.003), 4)}
    return ctx.cache["variables"]


class Variables(Mission):
    id, chapitre, titre = "s2.variables", S, "Inventer la bonne variable"
    competences = ("prep.features", "reg.polynome")

    def disponible(self, ctx):
        r = recherche_variables(ctx)
        if r["gain"] < 0.006:
            return "aucune variable simple (carré, produit) n'améliore nettement le modèle sur ce fichier"
        return None

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        return {"X_train": (X_train, "variables du train (brutes)"), "y_train": (y_train, "cible du train"),
                "colonnes_num": (list(ctx.num), "variables numériques"),
                "colonnes_cat": (list(ctx.cat), "variables catégorielles")}

    def enonce(self, ctx):
        r = recherche_variables(ctx)
        n = ctx.metrique()["nom"]
        return ("Un modèle linéaire additionne des effets ; il ne voit ni une courbe, ni un effet qui n'existe que "
                "dans un groupe. On peut l'aider en lui donnant de nouvelles variables : un carré (`age²`), un "
                "produit de deux variables (une **interaction**), ou une variable multipliée par l'indicatrice d'une "
                "modalité.\n\n"
                "Écrivez une fonction `ajouter_variables(X)` qui renvoie une copie de `X` avec une ou plusieurs "
                f"colonnes en plus. Le jeu mesure la {n} en validation croisée (5 plis, sur le train) avec et sans "
                f"vos variables. **Objectif : au moins {fmt(100 * r['seuil'], 1)} % d'amélioration.**\n\n"
                "Les tableaux croisés et graphiques de la semaine 1 sont vos meilleurs guides.")

    def consigne(self, ctx):
        return "`ajouter_variables(X)` : renvoie un DataFrame avec les colonnes de `X` et vos nouvelles colonnes numériques."

    def cellule_initiale(self, ctx):
        return code("def ajouter_variables(X):", "    X = X.copy()", "    # X['nouvelle'] = ...", "    return X")

    def indices(self, ctx):
        r = recherche_variables(ctx)
        return ["Cherchez un effet qui change selon un groupe : dans le tableau croisé de la semaine 1, l'écart "
                "entre tranches était-il le même sur chaque ligne ? Une indicatrice s'écrit `(X['col'] == 'modalite')`.",
                f"Essayez la variable « {r['nom']} » : `X['nouvelle'] = {r['expr']}`."]

    def solution(self, ctx):
        r = recherche_variables(ctx)
        return code("def ajouter_variables(X):", "    X = X.copy()", f"    X['nouvelle'] = ({r['expr']}).astype(float)",
                    "    return X")

    def fausse(self, ctx):
        return code("def ajouter_variables(X):", "    return X.copy()")

    def verifier(self, ctx, noyau):
        if not fonction_definie(noyau, "ajouter_variables"):
            return Verdict.echec("La fonction `ajouter_variables` n'est pas définie.")
        X_train, _, y_train, _ = ctx.decoupage
        try:
            X = noyau.evaluer("ajouter_variables(X_essai.copy())", X_essai=X_train)
        except ObjetNonTransmis:
            raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
        except Exception as exc:
            return Verdict.echec("La fonction lève une erreur.", erreur=erreur_de(exc))
        if not isinstance(X, pd.DataFrame) or len(X) != len(X_train):
            return Verdict.echec("La fonction doit renvoyer un DataFrame avec les mêmes lignes que `X`.")
        manquantes = [c for c in X_train.columns if c not in X.columns]
        if manquantes:
            return Verdict.echec(f"Gardez les colonnes d'origine (manquantes : {', '.join(manquantes)}).")
        nouvelles = [c for c in X.columns if c not in X_train.columns]
        if not nouvelles:
            return Verdict.echec("La fonction n'ajoute aucune colonne.")
        non_num = [c for c in nouvelles if not pd.api.types.is_numeric_dtype(X[c])]
        if non_num:
            return Verdict.echec(f"Les nouvelles colonnes doivent être numériques ({', '.join(non_num)} ne l'est pas : "
                                 "`.astype(float)`).")
        if ctx.cible in X.columns or (ctx.tache.derivee_de and ctx.tache.derivee_de in X.columns):
            return Verdict.echec("La cible ne doit pas entrer dans les variables.")
        r = recherche_variables(ctx)
        try:
            score = score_cv(ctx, X, y_train)
        except Exception as exc:
            return Verdict.echec("Le modèle ne s'entraîne pas avec vos variables.", erreur=erreur_de(exc))
        g = gain(ctx, r["base"], score)
        n = ctx.metrique()["nom"]
        detail = [f"{n} en validation croisée : {fmt(r['base'], 4)} sans, {fmt(score, 4)} avec ({'+' if g >= 0 else ''}{fmt(100 * g, 1)} %)"]
        if g >= r["seuil"]:
            return Verdict.reussite(f"Amélioration de {fmt(100 * g, 1)} % : objectif atteint.", detail,
                                    resultat={"gain": g, "variables": nouvelles, "score": score, "base": r["base"]})
        return Verdict.echec(f"Amélioration de {fmt(100 * g, 1)} % : il faut au moins {fmt(100 * r['seuil'], 1)} %.", detail)

    def bilan(self, ctx):
        r = recherche_variables(ctx)
        return (f"La meilleure variable simple trouvée par le jeu est « {r['nom']} » ({fmt(100 * r['gain'], 1)} % "
                "de mieux). Une bonne variable vient d'une observation (graphique, tableau croisé), pas d'un essai "
                "au hasard : c'est ce qui permet de la justifier devant le client.")


# ---------------------------------------------------------------------------
class VIF(Mission):
    id, chapitre, titre = "s2.vif", S, "Des variables qui disent la même chose"
    competences = ("reg.multicolinearite",)

    def disponible(self, ctx):
        return None if len(ctx.num) >= 2 else "il faut au moins deux variables numériques"

    def fournies(self, ctx):
        tr, _ = ref_impute(ctx)
        return {"X_train_imp": (tr, "train imputé"), "colonnes_num": (list(ctx.num), "variables numériques")}

    def attendu(self, ctx) -> pd.Series:
        import statsmodels.api as sm
        from statsmodels.stats.outliers_influence import variance_inflation_factor
        tr, _ = ref_impute(ctx)
        X = sm.add_constant(tr[ctx.num].astype(float))
        return pd.Series({c: variance_inflation_factor(X.values, i) for i, c in enumerate(X.columns) if c != "const"})

    def enonce(self, ctx):
        return ("Quand deux variables sont très corrélées, le modèle ne sait pas à laquelle attribuer l'effet : "
                "ses coefficients deviennent instables et impossibles à interpréter. Le **VIF** (facteur "
                "d'inflation de la variance) le mesure : au-delà de 5 à 10, c'est un problème.\n\n"
                "Calculez le VIF de chaque variable numérique de `X_train_imp` avec `statsmodels`, en ajoutant une "
                "constante au tableau (`sm.add_constant`) comme le fait la régression. La constante n'est pas une "
                "variable : elle ne doit pas figurer dans le résultat.")

    def consigne(self, ctx):
        return "`reponse` : Series variable → VIF (sans la constante)."

    def indices(self, ctx):
        return ["`from statsmodels.stats.outliers_influence import variance_inflation_factor` ; il prend le tableau "
                "complet (`.values`) et l'indice de la colonne.",
                "`Xc = sm.add_constant(X_train_imp[colonnes_num].astype(float))` ; "
                "`reponse = pd.Series({c: variance_inflation_factor(Xc.values, i) for i, c in enumerate(Xc.columns) if c != 'const'})`"]

    def solution(self, ctx):
        return code("import statsmodels.api as sm",
                    "from statsmodels.stats.outliers_influence import variance_inflation_factor",
                    "Xc = sm.add_constant(X_train_imp[colonnes_num].astype(float))",
                    "reponse = pd.Series({c: variance_inflation_factor(Xc.values, i) for i, c in enumerate(Xc.columns) if c != 'const'})")

    def fausse(self, ctx):
        return code("import statsmodels.api as sm",
                    "from statsmodels.stats.outliers_influence import variance_inflation_factor",
                    "Xc = sm.add_constant(X_train_imp[colonnes_num].astype(float))",
                    "reponse = pd.Series({c: variance_inflation_factor(Xc.values, i) for i, c in enumerate(Xc.columns)})")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_series(v, self.attendu(ctx), "votre Series", rel=1e-4)
        if not r.ok and "const" in r.message:
            r.message = "Retirez la constante (`const`) du résultat : ce n'est pas une variable du modèle."
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"VIF maximal : {fmt(float(a.max()), 2)} (`{a.idxmax()}`)."
            r.resultat = {k: float(x) for k, x in a.items()}
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        hauts = a[a > 5]
        if len(hauts):
            return (f"{', '.join(f'`{c}`' for c in hauts.index)} dépasse{'nt' if len(hauts) > 1 else ''} 5. Pistes : "
                    "garder une seule variable du groupe, les combiner, ou utiliser Ridge, qui stabilise les "
                    "coefficients de variables corrélées.")
        return ("Tous les VIF sont sous 5 : les coefficients peuvent être interprétés sans crainte de ce côté. "
                "C'est une vérification à faire avant de présenter des coefficients au client.")


# ---------------------------------------------------------------------------
class CibleLog(Mission):
    id, chapitre, titre = "s2.log", S, "Et si l'on prédisait le logarithme ?"
    competences = ("reg.multiple", "eda.descriptif")

    def disponible(self, ctx):
        if not ctx.regression:
            return "réservée à la régression"
        if ctx.propre[ctx.cible].min() <= -1:
            return "la cible a des valeurs négatives : le logarithme ne s'applique pas"
        return None

    def fournies(self, ctx):
        return fournir_prepare(ctx)

    def attendu(self, ctx):
        from sklearn.compose import TransformedTargetRegressor
        _, _, y_train, y_test = ctx.decoupage
        p = ctx.prepare
        m = TransformedTargetRegressor(LinearRegression(), func=np.log1p, inverse_func=np.expm1)
        m.fit(p["X_train_prep"], y_train)
        return ctx.mesures(y_test, m.predict(p["X_test_prep"]))

    def enonce(self, ctx):
        return ("Piste du brief : quand la cible est très asymétrique, prédire son logarithme peut aider. "
                "Testez-la : entraînez une régression linéaire sur `log1p(y)`, puis **revenez aux unités d'origine** "
                "(`expm1`) avant de mesurer. `TransformedTargetRegressor` fait les deux pour vous.\n\n"
                "Les mesures doivent être en unités de la cible : c'est ce que le client paie.")

    def consigne(self, ctx):
        return consigne_mesures(ctx)

    def indices(self, ctx):
        return ["`from sklearn.compose import TransformedTargetRegressor` ; paramètres `regressor`, `func`, "
                "`inverse_func`.",
                "`m = TransformedTargetRegressor(LinearRegression(), func=np.log1p, inverse_func=np.expm1)` ; "
                "`fit(X_train_prep, y_train)` ; `pred = m.predict(X_test_prep)` ; mesures sur `y_test`."]

    def solution(self, ctx):
        return code("from sklearn.compose import TransformedTargetRegressor",
                    "from sklearn.linear_model import LinearRegression", import_mesures(ctx),
                    "m = TransformedTargetRegressor(LinearRegression(), func=np.log1p, inverse_func=np.expm1)",
                    "m.fit(X_train_prep, y_train)", "pred = m.predict(X_test_prep)",
                    f"reponse = {code_mesures(ctx, 'y_test', 'pred')}")

    def fausse(self, ctx):
        return code("from sklearn.linear_model import LinearRegression", import_mesures(ctx),
                    "m = LinearRegression().fit(X_train_prep, np.log1p(y_train))", "pred = m.predict(X_test_prep)",
                    f"reponse = {code_mesures(ctx, 'np.log1p(y_test)', 'pred')}")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        if isinstance(v, dict) and nombre(v.get("mae")) is not None and nombre(v.get("mae")) < 0.05 * a["mae"]:
            return Verdict.echec("Ces erreurs sont minuscules : elles sont mesurées en **logarithme**. Revenez aux "
                                 "unités d'origine avant de mesurer.")
        r = comparer_dict_nombres(v, a, rel=2e-3)
        if r.ok:
            r.resultat = a
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        b = ctx.baseline["test"]
        mieux = a["mae"] < b["mae"]
        return (f"MAE : {fmt(a['mae'])} avec le logarithme, {fmt(b['mae'])} sans. "
                + ("Le logarithme aide ici : à garder comme piste." if mieux else
                   "Le logarithme dégrade le résultat : la transformation aide la forme de la distribution, pas "
                   "forcément l'erreur en unités métier. Piste écartée, et c'est un résultat à présenter.")
                + " Retenez surtout : une erreur se mesure toujours dans l'unité du client.")


# ---------------------------------------------------------------------------
class Soutenance2(Mission):
    id, chapitre, titre = "s2.soutenance", S, "Soutenance n° 2 : le premier modèle"
    competences = ("metier.vulgarisation", "pipe.fuite", "reg.coefficients")
    type = "decision"
    demandeur = "jury"

    def enonce(self, ctx):
        return ("Fin de la deuxième semaine. Le jury veut comprendre votre préparation et ce que vaut votre premier "
                "modèle, en mots simples. Il faut **au moins 4 bonnes réponses sur 5**.")

    def questions(self, ctx):
        qs = []
        n = ctx.metrique()
        a = ctx.baseline["test"]
        naif = Naif().attendu(ctx)
        cle = n["cle"]
        unite = "en unités de la cible" if ctx.regression else "entre 0 et 1"
        qs.append((q_nombre("metrique", f"« Quelle est la {n['nom']} de votre modèle de base sur le test ? »",
                            aide=f"{unite}, à 2 % près"), a[cle]))
        g = gain(ctx, naif[cle], a[cle]) if naif[cle] else 0
        bon = f"{fmt(100 * g, 0)} %"
        leurres = [f"{fmt(100 * x, 0)} %" for x in (g / 2, min(g * 1.6, 0.99) if g > 0 else 0.5)]
        if ctx.regression:
            q = "« De combien votre modèle réduit-il l'erreur moyenne par rapport au modèle naïf ? »"
        else:
            q = "« De combien votre modèle améliore-t-il le F1 par rapport au modèle naïf ? » (en relatif)"
            if not naif[cle]:
                q = None
        if q:
            opts = sorted({bon, *leurres}, key=lambda s: float(s.replace(" %", "").replace(",", ".").replace(" ", "")))
            qs.append((q_choix("gain", q, opts), bon))
        qs.append((q_choix("fuite", "« Pourquoi n'avez-vous pas standardisé les données avant de les découper ? »",
                           ["Le test aurait influencé la moyenne et l'écart-type appris : la mesure finale serait "
                            "trop optimiste",
                            "Parce que StandardScaler ne fonctionne que sur de petits tableaux",
                            "Pour gagner du temps de calcul"]),
                   "Le test aurait influencé la moyenne et l'écart-type appris : la mesure finale serait trop optimiste"))
        coefs = Coefficients().coefs(ctx)
        best = coefs.abs().idxmax()
        qs.append((q_choix("coef", f"« Votre plus gros coefficient est celui de `{best}`. Qu'en conclut-on ? »",
                           [f"`{best}` est la variable la plus associée à la prédiction, les autres variables restant égales",
                            f"`{best}` cause la variation de la cible",
                            f"`{best}` explique à elle seule la plus grande partie du R²"]),
                   f"`{best}` est la variable la plus associée à la prédiction, les autres variables restant égales"))
        segs = segments_erreur(ctx)
        if len(segs) >= 3:
            vrai = f"{segs[0][0]} = {segs[0][1]}"
            autres = [f"{s[0]} = {s[1]}" for s in segs[-2:]]
            opts = sorted({vrai, *autres})
            qs.append((q_choix("segment", "« Sur quels clients votre modèle est-il le moins fiable ? »", opts), vrai))
        else:
            qs.append((q_choix("surapp", "« Votre score sur le train est meilleur que sur le test. Est-ce grave ? »",
                               ["Un petit écart est normal ; un grand écart signale un modèle qui récite le train",
                                "Oui, toujours : il faut un score identique",
                                "Non, seul le score du train compte"]),
                       "Un petit écart est normal ; un grand écart signale un modèle qui récite le train"))
        return qs[:5]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: (next(o for o in q["options"] if o != bon) if q["type"] == "choix" else -1)
                for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=4)

    def bilan(self, ctx):
        return ("Un chiffre sans point de comparaison (le naïf) et sans unité ne convainc personne. Et un "
                "coefficient se présente comme une association, jamais comme une cause.")


MISSIONS = [Roles(), Decoupage(), Metriques(), Imputation(), Encodage(), Echelle(), Naif(), Baseline(),
            Coefficients(), Surapprentissage(), Erreurs(), GraphResidus(), Confusion(), Regularisation(), Variables(),
            VIF(), CibleLog(), Soutenance2()]
