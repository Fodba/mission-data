"""Semaine 3 : pipeline et optimisation (brief S3, notebooks 007 et 008)."""
from __future__ import annotations

import io
import json
import math

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.feature_selection import SelectKBest, f_classif, f_regression
from sklearn.linear_model import Lasso, LogisticRegression, Ridge
from sklearn.model_selection import GridSearchCV, cross_val_score, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.utils.validation import check_is_fitted

from ..noyau import ErreurNoyau, ObjetNonTransmis
from ..verif import (Verdict, comparer_dict_nombres, comparer_nombre, comparer_series, comparer_texte, erreur_de,
                     normaliser_texte, nombre, proche)
from .base import (Mission, chemin_du_travail, code, fonction_definie, lire_du_travail, lire_ou_echec, objet_absent,
                   q_choix, q_nombre)
from .outils import fmt, liste_code
from .semaine1 import noter_questions
from .semaine2 import code_mesures, consigne_mesures, import_mesures, segments_erreur

S = "s3"
LOGSPACE = "np.logspace(-3, 3, 13)"


# ---------------------------------------------------------------------------
# Références
# ---------------------------------------------------------------------------
def pipeline_final(ctx) -> Pipeline:
    """Pipeline de référence (préparation + modèle linéaire), entraîné sur le train."""
    if "pipeline_final" not in ctx.cache:
        X_train, _, y_train, _ = ctx.decoupage
        ctx.cache["pipeline_final"] = ctx.pipeline_reference().fit(X_train, y_train)
    return ctx.cache["pipeline_final"]


def mesures_test(ctx, pipe) -> dict:
    _, X_test, _, y_test = ctx.decoupage
    return ctx.mesures(y_test, pipe.predict(X_test))


def cv_reference(ctx, pipe) -> dict:
    """Moyenne et écart-type (np.std) de la métrique principale sur les plis de référence."""
    X_train, _, y_train, _ = ctx.decoupage
    m = ctx.metrique()
    res = cross_validate(pipe, X_train, y_train, cv=ctx.plis(), scoring=m["scoring"], return_train_score=True)
    signe = -1 if m["plus_petit"] else 1
    return {"moyenne": float(signe * res["test_score"].mean()), "ecart_type": float(np.std(res["test_score"])),
            "train": float(signe * res["train_score"].mean())}


def code_preparation(ctx, nom_num="colonnes_num", nom_cat="colonnes_cat") -> list[str]:
    return [
        "from sklearn.compose import ColumnTransformer",
        "from sklearn.pipeline import Pipeline",
        "from sklearn.impute import SimpleImputer",
        "from sklearn.preprocessing import OneHotEncoder, StandardScaler",
        "preparation = ColumnTransformer([",
        f"    ('num', Pipeline([('imputer', SimpleImputer(strategy='median')), ('echelle', StandardScaler())]), {nom_num}),",
        f"    ('cat', Pipeline([('imputer', SimpleImputer(strategy='most_frequent')),",
        f"                      ('onehot', OneHotEncoder(handle_unknown='ignore', sparse_output=False))]), {nom_cat}),",
        "])",
    ]


def fournir_brut(ctx) -> dict:
    X_train, X_test, y_train, y_test = ctx.decoupage
    return {"X_train": (X_train, "variables du train, brutes (avec trous et textes)"),
            "X_test": (X_test, "variables du test, brutes"), "y_train": (y_train, "cible du train"),
            "y_test": (y_test, "cible du test"), "colonnes_num": (list(ctx.num), "variables numériques"),
            "colonnes_cat": (list(ctx.cat), "variables catégorielles")}


def fournir_preparation(ctx) -> dict:
    d = fournir_brut(ctx)
    d["preparation"] = (ctx.preparation(), "ColumnTransformer de préparation, non entraîné")
    return d


def x_test_hostile(ctx) -> pd.DataFrame:
    """Copie du test avec des trous partout et des modalités jamais vues : un pipeline robuste doit prédire."""
    _, X_test, _, _ = ctx.decoupage
    X = X_test.head(6).copy()
    for i, c in enumerate(X.columns):
        X.iloc[i % len(X), X.columns.get_loc(c)] = np.nan
    for c in ctx.cat:
        X[c] = X[c].astype(object)
        X.iloc[-1, X.columns.get_loc(c)] = "modalite_jamais_vue"
    return X


# ---------------------------------------------------------------------------
class PipelineMission(Mission):
    id, chapitre, titre = "s3.pipeline", S, "Tout dans un seul objet"
    competences = ("pipe.pipeline", "prep.imputation", "prep.encodage", "prep.echelle")

    def fournies(self, ctx):
        return fournir_brut(ctx)

    def enonce(self, ctx):
        modele = "LinearRegression()" if ctx.regression else "LogisticRegression(max_iter=2000)"
        return ("En semaine 2, la préparation était faite à la main, étape par étape. Réunissez-la avec le modèle "
                "dans **un seul objet** `Pipeline` :\n\n"
                "- un `ColumnTransformer` qui traite `colonnes_num` (imputation par la médiane, puis "
                "standardisation) et `colonnes_cat` (imputation par la modalité la plus fréquente, puis one-hot "
                "tolérant aux modalités inconnues) ;\n"
                f"- puis le modèle `{modele}`.\n\n"
                "Entraînez-le sur les données **brutes** du train. Le jeu le testera aussi sur des lignes pleines de "
                "trous et de modalités jamais vues : en production, cela arrive.")

    def consigne(self, ctx):
        return "`pipeline` : entraîné ; " + consigne_mesures(ctx)

    def cellule_initiale(self, ctx):
        return code(*code_preparation(ctx), "", "pipeline = Pipeline([('prep', preparation), ('modele', ...)])")

    def indices(self, ctx):
        return ["Un `Pipeline` s'écrit comme une liste d'étapes `(nom, objet)`. Un `ColumnTransformer` prend une liste "
                "`(nom, transformation, colonnes)` ; chaque transformation peut elle-même être un `Pipeline`.",
                "`SimpleImputer(strategy='median')` puis `StandardScaler()` pour les numériques ; "
                "`SimpleImputer(strategy='most_frequent')` puis `OneHotEncoder(handle_unknown='ignore')` pour les "
                "catégorielles. Ensuite `pipeline.fit(X_train, y_train)` et `pipeline.predict(X_test)`."]

    def solution(self, ctx):
        imp = ("from sklearn.linear_model import LinearRegression" if ctx.regression
               else "from sklearn.linear_model import LogisticRegression")
        return code(*code_preparation(ctx), imp, import_mesures(ctx),
                    f"pipeline = Pipeline([('prep', preparation), ('modele', {ctx.code_modele_lineaire()})])",
                    "pipeline.fit(X_train, y_train)", "pred = pipeline.predict(X_test)",
                    f"reponse = {code_mesures(ctx, 'y_test', 'pred')}")

    def fausse(self, ctx):
        imp = ("from sklearn.linear_model import LinearRegression" if ctx.regression
               else "from sklearn.linear_model import LogisticRegression")
        return code("from sklearn.compose import ColumnTransformer", "from sklearn.pipeline import Pipeline",
                    "from sklearn.preprocessing import OneHotEncoder, StandardScaler", imp, import_mesures(ctx),
                    "from sklearn.impute import SimpleImputer",
                    "preparation = ColumnTransformer([('num', StandardScaler(), colonnes_num),"
                    " ('cat', Pipeline([('i', SimpleImputer(strategy='most_frequent')), ('o', OneHotEncoder())]), colonnes_cat)])",
                    f"pipeline = Pipeline([('prep', preparation), ('modele', {ctx.code_modele_lineaire()})])",
                    "pipeline.fit(X_train.fillna(0), y_train)", "pred = pipeline.predict(X_test.fillna(0))",
                    f"reponse = {code_mesures(ctx, 'y_test', 'pred')}")

    def verifier(self, ctx, noyau):
        # Le pipeline reste dans le noyau (R-NO-11) : on l'y interroge, seules des valeurs simples reviennent.
        err = objet_absent(noyau, "pipeline")
        if err:
            return err
        if not noyau.evaluer("isinstance(pipeline, _Pipeline)", _Pipeline=Pipeline):
            return Verdict.echec("`pipeline` doit être un `Pipeline` scikit-learn ; c'est un "
                                 f"{noyau.evaluer('type(pipeline).__name__')}.")
        # get_params(deep=True) parcourt les étapes imbriquées (pipelines et ColumnTransformer compris)
        if not noyau.evaluer("any(isinstance(o, _CT) for o in [pipeline, *pipeline.get_params(deep=True).values()])",
                             _CT=ColumnTransformer):
            return Verdict.echec("Le pipeline ne contient pas de `ColumnTransformer` : les colonnes numériques et "
                                 "catégorielles doivent être traitées séparément.")
        try:
            noyau.evaluer("_verifier(pipeline)", _verifier=check_is_fitted)
        except ErreurNoyau:
            return Verdict.echec("`pipeline` n'est pas entraîné : appelez `pipeline.fit(X_train, y_train)`.")
        details = []
        X_train, X_test, y_train, y_test = ctx.decoupage
        try:
            pred = np.asarray(noyau.evaluer("pipeline.predict(_X).tolist()", _X=X_test))
        except ObjetNonTransmis:
            raise  # prédictions hors de la liste d'échange : M-NO-06, essai non compté (R-NO-10)
        except ErreurNoyau as exc:
            return Verdict.echec("Le pipeline ne sait pas prédire sur `X_test` brut.", erreur=erreur_de(exc))
        try:
            noyau.evaluer("len(pipeline.predict(_X))", _X=x_test_hostile(ctx))
            details.append("✓ prédit malgré des trous et des modalités jamais vues")
        except ErreurNoyau as exc:
            return Verdict.echec("Le pipeline plante sur des lignes avec des valeurs manquantes ou une modalité "
                                 "inconnue. Imputation dans chaque branche, et `handle_unknown='ignore'`.",
                                 ["✗ robustesse"], erreur_de(exc))
        ref = mesures_test(ctx, pipeline_final(ctx))
        obtenu = ctx.mesures(y_test, pred)
        cle = ctx.metrique()["cle"]
        if not proche(obtenu[cle], ref[cle], 0.03, 1e-4):
            return Verdict.echec(f"Le pipeline fonctionne, mais sa {ctx.metrique()['nom']} ({fmt(obtenu[cle], 3)}) "
                                 "s'écarte de celle attendue : vérifiez la préparation demandée.", details)
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, obtenu, rel=2e-3)
        if not r.ok:
            return r
        return Verdict.reussite("Pipeline complet et robuste : il accepte directement des données brutes.",
                                details + r.details, resultat=obtenu)

    def bilan(self, ctx):
        return ("Le pipeline garantit que tout ce qui s'apprend (médianes, catégories, moyennes) l'est sur les "
                "données passées à `fit`. En validation croisée, la préparation est réapprise sur chaque pli : c'est "
                "ce qui rend l'évaluation honnête. Et c'est **un seul objet** à sauvegarder et à livrer.")


