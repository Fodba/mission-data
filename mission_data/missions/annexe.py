"""Approfondissement : classification (005, 007 §4) et régression (006) au-delà du brief.

Sur un fichier dont la cible est numérique, la classification se joue sur la tâche annexe
(« cible au-dessus du 80e centile ») ; sur un fichier dont la cible est une classe, la
régression se joue sur une variable numérique. Les missions binaires (déséquilibre, ROC)
utilisent la tâche principale quand c'est elle qui est une classification binaire.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score, recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures
from sklearn.tree import DecisionTreeClassifier

from ..verif import Verdict, comparer_dict_nombres, comparer_series, comparer_texte, nombre
from .base import Mission, code, lire_ou_echec
from .outils import fmt

S = "annexe"


@dataclass
class Jeu:
    """Une tâche prête à jouer : données découpées et colonnes."""
    tache: object
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series
    num: list
    cat: list
    annexe: bool  # True si c'est la tâche annexe (dérivée), False si la principale

    def fournies(self, ctx, extra=None) -> dict:
        d = {"X_train": (self.X_train, "variables du train (brutes)"), "X_test": (self.X_test, "variables du test"),
             "y_train": (self.y_train, f"cible du train : `{self.tache.cible}`"), "y_test": (self.y_test, "cible du test"),
             "preparation": (ctx.preparation(num=self.num, cat=self.cat), "ColumnTransformer de préparation, non entraîné")}
        d.update(extra or {})
        return d


def jeu_classification(ctx) -> Jeu | None:
    if not ctx.regression:
        X_train, X_test, y_train, y_test = ctx.decoupage
        return Jeu(ctx.tache, X_train, X_test, y_train, y_test, ctx.num, ctx.cat, False)
    if ctx.annexe is not None and ctx.annexe.type == "classification":
        X_train, X_test, y_train, y_test = ctx.decoupage_annexe
        return Jeu(ctx.annexe, X_train, X_test, y_train, y_test, ctx.num_annexe, ctx.cat_annexe, True)
    return None


def jeu_regression(ctx) -> Jeu | None:
    if ctx.regression:
        X_train, X_test, y_train, y_test = ctx.decoupage
        return Jeu(ctx.tache, X_train, X_test, y_train, y_test, ctx.num, ctx.cat, False)
    if ctx.annexe is not None and ctx.annexe.type == "regression":
        X_train, X_test, y_train, y_test = ctx.decoupage_annexe
        return Jeu(ctx.annexe, X_train, X_test, y_train, y_test, ctx.num_annexe, ctx.cat_annexe, True)
    return None


def presentation(jeu: Jeu) -> str:
    t = jeu.tache
    if jeu.annexe and t.seuil is not None:
        return (f"Tâche : **{t.description}**. La cible `{t.cible}` vaut 1 pour ces lignes, 0 sinon ; "
                f"`{t.derivee_de}` est retirée des variables, puisqu'elle contient la réponse.")
    if jeu.annexe:
        return f"Tâche annexe : **{t.description}**, à partir des autres variables."
    return f"Tâche principale : **{t.description}**."


def binaire(jeu: Jeu | None) -> bool:
    return jeu is not None and jeu.tache.type == "classification" and len(jeu.tache.classes) == 2


# ---------------------------------------------------------------------------
class CibleDerivee(Mission):
    id, chapitre, titre = "ap.cible", S, "Fabriquer une cible de classification"
    competences = ("pd.selection", "prep.roles")
    demandeur = "client"

    def disponible(self, ctx):
        j = jeu_classification(ctx)
        return None if j is not None and j.annexe and j.tache.seuil is not None else \
            "seulement quand la cible principale est numérique"

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées"),
                "SEUIL": (ctx.annexe.seuil, f"80e centile de `{ctx.annexe.derivee_de}` (valeur exacte)")}

    def enonce(self, ctx):
        t = ctx.annexe
        return (f"Au-delà d'une estimation, le client veut **repérer les dossiers à risque** : les 20 % de lignes où "
                f"`{t.derivee_de}` est la plus élevée, c'est-à-dire au-dessus de **{fmt(t.seuil)}** (80e centile, valeur "
                "exacte dans `SEUIL`).\n\n"
                f"Ajoutez à `df` une colonne `{t.cible}` qui vaut **1** au-dessus de ce seuil (strictement) et **0** "
                "sinon, calculez la part de 1, puis dites quelle colonne ne devra **jamais** servir à prédire cette "
                "nouvelle cible.")

    def consigne(self, ctx):
        # Le joueur recopie ce code : le nom, tiré du CSV, passe par repr() (R-SEC-08).
        return f"`df[{ctx.annexe.cible!r}]` (0/1) ; `part` : la proportion de 1 ; `interdite` : le nom de la colonne à exclure."

    def indices(self, ctx):
        t = ctx.annexe
        return ["Une comparaison donne des booléens ; `.astype(int)` les change en 0/1. La moyenne d'une colonne 0/1 est la part de 1.",
                f"`df[{t.cible!r}] = (df[{t.derivee_de!r}] > SEUIL).astype(int)` ; `part = df[{t.cible!r}].mean()` ; "
                f"`interdite = {t.derivee_de!r}`"]

    def solution(self, ctx):
        t = ctx.annexe
        return code(f"df[{t.cible!r}] = (df[{t.derivee_de!r}] > SEUIL).astype(int)",
                    f"part = df[{t.cible!r}].mean()", f"interdite = {t.derivee_de!r}")

    def fausse(self, ctx):
        t = ctx.annexe
        return code(f"df[{t.cible!r}] = (df[{t.derivee_de!r}] >= df[{t.derivee_de!r}].mean()).astype(int)",
                    f"part = df[{t.cible!r}].mean()", "interdite = None")

    def verifier(self, ctx, noyau):
        t = ctx.annexe
        df, err = lire_ou_echec(noyau, "df")
        if err:
            return err
        if not isinstance(df, pd.DataFrame) or t.cible not in df.columns:
            return Verdict.echec(f"`df` n'a pas de colonne `{t.cible}`.")
        attendu = (ctx.propre[t.derivee_de] > t.seuil).astype(int)
        obtenu = pd.to_numeric(df[t.cible], errors="coerce")
        if len(obtenu) != len(attendu) or not np.array_equal(obtenu.to_numpy(), attendu.to_numpy()):
            return Verdict.echec(f"`{t.cible}` ne vaut pas 1 exactement pour les lignes au-dessus de {fmt(t.seuil)}.")
        part, err = lire_ou_echec(noyau, "part")
        if err:
            return err
        r = comparer_dict_nombres({"part": part}, {"part": float(attendu.mean())})
        if not r.ok:
            return r
        interdite, err = lire_ou_echec(noyau, "interdite")
        if err:
            return err
        r = comparer_texte(interdite, t.derivee_de, "la colonne interdite")
        if r.ok:
            r.message = f"{fmt(100 * attendu.mean(), 1)} % de lignes à risque."
        return r

    def bilan(self, ctx):
        t = ctx.annexe
        return (f"`{t.cible}` est calculée à partir de `{t.derivee_de}` : la garder comme variable, c'est donner la "
                "réponse au modèle (fuite de la cible). Il aurait un score parfait, et serait inutilisable, puisqu'au "
                f"moment de prédire, `{t.derivee_de}` n'est pas encore connue.")


# ---------------------------------------------------------------------------
def mesures_binaires(y, p) -> dict:
    return {"exactitude": float(accuracy_score(y, p)), "precision": float(precision_score(y, p, zero_division=0)),
            "rappel": float(recall_score(y, p, zero_division=0)), "f1": float(f1_score(y, p, zero_division=0))}


class Logistique(Mission):
    id, chapitre, titre = "ap.logistique", S, "Une régression logistique"
    competences = ("clf.logistique", "clf.metriques", "pipe.pipeline")

    def disponible(self, ctx):
        j = jeu_classification(ctx)
        if j is None or not j.annexe:
            return "la classification est déjà la tâche principale de ce fichier (semaines 2 et 3)"
        return None

    def fournies(self, ctx):
        return jeu_classification(ctx).fournies(ctx)

    def attendu(self, ctx):
        j = jeu_classification(ctx)
        p = Pipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)), ("modele", LogisticRegression(max_iter=2000))])
        p.fit(j.X_train, j.y_train)
        return mesures_binaires(j.y_test, p.predict(j.X_test))

    def enonce(self, ctx):
        j = jeu_classification(ctx)
        return (f"{presentation(j)}\n\nConstruisez un pipeline `preparation` + `LogisticRegression(max_iter=2000)`, "
                "entraînez-le sur le train et mesurez sur le test l'**exactitude**, la **précision**, le **rappel** "
                "et le **F1** de la classe 1.")

    def consigne(self, ctx):
        return "`reponse = {'exactitude': …, 'precision': …, 'rappel': …, 'f1': …}`"

    def indices(self, ctx):
        return ["`sklearn.metrics` : `accuracy_score`, `precision_score`, `recall_score`, `f1_score` (classe positive 1 par défaut).",
                "`modele = Pipeline([('prep', preparation), ('modele', LogisticRegression(max_iter=2000))]).fit(X_train, y_train)` ; "
                "`pred = modele.predict(X_test)`"]

    def solution(self, ctx):
        return code("from sklearn.pipeline import Pipeline", "from sklearn.linear_model import LogisticRegression",
                    "from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score",
                    "modele = Pipeline([('prep', preparation), ('modele', LogisticRegression(max_iter=2000))]).fit(X_train, y_train)",
                    "pred = modele.predict(X_test)",
                    "reponse = {'exactitude': accuracy_score(y_test, pred), 'precision': precision_score(y_test, pred),",
                    "           'rappel': recall_score(y_test, pred), 'f1': f1_score(y_test, pred)}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("'precision': precision_score(y_test, pred)", "'precision': recall_score(y_test, pred)")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"Rappel {fmt(a['rappel'], 2)}, précision {fmt(a['precision'], 2)}."
            r.resultat = a
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"Exactitude {fmt(100 * a['exactitude'], 1)} %, mais le modèle ne trouve que {fmt(100 * a['rappel'], 0)} % "
                "des dossiers à risque. Avec 80 % de lignes « 0 », un modèle qui dirait toujours 0 aurait 80 % "
                "d'exactitude : c'est le rappel et le F1 qui disent si le modèle sert au client.")


# ---------------------------------------------------------------------------
class ArbreForet(Mission):
    id, chapitre, titre = "ap.arbres", S, "Arbre de décision et forêt aléatoire"
    competences = ("clf.arbres", "ens.foret")

    def disponible(self, ctx):
        return None if jeu_classification(ctx) is not None else "aucune tâche de classification sur ce fichier"

    def fournies(self, ctx):
        return jeu_classification(ctx).fournies(ctx)

    def f1(self, j, y, p):
        return float(f1_score(y, p, average="binary" if binaire(j) else "macro"))

    def attendu(self, ctx):
        if "ap_arbres" not in ctx.cache:
            j = jeu_classification(ctx)
            res = {}
            foret = None
            for nom, m in (("arbre", DecisionTreeClassifier(max_depth=4, random_state=42)),
                           ("foret", RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1))):
                p = Pipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)), ("modele", m)]).fit(j.X_train, j.y_train)
                res[nom] = self.f1(j, j.y_test, p.predict(j.X_test))
                foret = p
            imp = pd.Series(foret.named_steps["modele"].feature_importances_,
                            index=foret.named_steps["prep"].get_feature_names_out())
            ctx.cache["ap_arbres"] = (res, imp.idxmax())
        return ctx.cache["ap_arbres"]

    def enonce(self, ctx):
        j = jeu_classification(ctx)
        moy = "" if binaire(j) else " (moyenné par classe : `average='macro'`)"
        return (f"{presentation(j)}\n\nComparez deux modèles à base d'arbres, chacun dans un pipeline avec `preparation` :\n\n"
                "- un **arbre de décision** limité : `DecisionTreeClassifier(max_depth=4, random_state=42)` ;\n"
                "- une **forêt aléatoire** : `RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)`.\n\n"
                f"Donnez le **F1** de chacun sur le test{moy}, et la variable **la plus importante pour la forêt** "
                "(`feature_importances_`, avec les noms de colonnes de la préparation).")

    def consigne(self, ctx):
        return "`reponse = {'arbre': …, 'foret': …}` ; `importante` : le nom de la variable (tel que la préparation le donne)."

    def indices(self, ctx):
        return ["Dans un pipeline entraîné, `p.named_steps['modele']` est le modèle et `p.named_steps['prep']` la "
                "préparation ; `get_feature_names_out()` donne les noms des colonnes produites.",
                "`imp = pd.Series(p.named_steps['modele'].feature_importances_, index=p.named_steps['prep'].get_feature_names_out())` ; "
                "`importante = imp.idxmax()`"]

    def solution(self, ctx):
        j = jeu_classification(ctx)
        moy = "" if binaire(j) else ", average='macro'"
        return code("from sklearn.pipeline import Pipeline", "from sklearn.tree import DecisionTreeClassifier",
                    "from sklearn.ensemble import RandomForestClassifier", "from sklearn.metrics import f1_score",
                    "reponse = {}",
                    "for nom, m in [('arbre', DecisionTreeClassifier(max_depth=4, random_state=42)),",
                    "               ('foret', RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1))]:",
                    "    p = Pipeline([('prep', preparation), ('modele', m)]).fit(X_train, y_train)",
                    f"    reponse[nom] = f1_score(y_test, p.predict(X_test){moy})",
                    "imp = pd.Series(p.named_steps['modele'].feature_importances_, index=p.named_steps['prep'].get_feature_names_out())",
                    "importante = imp.idxmax()")

    def fausse(self, ctx):
        return self.solution(ctx).replace("max_depth=4", "max_depth=1")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        res, imp = self.attendu(ctx)
        r = comparer_dict_nombres(v, res, rel=2e-3)
        if not r.ok:
            return r
        i, err = lire_ou_echec(noyau, "importante")
        if err:
            return err
        r = comparer_texte(i, imp, "la variable la plus importante")
        if r.ok:
            r.message = f"Arbre {fmt(res['arbre'], 3)}, forêt {fmt(res['foret'], 3)} ; variable clé : `{imp}`."
        return r

    def bilan(self, ctx):
        res, imp = self.attendu(ctx)
        return ("Un arbre limité à 4 niveaux se lit comme une suite de règles « si… alors… », qu'on peut montrer au "
                "client. La forêt moyenne des centaines d'arbres : plus stable, souvent meilleure, mais plus une "
                "règle lisible. L'importance d'une forêt favorise les variables à beaucoup de valeurs : "
                "l'importance par permutation (semaine 3) est plus fiable.")


# ---------------------------------------------------------------------------
def proba_logistique(ctx, j: Jeu, **params):
    p = Pipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)),
                  ("modele", LogisticRegression(max_iter=2000, **params))]).fit(j.X_train, j.y_train)
    return p


class Desequilibre(Mission):
    id, chapitre, titre = "ap.desequilibre", S, "La classe rare"
    competences = ("clf.desequilibre", "clf.metriques")

    def disponible(self, ctx):
        return None if binaire(jeu_classification(ctx)) else "seulement pour une classification à deux classes"

    def fournies(self, ctx):
        return jeu_classification(ctx).fournies(ctx)

    def attendu(self, ctx):
        if "ap_deseq" not in ctx.cache:
            from imblearn.over_sampling import SMOTE
            from imblearn.pipeline import Pipeline as ImbPipeline
            j = jeu_classification(ctx)
            res = {}
            for nom, p in (("normal", proba_logistique(ctx, j)),
                           ("equilibre", proba_logistique(ctx, j, class_weight="balanced")),
                           ("smote", ImbPipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)),
                                                  ("smote", SMOTE(random_state=42)),
                                                  ("modele", LogisticRegression(max_iter=2000))]).fit(j.X_train, j.y_train))):
                pred = p.predict(j.X_test)
                res[f"rappel_{nom}"] = float(recall_score(j.y_test, pred))
                res[f"precision_{nom}"] = float(precision_score(j.y_test, pred, zero_division=0))
            ctx.cache["ap_deseq"] = res
        return ctx.cache["ap_deseq"]

    def enonce(self, ctx):
        j = jeu_classification(ctx)
        part = float(pd.Series(j.y_train).mean())
        return (f"{presentation(j)}\n\nLa classe 1 ne représente que {fmt(100 * part, 1)} % du train : un modèle "
                "apprend surtout à reconnaître la classe 0. Deux remèdes classiques :\n\n"
                "- **pondérer** les erreurs : `LogisticRegression(max_iter=2000, class_weight='balanced')` ;\n"
                "- **suréchantillonner** la classe rare avec **SMOTE**, *dans* un pipeline `imblearn` : "
                "`Pipeline([('prep', preparation), ('smote', SMOTE(random_state=42)), ('modele', LogisticRegression(max_iter=2000))])`.\n\n"
                "Comparez ces deux versions à la régression logistique normale : **rappel** et **précision** de la "
                "classe 1 sur le test.")

    def consigne(self, ctx):
        return ("`reponse` : clés `rappel_normal`, `precision_normal`, `rappel_equilibre`, `precision_equilibre`, "
                "`rappel_smote`, `precision_smote`.")

    def indices(self, ctx):
        return ["SMOTE fabrique des lignes : il doit être **dans** le pipeline, pour n'agir que sur le train de chaque "
                "entraînement. Le `Pipeline` de scikit-learn ne l'accepte pas : prenez `from imblearn.pipeline import Pipeline`.",
                "`from imblearn.over_sampling import SMOTE` ; trois modèles, `fit(X_train, y_train)`, puis "
                "`recall_score(y_test, pred)` et `precision_score(y_test, pred)`."]

    def solution(self, ctx):
        return code("from sklearn.pipeline import Pipeline", "from sklearn.linear_model import LogisticRegression",
                    "from sklearn.metrics import recall_score, precision_score",
                    "from imblearn.over_sampling import SMOTE", "from imblearn.pipeline import Pipeline as ImbPipeline",
                    "modeles = {",
                    "    'normal': Pipeline([('prep', preparation), ('modele', LogisticRegression(max_iter=2000))]),",
                    "    'equilibre': Pipeline([('prep', preparation), ('modele', LogisticRegression(max_iter=2000, class_weight='balanced'))]),",
                    "    'smote': ImbPipeline([('prep', preparation), ('smote', SMOTE(random_state=42)), ('modele', LogisticRegression(max_iter=2000))]),",
                    "}", "reponse = {}", "for nom, m in modeles.items():",
                    "    pred = m.fit(X_train, y_train).predict(X_test)",
                    "    reponse[f'rappel_{nom}'] = recall_score(y_test, pred)",
                    "    reponse[f'precision_{nom}'] = precision_score(y_test, pred)")

    def fausse(self, ctx):
        return self.solution(ctx).replace("class_weight='balanced'", "class_weight=None")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            a = self.attendu(ctx)
            r.message = (f"Rappel : {fmt(a['rappel_normal'], 2)} → {fmt(a['rappel_equilibre'], 2)} (pondéré), "
                         f"{fmt(a['rappel_smote'], 2)} (SMOTE).")
            r.resultat = a
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"Le rappel monte ({fmt(a['rappel_normal'], 2)} → {fmt(a['rappel_equilibre'], 2)}), la précision baisse "
                f"({fmt(a['precision_normal'], 2)} → {fmt(a['precision_equilibre'], 2)}) : on trouve plus de cas, au prix "
                "de fausses alertes. Le bon réglage dépend du coût de chaque erreur pour le client, pas d'une règle "
                "technique.")


# ---------------------------------------------------------------------------
def seuil_rappel(y, proba, cible=0.8) -> float:
    """Plus grand seuil s tel que la règle « proba ≥ s » détecte au moins 80 % des positifs."""
    pos = np.sort(np.asarray(proba)[np.asarray(y) == 1])[::-1]
    k = math.ceil(cible * len(pos))
    return float(pos[k - 1])


class Roc(Mission):
    id, chapitre, titre = "ap.roc", S, "Courbes ROC et choix du seuil"
    competences = ("clf.roc",)

    def disponible(self, ctx):
        return None if binaire(jeu_classification(ctx)) else "seulement pour une classification à deux classes"

    def fournies(self, ctx):
        j = jeu_classification(ctx)
        return {"modele": (proba_logistique(ctx, j), "régression logistique entraînée (pipeline)"),
                "X_test": (j.X_test, "variables du test"), "y_test": (j.y_test, "cible du test (0/1)")}

    def attendu(self, ctx):
        j = jeu_classification(ctx)
        proba = proba_logistique(ctx, j).predict_proba(j.X_test)[:, 1]
        return {"auc_roc": float(roc_auc_score(j.y_test, proba)),
                "auc_pr": float(average_precision_score(j.y_test, proba)),
                "seuil": seuil_rappel(j.y_test, proba)}

    def enonce(self, ctx):
        j = jeu_classification(ctx)
        return (f"{presentation(j)}\n\nUn modèle de classification donne une **probabilité** ; la classe dépend du "
                "seuil choisi (0,5 par défaut). Les courbes ROC et précision-rappel résument tous les seuils.\n\n"
                "1. Calculez l'**aire sous la courbe ROC** (`roc_auc_score`) et l'**aire sous la courbe "
                "précision-rappel** (`average_precision_score`) des probabilités de la classe 1 sur le test.\n"
                "2. Le client veut **détecter au moins 80 % des cas positifs**. Trouvez le **plus grand seuil** `s` "
                "tel que la règle « probabilité ≥ s » atteigne ce rappel sur le test.")

    def consigne(self, ctx):
        return "`reponse = {'auc_roc': …, 'auc_pr': …, 'seuil': …}`"

    def indices(self, ctx):
        return ["`proba = modele.predict_proba(X_test)[:, 1]`. Pour le seuil : triez les probabilités des vrais "
                "positifs de la plus grande à la plus petite ; il faut en garder 80 %.",
                "`pos = np.sort(proba[y_test == 1])[::-1]` ; `k = int(np.ceil(0.8 * len(pos)))` ; `seuil = pos[k - 1]`"]

    def solution(self, ctx):
        return code("from sklearn.metrics import roc_auc_score, average_precision_score",
                    "proba = modele.predict_proba(X_test)[:, 1]", "pos = np.sort(proba[y_test.to_numpy() == 1])[::-1]",
                    "k = int(np.ceil(0.8 * len(pos)))",
                    "reponse = {'auc_roc': roc_auc_score(y_test, proba), 'auc_pr': average_precision_score(y_test, proba), 'seuil': pos[k - 1]}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("k = int(np.ceil(0.8 * len(pos)))", "k = int(np.ceil(0.5 * len(pos)))")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=1e-4)
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"AUC ROC {fmt(a['auc_roc'], 3)} ; seuil pour 80 % de rappel : {fmt(a['seuil'], 3)}."
            r.resultat = a
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"Avec un seuil de {fmt(a['seuil'], 3)} au lieu de 0,5, le modèle détecte 80 % des cas, au prix de plus "
                "de fausses alertes. L'AUC ROC mesure la capacité à classer un positif avant un négatif ; quand la "
                "classe est rare, l'aire précision-rappel est plus parlante, car elle ne se laisse pas embellir par "
                "les nombreux vrais négatifs.")


# ---------------------------------------------------------------------------
def variable_simple(ctx, j: Jeu) -> str | None:
    X = j.X_train
    meilleures = []
    for c in j.num:
        if X[c].nunique() < 10:
            continue
        r = X[c].corr(j.y_train)
        if pd.notna(r):
            meilleures.append((abs(r), c))
    return max(meilleures)[1] if meilleures else None


def donnees_simples(j: Jeu, v: str):
    tr = j.X_train[v].notna()
    te = j.X_test[v].notna()
    return j.X_train.loc[tr, [v]], j.X_test.loc[te, [v]], j.y_train[tr], j.y_test[te]


class RegressionSimple(Mission):
    id, chapitre, titre = "ap.simple", S, "Une droite, une variable"
    competences = ("reg.simple", "reg.metriques")

    def disponible(self, ctx):
        j = jeu_regression(ctx)
        return None if j is not None and variable_simple(ctx, j) else "aucune tâche de régression avec une variable continue"

    def fournies(self, ctx):
        j = jeu_regression(ctx)
        v = variable_simple(ctx, j)
        Xtr, Xte, ytr, yte = donnees_simples(j, v)
        return {"X_train_1": (Xtr, f"la seule colonne `{v}` du train (sans les lignes vides)"),
                "X_test_1": (Xte, f"la seule colonne `{v}` du test"),
                "y_train_1": (ytr, "cible correspondante (train)"), "y_test_1": (yte, "cible correspondante (test)")}

    def attendu(self, ctx):
        j = jeu_regression(ctx)
        Xtr, Xte, ytr, yte = donnees_simples(j, variable_simple(ctx, j))
        m = LinearRegression().fit(Xtr, ytr)
        return {"pente": float(m.coef_[0]), "ordonnee": float(m.intercept_), "r2_test": float(r2_score(yte, m.predict(Xte)))}

    def enonce(self, ctx):
        j = jeu_regression(ctx)
        v = variable_simple(ctx, j)
        return (f"{presentation(j)}\n\nAvant le modèle à plusieurs variables, la version la plus simple : une droite "
                f"`{j.tache.cible} ≈ pente × {v} + ordonnée`.\n\nAjustez une `LinearRegression` sur `X_train_1` et "
                "donnez la **pente**, l'**ordonnée à l'origine** et le **R²** sur le test.")

    def consigne(self, ctx):
        return "`reponse = {'pente': …, 'ordonnee': …, 'r2_test': …}`"

    def indices(self, ctx):
        return ["Après `fit`, la pente est dans `coef_` (un tableau, un coefficient par colonne) et l'ordonnée dans `intercept_`.",
                "`m = LinearRegression().fit(X_train_1, y_train_1)` ; `reponse = {'pente': m.coef_[0], 'ordonnee': m.intercept_, "
                "'r2_test': r2_score(y_test_1, m.predict(X_test_1))}`"]

    def solution(self, ctx):
        return code("from sklearn.linear_model import LinearRegression", "from sklearn.metrics import r2_score",
                    "m = LinearRegression().fit(X_train_1, y_train_1)",
                    "reponse = {'pente': m.coef_[0], 'ordonnee': m.intercept_, 'r2_test': r2_score(y_test_1, m.predict(X_test_1))}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("r2_score(y_test_1, m.predict(X_test_1))", "r2_score(y_train_1, m.predict(X_train_1))")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=1e-4)
        if r.ok:
            r.resultat = self.attendu(ctx)
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        j = jeu_regression(ctx)
        v = variable_simple(ctx, j)
        return (f"Chaque unité de `{v}` ajoute en moyenne {fmt(a['pente'])} à la cible. Seule, cette variable explique "
                f"{fmt(100 * max(a['r2_test'], 0), 0)} % de la variance sur le test : le reste vient des autres variables "
                "(régression multiple), ou d'une relation qui n'est pas une droite.")


class Polynome(Mission):
    id, chapitre, titre = "ap.polynome", S, "Quand la relation se courbe"
    competences = ("reg.polynome", "pipe.pipeline")

    def disponible(self, ctx):
        return RegressionSimple().disponible(ctx)

    def fournies(self, ctx):
        return RegressionSimple().fournies(ctx)

    def attendu(self, ctx):
        j = jeu_regression(ctx)
        Xtr, Xte, ytr, yte = donnees_simples(j, variable_simple(ctx, j))
        res = {}
        for d in (1, 2, 3):
            m = Pipeline([("poly", PolynomialFeatures(degree=d)), ("modele", LinearRegression())]).fit(Xtr, ytr)
            res[f"r2_degre{d}"] = float(r2_score(yte, m.predict(Xte)))
        return res

    def enonce(self, ctx):
        j = jeu_regression(ctx)
        v = variable_simple(ctx, j)
        return (f"Une droite ne suit pas une courbe. `PolynomialFeatures` ajoute `{v}²`, `{v}³`… et la régression "
                "reste linéaire **dans ses coefficients**.\n\nAvec `Pipeline([('poly', PolynomialFeatures(degree=d)), "
                "('modele', LinearRegression())])`, donnez le **R² sur le test** pour les degrés **1, 2 et 3**.")

    def consigne(self, ctx):
        return "`reponse = {'r2_degre1': …, 'r2_degre2': …, 'r2_degre3': …}`"

    def indices(self, ctx):
        return ["Une boucle sur `d in (1, 2, 3)` ; à chaque tour, un pipeline neuf, `fit` sur le train, R² sur le test.",
                "`reponse[f'r2_degre{d}'] = r2_score(y_test_1, m.predict(X_test_1))`"]

    def solution(self, ctx):
        return code("from sklearn.pipeline import Pipeline", "from sklearn.preprocessing import PolynomialFeatures",
                    "from sklearn.linear_model import LinearRegression", "from sklearn.metrics import r2_score",
                    "reponse = {}", "for d in (1, 2, 3):",
                    "    m = Pipeline([('poly', PolynomialFeatures(degree=d)), ('modele', LinearRegression())]).fit(X_train_1, y_train_1)",
                    "    reponse[f'r2_degre{d}'] = r2_score(y_test_1, m.predict(X_test_1))")

    def fausse(self, ctx):
        return self.solution(ctx).replace("PolynomialFeatures(degree=d)", "PolynomialFeatures(degree=1)")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=1e-4)
        if r.ok:
            r.resultat = self.attendu(ctx)
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        meilleur = max(a, key=a.get)
        return (f"Le meilleur R² sur le test est celui du {meilleur.replace('r2_degre', 'degré ')} ({fmt(a[meilleur], 3)}). "
                "Monter le degré améliore toujours le train, pas forcément le test : au-delà, la courbe suit le bruit.")


class CheminLasso(Mission):
    id, chapitre, titre = "ap.lasso", S, "Le Lasso fait le tri"
    competences = ("reg.regularisation", "prep.echelle")

    def disponible(self, ctx):
        j = jeu_regression(ctx)
        return None if j is not None and len(j.num) + len(j.cat) >= 3 else "il faut une régression avec au moins trois variables"

    def alphas(self, ctx):
        j = jeu_regression(ctx)
        e = float(j.y_train.std())
        return [float(f"{e * k:.3g}") for k in (0.001, 0.01, 0.1, 0.5)]

    def fournies(self, ctx):
        return jeu_regression(ctx).fournies(ctx, {"alphas": (self.alphas(ctx), "valeurs de pénalité à essayer")})

    def attendu(self, ctx) -> pd.Series:
        j = jeu_regression(ctx)
        res = {}
        for a in self.alphas(ctx):
            p = Pipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)), ("modele", Lasso(alpha=a, max_iter=20000))])
            p.fit(j.X_train, j.y_train)
            res[a] = int(np.sum(p.named_steps["modele"].coef_ != 0))
        return pd.Series(res)

    def enonce(self, ctx):
        j = jeu_regression(ctx)
        return (f"{presentation(j)}\n\nPlus la pénalité `alpha` du Lasso est forte, plus il met de coefficients "
                "**exactement à zéro** : il sélectionne les variables. Pour chaque valeur de `alphas`, entraînez "
                "`Pipeline([('prep', preparation), ('modele', Lasso(alpha=a, max_iter=20000))])` sur le train et "
                "comptez les **coefficients non nuls**.")

    def consigne(self, ctx):
        return "`reponse` : Series alpha → nombre de coefficients non nuls."

    def indices(self, ctx):
        return ["`p.named_steps['modele'].coef_` après `fit` ; `np.sum(coef != 0)` compte les non nuls.",
                "`reponse = pd.Series({a: int(np.sum(Pipeline([...]).fit(X_train, y_train).named_steps['modele'].coef_ != 0)) for a in alphas})`"]

    def solution(self, ctx):
        return code("from sklearn.pipeline import Pipeline", "from sklearn.linear_model import Lasso", "res = {}",
                    "for a in alphas:",
                    "    p = Pipeline([('prep', preparation), ('modele', Lasso(alpha=a, max_iter=20000))]).fit(X_train, y_train)",
                    "    res[a] = int(np.sum(p.named_steps['modele'].coef_ != 0))", "reponse = pd.Series(res)")

    def fausse(self, ctx):
        return self.solution(ctx).replace("coef_ != 0", "coef_ == 0")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        a.index = [repr(float(x)) for x in a.index]
        if isinstance(v, pd.Series):
            v = pd.Series(v.to_numpy(), index=[repr(float(x)) for x in v.index])
        elif isinstance(v, dict):
            v = {repr(float(k)): x for k, x in v.items()}
        r = comparer_series(v, a, "votre Series", rel=0)
        if r.ok:
            r.message = "Le Lasso retire des variables à mesure que la pénalité grandit."
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"De {a.iloc[0]} à {a.iloc[-1]} coefficients non nuls. Les variables qui survivent à une forte pénalité "
                "sont celles qui portent le plus d'information ; c'est une sélection de variables automatique, utile "
                "quand on en a beaucoup.")


class RegressionAnnexe(Mission):
    id, chapitre, titre = "ap.regression", S, "Un pipeline de régression complet"
    competences = ("reg.multiple", "reg.metriques", "pipe.pipeline")

    def disponible(self, ctx):
        j = jeu_regression(ctx)
        return None if j is not None and j.annexe else "la régression est déjà la tâche principale de ce fichier"

    def fournies(self, ctx):
        return jeu_regression(ctx).fournies(ctx)

    def attendu(self, ctx):
        j = jeu_regression(ctx)
        p = Pipeline([("prep", ctx.preparation(num=j.num, cat=j.cat)), ("modele", LinearRegression())]).fit(j.X_train, j.y_train)
        pred = p.predict(j.X_test)
        return {"mae": float(mean_absolute_error(j.y_test, pred)), "rmse": float(np.sqrt(mean_squared_error(j.y_test, pred))),
                "r2": float(r2_score(j.y_test, pred))}

    def enonce(self, ctx):
        j = jeu_regression(ctx)
        return (f"{presentation(j)}\n\nAppliquez à cette régression la méthode de la semaine 3 : un pipeline "
                "`preparation` + `LinearRegression()`, entraîné sur le train, mesuré sur le test (**MAE**, **RMSE**, **R²**).")

    def consigne(self, ctx):
        return "`reponse = {'mae': …, 'rmse': …, 'r2': …}`"

    def indices(self, ctx):
        return ["Même structure qu'en semaine 3 ; les métriques viennent de `sklearn.metrics`.",
                "`p = Pipeline([('prep', preparation), ('modele', LinearRegression())]).fit(X_train, y_train)` ; "
                "`pred = p.predict(X_test)` ; RMSE = `np.sqrt(mean_squared_error(y_test, pred))`"]

    def solution(self, ctx):
        return code("from sklearn.pipeline import Pipeline", "from sklearn.linear_model import LinearRegression",
                    "from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score",
                    "p = Pipeline([('prep', preparation), ('modele', LinearRegression())]).fit(X_train, y_train)",
                    "pred = p.predict(X_test)",
                    "reponse = {'mae': mean_absolute_error(y_test, pred), 'rmse': np.sqrt(mean_squared_error(y_test, pred)), 'r2': r2_score(y_test, pred)}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("np.sqrt(mean_squared_error(y_test, pred))", "mean_squared_error(y_test, pred)")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            r.resultat = self.attendu(ctx)
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"MAE {fmt(a['mae'])}, RMSE {fmt(a['rmse'])}, R² {fmt(a['r2'], 3)}. Si la RMSE est bien plus grande que "
                "la MAE, quelques lignes sont très mal prédites : regardez-les avant de conclure.")


MISSIONS = [CibleDerivee(), Logistique(), ArbreForet(), Desequilibre(), Roc(), RegressionSimple(), Polynome(),
            CheminLasso(), RegressionAnnexe()]
