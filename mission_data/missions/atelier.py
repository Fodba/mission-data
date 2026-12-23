"""Atelier : les fondamentaux NumPy et Pandas (notebooks 001 et 002), sur le fichier du joueur."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from ..verif import (Verdict, comparer_nombre, comparer_series, comparer_tableau, erreur_de, normaliser_texte, nombre)
from .base import Mission, code, lire_du_travail, lire_ou_echec
from .outils import code_y_code, decoupable, ecarts_groupes, fmt, nom_statistique, variable_continue, y_code

S = "atelier"


def fournir_df(ctx):
    return {"df": (ctx.propre, "les données nettoyées")}


# ---------------------------------------------------------------------------
class Selection(Mission):
    id, chapitre, titre = "at.selection", S, "Filtrer avec loc"
    competences = ("pd.selection", "np.masques")

    def criteres(self, ctx):
        v = variable_continue(ctx)
        e = ecarts_groupes(ctx)
        if v is None:
            return None
        if len(e):
            c = e.index[0]
            m = y_code(ctx, ctx.propre).groupby(ctx.propre[c]).mean().idxmax()
            return v, float(ctx.propre[v].median()), c, m
        return v, float(ctx.propre[v].median()), None, None

    def disponible(self, ctx):
        return None if self.criteres(ctx) else "aucune variable continue"

    def fournies(self, ctx):
        return fournir_df(ctx)

    def masque(self, ctx):
        v, med, c, m = self.criteres(ctx)
        df = ctx.propre
        mk = df[v] > med
        if c:
            mk &= df[c] == m
        return mk

    def colonnes(self, ctx):
        v, med, c, m = self.criteres(ctx)
        return [v] + ([c] if c else []) + [ctx.cible]

    def enonce(self, ctx):
        v, med, c, m = self.criteres(ctx)
        cond = f"`{v}` **strictement supérieur à {fmt(med)}** (sa médiane)" + (f" **et** `{c}` égal à `{m!r}`" if c else "")
        return (f"Le client veut isoler un profil : les lignes où {cond}.\n\n"
                "1. Comptez ces lignes.\n"
                f"2. Gardez-en, avec `loc`, uniquement les colonnes {', '.join(f'`{x}`' for x in self.colonnes(ctx))}, "
                "dans cet ordre.")

    def consigne(self, ctx):
        return "`reponse` : le nombre de lignes ; `extrait` : le DataFrame filtré (toutes les lignes, ces colonnes)."

    def code_masque(self, ctx):
        v, med, c, m = self.criteres(ctx)
        return f"(df[{v!r}] > {med!r})" + (f" & (df[{c!r}] == {m!r})" if c else "")

    def indices(self, ctx):
        return ["Un filtre combine des conditions avec `&`, chacune **entre parenthèses**. `df.loc[masque, colonnes]` "
                "sélectionne lignes et colonnes en une fois.",
                f"`masque = {self.code_masque(ctx)}` ; `reponse = int(masque.sum())` ; "
                f"`extrait = df.loc[masque, {self.colonnes(ctx)!r}]`"]

    def solution(self, ctx):
        return code(f"masque = {self.code_masque(ctx)}", "reponse = int(masque.sum())",
                    f"extrait = df.loc[masque, {self.colonnes(ctx)!r}]")

    def fausse(self, ctx):
        v, med, c, m = self.criteres(ctx)
        faux = self.code_masque(ctx).replace(" & ", " | ") if c else self.code_masque(ctx).replace(" > ", " < ")
        return code(f"masque = {faux}", "reponse = int(masque.sum())",
                    f"extrait = df.loc[masque, {self.colonnes(ctx)!r}]")

    def verifier(self, ctx, noyau):
        r, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        mk = self.masque(ctx)
        v = comparer_nombre(r, int(mk.sum()), "le nombre de lignes", rel=0, abs_=0.5)
        if not v.ok:
            return Verdict.echec(v.message + " Vérifiez « strictement supérieur » et les parenthèses autour de chaque condition.")
        e, err = lire_ou_echec(noyau, "extrait")
        if err:
            return err
        attendu = ctx.propre.loc[mk, self.colonnes(ctx)]
        if not isinstance(e, pd.DataFrame) or list(e.columns) != list(attendu.columns):
            return Verdict.echec(f"`extrait` doit avoir exactement les colonnes {list(attendu.columns)}, dans cet ordre.")
        if len(e) != len(attendu) or set(e.index) != set(attendu.index):
            return Verdict.echec("`extrait` n'a pas les bonnes lignes : gardez l'index d'origine (pas de reset_index).")
        return Verdict.reussite(f"{int(mk.sum())} lignes sélectionnées.")

    def bilan(self, ctx):
        return ("`loc` sélectionne par étiquette (noms de colonnes, masques), `iloc` par position. Oublier les "
                "parenthèses autour d'une condition est l'erreur la plus fréquente : `&` est prioritaire sur `>`.")


# ---------------------------------------------------------------------------
class Tranches(Mission):
    id, chapitre, titre = "at.tranches", S, "Des tranches lisibles avec cut"
    competences = ("pd.selection", "prep.features")

    def variable(self, ctx):
        return variable_continue(ctx)

    def disponible(self, ctx):
        return None if self.variable(ctx) else "aucune variable continue"

    def bornes(self, ctx):
        """Quatre tranches de même largeur, aux limites rondes."""
        s = ctx.propre[self.variable(ctx)].dropna()
        pas = 10 ** np.floor(np.log10(max(abs(s.max() - s.min()), 1e-9)) - 1)
        bas = float(np.floor(s.min() / pas) * pas)
        if bas >= s.min():  # cut ferme les intervalles à droite : le minimum doit être strictement au-dessus
            bas -= pas
        haut = float(np.ceil(s.max() / pas) * pas)
        if haut <= s.max():
            haut += pas
        return [float(np.round(x / pas) * pas) for x in np.linspace(bas, haut, 5)]

    def fournies(self, ctx):
        return fournir_df(ctx) | {"bornes": (self.bornes(ctx), "limites des tranches")}

    def attendu(self, ctx):
        b = self.bornes(ctx)
        noms = [f"T{i + 1}" for i in range(len(b) - 1)]
        t = pd.cut(ctx.propre[self.variable(ctx)], bins=b, labels=noms)
        return y_code(ctx, ctx.propre).groupby(t, observed=False).mean()

    def enonce(self, ctx):
        v = self.variable(ctx)
        n = len(self.bornes(ctx)) - 1
        return (f"Pour le rapport, découpez `{v}` en {n} tranches de même largeur avec `pd.cut`, aux limites données dans `bornes`, "
                f"et nommez-les `T1`… `T{n}`. Puis calculez {nom_statistique(ctx)} dans chaque tranche.\n\n"
                "Contrairement à `qcut` (même effectif par tranche), `cut` utilise des limites choisies : des chiffres "
                "ronds, lisibles par le client.")

    def consigne(self, ctx):
        return "`reponse` : Series tranche → valeur, dans l'ordre des tranches."

    def indices(self, ctx):
        y = code_y_code(ctx, "df")
        n = len(self.bornes(ctx)) - 1
        return [f"`pd.cut(serie, bins=bornes, labels=[...])` ; puis `groupby` de la cible sur ces tranches.",
                f"`t = pd.cut(df[{self.variable(ctx)!r}], bins=bornes, labels=[f'T{{i}}' for i in range(1, {n + 1})])` ; "
                f"`reponse = {y}.groupby(t, observed=False).mean()`"]

    def solution(self, ctx):
        n = len(self.bornes(ctx)) - 1
        return code(f"t = pd.cut(df[{self.variable(ctx)!r}], bins=bornes, labels=[f'T{{i}}' for i in range(1, {n + 1})])",
                    f"reponse = {code_y_code(ctx, 'df')}.groupby(t, observed=False).mean()")

    def fausse(self, ctx):
        """Confond `cut` et `qcut` ; si `qcut` échouerait sur cette variable, somme au lieu de moyenne (R-MI-04)."""
        v, n = self.variable(ctx), len(self.bornes(ctx)) - 1
        if decoupable(ctx, v, n):
            decoupe, agregat = f"pd.qcut(df[{v!r}], {n}", "mean"
        else:
            decoupe, agregat = f"pd.cut(df[{v!r}], bins=bornes", "sum"
        return code(f"t = {decoupe}, labels=[f'T{{i}}' for i in range(1, {n + 1})])",
                    f"reponse = {code_y_code(ctx, 'df')}.groupby(t, observed=False).{agregat}()")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx).dropna()
        if isinstance(v, pd.Series):
            v = v.dropna()
            v.index = [str(i) for i in v.index]
        a.index = [str(i) for i in a.index]
        r = comparer_series(v, a, "votre Series", rel=1e-6)
        if not r.ok and "valeurs fausses" in r.message:
            r.message += " Avez-vous utilisé `cut` avec `bornes` (et pas `qcut`) ?"
        return r

    def bilan(self, ctx):
        return ("`cut` sert à communiquer (des tranches aux limites parlantes), `qcut` à comparer des groupes de même "
                "taille. Attention aux bornes : par défaut, l'intervalle est ouvert à gauche, fermé à droite.")


# ---------------------------------------------------------------------------
class Fusion(Mission):
    id, chapitre, titre = "at.fusion", S, "Joindre une table de référence"
    competences = ("pd.fusion", "pd.manquants")

    def colonne(self, ctx):
        e = ecarts_groupes(ctx)
        return e.index[0] if len(e) else None

    def disponible(self, ctx):
        c = self.colonne(ctx)
        return None if c and ctx.propre[c].nunique() >= 2 else "il faut une variable catégorielle"

    def table(self, ctx) -> pd.DataFrame:
        c = self.colonne(ctx)
        mods = sorted(ctx.propre[c].dropna().unique(), key=str)
        gardees = mods[:-1]  # la dernière modalité manque volontairement au référentiel
        return pd.DataFrame({c: gardees, "code": [f"R{i + 1:02d}" for i in range(len(gardees))],
                             "responsable": [f"Équipe {chr(65 + i)}" for i in range(len(gardees))]})

    def fournies(self, ctx):
        return fournir_df(ctx) | {"referentiel": (self.table(ctx), f"table de référence du client, une ligne par modalité de `{self.colonne(ctx)}`")}

    def enonce(self, ctx):
        c = self.colonne(ctx)
        return (f"Le client envoie un **référentiel** : pour chaque modalité de `{c}`, un code interne et l'équipe "
                "responsable. Ajoutez ces informations à chaque ligne de `df`, **sans perdre de ligne**.\n\n"
                "Puis comptez les lignes de `df` qui n'ont trouvé **aucune correspondance** dans le référentiel.")

    def consigne(self, ctx):
        return "`fusion` : le DataFrame enrichi (autant de lignes que `df`) ; `reponse` : le nombre de lignes sans correspondance."

    def indices(self, ctx):
        c = self.colonne(ctx)
        return ["`merge` avec `how='left'` garde toutes les lignes de gauche ; celles sans correspondance ont des "
                "valeurs manquantes dans les nouvelles colonnes.",
                f"`fusion = df.merge(referentiel, on={c!r}, how='left')` ; `reponse = int(fusion['code'].isna().sum())`"]

    def solution(self, ctx):
        c = self.colonne(ctx)
        return code(f"fusion = df.merge(referentiel, on={c!r}, how='left')", "reponse = int(fusion['code'].isna().sum())")

    def fausse(self, ctx):
        c = self.colonne(ctx)
        return code(f"fusion = df.merge(referentiel, on={c!r})", "reponse = int(fusion['code'].isna().sum())")

    def verifier(self, ctx, noyau):
        f, err = lire_ou_echec(noyau, "fusion")
        if err:
            return err
        c = self.colonne(ctx)
        attendu = ctx.propre.merge(self.table(ctx), on=c, how="left")
        if not isinstance(f, pd.DataFrame):
            return Verdict.echec("`fusion` doit être un DataFrame.")
        if len(f) < len(attendu):
            return Verdict.echec(f"`fusion` a {len(f)} lignes au lieu de {len(attendu)} : la jointure par défaut "
                                 "(`inner`) a supprimé les lignes sans correspondance.")
        if len(f) != len(attendu) or "code" not in f.columns:
            return Verdict.echec("`fusion` doit garder toutes les lignes de `df` et ajouter les colonnes du référentiel.")
        r, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        manquants = int(attendu["code"].isna().sum())
        v = comparer_nombre(r, manquants, "le nombre", rel=0, abs_=0.5)
        if v.ok:
            v.message = f"{manquants} lignes sans correspondance : une modalité manque au référentiel."
        return v

    def bilan(self, ctx):
        return ("Après une jointure, vérifiez toujours le nombre de lignes : une jointure `inner` perd des lignes en "
                "silence, une clé en double dans le référentiel en duplique. Ici, une modalité absente du référentiel "
                "est à signaler au client.")


# ---------------------------------------------------------------------------
class Dates(Mission):
    id, chapitre, titre = "at.dates", S, "Faire parler une date"
    competences = ("pd.types", "prep.features")

    def colonne(self, ctx):
        dates = [p["colonne"] for p in ctx.pieges if p["genre"] == "date"]
        return dates[0] if dates else None

    def disponible(self, ctx):
        return None if self.colonne(ctx) else "le fichier n'a pas de colonne de dates"

    def fournies(self, ctx):
        return fournir_df(ctx)

    def attendu(self, ctx):
        d = pd.to_datetime(ctx.propre[self.colonne(ctx)], errors="coerce")
        return y_code(ctx, ctx.propre).groupby(d.dt.month).mean()

    def enonce(self, ctx):
        c = self.colonne(ctx)
        return (f"`{c}` est une date écrite en texte : inutilisable telle quelle. Convertissez-la avec "
                f"`pd.to_datetime`, extrayez le **mois** (1 à 12), puis calculez {nom_statistique(ctx)} par mois.")

    def consigne(self, ctx):
        return "`reponse` : Series mois → valeur."

    def indices(self, ctx):
        c = self.colonne(ctx)
        return ["Une colonne de dates a un accesseur `.dt` : `.dt.month`, `.dt.dayofweek`, `.dt.year`…",
                f"`mois = pd.to_datetime(df[{c!r}]).dt.month` ; `reponse = {code_y_code(ctx, 'df')}.groupby(mois).mean()`"]

    def solution(self, ctx):
        c = self.colonne(ctx)
        return code(f"mois = pd.to_datetime(df[{c!r}], errors='coerce').dt.month",
                    f"reponse = {code_y_code(ctx, 'df')}.groupby(mois).mean()")

    def fausse(self, ctx):
        c = self.colonne(ctx)
        return code(f"mois = pd.to_datetime(df[{c!r}], errors='coerce').dt.day",
                    f"reponse = {code_y_code(ctx, 'df')}.groupby(mois).mean()")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        a.index = [str(int(i)) for i in a.index]
        if isinstance(v, pd.Series):
            v = pd.Series(v.to_numpy(), index=[str(int(float(i))) for i in v.index])
        return comparer_series(v, a, "votre Series", rel=1e-6)

    def bilan(self, ctx):
        return ("Une date devient utile quand on en extrait ce qui a un sens métier : mois (saisonnalité), jour de la "
                "semaine, ancienneté. Ces variables peuvent alors entrer dans le modèle.")


# ---------------------------------------------------------------------------
class Export(Mission):
    id, chapitre, titre = "at.export", S, "Rendre un fichier au client"
    competences = ("pd.export",)

    def fournies(self, ctx):
        return fournir_df(ctx)

    def enonce(self, ctx):
        return ("Le client ouvre ses fichiers dans un tableur français. Exportez `df` nettoyé en deux formats :\n\n"
                "1. `livraison/donnees_propres.csv` : séparateur **point-virgule**, décimale **virgule**, sans la "
                "colonne d'index, encodage `utf-8-sig` (pour que le tableur lise les accents) ;\n"
                "2. `livraison/donnees_propres.json` : une liste d'enregistrements (`orient='records'`).")

    def consigne(self, ctx):
        return "Les deux fichiers dans `livraison/` (dossier de travail)."

    def indices(self, ctx):
        return ["`to_csv` accepte `sep`, `decimal`, `index`, `encoding` ; `to_json` accepte `orient`. "
                "`os.makedirs('livraison', exist_ok=True)` crée le dossier.",
                "`df.to_csv('livraison/donnees_propres.csv', sep=';', decimal=',', index=False, encoding='utf-8-sig')` ; "
                "`df.to_json('livraison/donnees_propres.json', orient='records', force_ascii=False)`"]

    def solution(self, ctx):
        return code("import os", "os.makedirs('livraison', exist_ok=True)",
                    "df.to_csv('livraison/donnees_propres.csv', sep=';', decimal=',', index=False, encoding='utf-8-sig')",
                    "df.to_json('livraison/donnees_propres.json', orient='records', force_ascii=False)")

    def fausse(self, ctx):
        return code("import os, shutil", "shutil.rmtree('livraison', ignore_errors=True)", "os.makedirs('livraison', exist_ok=True)",
                    "df.to_csv('livraison/donnees_propres.csv')",
                    "df.to_json('livraison/donnees_propres.json')")

    def verifier(self, ctx, noyau):
        # Lus par le serveur dans le dossier de travail : fichiers ordinaires seulement, sans jonction (R-SEC-24).
        brut = lire_du_travail(ctx, "livraison", "donnees_propres.csv")
        if brut is None:
            return Verdict.echec("Je ne trouve pas `livraison/donnees_propres.csv`.")
        if not brut.startswith(b"\xef\xbb\xbf"):
            return Verdict.echec("Le CSV n'est pas en `utf-8-sig` : un tableur risque d'abîmer les accents.")
        try:
            relu = pd.read_csv(io.BytesIO(brut), sep=";", decimal=",", encoding="utf-8-sig")
        except Exception as exc:
            return Verdict.echec("Le CSV ne se relit pas avec `sep=';'` et `decimal=','`.", erreur=erreur_de(exc))
        ref = ctx.propre
        if list(relu.columns) != list(ref.columns):
            return Verdict.echec("Les colonnes du CSV ne correspondent pas à `df` (colonne d'index en trop ? séparateur ?).")
        num = [c for c in ref.columns if pd.api.types.is_numeric_dtype(ref[c])]
        mal = [c for c in num if not pd.api.types.is_numeric_dtype(relu[c])]
        if mal:
            return Verdict.echec(f"Relu en français, {', '.join(mal[:3])} n'est pas numérique : la décimale doit être une virgule.")
        brut_json = lire_du_travail(ctx, "livraison", "donnees_propres.json")
        if brut_json is None:
            return Verdict.echec("Le CSV est bon ; il manque `livraison/donnees_propres.json`.")
        try:
            j = pd.read_json(io.BytesIO(brut_json), orient="records")
        except ValueError as exc:
            return Verdict.echec("Le JSON ne se relit pas comme une liste d'enregistrements.", erreur=erreur_de(exc))
        if len(j) != len(ref):
            return Verdict.echec("Le JSON n'a pas une entrée par ligne : utilisez `orient='records'`.")
        return Verdict.reussite("Deux fichiers prêts pour le client.")

    def bilan(self, ctx):
        return ("Un export se vérifie en le relisant comme le fera son destinataire. Le CSV « à la française » "
                "(point-virgule, virgule décimale) évite que le tableur colle toutes les colonnes ou lise 3.5 comme une date.")


# ---------------------------------------------------------------------------
class Agregations(Mission):
    id, chapitre, titre = "at.agregations", S, "Un tableau de synthèse"
    competences = ("pd.groupby", "eda.descriptif")

    def colonne(self, ctx):
        e = ecarts_groupes(ctx)
        return e.index[0] if len(e) else None

    def disponible(self, ctx):
        return None if self.colonne(ctx) else "il faut une variable catégorielle"

    def fournies(self, ctx):
        return fournir_df(ctx)

    def attendu(self, ctx):
        c = self.colonne(ctx)
        df = ctx.propre.assign(_y=y_code(ctx, ctx.propre))
        return (df.groupby(c).agg(moyenne=("_y", "mean"), mediane=("_y", "median"), effectif=("_y", "size"))
                .sort_values("moyenne", ascending=False))

    def enonce(self, ctx):
        c = self.colonne(ctx)
        quoi = f"`{ctx.cible}`" if ctx.regression else f"l'indicatrice `{ctx.cible} == …` (1/0, `y = {code_y_code(ctx, 'df')}`)"
        return (f"Construisez le tableau de synthèse de la présentation : pour chaque modalité de `{c}`, la "
                f"**moyenne**, la **médiane** et l'**effectif** de {quoi}, dans des colonnes nommées `moyenne`, "
                "`mediane`, `effectif`, **triées par moyenne décroissante**.")

    def consigne(self, ctx):
        return "`reponse` : le DataFrame (une ligne par modalité)."

    def indices(self, ctx):
        return ["Les agrégations nommées : `groupby(...).agg(nom=(colonne, 'fonction'), ...)`.",
                f"`reponse = df.assign(y={code_y_code(ctx, 'df')}).groupby({self.colonne(ctx)!r}).agg(moyenne=('y', 'mean'), "
                "mediane=('y', 'median'), effectif=('y', 'size')).sort_values('moyenne', ascending=False)`"]

    def solution(self, ctx):
        return code(f"reponse = (df.assign(y={code_y_code(ctx, 'df')}).groupby({self.colonne(ctx)!r})",
                    "           .agg(moyenne=('y', 'mean'), mediane=('y', 'median'), effectif=('y', 'size'))",
                    "           .sort_values('moyenne', ascending=False))")

    def fausse(self, ctx):
        return self.solution(ctx).replace("ascending=False", "ascending=True")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        if not isinstance(v, pd.DataFrame):
            return Verdict.echec("`reponse` doit être un DataFrame.")
        cols = [normaliser_texte(c) for c in v.columns]
        if cols[:3] != ["moyenne", "mediane", "effectif"]:
            return Verdict.echec("Colonnes attendues, dans l'ordre : `moyenne`, `mediane`, `effectif`.")
        if [normaliser_texte(i) for i in v.index] != [normaliser_texte(i) for i in a.index]:
            if {normaliser_texte(i) for i in v.index} == {normaliser_texte(i) for i in a.index}:
                return Verdict.echec("Les modalités sont là, mais pas dans le bon ordre : triez par moyenne décroissante.")
            return Verdict.echec("Les lignes ne correspondent pas aux modalités attendues.")
        r = comparer_tableau(v.iloc[:, :3].to_numpy(float), a.to_numpy(float), "le tableau", rel=1e-6)
        if r.ok:
            r.message = "Tableau de synthèse exact."
        return r

    def bilan(self, ctx):
        return ("Moyenne et médiane côte à côte montrent l'asymétrie dans chaque groupe ; l'effectif dit si un écart "
                "repose sur assez de lignes pour être pris au sérieux.")


# ---------------------------------------------------------------------------
class MoindresCarres(Mission):
    id, chapitre, titre = "at.moindres_carres", S, "La régression, en algèbre linéaire"
    competences = ("np.algebre", "reg.multiple")

    def disponible(self, ctx):
        return None if ctx.num else "aucune variable numérique"

    def matrices(self, ctx):
        df = ctx.propre.dropna(subset=ctx.num)
        X = df[ctx.num].to_numpy(float)
        X = (X - X.mean(axis=0)) / X.std(axis=0)
        A = np.column_stack([np.ones(len(X)), X])
        b = y_code(ctx, df).to_numpy(float)
        return A, b

    def fournies(self, ctx):
        A, b = self.matrices(ctx)
        return {"A": (A, "matrice des variables numériques standardisées, précédée d'une colonne de 1"),
                "b": (b, "cible (codée 1/0 en classification)")}

    def attendu(self, ctx):
        A, b = self.matrices(ctx)
        return np.linalg.lstsq(A, b, rcond=None)[0]

    def enonce(self, ctx):
        return ("Que calcule `LinearRegression.fit` ? Les coefficients β qui minimisent ‖Aβ − b‖². Ils vérifient "
                "les **équations normales** : (AᵀA) β = Aᵀb.\n\n"
                "Avec NumPy seulement, résolvez ce système pour trouver `beta` (le premier coefficient est "
                "l'ordonnée à l'origine, grâce à la colonne de 1).")

    def consigne(self, ctx):
        return "`beta` : tableau NumPy de longueur `A.shape[1]`."

    def indices(self, ctx):
        return ["`A.T @ A` est le produit matriciel ; `np.linalg.solve(M, v)` résout M x = v (plus sûr que d'inverser M).",
                "`beta = np.linalg.solve(A.T @ A, A.T @ b)`"]

    def solution(self, ctx):
        return "beta = np.linalg.solve(A.T @ A, A.T @ b)"

    def fausse(self, ctx):
        return "beta = np.linalg.solve(A.T @ A, A.T @ b)[::-1]"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "beta")
        if err:
            return err
        r = comparer_tableau(v, self.attendu(ctx), "`beta`", rel=1e-6, abs_=1e-8)
        if r.ok:
            r.message = "Ce sont exactement les coefficients que donnerait LinearRegression sur ces données."
        return r

    def bilan(self, ctx):
        return ("C'est tout le calcul d'une régression linéaire : un système d'équations. Quand deux colonnes de A "
                "sont presque identiques (multicolinéarité), AᵀA est presque non inversible et β devient instable : "
                "c'est ce que Ridge corrige en ajoutant α·I à AᵀA.")


# ---------------------------------------------------------------------------
class Bootstrap(Mission):
    id, chapitre, titre = "at.bootstrap", S, "Un intervalle de confiance par simulation"
    competences = ("np.simulation", "np.vectorisation", "metier.limites")

    def fournies(self, ctx):
        return {"y": (y_code(ctx, ctx.propre).to_numpy(float), "la cible en tableau NumPy (1/0 en classification)")}

    def attendu(self, ctx):
        y = y_code(ctx, ctx.propre).to_numpy(float)
        rng = np.random.default_rng(42)
        idx = rng.integers(0, len(y), size=(2000, len(y)))
        return np.percentile(y[idx].mean(axis=1), [2.5, 97.5])

    def enonce(self, ctx):
        stat = "la moyenne de la cible" if ctx.regression else "le taux de la classe suivie"
        return (f"Quelle confiance accorder à {stat} ? Le **bootstrap** répond par simulation : on tire 2 000 "
                "échantillons **avec remise** de même taille, on calcule la moyenne de chacun, et l'intervalle entre "
                "les centiles 2,5 et 97,5 de ces moyennes est un intervalle de confiance à 95 %.\n\n"
                "Faites-le **sans boucle**, avec ce générateur, pour que le résultat soit reproductible :\n\n"
                "```python\nrng = np.random.default_rng(42)\nidx = rng.integers(0, len(y), size=(2000, len(y)))\n```")

    def consigne(self, ctx):
        return "`ic` : tableau `[borne_basse, borne_haute]`."

    def indices(self, ctx):
        return ["`y[idx]` est une matrice 2000 × n : chaque ligne est un échantillon. La moyenne par ligne se prend avec `axis=1`.",
                "`moyennes = y[idx].mean(axis=1)` ; `ic = np.percentile(moyennes, [2.5, 97.5])`"]

    def solution(self, ctx):
        return code("rng = np.random.default_rng(42)", "idx = rng.integers(0, len(y), size=(2000, len(y)))",
                    "ic = np.percentile(y[idx].mean(axis=1), [2.5, 97.5])")

    def fausse(self, ctx):
        return code("rng = np.random.default_rng(42)", "idx = rng.integers(0, len(y), size=(2000, len(y)))",
                    "ic = np.percentile(y[idx].mean(axis=0), [2.5, 97.5])")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "ic")
        if err:
            return err
        r = comparer_tableau(v, self.attendu(ctx), "`ic`", rel=1e-9)
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"Intervalle à 95 % : [{fmt(a[0])} ; {fmt(a[1])}]."
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"La vraie valeur est probablement entre {fmt(a[0])} et {fmt(a[1])}. La même méthode s'applique à "
                "n'importe quelle statistique, y compris l'erreur d'un modèle : c'est une façon honnête d'annoncer "
                "une incertitude au client, sans hypothèse de loi normale.")


MISSIONS = [Selection(), Tranches(), Fusion(), Dates(), Export(), Agregations(), MoindresCarres(), Bootstrap()]