# ---------------------------------------------------------------------------
class Fuite(Mission):
    id, chapitre, titre = "s3.fuite", S, "Prouver une fuite de données"
    competences = ("pipe.fuite", "pipe.selection", "pipe.cv")

    def bruit(self, ctx) -> pd.DataFrame:
        X_train, _, _, _ = ctx.decoupage
        rng = np.random.default_rng(0)
        return pd.DataFrame(rng.normal(size=(len(X_train), 300)), index=X_train.index,
                            columns=[f"bruit_{i}" for i in range(300)])

    def fournies(self, ctx):
        _, _, y_train, _ = ctx.decoupage
        return {"X_bruit": (self.bruit(ctx), "300 colonnes de pur hasard, une ligne par ligne du train"),
                "y_train": (y_train, "la vraie cible du train")}

    def scoring(self, ctx):
        return "r2" if ctx.regression else "accuracy"

    def objets(self, ctx):
        f = f_regression if ctx.regression else f_classif
        return f, ctx.modele_lineaire()

    def attendu(self, ctx):
        if "fuite" not in ctx.cache:
            _, _, y_train, _ = ctx.decoupage
            X = self.bruit(ctx)
            f, m = self.objets(ctx)
            X_sel = SelectKBest(f, k=10).fit_transform(X, y_train)
            fuite = cross_val_score(clone(m), X_sel, y_train, cv=ctx.plis(), scoring=self.scoring(ctx)).mean()
            pipe = Pipeline([("selection", SelectKBest(f, k=10)), ("modele", clone(m))])
            propre = cross_val_score(pipe, X, y_train, cv=ctx.plis(), scoring=self.scoring(ctx)).mean()
            ctx.cache["fuite"] = {"fuite": float(fuite), "pipeline": float(propre)}
        return ctx.cache["fuite"]

    def enonce(self, ctx):
        f = "f_regression" if ctx.regression else "f_classif"
        s = "R²" if ctx.regression else "exactitude"
        return ("`X_bruit` contient 300 colonnes tirées au hasard : elles n'ont **aucun** lien avec la cible. Un "
                "modèle honnête ne doit rien pouvoir en tirer.\n\n"
                f"1. **Version piège** : sélectionnez les 10 « meilleures » colonnes avec `SelectKBest({f}, k=10)` "
                f"sur tout `X_bruit`, puis mesurez le {s} du modèle linéaire en validation croisée sur ces 10 "
                "colonnes.\n"
                "2. **Version propre** : mettez la sélection **dans** un `Pipeline` avec le modèle, et mesurez la "
                "validation croisée sur `X_bruit` entier.\n\n"
                f"Plis : `{ctx.code_plis()}`. Comparez.")

    def consigne(self, ctx):
        return "`reponse = {'fuite': …, 'pipeline': …}` : les deux scores moyens de validation croisée."

    def indices(self, ctx):
        return ["Version piège : `SelectKBest(...).fit_transform(X_bruit, y_train)`, puis `cross_val_score` sur le "
                "résultat. Version propre : `cross_val_score(Pipeline([('selection', SelectKBest(...)), "
                "('modele', ...)]), X_bruit, y_train, ...)`.",
                "Dans la version piège, la sélection a vu **toutes** les lignes, y compris celles qui servent "
                "ensuite de validation : elle a choisi les colonnes qui, par hasard, collent à leur cible."]

    def solution(self, ctx):
        f = "f_regression" if ctx.regression else "f_classif"
        imp = "LinearRegression" if ctx.regression else "LogisticRegression"
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        return code(f"from sklearn.feature_selection import SelectKBest, {f}",
                    f"from sklearn.model_selection import cross_val_score, {plis}",
                    f"from sklearn.linear_model import {imp}", "from sklearn.pipeline import Pipeline",
                    f"plis = {ctx.code_plis()}",
                    f"X_sel = SelectKBest({f}, k=10).fit_transform(X_bruit, y_train)",
                    f"fuite = cross_val_score({ctx.code_modele_lineaire()}, X_sel, y_train, cv=plis, scoring={self.scoring(ctx)!r}).mean()",
                    f"pipe = Pipeline([('selection', SelectKBest({f}, k=10)), ('modele', {ctx.code_modele_lineaire()})])",
                    f"propre = cross_val_score(pipe, X_bruit, y_train, cv=plis, scoring={self.scoring(ctx)!r}).mean()",
                    "reponse = {'fuite': fuite, 'pipeline': propre}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("reponse = {'fuite': fuite, 'pipeline': propre}",
                                          "reponse = {'fuite': propre, 'pipeline': fuite}")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"Avec fuite : {fmt(a['fuite'], 3)} ; sans fuite : {fmt(a['pipeline'], 3)}."
            r.resultat = a
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        s = "R²" if ctx.regression else "exactitude"
        ref = "0" if ctx.regression else "la part de la classe majoritaire"
        return (f"Sur du pur hasard, la version piège annonce un {s} de {fmt(a['fuite'], 3)} ; la version propre "
                f"{fmt(a['pipeline'], 3)}, proche de {ref} : la vérité. Toute étape qui **apprend** quelque chose des "
                "données (sélection, imputation, mise à l'échelle) doit être dans le pipeline, sinon la validation "
                "croisée ment.")


# ---------------------------------------------------------------------------
class ValidationCroisee(Mission):
    id, chapitre, titre = "s3.cv", S, "Une mesure qui ne dépend pas d'un seul découpage"
    competences = ("pipe.cv", "pipe.surapprentissage")

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        return {"X_train": (X_train, "variables du train, brutes"), "y_train": (y_train, "cible du train"),
                "pipeline_ref": (ctx.pipeline_reference(), "pipeline de référence (préparation + modèle linéaire), non entraîné")}

    def cles(self, ctx):
        c = ctx.metrique()["cle"]
        return c, f"{c}_ecart_type", f"{c}_train"

    def attendu(self, ctx):
        if "cv_lineaire" not in ctx.cache:
            ctx.cache["cv_lineaire"] = cv_reference(ctx, ctx.pipeline_reference())
        r = ctx.cache["cv_lineaire"]
        a, b, c = self.cles(ctx)
        return {a: r["moyenne"], b: r["ecart_type"], c: r["train"]}

    def enonce(self, ctx):
        n = ctx.metrique()
        return ("Un seul découpage train / test peut être chanceux ou malchanceux. La validation croisée découpe le "
                "train en 5 plis, entraîne 5 fois et mesure 5 fois.\n\n"
                f"Avec `cross_validate`, plis `{ctx.code_plis()}`, scoring `{n['scoring']!r}`, et les scores "
                "d'entraînement (`return_train_score=True`), donnez pour `pipeline_ref` :\n\n"
                f"- la **{n['nom']} moyenne** en validation (dans son vrai sens : "
                + ("une erreur positive" if n["plus_petit"] else "un score entre 0 et 1") + ") ;\n"
                "- son **écart-type** entre les plis (`np.std`) ;\n"
                f"- la **{n['nom']} moyenne sur les plis d'entraînement**.")

    def consigne(self, ctx):
        a, b, c = self.cles(ctx)
        return f"`reponse = {{{a!r}: …, {b!r}: …, {c!r}: …}}`"

    def indices(self, ctx):
        n = ctx.metrique()
        signe = "-" if n["plus_petit"] else ""
        return ["`cross_validate` renvoie un dictionnaire avec `test_score` et `train_score` (un score par pli)."
                + (" Les erreurs y sont négatives (« neg_… ») : remettez le signe." if n["plus_petit"] else ""),
                f"`res = cross_validate(pipeline_ref, X_train, y_train, cv=plis, scoring={n['scoring']!r}, "
                f"return_train_score=True)` ; moyenne : `{signe}res['test_score'].mean()` ; écart-type : "
                "`np.std(res['test_score'])`."]

    def solution(self, ctx):
        n = ctx.metrique()
        signe = "-" if n["plus_petit"] else ""
        a, b, c = self.cles(ctx)
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        return code(f"from sklearn.model_selection import cross_validate, {plis}", f"plis = {ctx.code_plis()}",
                    f"res = cross_validate(pipeline_ref, X_train, y_train, cv=plis, scoring={n['scoring']!r}, return_train_score=True)",
                    f"reponse = {{{a!r}: {signe}res['test_score'].mean(), {b!r}: np.std(res['test_score']), "
                    f"{c!r}: {signe}res['train_score'].mean()}}")

    def fausse(self, ctx):
        return self.solution(ctx).replace("shuffle=True, random_state=42", "shuffle=False")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            a, b, c = self.cles(ctx)
            att = self.attendu(ctx)
            r.message = f"{fmt(att[a], 3)} ± {fmt(att[b], 3)} en validation."
            r.resultat = att
        return r

    def bilan(self, ctx):
        a, b, c = self.cles(ctx)
        att = self.attendu(ctx)
        return (f"L'écart-type entre plis ({fmt(att[b], 3)}) est votre **unité de bruit** : un modèle qui ne fait mieux "
                f"que de quelques centièmes de cette valeur ne fait pas vraiment mieux. Train : {fmt(att[c], 3)}, "
                f"validation : {fmt(att[a], 3)} : un écart faible signale un modèle qui généralise.")


# ---------------------------------------------------------------------------
def grille_reference(ctx) -> dict:
    if "grille" not in ctx.cache:
        X_train, _, y_train, _ = ctx.decoupage
        m = ctx.metrique()
        signe = -1 if m["plus_petit"] else 1
        grille = np.logspace(-3, 3, 13)
        res = {}
        if ctx.regression:
            for nom, modele in (("ridge", Ridge()), ("lasso", Lasso(max_iter=10000))):
                g = GridSearchCV(Pipeline([("prep", ctx.preparation()), ("modele", modele)]),
                                 {"modele__alpha": grille}, cv=ctx.plis(), scoring=m["scoring"])
                g.fit(X_train, y_train)
                res[nom] = {"alpha": float(g.best_params_["modele__alpha"]), "score": float(signe * g.best_score_),
                            "ecart_type": float(g.cv_results_["std_test_score"][g.best_index_])}
        else:
            g = GridSearchCV(Pipeline([("prep", ctx.preparation()), ("modele", LogisticRegression(max_iter=2000))]),
                             {"modele__C": grille}, cv=ctx.plis(), scoring=m["scoring"])
            g.fit(X_train, y_train)
            res["logistique"] = {"C": float(g.best_params_["modele__C"]), "score": float(g.best_score_),
                                 "ecart_type": float(g.cv_results_["std_test_score"][g.best_index_])}
        ctx.cache["grille"] = res
    return ctx.cache["grille"]


class Grille(Mission):
    id, chapitre, titre = "s3.grille", S, "Régler la pénalité"
    competences = ("pipe.grille", "reg.regularisation")
    lourde = True

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        return {"X_train": (X_train, "variables du train, brutes"), "y_train": (y_train, "cible du train"),
                "preparation": (ctx.preparation(), "ColumnTransformer de préparation, non entraîné")}

    def attendu(self, ctx):
        g = grille_reference(ctx)
        if ctx.regression:
            return {"ridge_alpha": g["ridge"]["alpha"], "ridge_score": g["ridge"]["score"],
                    "lasso_alpha": g["lasso"]["alpha"], "lasso_score": g["lasso"]["score"]}
        return {"C": g["logistique"]["C"], "score": g["logistique"]["score"]}

    def enonce(self, ctx):
        n = ctx.metrique()
        if ctx.regression:
            quoi = ("pour **Ridge** et pour **Lasso** (`max_iter=10000`), trouvez le meilleur `alpha` parmi "
                    f"`{LOGSPACE}`")
        else:
            quoi = f"pour la **régression logistique** (`max_iter=2000`), trouvez le meilleur `C` parmi `{LOGSPACE}`"
        return (f"Réglez la pénalité par validation croisée : {quoi}, avec `GridSearchCV`, le pipeline "
                f"`Pipeline([('prep', preparation), ('modele', …)])`, les plis `{ctx.code_plis()}` et le scoring "
                f"`{n['scoring']!r}`.\n\nDonnez le meilleur réglage et la {n['nom']} correspondante (dans son vrai sens).")

    def consigne(self, ctx):
        if ctx.regression:
            return "`reponse = {'ridge_alpha': …, 'ridge_score': …, 'lasso_alpha': …, 'lasso_score': …}`"
        return "`reponse = {'C': …, 'score': …}`"

    def indices(self, ctx):
        p = "modele__alpha" if ctx.regression else "modele__C"
        return [f"Le nom d'un paramètre dans un pipeline s'écrit `etape__parametre` : ici `{p}`. "
                "`best_params_` et `best_score_` donnent le résultat.",
                f"`g = GridSearchCV(Pipeline([('prep', preparation), ('modele', ...)]), {{{p!r}: {LOGSPACE}}}, "
                f"cv=plis, scoring={ctx.metrique()['scoring']!r}).fit(X_train, y_train)`"
                + (" ; l'erreur est `-g.best_score_`." if ctx.regression else "")]

    def solution(self, ctx):
        n = ctx.metrique()
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        debut = [f"from sklearn.model_selection import GridSearchCV, {plis}", "from sklearn.pipeline import Pipeline",
                 f"plis = {ctx.code_plis()}"]
        if ctx.regression:
            return code(*debut, "from sklearn.linear_model import Ridge, Lasso", "reponse = {}",
                        "for nom, modele in [('ridge', Ridge()), ('lasso', Lasso(max_iter=10000))]:",
                        f"    g = GridSearchCV(Pipeline([('prep', preparation), ('modele', modele)]), "
                        f"{{'modele__alpha': {LOGSPACE}}}, cv=plis, scoring={n['scoring']!r}).fit(X_train, y_train)",
                        "    reponse[nom + '_alpha'] = g.best_params_['modele__alpha']",
                        "    reponse[nom + '_score'] = -g.best_score_")
        return code(*debut, "from sklearn.linear_model import LogisticRegression",
                    f"g = GridSearchCV(Pipeline([('prep', preparation), ('modele', LogisticRegression(max_iter=2000))]), "
                    f"{{'modele__C': {LOGSPACE}}}, cv=plis, scoring={n['scoring']!r}).fit(X_train, y_train)",
                    "reponse = {'C': g.best_params_['modele__C'], 'score': g.best_score_}")

    def fausse(self, ctx):
        if ctx.regression:
            return self.solution(ctx).replace("reponse[nom + '_score'] = -g.best_score_",
                                              "reponse[nom + '_score'] = g.best_score_")
        return self.solution(ctx).replace(LOGSPACE, "[1.0]")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=2e-3)
        if r.ok:
            r.resultat = self.attendu(ctx)
            r.message = "Réglage trouvé."
        return r

    def bilan(self, ctx):
        g = grille_reference(ctx)
        if ctx.regression:
            bord = [n for n in ("ridge", "lasso") if g[n]["alpha"] in (1e-3, 1e3)]
            txt = (f"Meilleurs `alpha` : {fmt(g['ridge']['alpha'], 3)} (Ridge), {fmt(g['lasso']['alpha'], 3)} (Lasso). ")
            if bord:
                txt += ("Un réglage au **bord** de la grille veut dire que l'optimum est peut-être au-delà ; un `alpha` "
                        "minuscule veut dire que la pénalité n'aide pas : le modèle ne sur-apprend pas. ")
        else:
            txt = f"Meilleur `C` : {fmt(g['logistique']['C'], 3)}. "
        return txt + ("Attention : `best_score_` a servi à **choisir** ; il est donc un peu optimiste. La mesure "
                      "honnête du modèle retenu se fera sur le test, une seule fois.")


# ---------------------------------------------------------------------------
def aleatoire_reference(ctx) -> dict:
    if "aleatoire" not in ctx.cache:
        from scipy.stats import loguniform, randint, uniform
        from sklearn.linear_model import ElasticNet
        from sklearn.model_selection import RandomizedSearchCV
        from sklearn.tree import DecisionTreeClassifier
        X_train, _, y_train, _ = ctx.decoupage
        m = ctx.metrique()
        if ctx.regression:
            modele = ElasticNet(max_iter=10000)
            espace = {"modele__alpha": loguniform(1e-3, 1e2), "modele__l1_ratio": uniform(0, 1)}
        else:
            modele = DecisionTreeClassifier(random_state=42)
            espace = {"modele__max_depth": randint(1, 15), "modele__min_samples_leaf": randint(1, 40)}
        r = RandomizedSearchCV(Pipeline([("prep", ctx.preparation()), ("modele", modele)]), espace, n_iter=20,
                               cv=ctx.plis(), scoring=m["scoring"], random_state=42).fit(X_train, y_train)
        res = {k.replace("modele__", ""): float(v) for k, v in r.best_params_.items()}
        res["score"] = float(-r.best_score_ if m["plus_petit"] else r.best_score_)
        ctx.cache["aleatoire"] = res
    return ctx.cache["aleatoire"]


class Aleatoire(Mission):
    id, chapitre, titre = "s3.aleatoire", S, "Chercher au hasard, mais bien"
    competences = ("pipe.aleatoire",)
    lourde = True

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        return {"X_train": (X_train, "variables du train, brutes"), "y_train": (y_train, "cible du train"),
                "preparation": (ctx.preparation(), "ColumnTransformer de préparation, non entraîné")}

    def code_espace(self, ctx):
        if ctx.regression:
            return ("{'modele__alpha': loguniform(1e-3, 1e2), 'modele__l1_ratio': uniform(0, 1)}",
                    "ElasticNet(max_iter=10000)", "from sklearn.linear_model import ElasticNet",
                    "from scipy.stats import loguniform, uniform")
        return ("{'modele__max_depth': randint(1, 15), 'modele__min_samples_leaf': randint(1, 40)}",
                "DecisionTreeClassifier(random_state=42)", "from sklearn.tree import DecisionTreeClassifier",
                "from scipy.stats import randint")

    def enonce(self, ctx):
        espace, modele, _, _ = self.code_espace(ctx)
        n = ctx.metrique()
        quoi = ("deux réglages d'**ElasticNet** (pénalité `alpha` et dosage L1/L2 `l1_ratio`)" if ctx.regression
                else "deux réglages d'un **arbre de décision** (profondeur et taille minimale des feuilles)")
        return ("Une grille complète devient vite trop chère : 10 valeurs pour chacun de 3 réglages, c'est 1 000 "
                "modèles × 5 plis. `RandomizedSearchCV` tire au hasard un nombre fixé de combinaisons dans des "
                f"**distributions**.\n\nRéglez {quoi} : 20 tirages (`n_iter=20`), `random_state=42`, plis "
                f"`{ctx.code_plis()}`, scoring `{n['scoring']!r}`, sur le pipeline "
                f"`Pipeline([('prep', preparation), ('modele', {modele})])`, avec l'espace :\n\n"
                f"```python\n{espace}\n```")

    def consigne(self, ctx):
        if ctx.regression:
            return "`reponse = {'alpha': …, 'l1_ratio': …, 'score': …}` (score : la MAE, positive)."
        return f"`reponse = {{'max_depth': …, 'min_samples_leaf': …, 'score': …}}` (score : le {ctx.metrique()['nom']})."

    def indices(self, ctx):
        return ["`from sklearn.model_selection import RandomizedSearchCV` ; mêmes arguments que `GridSearchCV`, avec "
                "`param_distributions`, `n_iter` et `random_state`.",
                "`r = RandomizedSearchCV(pipe, espace, n_iter=20, cv=plis, scoring=..., random_state=42).fit(X_train, y_train)` ; "
                "`r.best_params_` (clés `modele__…`) et `r.best_score_`."]

    def solution(self, ctx):
        espace, modele, imp_m, imp_d = self.code_espace(ctx)
        n = ctx.metrique()
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        signe = "-" if n["plus_petit"] else ""
        return code(f"from sklearn.model_selection import RandomizedSearchCV, {plis}", "from sklearn.pipeline import Pipeline",
                    imp_m, imp_d, f"plis = {ctx.code_plis()}", f"espace = {espace}",
                    f"r = RandomizedSearchCV(Pipeline([('prep', preparation), ('modele', {modele})]), espace, n_iter=20,",
                    f"                       cv=plis, scoring={n['scoring']!r}, random_state=42).fit(X_train, y_train)",
                    "reponse = {k.replace('modele__', ''): v for k, v in r.best_params_.items()}",
                    f"reponse['score'] = {signe}r.best_score_")

    def fausse(self, ctx):
        return self.solution(ctx).replace("random_state=42).fit", "random_state=7).fit")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, aleatoire_reference(ctx), rel=2e-3)
        if r.ok:
            r.message = "Recherche aléatoire reproduite."
            r.resultat = aleatoire_reference(ctx)
        return r

    def bilan(self, ctx):
        return ("Avec 20 tirages, on explore un espace continu qu'une grille couvrirait mal, pour un coût fixé "
                "d'avance. La graine rend la recherche reproductible. Une distribution log-uniforme convient aux "
                "réglages qui varient sur plusieurs ordres de grandeur, comme une pénalité.")


# ---------------------------------------------------------------------------
class Significatif(Mission):
    id, chapitre, titre = "s3.significatif", S, "Un vrai gain, ou du bruit ?"
    competences = ("metier.significatif", "pipe.cv")
    lourde = True
    type = "decision"

    def chiffres(self, ctx):
        cv = ValidationCroisee().attendu(ctx)
        cle = ctx.metrique()["cle"]
        g = grille_reference(ctx)
        meilleur = g["ridge"] if ctx.regression else g["logistique"]
        nom = "Ridge réglé" if ctx.regression else "la logistique réglée"
        ecart = (cv[cle] - meilleur["score"]) if ctx.metrique()["plus_petit"] else (meilleur["score"] - cv[cle])
        return {"base": cv[cle], "std": cv[f"{cle}_ecart_type"], "regle": meilleur["score"], "ecart": ecart, "nom": nom}

    def enonce(self, ctx):
        c = self.chiffres(ctx)
        n = ctx.metrique()["nom"]
        sens = "plus petit est meilleur" if ctx.metrique()["plus_petit"] else "plus grand est meilleur"
        return (f"Validation croisée (5 plis, {sens}) :\n\n"
                f"- modèle linéaire par défaut : **{n} = {fmt(c['base'], 4)}**, écart-type entre plis **{fmt(c['std'], 4)}** ;\n"
                f"- {c['nom']} : **{n} = {fmt(c['regle'], 4)}**.\n\n"
                "La cheffe de projet vous demande de trancher.")

    def questions(self, ctx):
        c = self.chiffres(ctx)
        vrai = abs(c["ecart"]) > c["std"]
        bon1 = ("Oui : l'écart dépasse la variation d'un pli à l'autre" if vrai and c["ecart"] > 0 else
                "Non : l'écart est plus petit que la variation d'un pli à l'autre")
        q1 = q_choix("gain", f"« {c['nom'].capitalize()} fait-il vraiment mieux que le modèle par défaut ? »",
                     ["Oui : l'écart dépasse la variation d'un pli à l'autre",
                      "Non : l'écart est plus petit que la variation d'un pli à l'autre",
                      "Oui : toute amélioration du score compte"])
        bon2 = ("Le modèle réglé, car son gain est réel" if vrai and c["ecart"] > 0 else
                "Le plus simple, car les performances sont équivalentes")
        q2 = q_choix("choix", "« Lequel gardez-vous ? »",
                     ["Le plus simple, car les performances sont équivalentes",
                      "Le modèle réglé, car son gain est réel",
                      "Celui qui a le meilleur score sur le test"])
        q3 = q_choix("optimiste", "« Pourquoi le meilleur score de GridSearchCV est-il un peu optimiste ? »",
                     ["Il a servi à choisir le réglage : il profite en partie de la chance des plis",
                      "Parce que GridSearchCV utilise le jeu de test",
                      "Il n'est pas optimiste : c'est une mesure exacte"])
        return [(q1, bon1), (q2, bon2),
                (q3, "Il a servi à choisir le réglage : il profite en partie de la chance des plis")]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=3)

    def bilan(self, ctx):
        c = self.chiffres(ctx)
        return (f"Écart : {fmt(c['ecart'], 4)} ; bruit entre plis : {fmt(c['std'], 4)}. À performance équivalente, "
                "le modèle le plus simple gagne : moins de réglages, coefficients lisibles, moins de surprises en "
                "production.")


# ---------------------------------------------------------------------------
def modeles_ensemble(ctx) -> dict:
    from lightgbm import LGBMClassifier, LGBMRegressor
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
    from xgboost import XGBClassifier, XGBRegressor
    if ctx.regression:
        return {"foret": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
                "xgboost": XGBRegressor(n_estimators=200, learning_rate=0.05, max_depth=4, random_state=42, n_jobs=4),
                "lightgbm": LGBMRegressor(n_estimators=200, learning_rate=0.05, random_state=42, verbose=-1, n_jobs=4)}
    return {"foret": RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1),
            "xgboost": XGBClassifier(n_estimators=200, learning_rate=0.05, max_depth=4, random_state=42, n_jobs=4),
            "lightgbm": LGBMClassifier(n_estimators=200, learning_rate=0.05, random_state=42, verbose=-1, n_jobs=4)}


CODE_ENSEMBLES_R = ("{'foret': RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),\n"
                    "           'xgboost': XGBRegressor(n_estimators=200, learning_rate=0.05, max_depth=4, random_state=42, n_jobs=4),\n"
                    "           'lightgbm': LGBMRegressor(n_estimators=200, learning_rate=0.05, random_state=42, verbose=-1, n_jobs=4)}")
CODE_ENSEMBLES_C = CODE_ENSEMBLES_R.replace("Regressor", "Classifier")


def y_entier(ctx, y):
    """XGBoost veut des classes numérotées 0..k-1 : on code les classes textuelles."""
    if ctx.regression or ctx.tache.binaire:
        return y
    return y.map({c: i for i, c in enumerate(ctx.tache.classes)})


def ensembles_reference(ctx) -> dict:
    if "ensembles" not in ctx.cache:
        X_train, _, y_train, _ = ctx.decoupage
        y = y_entier(ctx, y_train)
        res = {}
        m = ctx.metrique()
        for nom, modele in modeles_ensemble(ctx).items():
            pipe = Pipeline([("prep", ctx.preparation()), ("modele", modele)])
            s = cross_val_score(pipe, X_train, y, cv=ctx.plis(), scoring=m["scoring"])
            res[nom] = {"moyenne": float(-s.mean() if m["plus_petit"] else s.mean()), "ecart_type": float(np.std(s))}
        ctx.cache["ensembles"] = res
    return ctx.cache["ensembles"]


class Ensembles(Mission):
    id, chapitre, titre = "s3.ensembles", S, "Forêts et boosting"
    competences = ("ens.foret", "ens.boosting", "pipe.cv")
    lourde = True

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        d = {"X_train": (X_train, "variables du train, brutes"), "y_train": (y_train, "cible du train"),
             "preparation": (ctx.preparation(), "ColumnTransformer de préparation, non entraîné")}
        if not ctx.regression and not ctx.tache.binaire:
            d["y_train_code"] = (y_entier(ctx, y_train), "cible du train, classes numérotées 0, 1, 2… (pour XGBoost)")
        return d

    def enonce(self, ctx):
        n = ctx.metrique()
        y = "y_train" if ctx.regression or ctx.tache.binaire else "y_train_code"
        return ("Les modèles linéaires additionnent des effets. Les méthodes d'ensemble combinent des centaines "
                "d'arbres : elles captent seules les interactions et les seuils, au prix de la lisibilité.\n\n"
                "Évaluez en validation croisée trois modèles, chacun dans `Pipeline([('prep', preparation), "
                f"('modele', …)])`, avec les plis `{ctx.code_plis()}` et le scoring `{n['scoring']!r}`, sur "
                f"`X_train` et `{y}` :\n\n```python\nmodeles = {CODE_ENSEMBLES_R if ctx.regression else CODE_ENSEMBLES_C}\n```")

    def consigne(self, ctx):
        return (f"`reponse` : Series nom du modèle → {ctx.metrique()['nom']} moyenne en validation "
                "(dans son vrai sens).")

    def indices(self, ctx):
        return ["Une boucle sur le dictionnaire ; pour chaque modèle, `cross_val_score(Pipeline(...), X_train, y, "
                "cv=plis, scoring=...)`, puis la moyenne.",
                "`from sklearn.ensemble import RandomForest…` ; `from xgboost import XGB…` ; "
                "`from lightgbm import LGBM…`. `pd.Series(dictionnaire)` pour finir."]

    def solution(self, ctx):
        n = ctx.metrique()
        signe = "-" if n["plus_petit"] else ""
        suf = "Regressor" if ctx.regression else "Classifier"
        y = "y_train" if ctx.regression or ctx.tache.binaire else "y_train_code"
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        return code(f"from sklearn.ensemble import RandomForest{suf}", f"from xgboost import XGB{suf}",
                    f"from lightgbm import LGBM{suf}", f"from sklearn.model_selection import cross_val_score, {plis}",
                    "from sklearn.pipeline import Pipeline", f"plis = {ctx.code_plis()}",
                    f"modeles = {CODE_ENSEMBLES_R if ctx.regression else CODE_ENSEMBLES_C}",
                    "scores = {}", "for nom, modele in modeles.items():",
                    "    pipe = Pipeline([('prep', preparation), ('modele', modele)])",
                    f"    scores[nom] = {signe}cross_val_score(pipe, X_train, {y}, cv=plis, scoring={n['scoring']!r}).mean()",
                    "reponse = pd.Series(scores)")

    def fausse(self, ctx):
        return self.solution(ctx).replace("RandomForest" + ("Regressor" if ctx.regression else "Classifier") + "(n_estimators=100",
                                          "RandomForest" + ("Regressor" if ctx.regression else "Classifier") + "(n_estimators=5")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = pd.Series({k: x["moyenne"] for k, x in ensembles_reference(ctx).items()})
        r = comparer_series(v, a, "`reponse`", rel=2e-3)
        if r.ok:
            r.message = "Comparaison faite."
            r.resultat = {k: float(x) for k, x in a.items()}
        return r

    def bilan(self, ctx):
        e = ensembles_reference(ctx)
        cv = ValidationCroisee().attendu(ctx)
        cle = ctx.metrique()["cle"]
        plus_petit = ctx.metrique()["plus_petit"]
        meilleur = min(e, key=lambda k: e[k]["moyenne"]) if plus_petit else max(e, key=lambda k: e[k]["moyenne"])
        return (f"Meilleur ensemble : {meilleur} ({fmt(e[meilleur]['moyenne'], 4)}), contre {fmt(cv[cle], 4)} pour le "
                "modèle linéaire. Si l'ensemble gagne nettement, c'est qu'il capte une structure (seuils, "
                "interactions) que le linéaire ne voit pas : on peut alors chercher la variable qui la décrit, et "
                "garder un modèle lisible, ou accepter la boîte noire en l'expliquant (importance par permutation).")


# ---------------------------------------------------------------------------
class Importance(Mission):
    id, chapitre, titre = "s3.importance", S, "Qu'est-ce qui compte vraiment ?"
    competences = ("pipe.importance",)

    def fournies(self, ctx):
        _, X_test, _, y_test = ctx.decoupage
        return {"pipeline_final": (pipeline_final(ctx), "pipeline linéaire entraîné sur le train"),
                "X_test": (X_test, "variables du test, brutes"), "y_test": (y_test, "cible du test")}

    def attendu(self, ctx) -> pd.Series:
        if "importance" not in ctx.cache:
            from sklearn.inspection import permutation_importance
            _, X_test, _, y_test = ctx.decoupage
            r = permutation_importance(pipeline_final(ctx), X_test, y_test, n_repeats=10, random_state=42,
                                       scoring=ctx.metrique()["scoring"])
            ctx.cache["importance"] = pd.Series(r.importances_mean, index=X_test.columns)
        return ctx.cache["importance"]

    def enonce(self, ctx):
        return ("Les coefficients ne se comparent pas toujours bien (variables one-hot, corrélations). "
                "L'**importance par permutation** est plus parlante : on mélange une colonne du test au hasard et "
                "on regarde de combien le score se dégrade. Plus il se dégrade, plus la variable compte.\n\n"
                f"Calculez-la pour `pipeline_final` sur le test : `n_repeats=10`, `random_state=42`, scoring "
                f"`{ctx.metrique()['scoring']!r}`.")

    def consigne(self, ctx):
        return "`importances` : Series colonne → importance moyenne ; `reponse` : la variable la plus importante."

    def indices(self, ctx):
        return ["`from sklearn.inspection import permutation_importance` ; le résultat a un attribut "
                "`importances_mean`, dans l'ordre des colonnes de `X_test`.",
                f"`r = permutation_importance(pipeline_final, X_test, y_test, n_repeats=10, random_state=42, "
                f"scoring={ctx.metrique()['scoring']!r})` ; `importances = pd.Series(r.importances_mean, "
                "index=X_test.columns)` ; `reponse = importances.idxmax()`"]

    def solution(self, ctx):
        return code("from sklearn.inspection import permutation_importance",
                    f"r = permutation_importance(pipeline_final, X_test, y_test, n_repeats=10, random_state=42, "
                    f"scoring={ctx.metrique()['scoring']!r})",
                    "importances = pd.Series(r.importances_mean, index=X_test.columns)",
                    "reponse = importances.idxmax()")

    def fausse(self, ctx):
        return self.solution(ctx).replace("n_repeats=10", "n_repeats=2")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "importances")
        if err:
            return err
        a = self.attendu(ctx)
        r = comparer_series(v, a, "`importances`", rel=1e-3)
        if not r.ok:
            return r
        rep, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_texte(rep, a.idxmax(), "la variable")
        if r.ok:
            r.message = f"`{a.idxmax()}` est la variable dont le modèle dépend le plus."
            r.resultat = {k: float(x) for k, x in a.sort_values(ascending=False).items()}
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx).sort_values(ascending=False)
        faibles = [k for k, x in a.items() if x <= 0.01 * max(a.max(), 1e-12)]
        txt = f"Ordre d'importance : {', '.join(f'`{k}`' for k in a.index[:4])}. "
        if faibles:
            txt += (f"{', '.join(f'`{k}`' for k in faibles)} n'apporte{'nt' if len(faibles) > 1 else ''} presque "
                    "rien : on pourrait simplifier le modèle. ")
        return txt + "C'est le graphique à montrer au client pour expliquer « ce qui fait le prix »."


# ---------------------------------------------------------------------------
class Hypotheses(Mission):
    id, chapitre, titre = "s3.hypotheses", S, "Vérifier les hypothèses de la régression"
    competences = ("reg.hypotheses", "reg.residus")

    def disponible(self, ctx):
        return None if ctx.regression else "réservée à la régression"

    def fournies(self, ctx):
        p = ctx.prepare
        _, _, y_train, _ = ctx.decoupage
        return {"X_train_prep": (p["X_train_prep"], "train préparé"), "y_train": (y_train, "cible du train")}

    def attendu(self, ctx):
        import statsmodels.api as sm
        from statsmodels.stats.diagnostic import het_breuschpagan
        _, _, y_train, _ = ctx.decoupage
        X = sm.add_constant(ctx.prepare["X_train_prep"])
        res = sm.OLS(np.asarray(y_train, float), X).fit()
        p = float(het_breuschpagan(res.resid, X)[1])
        return p

    def enonce(self, ctx):
        return ("Les intervalles de confiance « théoriques » de la régression supposent que la dispersion des "
                "erreurs est la même partout (**homoscédasticité**). Le test de **Breusch-Pagan** le vérifie.\n\n"
                "Ajustez une régression `statsmodels` (`sm.OLS`) de `y_train` sur `X_train_prep` **avec une "
                "constante**, puis appliquez `het_breuschpagan` à ses résidus. Donnez la p-valeur du test (2ᵉ "
                "élément du résultat), et concluez au seuil de 5 %.")

    def consigne(self, ctx):
        return "`p_valeur` : nombre ; `heteroscedastique` : True ou False."

    def indices(self, ctx):
        return ["`from statsmodels.stats.diagnostic import het_breuschpagan` ; il prend les résidus et la matrice "
                "des variables (avec constante).",
                "`X = sm.add_constant(X_train_prep)` ; `res = sm.OLS(y_train, X).fit()` ; "
                "`p_valeur = het_breuschpagan(res.resid, X)[1]` ; `heteroscedastique = p_valeur < 0.05`"]

    def solution(self, ctx):
        return code("import statsmodels.api as sm", "from statsmodels.stats.diagnostic import het_breuschpagan",
                    "X = sm.add_constant(X_train_prep)", "res = sm.OLS(np.asarray(y_train, float), X).fit()",
                    "p_valeur = het_breuschpagan(res.resid, X)[1]", "heteroscedastique = p_valeur < 0.05")

    def fausse(self, ctx):
        return self.solution(ctx).replace("heteroscedastique = p_valeur < 0.05", "heteroscedastique = p_valeur > 0.05")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "p_valeur")
        if err:
            return err
        a = self.attendu(ctx)
        r = comparer_nombre(v, a, "la p-valeur", rel=1e-3, abs_=1e-12)
        if not r.ok:
            return r
        h, err = lire_ou_echec(noyau, "heteroscedastique")
        if err:
            return err
        if bool(h) != (a < 0.05):
            return Verdict.echec("La p-valeur est juste, mais la conclusion est inversée : une p-valeur **sous** "
                                 "5 % rejette l'hypothèse d'une dispersion constante.")
        return Verdict.reussite(f"p-valeur {a:.3g} : " + ("dispersion non constante." if a < 0.05 else
                                                         "pas de preuve d'une dispersion non constante."),
                                resultat={"p_valeur": a, "heteroscedastique": a < 0.05})

    def bilan(self, ctx):
        a = self.attendu(ctx)
        if a < 0.05:
            return ("La dispersion des erreurs varie selon les profils. Les prédictions restent utilisables, mais les "
                    "intervalles de confiance théoriques ne le sont pas : annoncez plutôt une marge mesurée (l'erreur "
                    "observée sur le test, par segment).")
        return ("Rien ne permet de rejeter une dispersion constante. Cela ne prouve pas qu'elle l'est : un test qui "
                "ne rejette pas manque peut-être simplement de données.")


# ---------------------------------------------------------------------------
def lignes_comparatif(ctx) -> dict:
    """Mesures de référence des modèles du comparatif : CV (moyenne, écart-type) et test."""
    if "comparatif" not in ctx.cache:
        X_train, X_test, y_train, y_test = ctx.decoupage
        naif = DummyRegressor() if ctx.regression else DummyClassifier(strategy="most_frequent")
        lin_nom = "lineaire" if ctx.regression else "logistique"
        cle = ctx.metrique()["cle"]
        res = {}
        for nom, pipe in (("naif", Pipeline([("prep", ctx.preparation()), ("modele", naif)])),
                          (lin_nom, ctx.pipeline_reference())):
            cv = cv_reference(ctx, pipe)
            pipe.fit(X_train, y_train)
            res[nom] = {f"{cle}_cv": cv["moyenne"], f"{cle}_cv_std": cv["ecart_type"],
                        f"{cle}_test": ctx.mesures(y_test, pipe.predict(X_test))[cle]}
        ctx.cache["comparatif"] = res
    return ctx.cache["comparatif"]


class Comparatif(Mission):
    id, chapitre, titre = "s3.comparatif", S, "Le tableau comparatif final"
    competences = ("metier.recommandation", "pipe.cv", "pipe.baseline")
    lourde = True

    def fournies(self, ctx):
        return fournir_preparation(ctx)

    def colonnes(self, ctx):
        c = ctx.metrique()["cle"]
        return [f"{c}_cv", f"{c}_cv_std", f"{c}_test", "points_forts", "points_faibles"]

    def lignes(self, ctx):
        return (["naif", "lineaire", "ridge", "lasso", "foret", "boosting"] if ctx.regression
                else ["naif", "logistique", "logistique_l1", "foret", "boosting"])

    def enonce(self, ctx):
        n = ctx.metrique()
        lignes = ", ".join(f"`{l}`" for l in self.lignes(ctx))
        lin = "lineaire" if ctx.regression else "logistique"
        return ("Le livrable central du brief : un tableau qui compare les modèles sur les mêmes bases, avec leurs "
                "points forts et faibles.\n\n"
                "Écrivez d'abord une fonction `banc(pipe)` qui évalue n'importe quel pipeline **de la même façon** : "
                f"validation croisée sur le train (plis `{ctx.code_plis()}`, scoring `{n['scoring']!r}`), puis "
                "entraînement sur tout le train et mesure sur le test.\n\n"
                f"Construisez ensuite le DataFrame `comparatif`, avec au moins quatre lignes parmi {lignes} (dont "
                f"`naif` et `{lin}`), et les colonnes : `{'`, `'.join(self.colonnes(ctx))}`. Les deux dernières "
                "sont des phrases courtes.")

    def consigne(self, ctx):
        return "`comparatif` : DataFrame, un modèle par ligne (index), mesures et appréciations en colonnes."

    def indices(self, ctx):
        c = ctx.metrique()["cle"]
        return ["La fonction renvoie un dictionnaire `{'…_cv': moyenne, '…_cv_std': écart-type, '…_test': mesure}` ; "
                "`pd.DataFrame({nom: banc(pipe) for nom, pipe in …}).T` met les modèles en lignes.",
                f"Le naïf : `DummyRegressor()` ou `DummyClassifier(strategy='most_frequent')` dans le même pipeline. "
                f"Clés : `{c}_cv`, `{c}_cv_std`, `{c}_test`. Ajoutez ensuite les colonnes de texte."]

    def solution(self, ctx):
        n = ctx.metrique()
        signe = "-" if n["plus_petit"] else ""
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        c = n["cle"]
        if ctx.regression:
            imp = ["from sklearn.dummy import DummyRegressor",
                   "from sklearn.linear_model import LinearRegression, Ridge, Lasso",
                   "from sklearn.ensemble import RandomForestRegressor"]
            modeles = ("{'naif': DummyRegressor(), 'lineaire': LinearRegression(), 'ridge': Ridge(alpha=1.0), "
                       "'foret': RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)}")
            textes = ("{'naif': ('repère plancher', 'ne prédit rien'), 'lineaire': ('simple, coefficients lisibles', "
                      "'ne voit pas les interactions'), 'ridge': ('stable si variables corrélées', 'un réglage de plus'), "
                      "'foret': ('capte seuils et interactions', 'boîte noire, plus lourde')}")
        else:
            imp = ["from sklearn.dummy import DummyClassifier", "from sklearn.linear_model import LogisticRegression",
                   "from sklearn.ensemble import RandomForestClassifier"]
            modeles = ("{'naif': DummyClassifier(strategy='most_frequent'), 'logistique': LogisticRegression(max_iter=2000), "
                       "'logistique_l1': LogisticRegression(penalty='l1', solver='saga', max_iter=5000, random_state=42), "
                       "'foret': RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)}")
            textes = ("{'naif': ('repère plancher', 'ne détecte rien'), 'logistique': ('simple, lisible', "
                      "'frontière linéaire'), 'logistique_l1': ('sélectionne les variables', 'un réglage de plus'), "
                      "'foret': ('capte seuils et interactions', 'boîte noire')}")
        return code(f"from sklearn.model_selection import cross_val_score, {plis}", "from sklearn.base import clone",
                    "from sklearn.pipeline import Pipeline", *imp, import_mesures(ctx), f"plis = {ctx.code_plis()}", "",
                    "def banc(pipe):",
                    f"    s = cross_val_score(clone(pipe), X_train, y_train, cv=plis, scoring={n['scoring']!r})",
                    "    pipe = clone(pipe).fit(X_train, y_train)",
                    f"    test = {code_mesures(ctx, 'y_test', 'pipe.predict(X_test)')}[{c!r}]",
                    f"    return {{{c + '_cv'!r}: {signe}s.mean(), {c + '_cv_std'!r}: np.std(s), {c + '_test'!r}: test}}", "",
                    f"modeles = {modeles}",
                    "comparatif = pd.DataFrame({nom: banc(Pipeline([('prep', preparation), ('modele', m)])) for nom, m in modeles.items()}).T",
                    f"textes = {textes}",
                    "comparatif['points_forts'] = [textes[i][0] for i in comparatif.index]",
                    "comparatif['points_faibles'] = [textes[i][1] for i in comparatif.index]",
                    "comparatif")

    def fausse(self, ctx):
        c = ctx.metrique()["cle"]
        return self.solution(ctx).replace(f", {c + '_cv_std'!r}: np.std(s)", "")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "comparatif")
        if err:
            return err
        if not isinstance(v, pd.DataFrame):
            return Verdict.echec("`comparatif` doit être un DataFrame.")
        t = v.rename(index=normaliser_texte, columns=normaliser_texte)
        manquantes = [c for c in self.colonnes(ctx) if c not in t.columns]
        if manquantes:
            return Verdict.echec(f"Colonnes manquantes : {', '.join(manquantes)}.")
        autorisees = set(self.lignes(ctx))
        inconnues = [i for i in t.index if i not in autorisees]
        if inconnues:
            return Verdict.echec(f"Lignes inconnues : {', '.join(inconnues)}. Noms possibles : {', '.join(self.lignes(ctx))}.")
        if len(t) < 4:
            return Verdict.echec(f"{len(t)} modèles : il en faut au moins quatre.")
        ref = lignes_comparatif(ctx)
        for nom in ref:
            if nom not in t.index:
                return Verdict.echec(f"La ligne `{nom}` est obligatoire : c'est le point de comparaison.")
        details = []
        for nom, mesures in ref.items():
            for col, val in mesures.items():
                obtenu = nombre(t.loc[nom, col])
                if obtenu is None or not proche(obtenu, val, 2e-3, 1e-6):
                    return Verdict.echec(f"`{nom}` / `{col}` ne correspond pas au calcul de référence. Vérifiez la "
                                         "fonction `banc` : mêmes plis, même scoring, signe, `np.std`.", details)
            details.append(f"✓ ligne `{nom}` exacte")
        for nom in t.index:
            for col in ("points_forts", "points_faibles"):
                if not isinstance(t.loc[nom, col], str) or len(t.loc[nom, col].strip()) < 4:
                    return Verdict.echec(f"`{nom}` : la colonne `{col}` doit contenir une phrase courte.", details)
            for col in self.colonnes(ctx)[:3]:
                x = nombre(t.loc[nom, col])
                if x is None or not math.isfinite(x):
                    return Verdict.echec(f"`{nom}` / `{col}` n'est pas un nombre.", details)
        resume = {i: {c: (nombre(t.loc[i, c]) if c in self.colonnes(ctx)[:3] else t.loc[i, c])
                      for c in self.colonnes(ctx)} for i in t.index}
        return Verdict.reussite(f"Comparatif de {len(t)} modèles, prêt pour la soutenance.", details,
                                resultat={"comparatif": resume})

    def bilan(self, ctx):
        return ("La fonction `banc` est la vraie compétence : tous les modèles passent par la même mesure, sur les "
                "mêmes plis. Sans elle, un écart entre deux lignes peut venir du découpage plutôt que du modèle.")


# ---------------------------------------------------------------------------
ORDRE_SIMPLICITE = ["lineaire", "logistique", "ridge", "lasso", "logistique_reglee", "foret", "xgboost", "lightgbm"]
LIBELLES = {"lineaire": "Régression linéaire", "logistique": "Régression logistique", "ridge": "Ridge réglé",
            "lasso": "Lasso réglé", "logistique_reglee": "Logistique réglée (C)", "foret": "Forêt aléatoire",
            "xgboost": "XGBoost", "lightgbm": "LightGBM"}


def candidats_finaux(ctx) -> dict:
    cv = ValidationCroisee().attendu(ctx)
    cle = ctx.metrique()["cle"]
    res = {("lineaire" if ctx.regression else "logistique"): {"moyenne": cv[cle], "ecart_type": cv[f"{cle}_ecart_type"]}}
    g = grille_reference(ctx)
    if ctx.regression:
        res["ridge"] = {"moyenne": g["ridge"]["score"], "ecart_type": g["ridge"]["ecart_type"]}
        res["lasso"] = {"moyenne": g["lasso"]["score"], "ecart_type": g["lasso"]["ecart_type"]}
    else:
        res["logistique_reglee"] = {"moyenne": g["logistique"]["score"], "ecart_type": g["logistique"]["ecart_type"]}
    res.update(ensembles_reference(ctx))
    return res


def choix_reference(ctx) -> str:
    """Le plus simple des modèles dont la moyenne est à moins d'un écart-type du meilleur."""
    c = candidats_finaux(ctx)
    petit = ctx.metrique()["plus_petit"]
    meilleur = min(c, key=lambda k: c[k]["moyenne"]) if petit else max(c, key=lambda k: c[k]["moyenne"])
    seuil = c[meilleur]["ecart_type"]
    proches = [k for k in c if abs(c[k]["moyenne"] - c[meilleur]["moyenne"]) <= seuil]
    return min(proches, key=ORDRE_SIMPLICITE.index)


class ChoixFinal(Mission):
    id, chapitre, titre = "s3.choix", S, "La recommandation"
    competences = ("metier.recommandation", "metier.significatif")
    lourde = True
    type = "decision"
    demandeur = "client"

    def enonce(self, ctx):
        c = candidats_finaux(ctx)
        n = ctx.metrique()
        sens = "plus petit est meilleur" if n["plus_petit"] else "plus grand est meilleur"
        lignes = "\n".join(f"| {LIBELLES[k]} | {fmt(v['moyenne'], 4)} | {fmt(v['ecart_type'], 4)} |"
                           for k, v in sorted(c.items(), key=lambda kv: ORDRE_SIMPLICITE.index(kv[0])))
        return ("Le client attend une recommandation. Voici les résultats de validation croisée de tous les "
                f"modèles essayés ({n['nom']}, {sens}), du plus simple au plus complexe :\n\n"
                f"| Modèle | {n['nom']} (moyenne) | Écart-type entre plis |\n|---|---:|---:|\n{lignes}\n\n"
                "Règle du cabinet : parmi les modèles dont la moyenne est **à moins d'un écart-type du meilleur**, "
                "on recommande **le plus simple**.")

    def questions(self, ctx):
        c = candidats_finaux(ctx)
        bon = LIBELLES[choix_reference(ctx)]
        q1 = q_choix("modele", "« Quel modèle recommandez-vous ? »", [LIBELLES[k] for k in sorted(c, key=ORDRE_SIMPLICITE.index)])
        q2 = q_choix("pourquoi", "« Pourquoi celui-là ? »",
                     ["Ses performances sont équivalentes au meilleur, et il est plus simple à expliquer et à maintenir",
                      "C'est celui qui a le meilleur score, même de très peu",
                      "C'est le plus récent des algorithmes"])
        bon2 = "Ses performances sont équivalentes au meilleur, et il est plus simple à expliquer et à maintenir"
        petit = ctx.metrique()["plus_petit"]
        meilleur = min(c, key=lambda k: c[k]["moyenne"]) if petit else max(c, key=lambda k: c[k]["moyenne"])
        if choix_reference(ctx) == meilleur:
            bon2 = ("Il est nettement meilleur que les modèles plus simples : le gain dépasse le bruit entre plis")
            q2["options"][1] = bon2
        return [(q1, bon), (q2, bon2)]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        v = noter_questions(self.questions(ctx), reponses, seuil=2)
        if v.ok:
            v.resultat = {"modele": choix_reference(ctx)}
        return v

    def bilan(self, ctx):
        k = choix_reference(ctx)
        return (f"Recommandation : {LIBELLES[k]}. La complexité a un coût (explications, maintenance, risque de "
                "comportement étrange sur des cas rares) ; elle doit se payer par un gain mesurable.")


# ---------------------------------------------------------------------------
class Sauvegarde(Mission):
    id, chapitre, titre = "s3.sauvegarde", S, "Livrer le modèle"
    competences = ("pipe.sauvegarde", "pd.export")

    def fournies(self, ctx):
        _, X_test, _, _ = ctx.decoupage
        return {"pipeline_final": (pipeline_final(ctx), "le pipeline retenu, entraîné"),
                "X_test": (X_test, "variables du test"),
                "metriques_test": (mesures_test(ctx, pipeline_final(ctx)), "ses mesures sur le test")}

    def enonce(self, ctx):
        return ("Le modèle doit pouvoir servir sans votre notebook. Livrez-le dans le dossier `modeles/` (à créer) :\n\n"
                "1. `modeles/modele.joblib` : `pipeline_final`, sauvegardé avec `joblib` ;\n"
                "2. `modeles/modele.json` : ses métadonnées, avec au moins les clés `date` (texte), `colonnes` "
                "(la liste des colonnes attendues en entrée, dans l'ordre) et `metriques` (le dictionnaire "
                "`metriques_test`).\n\n"
                "Sans métadonnées, personne ne saura dans six mois ce que ce fichier attend ni ce qu'il vaut.")

    def consigne(self, ctx):
        return "Les deux fichiers, dans `modeles/` (dossier de travail de la partie)."

    def indices(self, ctx):
        return ["`import joblib` ; `joblib.dump(objet, chemin)`. Pour le JSON : `json.dump(dictionnaire, fichier)`. "
                "`os.makedirs('modeles', exist_ok=True)` crée le dossier.",
                "`meta = {'date': str(pd.Timestamp.now()), 'colonnes': list(X_test.columns), 'metriques': metriques_test}` ; "
                "`with open('modeles/modele.json', 'w', encoding='utf-8') as f: json.dump(meta, f, indent=2)`"]

    def solution(self, ctx):
        return code("import joblib, json, os", "os.makedirs('modeles', exist_ok=True)",
                    "joblib.dump(pipeline_final, 'modeles/modele.joblib')",
                    "meta = {'date': str(pd.Timestamp.now()), 'colonnes': list(X_test.columns), 'metriques': metriques_test}",
                    "with open('modeles/modele.json', 'w', encoding='utf-8') as f:",
                    "    json.dump(meta, f, indent=2, ensure_ascii=False)")

    def fausse(self, ctx):
        return code("import joblib, os, shutil", "shutil.rmtree('modeles', ignore_errors=True)",
                    "os.makedirs('modeles', exist_ok=True)", "joblib.dump(pipeline_final, 'modeles/modele.joblib')")

    def verifier(self, ctx, noyau):
        # Le serveur ne relit que des fichiers ordinaires du dossier de travail, sans jonction (R-SEC-24) ; le modèle,
        # lui, n'est rechargé que par le noyau.
        f_mod = chemin_du_travail(ctx, "modeles", "modele.joblib")
        if f_mod is None:
            return Verdict.echec("Je ne trouve pas `modeles/modele.joblib` dans le dossier de travail.")
        # Recharger un joblib peut exécuter du code : c'est le noyau qui le recharge, jamais le serveur (R-SEC-12).
        charger = "__import__('joblib').load(_chemin)"
        try:
            noyau.evaluer(f"type({charger}).__name__", _chemin=str(f_mod))
        except ErreurNoyau as exc:
            return Verdict.echec("`modele.joblib` ne se recharge pas.", erreur=erreur_de(exc))
        _, X_test, _, _ = ctx.decoupage
        try:
            p = noyau.evaluer(f"{charger}.predict(_X).tolist()", _chemin=str(f_mod), _X=X_test)
        except ObjetNonTransmis:
            raise  # prédictions hors de la liste d'échange : M-NO-06, essai non compté (R-NO-10)
        except ErreurNoyau as exc:
            return Verdict.echec("Le modèle rechargé ne prédit pas sur des données brutes.", erreur=erreur_de(exc))
        p_ref = pipeline_final(ctx).predict(X_test)
        memes = (np.allclose(np.asarray(p, float), np.asarray(p_ref, float)) if ctx.regression
                 else np.array_equal(np.asarray(p), np.asarray(p_ref)))
        if not memes:
            return Verdict.echec("Le modèle sauvegardé ne donne pas les mêmes prédictions que `pipeline_final`.")
        brut_meta = lire_du_travail(ctx, "modeles", "modele.json")
        if brut_meta is None:
            return Verdict.echec("Le modèle est là, mais pas `modeles/modele.json` : il manque les métadonnées.")
        try:
            meta = json.loads(brut_meta.decode("utf-8"))
        except Exception as exc:
            return Verdict.echec("`modele.json` n'est pas un JSON valide.", erreur=erreur_de(exc))
        for cle in ("date", "colonnes", "metriques"):
            if cle not in meta:
                return Verdict.echec(f"`modele.json` n'a pas la clé `{cle}`.")
        if list(meta["colonnes"]) != list(X_test.columns):
            return Verdict.echec("`colonnes` doit être la liste exacte des colonnes d'entrée, dans l'ordre.")
        if not isinstance(meta["metriques"], dict) or not meta["metriques"]:
            return Verdict.echec("`metriques` doit être un dictionnaire de mesures.")
        return Verdict.reussite("Modèle livré avec ses métadonnées.", ["✓ modele.joblib", "✓ modele.json"])

    def bilan(self, ctx):
        return ("Un `.joblib` se recharge avec la **même version** de scikit-learn : notez-la aussi dans les "
                "métadonnées (`sklearn.__version__`). Et ne rechargez jamais un fichier joblib d'origine inconnue : "
                "le charger peut exécuter du code.")


# ---------------------------------------------------------------------------
class FonctionPrediction(Mission):
    id, chapitre, titre = "s3.api", S, "Une fonction de prédiction pour l'application"
    competences = ("pipe.api", "metier.vulgarisation")

    def fournies(self, ctx):
        _, X_test, _, _ = ctx.decoupage
        d = {"pipeline_final": (pipeline_final(ctx), "le pipeline retenu, entraîné"),
             "colonnes": (list(X_test.columns), "colonnes attendues en entrée")}
        if ctx.regression:
            d["rmse_test"] = (mesures_test(ctx, pipeline_final(ctx))["rmse"], "RMSE du modèle sur le test")
        return d

    def enonce(self, ctx):
        if ctx.regression:
            sortie = ("un dictionnaire `{'estimation': …, 'bas': …, 'haut': …}` : la prédiction, et une fourchette "
                      "approximative **estimation ± RMSE du test** (`rmse_test`)")
        else:
            sortie = ("un dictionnaire `{'classe': …, 'probabilite': …}` : la classe prédite et la probabilité que "
                      "le modèle lui donne")
        return ("L'application Streamlit du brief a besoin d'une fonction simple : un profil saisi dans un formulaire "
                f"entre, une réponse lisible sort.\n\nÉcrivez `predire(profil)` qui reçoit un dictionnaire colonne → "
                f"valeur et renvoie {sortie}.\n\n"
                "Un profil peut être **incomplet** : les colonnes absentes sont considérées comme manquantes (le "
                "pipeline sait les imputer).")

    def consigne(self, ctx):
        return "`predire(profil)` : testée sur des profils du test, complets et incomplets."

    def cellule_initiale(self, ctx):
        return code("def predire(profil):", "    X = pd.DataFrame([profil]).reindex(columns=colonnes)", "    ...")

    def indices(self, ctx):
        return ["`pd.DataFrame([profil])` fait une ligne ; `.reindex(columns=colonnes)` ajoute les colonnes absentes "
                "(NaN) et remet l'ordre.",
                ("`e = float(pipeline_final.predict(X)[0])` ; `return {'estimation': e, 'bas': e - rmse_test, "
                 "'haut': e + rmse_test}`") if ctx.regression else
                ("`proba = pipeline_final.predict_proba(X)[0]` ; `i = proba.argmax()` ; `return {'classe': "
                 "pipeline_final.classes_[i], 'probabilite': float(proba[i])}`")]

    def solution(self, ctx):
        if ctx.regression:
            corps = ["    e = float(pipeline_final.predict(X)[0])",
                     "    return {'estimation': e, 'bas': e - rmse_test, 'haut': e + rmse_test}"]
        else:
            corps = ["    proba = pipeline_final.predict_proba(X)[0]", "    i = int(proba.argmax())",
                     "    return {'classe': pipeline_final.classes_[i], 'probabilite': float(proba[i])}"]
        return code("def predire(profil):", "    X = pd.DataFrame([profil]).reindex(columns=colonnes)", *corps)

    def fausse(self, ctx):
        if ctx.regression:
            return code("def predire(profil):", "    X = pd.DataFrame([profil])",
                        "    e = float(pipeline_final.predict(X)[0])", "    return {'estimation': e, 'bas': e, 'haut': e}")
        return code("def predire(profil):", "    X = pd.DataFrame([profil])",
                    "    return {'classe': pipeline_final.predict(X)[0], 'probabilite': 1.0}")

    def profils(self, ctx):
        _, X_test, _, _ = ctx.decoupage
        res = []
        for _, ligne in X_test.head(3).iterrows():
            res.append({k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in ligne.items()})
        incomplet = dict(res[0])
        incomplet.pop(X_test.columns[-1])
        res.append(incomplet)
        return res

    def verifier(self, ctx, noyau):
        if not fonction_definie(noyau, "predire"):
            return Verdict.echec("La fonction `predire` n'est pas définie.")
        profils = self.profils(ctx)
        try:
            # Un profil par évaluation : l'expression est alors l'appel de la fonction du joueur, et un résultat hors
            # de la liste d'échange donne M-NO-06 sous-variante « fonction » qui cite `predire` (R-NO-11, D-43).
            sorties = [noyau.evaluer("predire(dict(_profil))", _profil=profil) for profil in profils]
        except ObjetNonTransmis:
            raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
        except Exception as exc:
            return Verdict.echec("`predire` échoue sur un profil du test.", erreur=erreur_de(exc))
        cols = list(ctx.decoupage[1].columns)
        X = pd.DataFrame(profils).reindex(columns=cols)
        pipe = pipeline_final(ctx)
        details = []
        if ctx.regression:
            rmse = mesures_test(ctx, pipe)["rmse"]
            attendu = pipe.predict(X)
            for i, (s, e) in enumerate(zip(sorties, attendu), 1):
                if not isinstance(s, dict):
                    return Verdict.echec("`predire` doit renvoyer un dictionnaire.")
                for cle, val in (("estimation", e), ("bas", e - rmse), ("haut", e + rmse)):
                    n = nombre(s.get(cle))
                    if n is None or not proche(n, float(val), 1e-6, 1e-6):
                        return Verdict.echec(f"Profil {i} : `{cle}` n'a pas la valeur attendue"
                                             + (" (profil incomplet : avez-vous complété les colonnes absentes ?)" if i == 4 else "") + ".")
                details.append(f"✓ profil {i}" + (" (incomplet)" if i == 4 else ""))
        else:
            proba = pipe.predict_proba(X)
            for i, (s, pr) in enumerate(zip(sorties, proba), 1):
                if not isinstance(s, dict):
                    return Verdict.echec("`predire` doit renvoyer un dictionnaire.")
                j = int(pr.argmax())
                if normaliser_texte(s.get("classe")) != normaliser_texte(pipe.classes_[j]):
                    return Verdict.echec(f"Profil {i} : la classe prédite n'est pas la bonne.")
                n = nombre(s.get("probabilite"))
                if n is None or not proche(n, float(pr[j]), 1e-6, 1e-9):
                    return Verdict.echec(f"Profil {i} : `probabilite` doit être celle de la classe prédite.")
                details.append(f"✓ profil {i}" + (" (incomplet)" if i == 4 else ""))
        return Verdict.reussite("La fonction est prête à brancher sur un formulaire.", details)

    def bilan(self, ctx):
        if ctx.regression:
            return ("La fourchette ± RMSE est une approximation honnête et simple à expliquer : « dans la plupart des "
                    "cas, la vraie valeur tombe dans cet intervalle ». Elle est la même pour tous les profils ; une "
                    "fourchette par segment (erreur mesurée par groupe) serait plus juste.")
        return ("Afficher la probabilité, pas seulement la classe, permet au métier de fixer son propre seuil : une "
                "prédiction à 51 % ne mérite pas la même confiance qu'une prédiction à 95 %.")


# ---------------------------------------------------------------------------
class Suivi(Mission):
    id, chapitre, titre = "s3.suivi", S, "Garder la trace des expériences"
    competences = ("pipe.suivi", "pd.export")

    def fournies(self, ctx):
        return fournir_preparation(ctx)

    def enonce(self, ctx):
        n = ctx.metrique()
        return ("Après trois semaines, plus personne ne se souvient du réglage qui donnait tel score. Le brief "
                "propose MLflow ; une version minimale suffit : un **journal d'expériences** en CSV.\n\n"
                "1. Écrivez `consigner(modele, parametres, score)` qui **ajoute** une ligne au fichier "
                "`experiences.csv` (colonnes `date`, `modele`, `parametres`, `score`), en créant le fichier s'il "
                "n'existe pas.\n"
                f"2. Consignez au moins **trois** expériences réelles : un modèle, ses paramètres en texte, sa "
                f"{n['nom']} en validation croisée (plis `{ctx.code_plis()}`).")

    def consigne(self, ctx):
        return "`experiences.csv` dans le dossier de travail, au moins 3 lignes."

    def indices(self, ctx):
        return ["Pour ajouter sans écraser : `df.to_csv(chemin, mode='a', header=not os.path.exists(chemin), index=False)`.",
                "`consigner('ridge', 'alpha=1.0', score)` après chaque `cross_val_score` ; la date : `str(pd.Timestamp.now())`."]

    def solution(self, ctx):
        n = ctx.metrique()
        signe = "-" if n["plus_petit"] else ""
        plis = "KFold" if ctx.regression else "StratifiedKFold"
        mods = ("[('ridge', 'alpha=0.1', Ridge(alpha=0.1)), ('ridge', 'alpha=10', Ridge(alpha=10)), "
                "('lineaire', '-', LinearRegression())]" if ctx.regression else
                "[('logistique', 'C=0.1', LogisticRegression(C=0.1, max_iter=2000)), "
                "('logistique', 'C=1', LogisticRegression(C=1, max_iter=2000)), "
                "('logistique', 'C=10', LogisticRegression(C=10, max_iter=2000))]")
        imp = ("from sklearn.linear_model import Ridge, LinearRegression" if ctx.regression
               else "from sklearn.linear_model import LogisticRegression")
        return code("import os", f"from sklearn.model_selection import cross_val_score, {plis}",
                    "from sklearn.pipeline import Pipeline", imp, "", "def consigner(modele, parametres, score):",
                    "    ligne = pd.DataFrame([{'date': str(pd.Timestamp.now()), 'modele': modele, 'parametres': parametres, 'score': score}])",
                    "    ligne.to_csv('experiences.csv', mode='a', header=not os.path.exists('experiences.csv'), index=False)", "",
                    "if os.path.exists('experiences.csv'):", "    os.remove('experiences.csv')",
                    f"plis = {ctx.code_plis()}", f"for nom, params, m in {mods}:",
                    f"    s = {signe}cross_val_score(Pipeline([('prep', preparation), ('modele', m)]), X_train, y_train, cv=plis, scoring={n['scoring']!r}).mean()",
                    "    consigner(nom, params, s)", "pd.read_csv('experiences.csv')")

    def fausse(self, ctx):
        return self.solution(ctx).replace("mode='a', header=not os.path.exists('experiences.csv')", "mode='w'")

    def verifier(self, ctx, noyau):
        brut = lire_du_travail(ctx, "experiences.csv")  # fichier ordinaire seulement, sans lien (R-SEC-24)
        if brut is None:
            return Verdict.echec("Je ne trouve pas `experiences.csv` dans le dossier de travail.")
        try:
            d = pd.read_csv(io.BytesIO(brut))
        except Exception as exc:
            return Verdict.echec("`experiences.csv` ne se lit pas.", erreur=erreur_de(exc))
        cols = [normaliser_texte(c) for c in d.columns]
        manq = [c for c in ("date", "modele", "parametres", "score") if c not in cols]
        if manq:
            return Verdict.echec(f"Colonnes manquantes : {', '.join(manq)}.")
        if len(d) < 3:
            return Verdict.echec(f"{len(d)} expérience(s) dans le fichier : chaque appel doit **ajouter** une ligne "
                                 "(mode `'a'`), pas réécrire le fichier.")
        d.columns = cols
        if not pd.to_numeric(d["score"], errors="coerce").notna().all():
            return Verdict.echec("La colonne `score` doit ne contenir que des nombres.")
        return Verdict.reussite(f"{len(d)} expériences consignées.")

    def bilan(self, ctx):
        return ("MLflow fait la même chose en plus riche : paramètres, métriques, fichiers, interface de "
                "comparaison. L'essentiel est l'habitude : chaque essai laisse une trace datée, reproductible.")


# ---------------------------------------------------------------------------
class Soutenance3(Mission):
    id, chapitre, titre = "s3.soutenance", S, "Soutenance finale"
    competences = ("metier.recommandation", "metier.limites", "metier.vulgarisation")
    type = "decision"
    demandeur = "jury"

    def enonce(self, ctx):
        return ("Dernière présentation : architecture, résultats, démonstration, limites et suite. Le client "
                "décide ce soir s'il utilise votre modèle. **4 bonnes réponses sur 5** au moins.")

    def questions(self, ctx):
        qs = []
        n = ctx.metrique()
        t = mesures_test(ctx, pipeline_final(ctx))
        qs.append((q_nombre("annonce", f"« Quelle {n['nom']} annoncez-vous pour le modèle livré, mesurée sur le test ? »",
                            aide="à 2 % près"), t[n["cle"]]))
        qs.append((q_choix("pourquoi_test", "« Pourquoi annoncer le score du test, et pas le meilleur score de la "
                                            "validation croisée ? »",
                           ["Le test n'a servi à aucune décision : c'est la seule mesure non biaisée par nos choix",
                            "Le test est toujours meilleur, c'est plus vendeur",
                            "La validation croisée n'est utile que pour les petits jeux de données"]),
                   "Le test n'a servi à aucune décision : c'est la seule mesure non biaisée par nos choix"))
        qs.append((q_choix("architecture", "« Dans quel ordre se fait le travail, de la donnée au modèle livré ? »",
                           ["Nettoyage → découpage → pipeline (préparation + modèle) → validation croisée → test → export",
                            "Nettoyage → préparation de tout le fichier → découpage → modèle → test → export",
                            "Découpage → modèle → nettoyage → test → export"]),
                   "Nettoyage → découpage → pipeline (préparation + modèle) → validation croisée → test → export"))
        segs = segments_erreur(ctx)
        if segs:
            var, mod, val, _ = segs[0]
            bon = f"Être prudent sur le segment `{var} = {mod}`, où l'erreur est la plus forte"
            qs.append((q_choix("limite", "« Quelle limite devons-nous connaître avant d'utiliser le modèle ? »",
                               [bon, "Aucune : le score est bon", "Le modèle ne fonctionne que sur le jeu de test"]), bon))
        else:
            qs.append((q_choix("limite", "« Quelle limite devons-nous connaître ? »",
                               ["Il apprend des associations, pas des causes : il ne dit pas quoi changer pour réduire la cible",
                                "Aucune : le score est bon", "Le modèle ne fonctionne que sur le jeu de test"]),
                       "Il apprend des associations, pas des causes : il ne dit pas quoi changer pour réduire la cible"))
        qs.append((q_choix("suite", "« Et dans six mois, avec de nouvelles données ? »",
                           ["Mesurer de nouveau l'erreur sur ces données, et réentraîner si elle s'est dégradée",
                            "Rien : un modèle entraîné reste valable",
                            "Réentraîner chaque jour sans mesurer"]),
                   "Mesurer de nouveau l'erreur sur ces données, et réentraîner si elle s'est dégradée"))
        return qs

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
        return ("Un projet ML réussi ne se juge pas à son meilleur score, mais à la confiance qu'on peut lui "
                "accorder : mesure honnête, limites connues, et un plan pour la suite.")


MISSIONS = [PipelineMission(), Fuite(), ValidationCroisee(), Grille(), Aleatoire(), Significatif(), Ensembles(), Importance(),
            Hypotheses(), Comparatif(), ChoixFinal(), Sauvegarde(), FonctionPrediction(), Suivi(), Soutenance3()]


def prechauffer(ctx) -> None:
    """Calcule à l'avance les références coûteuses (appelé dans un fil d'arrière-plan)."""
    from .semaine2 import recherche_variables
    for f in (pipeline_final, lambda c: ValidationCroisee().attendu(c), grille_reference, ensembles_reference,
              lignes_comparatif, lambda c: Fuite().attendu(c), lambda c: Importance().attendu(c),
              recherche_variables):
        try:
            f(ctx)
        except Exception:  # une référence indisponible sur ce fichier : la mission le dira elle-même
            pass
