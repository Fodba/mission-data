"""Semaine 1 : comprendre les données (brief S1, notebooks 001 à 004)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..donnees import NOMS_SEPARATEURS
from ..verif import (Verdict, comparer_dict_nombres, comparer_ensemble, comparer_nombre, comparer_series,
                     comparer_tableau, comparer_texte, en_series, normaliser_texte, nombre, proche)
from .base import Mission, code, lire_ou_echec, q_choix, q_nombre
from .outils import (classe_reference, code_y_code, ecarts_groupes, fmt, liens, liste_code, meilleure_categorie,
                     nom_statistique, variable_asymetrique, variable_continue, variable_decoupable, y_code)

S = "s1"


# ---------------------------------------------------------------------------
class Charger(Mission):
    id, chapitre, titre = "s1.charger", S, "Ouvrir l'export du client"
    competences = ("pd.lecture",)
    demandeur = "client"

    def enonce(self, ctx):
        extrait = f" (un extrait de {fmt(len(ctx.base), 0)} lignes sur {fmt(ctx.lignes_source, 0)})" \
            if ctx.lignes_source > len(ctx.base) else ""
        return (
            f"Bonjour, voici notre export{extrait}. Il sort directement de notre outil interne : "
            "nous ne garantissons ni sa propreté ni son format.\n\n"
            "Le chemin du fichier est dans la variable `CHEMIN`. Chargez-le dans un DataFrame nommé `df_brut`, "
            "**avec toutes ses lignes et ses colonnes correctement séparées**.\n\n"
            "Avant d'écrire le `read_csv`, regardez les premières lignes du fichier brut : séparateur de colonnes, "
            "séparateur décimal, accents."
        )

    def consigne(self, ctx):
        return "`df_brut` : le fichier complet, colonnes bien séparées, nombres lus comme des nombres."

    def cellule_initiale(self, ctx):
        return code("# Les premières lignes du fichier, telles quelles :",
                    "print(open(CHEMIN, encoding='latin-1').read(400))")

    def indices(self, ctx):
        f = ctx.fmt
        return [
            "Si `df_brut.shape` n'annonce qu'une seule colonne, pandas n'a pas trouvé le séparateur. "
            "Si des colonnes de nombres sont de type `object`, c'est le séparateur décimal. "
            "Si les accents sont abîmés, c'est l'encodage. `pd.read_csv` a un paramètre pour chacun.",
            f"Colonnes séparées par : {NOMS_SEPARATEURS[f.separateur]} (`{f.separateur!r}`) ; décimales : "
            f"`{f.decimal!r}` ; encodage : {f.encodage}. Paramètres de `pd.read_csv` : `sep`, `decimal`, `encoding`.",
        ]

    def solution(self, ctx):
        return f"df_brut = {ctx.code_lecture()}"

    def fausse(self, ctx):
        return "df_brut = pd.read_csv(CHEMIN, nrows=50)"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "df_brut")
        if err:
            return err
        ref = ctx.brut
        if not isinstance(v, pd.DataFrame):
            return Verdict.echec(f"`df_brut` doit être un DataFrame ; c'est un {type(v).__name__}.")
        if v.shape[1] == 1 and ref.shape[1] > 1:
            return Verdict.echec("Toutes les colonnes sont collées en une seule : le séparateur n'est pas le bon.")
        if [normaliser_texte(c) for c in v.columns] != [normaliser_texte(c) for c in ref.columns]:
            return Verdict.echec("Les noms de colonnes ne correspondent pas au fichier (accents abîmés ? "
                                 "ligne d'en-tête sautée ?). Vérifiez l'encodage et l'en-tête.")
        if len(v) != len(ref):
            return Verdict.echec(f"`df_brut` a {len(v)} lignes ; le fichier en contient davantage. "
                                 "Retirez tout paramètre qui limite la lecture.")
        mal_lues = [c for c in ref.columns if pd.api.types.is_numeric_dtype(ref[c])
                    and not pd.api.types.is_numeric_dtype(v[c])]
        if mal_lues:
            return Verdict.echec(f"Des colonnes numériques sont lues comme du texte ({', '.join(mal_lues[:4])}) : "
                                 "le séparateur décimal n'est pas le bon.")
        try:
            pd.testing.assert_frame_equal(v.reset_index(drop=True), ref, check_dtype=False, check_names=False)
        except AssertionError:
            return Verdict.echec("La forme est bonne, mais certaines valeurs diffèrent du fichier. "
                                 "Avez-vous modifié `df_brut` après la lecture ? Gardez-le intact.")
        return Verdict.reussite(f"Fichier chargé : {fmt(len(v), 0)} lignes, {v.shape[1]} colonnes.",
                                resultat={"lignes": len(v), "colonnes": v.shape[1]})

    def bilan(self, ctx):
        return ("Toujours regarder le fichier brut avant de le charger : un mauvais séparateur ou une mauvaise "
                "décimale ne déclenchent pas d'erreur, ils produisent silencieusement de mauvaises données. "
                "Gardez `df_brut` intact : c'est la trace de ce que le client a réellement envoyé.")


# ---------------------------------------------------------------------------
class Types(Mission):
    id, chapitre, titre = "s1.types", S, "Des nombres déguisés en texte"
    competences = ("pd.apercu", "pd.types")

    def attendu(self, ctx):
        return [c.nom for c in ctx.profil if c.genre in ("numerique", "binaire")
                and pd.api.types.is_numeric_dtype(ctx.base[c.nom])
                and not pd.api.types.is_numeric_dtype(ctx.brut[c.nom])]

    def disponible(self, ctx):
        return None if self.attendu(ctx) else "aucune colonne numérique n'est lue comme du texte dans ce fichier"

    def fournies(self, ctx):
        return {"df_brut": (ctx.brut, "l'export du client, lu correctement")}

    def enonce(self, ctx):
        return ("Avant toute analyse, vérifions que pandas a compris chaque colonne. Une colonne de nombres lue "
                "comme du texte (`object`) empêche tout calcul : moyenne, corrélation, modèle.\n\n"
                "Trouvez **les colonnes qui devraient être numériques mais que pandas a lues comme du texte**.")

    def consigne(self, ctx):
        return "`reponse` : la liste de leurs noms, par exemple `['col_a']`."

    def cellule_initiale(self, ctx):
        return "df_brut.info()"

    def indices(self, ctx):
        c = self.attendu(ctx)[0]
        return [
            "`df_brut.info()` ou `df_brut.dtypes` donne le type de chaque colonne. Pour chaque colonne `object`, "
            "regardez quelques valeurs avec `df_brut['nom'].unique()[:20]` : sont-ce des mots ou des nombres ?",
            f"Regardez `df_brut[{c!r}].unique()[:20]` : ce sont des nombres, écrits d'une façon que pandas "
            "n'a pas reconnue.",
        ]

    def solution(self, ctx):
        return f"reponse = {liste_code(self.attendu(ctx))}"

    def fausse(self, ctx):
        return "reponse = []"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_ensemble(v, self.attendu(ctx), "votre liste")
        if r.ok:
            r.message = "Bien vu : ces colonnes seront converties au nettoyage."
        return r

    def bilan(self, ctx):
        s = ctx.salissures
        cause = (f"des valeurs « {s.texte_dans_numerique} » (non communiqué) au milieu des nombres"
                 if s.texte_dans_numerique else "des nombres écrits avec une virgule décimale")
        return (f"Ici, la cause est {cause}. Une seule valeur non numérique suffit pour que pandas lise toute la "
                "colonne comme du texte. `pd.to_numeric` la convertira ; avec `errors='coerce'`, ce qui ne se "
                "convertit pas devient NaN, à traiter ensuite comme une valeur manquante.")


# ---------------------------------------------------------------------------
class Manquants(Mission):
    id, chapitre, titre = "s1.manquants", S, "Où sont les trous ?"
    competences = ("pd.manquants",)

    def attendu(self, ctx):
        s = ctx.brut.isna().sum()
        return s[s > 0].sort_values(ascending=False)

    def disponible(self, ctx):
        return None if len(self.attendu(ctx)) else "le fichier n'a aucune valeur manquante"

    def fournies(self, ctx):
        return {"df_brut": (ctx.brut, "l'export du client")}

    def enonce(self, ctx):
        return ("Le client veut savoir si son export est complet.\n\n"
                "Comptez **les valeurs manquantes de chaque colonne**, ne gardez que les colonnes concernées et "
                "triez-les de la plus touchée à la moins touchée.")

    def consigne(self, ctx):
        return "`reponse` : une Series pandas, colonne → nombre de valeurs manquantes, triée par ordre décroissant."

    def indices(self, ctx):
        return ["`isna()` repère les valeurs manquantes ; `.sum()` les compte colonne par colonne.",
                "`s = df_brut.isna().sum()`, puis filtrez `s[s > 0]` et triez avec `sort_values(ascending=False)`."]

    def solution(self, ctx):
        return code("s = df_brut.isna().sum()", "reponse = s[s > 0].sort_values(ascending=False)")

    def fausse(self, ctx):
        return "reponse = df_brut.isna().sum()"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_series(v, self.attendu(ctx), "votre Series", ordre=True)
        if r.ok:
            a = self.attendu(ctx)
            r.message = f"{len(a)} colonne{'s' if len(a) > 1 else ''} incomplète{'s' if len(a) > 1 else ''}."
            r.resultat = {k: int(x) for k, x in a.items()}
        return r

    def bilan(self, ctx):
        cible = ctx.cible
        a = self.attendu(ctx)
        txt = ("On ne bouche pas encore ces trous : la stratégie (médiane, valeur la plus fréquente, suppression) "
               "se choisit en semaine 2, **après** le découpage train / test, pour ne rien apprendre du test.")
        if cible in a.index:
            txt += (f"\n\nAttention : `{cible}` est la cible. Une ligne sans cible ne peut ni entraîner ni évaluer "
                    "un modèle ; on la supprime, on ne l'impute jamais.")
        return txt


# ---------------------------------------------------------------------------
class Doublons(Mission):
    id, chapitre, titre = "s1.doublons", S, "Les lignes en double"
    competences = ("pd.doublons",)

    def fournies(self, ctx):
        return {"df_brut": (ctx.brut, "l'export du client")}

    def enonce(self, ctx):
        return ("Des lignes identiques gonflent artificiellement certains profils et, si elles tombent à la fois "
                "dans le train et le test, le modèle « reconnaît » des lignes déjà vues.\n\n"
                "Combien de lignes de `df_brut` sont **des copies exactes d'une ligne précédente** ?")

    def consigne(self, ctx):
        return "`reponse` : un entier, le nombre de lignes en trop (la première occurrence n'est pas comptée)."

    def indices(self, ctx):
        return ["`duplicated()` renvoie True pour chaque ligne qui répète une ligne précédente.",
                "`df_brut.duplicated().sum()`. Attention à `keep=False`, qui compte aussi les originaux."]

    def solution(self, ctx):
        return "reponse = int(df_brut.duplicated().sum())"

    def fausse(self, ctx):
        return "reponse = int(df_brut.duplicated(keep=False).sum())"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        attendu = int(ctx.brut.duplicated().sum())
        n = nombre(v)
        if n is not None and attendu and int(n) == int(ctx.brut.duplicated(keep=False).sum()):
            return Verdict.echec("Vous comptez aussi les lignes originales : seules les copies sont en trop.")
        r = comparer_nombre(v, attendu, "votre nombre", rel=0, abs_=0.5)
        if r.ok:
            r.message = f"{attendu} lignes en double."
            r.resultat = attendu
        return r

    def bilan(self, ctx):
        return ("Ce compte ne voit que les copies **exactes**. Une même personne écrite « Male » sur une ligne et "
                "« male » sur l'autre n'est pas détectée : c'est pourquoi on harmonise les textes **avant** de "
                "supprimer les doublons.")


# ---------------------------------------------------------------------------
class Nettoyer(Mission):
    id, chapitre, titre = "s1.nettoyer", S, "Le grand nettoyage"
    competences = ("pd.types", "pd.textes", "pd.doublons", "pd.manquants")

    def fournies(self, ctx):
        return {"df_brut": (ctx.brut, "l'export du client")}

    def enonce(self, ctx):
        return ("Produisez une version propre de l'export, `df`, qui servira à toute la suite. Elle doit corriger "
                "**tout ce que vous avez repéré** :\n\n"
                "- les colonnes numériques lues comme du texte ;\n"
                "- les catégories écrites de plusieurs façons (casse, espaces) : regardez `value_counts()` sur "
                "chaque colonne texte ;\n"
                f"- les lignes sans valeur de cible (`{ctx.cible}`) ;\n"
                "- les doublons.\n\n"
                "Ne bouchez pas les autres valeurs manquantes : ce sera fait en semaine 2, proprement.")

    def consigne(self, ctx):
        return "`df` : le DataFrame nettoyé. `df_brut` reste intact."

    def cellule_initiale(self, ctx):
        return code("for col in df_brut.select_dtypes('object'):", "    print(col, df_brut[col].unique()[:12])")

    def indices(self, ctx):
        s = ctx.salissures
        precis = []
        if s.numerique_en_texte:
            precis.append(f"`{s.numerique_en_texte}` se convertit avec `pd.to_numeric`"
                          + (" (`errors='coerce'`)" if s.texte_dans_numerique else " après avoir remplacé la virgule par un point"))
        if s.categorie_heterogene:
            precis.append(f"`{s.categorie_heterogene}` s'harmonise avec `.str.strip().str.lower()`")
        precis.append(f"`dropna(subset=[{ctx.cible!r}])` retire les lignes sans cible")
        precis.append("`drop_duplicates()` en dernier, une fois les textes harmonisés")
        return ["Travaillez sur une copie : `df = df_brut.copy()`, puis une correction par ligne. Ordre conseillé : "
                "types, textes, lignes sans cible, et les doublons en dernier.",
                " ; ".join(precis) + "."]

    def solution(self, ctx):
        from ..donnees import code_nettoyage_reference
        return code_nettoyage_reference(ctx.salissures, ctx.tache)

    def fausse(self, ctx):
        return "df = df_brut.drop_duplicates()"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "df")
        if err:
            return err
        if not isinstance(v, pd.DataFrame):
            return Verdict.echec(f"`df` doit être un DataFrame ; c'est un {type(v).__name__}.")
        ref = ctx.propre
        s = ctx.salissures
        details, ok = [], True

        def point(reussi: bool, texte_ok: str, texte_ko: str):
            nonlocal ok
            details.append(("✓ " if reussi else "✗ ") + (texte_ok if reussi else texte_ko))
            ok &= reussi

        manquantes = [c for c in ref.columns if c not in v.columns]
        if manquantes:
            return Verdict.echec(f"Des colonnes ont disparu : {', '.join(manquantes)}. On les gardera jusqu'au "
                                 "choix des variables, en semaine 2.")
        if s.numerique_en_texte:
            c = s.numerique_en_texte
            num = pd.api.types.is_numeric_dtype(v[c])
            bonnes = num and np.allclose(np.sort(v[c].dropna().to_numpy(float)),
                                         np.sort(ref[c].dropna().to_numpy(float))) if num and v[c].notna().sum() == ref[c].notna().sum() else False
            point(num and bonnes, f"`{c}` est numérique", f"`{c}` n'est pas (correctement) convertie en nombres")
        if s.categorie_heterogene:
            c = s.categorie_heterogene
            n_ref = ref[c].dropna().nunique()
            n_v = v[c].dropna().nunique()
            point(n_v == n_ref, f"`{c}` a {n_ref} modalités harmonisées",
                  f"`{c}` a {n_v} modalités au lieu de {n_ref} : certaines sont encore écrites de plusieurs façons")
        point(v[ctx.cible].notna().all(), "aucune ligne sans cible", f"il reste des lignes sans `{ctx.cible}`")
        dup = int(v.duplicated().sum())
        point(dup == 0, "aucun doublon", f"il reste {dup} doublon{'s' if dup > 1 else ''}"
              + (" (supprimez les doublons après avoir harmonisé les textes)" if dup and len(v) == len(ref) + dup else ""))
        point(len(v) == len(ref), f"{len(ref)} lignes", f"{len(v)} lignes au lieu de {len(ref)} : "
              + ("trop de lignes supprimées (dropna() sans subset retire aussi les lignes avec un trou ailleurs ?)"
                 if len(v) < len(ref) else "il reste des lignes à retirer"))
        if ok:
            return Verdict.reussite(f"Données propres : {len(ref)} lignes sur {len(ctx.brut)}.", details,
                                    resultat={"lignes": len(ref), "retirees": len(ctx.brut) - len(ref)})
        return Verdict.echec("Le nettoyage n'est pas complet.", details)

    def bilan(self, ctx):
        return ("Chaque correction est une décision à tracer : combien de lignes retirées, pourquoi. "
                "Le client doit pouvoir la refaire sur son prochain export : c'est pour cela qu'un nettoyage "
                "s'écrit en code, jamais à la main dans un tableur.")


# ---------------------------------------------------------------------------
class StatsCible(Mission):
    id, chapitre, titre = "s1.cible", S, "Portrait de la cible"
    competences = ("eda.descriptif",)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def enonce(self, ctx):
        if ctx.regression:
            return (f"La cible est `{ctx.cible}`. Avant de la prédire, décrivez-la : valeur typique, dispersion, "
                    "forme de la distribution.\n\nCalculez sa **moyenne**, sa **médiane**, son **écart-type** "
                    "(celui de pandas) et son **asymétrie** (`skew`).")
        return (f"La cible est `{ctx.cible}`. Avant de la prédire, regardez comment les classes se répartissent : "
                "si l'une est rare, un modèle qui l'ignore aura l'air excellent.\n\n"
                "Calculez **la proportion de chaque classe**.")

    def consigne(self, ctx):
        if ctx.regression:
            return "`reponse = {'moyenne': …, 'mediane': …, 'ecart_type': …, 'asymetrie': …}`"
        return "`reponse` : une Series classe → proportion (entre 0 et 1)."

    def attendu(self, ctx):
        s = ctx.propre[ctx.cible]
        if ctx.regression:
            return {"moyenne": s.mean(), "mediane": s.median(), "ecart_type": s.std(), "asymetrie": s.skew()}
        return s.value_counts(normalize=True)

    def indices(self, ctx):
        if ctx.regression:
            return ["Une Series pandas a des méthodes pour chacune : `mean`, `median`, `std`, `skew`.",
                    f"`s = df[{ctx.cible!r}]`, puis `reponse = {{'moyenne': s.mean(), 'mediane': s.median(), "
                    "'ecart_type': s.std(), 'asymetrie': s.skew()}`."]
        return ["`value_counts` compte les classes ; un paramètre le transforme en proportions.",
                f"`reponse = df[{ctx.cible!r}].value_counts(normalize=True)`"]

    def solution(self, ctx):
        if ctx.regression:
            return code(f"s = df[{ctx.cible!r}]",
                        "reponse = {'moyenne': s.mean(), 'mediane': s.median(), 'ecart_type': s.std(), 'asymetrie': s.skew()}")
        return f"reponse = df[{ctx.cible!r}].value_counts(normalize=True)"

    def fausse(self, ctx):
        if ctx.regression:
            return code(f"s = df[{ctx.cible!r}]",
                        "reponse = {'moyenne': s.mean(), 'mediane': s.mean(), 'ecart_type': s.std(), 'asymetrie': s.skew()}")
        return f"reponse = df[{ctx.cible!r}].value_counts()"

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        if ctx.regression:
            return comparer_dict_nombres(v, a, rel=2e-3)
        s = en_series(v)
        if s is not None and s.sum() > 1.5:
            return Verdict.echec("Ce sont des effectifs, pas des proportions : la somme doit valoir 1.")
        r = comparer_series(v, a, "votre Series")
        if r.ok:
            r.resultat = {str(k): float(x) for k, x in a.items()}
        return r

    def bilan(self, ctx):
        if ctx.regression:
            a = self.attendu(ctx)
            sk = a["asymetrie"]
            if sk > 1:
                return (f"Asymétrie de {fmt(sk)} : quelques valeurs très élevées tirent la moyenne "
                        f"({fmt(a['moyenne'])}) au-dessus de la médiane ({fmt(a['mediane'])}). Présentez les deux "
                        "au client, et gardez en tête une piste : modéliser le logarithme de la cible.")
            return (f"Asymétrie de {fmt(sk)} : la distribution est assez symétrique, la moyenne est un bon "
                    "résumé de la valeur typique.")
        a = self.attendu(ctx)
        mini = a.min()
        return (f"La classe la plus rare représente {fmt(100 * mini, 1)} % des lignes. "
                + ("C'est un déséquilibre : l'exactitude seule sera trompeuse, il faudra regarder le rappel et le F1."
                   if mini < 0.35 else "Les classes sont assez équilibrées : l'exactitude reste lisible, "
                                       "mais on la complétera par le F1."))


# ---------------------------------------------------------------------------
class NumpyZ(Mission):
    id, chapitre, titre = "s1.numpy_z", S, "Standardiser à la main"
    competences = ("np.tableaux", "np.axes", "np.broadcasting", "np.vectorisation")

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées"),
                "colonnes_num": (list(ctx.num), "les variables numériques")}

    def disponible(self, ctx):
        return None if ctx.num else "aucune variable numérique"

    def enonce(self, ctx):
        return ("Pour comparer des variables d'unités différentes, on les **standardise** : pour chaque colonne, "
                "on retire sa moyenne et on divise par son écart-type. `StandardScaler` le fera plus tard ; "
                "faites-le une fois à la main pour comprendre ce qu'il calcule.\n\n"
                "1. Convertissez `df[colonnes_num]` en tableau NumPy `M` (de type float).\n"
                "2. Calculez `Z`, la version standardisée de `M`, **sans boucle**, en ignorant les valeurs "
                "manquantes dans les moyennes et écarts-types (elles restent NaN dans `Z`).")

    def consigne(self, ctx):
        return "`Z` : tableau NumPy de même forme que `M`. Écart-type « population » (ddof=0, celui de NumPy)."

    def indices(self, ctx):
        return ["Il faut une moyenne **par colonne** : c'est le paramètre `axis`. Les fonctions `np.nanmean` et "
                "`np.nanstd` ignorent les NaN. Le broadcasting fait le reste.",
                "`M = df[colonnes_num].to_numpy(dtype=float)` ; `Z = (M - np.nanmean(M, axis=0)) / np.nanstd(M, axis=0)`"]

    def solution(self, ctx):
        return code("M = df[colonnes_num].to_numpy(dtype=float)",
                    "Z = (M - np.nanmean(M, axis=0)) / np.nanstd(M, axis=0)")

    def fausse(self, ctx):
        return code("M = df[colonnes_num].to_numpy(dtype=float)",
                    "Z = (M - np.nanmean(M)) / np.nanstd(M)")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "Z")
        if err:
            return err
        M = ctx.propre[ctx.num].to_numpy(dtype=float)
        attendu = (M - np.nanmean(M, axis=0)) / np.nanstd(M, axis=0)
        r = comparer_tableau(v, attendu, "`Z`", rel=1e-6)
        if not r.ok:
            try:
                a = np.asarray(v, dtype=float)
                glob = (M - np.nanmean(M)) / np.nanstd(M)
                if a.shape == M.shape and np.allclose(a, glob, equal_nan=True):
                    return Verdict.echec("Vous avez utilisé la moyenne de **tout** le tableau. Il en faut une "
                                         "par colonne : `axis=0`.")
                ddof1 = (M - np.nanmean(M, axis=0)) / np.nanstd(M, axis=0, ddof=1)
                if a.shape == M.shape and np.allclose(a, ddof1, equal_nan=True):
                    return Verdict.echec("C'est l'écart-type « échantillon » (ddof=1, celui de pandas). "
                                         "La consigne demande celui de NumPy (ddof=0), comme StandardScaler.")
            except (TypeError, ValueError):
                pass
            return r
        moy = np.nanmean(np.asarray(v, float), axis=0)
        return Verdict.reussite("Chaque colonne de `Z` a maintenant une moyenne de 0 et un écart-type de 1.",
                                [f"✓ moyenne max par colonne : {np.nanmax(np.abs(moy)):.1e}"])

    def bilan(self, ctx):
        return ("`M - moyenne` soustrait un vecteur (une valeur par colonne) à une matrice : NumPy « étire » le "
                "vecteur sur toutes les lignes, c'est le broadcasting. `StandardScaler` fait exactement ce calcul, "
                "avec l'écart-type ddof=0. Retenez qu'il **apprend** moyenne et écart-type : en semaine 2, il ne "
                "devra les apprendre que sur le train.")


# ---------------------------------------------------------------------------
class NumpyMasque(Mission):
    id, chapitre, titre = "s1.numpy_masque", S, "Les valeurs extrêmes au masque"
    competences = ("np.masques", "np.vectorisation")

    def variable(self, ctx):
        return variable_asymetrique(ctx)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def enonce(self, ctx):
        v = self.variable(ctx)
        return (f"On s'intéresse aux valeurs extrêmes de `{v}`. Une règle simple : une valeur est « extrême » si "
                "elle dépasse **la moyenne plus deux écarts-types**.\n\n"
                f"Avec NumPy uniquement (pas de boucle), calculez **la proportion** des valeurs non manquantes de "
                f"`{v}` qui dépassent ce seuil.")

    def consigne(self, ctx):
        return "`reponse` : un nombre entre 0 et 1. Écart-type de NumPy (ddof=0)."

    def attendu(self, ctx):
        x = ctx.propre[self.variable(ctx)].dropna().to_numpy(float)
        return float((x > x.mean() + 2 * x.std()).mean())

    def indices(self, ctx):
        v = self.variable(ctx)
        return ["Une comparaison sur un tableau donne un tableau de booléens (le masque). La moyenne d'un masque "
                "est la proportion de True.",
                f"`x = df[{v!r}].dropna().to_numpy()` ; `masque = x > x.mean() + 2 * x.std()` ; `reponse = masque.mean()`"]

    def solution(self, ctx):
        v = self.variable(ctx)
        return code(f"x = df[{v!r}].dropna().to_numpy()", "reponse = (x > x.mean() + 2 * x.std()).mean()")

    def fausse(self, ctx):
        v = self.variable(ctx)
        return code(f"x = df[{v!r}].dropna().to_numpy()", "reponse = (x > x.mean() + 2 * x.std()).sum()")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        n = nombre(v)
        if n is not None and n > 1:
            return Verdict.echec("C'est un nombre de valeurs, pas une proportion : divisez par le total (ou prenez "
                                 "la moyenne du masque).")
        r = comparer_nombre(v, a, "votre proportion", rel=1e-6, abs_=1e-9)
        if r.ok:
            r.message = f"{fmt(100 * a, 1)} % des valeurs dépassent la moyenne + 2 écarts-types."
        return r

    def bilan(self, ctx):
        a = self.attendu(ctx)
        return (f"Pour une loi normale, on attendrait environ 2,3 % de valeurs au-delà de ce seuil ; ici "
                f"{fmt(100 * a, 1)} %. "
                + ("Bien plus : la distribution a une « queue » à droite. " if a > 0.035 else "")
                + "Cette règle suppose une distribution symétrique ; la règle IQR (mission suivante) est plus "
                  "robuste, car elle repose sur des quantiles que les valeurs extrêmes ne déplacent pas.")


# ---------------------------------------------------------------------------
class IQR(Mission):
    id, chapitre, titre = "s1.iqr", S, "La règle de l'écart interquartile"
    competences = ("eda.aberrants",)

    def variable(self, ctx):
        return variable_asymetrique(ctx)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def attendu(self, ctx):
        s = ctx.propre[self.variable(ctx)]
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        b, h = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        return {"borne_basse": float(b), "borne_haute": float(h), "nombre": int(((s < b) | (s > h)).sum())}

    def enonce(self, ctx):
        v = self.variable(ctx)
        return (f"Appliquez la règle IQR à `{v}` : une valeur est aberrante si elle sort de "
                "**[Q1 − 1,5 × IQR ; Q3 + 1,5 × IQR]**, où IQR = Q3 − Q1 (quantiles 25 % et 75 % de pandas).\n\n"
                "Donnez les deux bornes et le nombre de valeurs en dehors.")

    def consigne(self, ctx):
        return "`reponse = {'borne_basse': …, 'borne_haute': …, 'nombre': …}`"

    def indices(self, ctx):
        v = self.variable(ctx)
        return ["`quantile(0.25)` et `quantile(0.75)` donnent Q1 et Q3. Le masque `(s < basse) | (s > haute)` "
                "repère les valeurs hors bornes.",
                f"`s = df[{v!r}]` ; `q1, q3 = s.quantile(0.25), s.quantile(0.75)` ; `iqr = q3 - q1` ; "
                "`basse, haute = q1 - 1.5*iqr, q3 + 1.5*iqr` ; `nombre = ((s < basse) | (s > haute)).sum()`"]

    def solution(self, ctx):
        v = self.variable(ctx)
        return code(f"s = df[{v!r}]", "q1, q3 = s.quantile(0.25), s.quantile(0.75)", "iqr = q3 - q1",
                    "basse, haute = q1 - 1.5 * iqr, q3 + 1.5 * iqr",
                    "reponse = {'borne_basse': basse, 'borne_haute': haute, 'nombre': int(((s < basse) | (s > haute)).sum())}")

    def fausse(self, ctx):
        v = self.variable(ctx)
        return code(f"s = df[{v!r}]", "basse, haute = s.mean() - 1.5 * s.std(), s.mean() + 1.5 * s.std()",
                    "reponse = {'borne_basse': basse, 'borne_haute': haute, 'nombre': int(((s < basse) | (s > haute)).sum())}")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        r = comparer_dict_nombres(v, self.attendu(ctx), rel=1e-6)
        if r.ok:
            r.message = f"{self.attendu(ctx)['nombre']} valeurs hors des bornes."
        return r

    def bilan(self, ctx):
        n = self.attendu(ctx)["nombre"]
        v = self.variable(ctx)
        txt = f"{n} valeurs de `{v}` sont hors bornes. "
        if v == ctx.cible:
            txt += ("Ce sont des cas réels et coûteux : les supprimer rendrait le modèle aveugle à ce qui compte "
                    "le plus pour le client. On les garde, et on mesurera l'erreur sur ces cas.")
        else:
            txt += ("Une valeur aberrante n'est pas une erreur : avant de supprimer, on vérifie si elle est "
                    "possible dans le métier.")
        return txt


# ---------------------------------------------------------------------------
class Groupby(Mission):
    """Comparer la cible entre groupes : par modalité, ou par quartile d'une variable continue si le fichier n'a
    aucune variable catégorielle exploitable (R-MI-02)."""

    id, chapitre, titre = "s1.groupby", S, "Quel groupe se démarque ?"
    competences = ("pd.groupby",)

    # Sans ces noms, l'index de `tableau` serait fait d'intervalles, que le jeu ne relit pas (R-MI-01, R-NO-10).
    QUARTILES = ["Q1", "Q2", "Q3", "Q4"]

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def avec_cat(self, ctx):
        return len(ecarts_groupes(ctx)) > 0

    def variable(self, ctx):
        """Variable découpée en quartiles, la même dans les textes, les codes et la vérification (R-MI-03)."""
        return variable_decoupable(ctx, len(self.QUARTILES))

    def disponible(self, ctx):
        if self.avec_cat(ctx) or self.variable(ctx):
            return None
        if variable_continue(ctx) is None:
            return "ni variable catégorielle ni numérique continue"
        return ("aucune variable catégorielle, et aucune variable numérique ne se découpe en quatre groupes de même "
                "effectif (trop de valeurs identiques)")

    def enonce(self, ctx):
        stat = nom_statistique(ctx)
        if self.avec_cat(ctx):
            cats = ", ".join(f"`{c}`" for c in ecarts_groupes(ctx).index)
            return (f"Le client veut savoir quels profils se distinguent. Pour chaque variable catégorielle "
                    f"({cats}), calculez {stat} par modalité.\n\n"
                    "Trouvez **la variable dont les groupes s'écartent le plus** (plus grand écart entre la plus "
                    "haute et la plus basse valeur de groupe), et gardez son tableau par modalité.")
        v = self.variable(ctx)
        return (f"Ce fichier n'a pas de variable catégorielle. Découpez `{v}` en quatre groupes de même effectif "
                "(quartiles) avec `pd.qcut`, et nommez-les `Q1` (valeurs les plus basses) à `Q4` (valeurs les plus "
                f"hautes). Puis calculez {stat} dans chaque groupe.\n\n"
                "Donnez l'écart entre le plus grand et le plus petit de ces quatre résultats.")

    def consigne(self, ctx):
        if self.avec_cat(ctx):
            return "`reponse` : le nom de la variable ; `tableau` : la Series modalité → valeur."
        return "`tableau` : la Series groupe (`Q1` à `Q4`) → valeur ; `reponse` : max − min de ce tableau."

    def code_y(self, ctx):
        return code_y_code(ctx, "df")

    def code_quartiles(self, ctx, agregat="mean"):
        """Les deux lignes de code du cas sans variable catégorielle : `tableau` par quartile, puis `reponse`.

        Une seule source pour l'indice, la solution et la réponse fausse (`agregat="sum"`) : ils ne peuvent pas
        diverger. Le nom de la variable est inséré par `repr()` (R-SEC-08).
        """
        decoupe = f"pd.qcut(df[{self.variable(ctx)!r}], 4, labels={self.QUARTILES!r})"
        return (f"tableau = {self.code_y(ctx)}.groupby({decoupe}, observed=True).{agregat}()",
                "reponse = tableau.max() - tableau.min()")

    def indices(self, ctx):
        if self.avec_cat(ctx):
            y = self.code_y(ctx)
            return ["`groupby(colonne)` suivi de `.mean()` donne la valeur par modalité. Une boucle sur les variables "
                    "catégorielles, et `max() - min()` pour l'écart.",
                    f"`y = {y}` ; pour chaque `c` : `t = y.groupby(df[c]).mean()` ; écart = `t.max() - t.min()`."]
        tableau, ecart = self.code_quartiles(ctx)
        return ["`pd.qcut(série, 4, labels=[...])` découpe en quartiles et leur donne un nom.",
                f"`{tableau}` ; `{ecart}`"]

    def solution(self, ctx):
        if self.avec_cat(ctx):
            y = self.code_y(ctx)
            return code(f"y = {y}", f"ecarts = {{c: y.groupby(df[c]).mean() for c in {liste_code(ctx.cat)}}}",
                        "reponse = max(ecarts, key=lambda c: ecarts[c].max() - ecarts[c].min())",
                        "tableau = ecarts[reponse]")
        return code(*self.code_quartiles(ctx))

    def fausse(self, ctx):
        if self.avec_cat(ctx):
            y = self.code_y(ctx)
            e = ecarts_groupes(ctx)
            autre = e.index[-1] if len(e) > 1 else "aucune"
            return code(f"reponse = {autre!r}", f"tableau = {y}.groupby(df[{e.index[0]!r}]).sum()")
        return code(*self.code_quartiles(ctx, agregat="sum"))

    def verifier(self, ctx, noyau):
        rep, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        tab, err = lire_ou_echec(noyau, "tableau")
        if err:
            return err
        df = ctx.propre
        y = y_code(ctx, df)
        if self.avec_cat(ctx):
            meilleure = ecarts_groupes(ctx).index[0]
            r1 = comparer_texte(rep, meilleure, "la variable")
            if not r1.ok:
                return r1
            attendu = y.groupby(df[meilleure]).mean()
            r2 = comparer_series(tab, attendu, "`tableau`")
            if not r2.ok:
                return r2
            return Verdict.reussite(f"`{meilleure}` sépare le plus : de {fmt(attendu.min())} à {fmt(attendu.max())}.",
                                    resultat={"variable": meilleure, "tableau": {str(k): float(x) for k, x in attendu.items()}})
        v = self.variable(ctx)
        attendu = y.groupby(pd.qcut(df[v], 4, labels=self.QUARTILES), observed=True).mean()
        r2 = comparer_series(tab, attendu, "`tableau`")
        if not r2.ok:
            return r2
        return comparer_nombre(rep, float(attendu.max() - attendu.min()), "l'écart")

    def bilan(self, ctx):
        if not self.avec_cat(ctx):
            return "Découper une variable continue en tranches rend un effet lisible pour un public métier."
        e = ecarts_groupes(ctx)
        return (f"`{e.index[0]}` est le premier candidat pour expliquer la cible. Mais un écart de moyennes ne "
                "prouve pas une cause : un groupe peut aussi être plus âgé, plus grand… On vérifiera avec le "
                "modèle, qui tient compte de toutes les variables à la fois.")


# ---------------------------------------------------------------------------
class Correlations(Mission):
    id, chapitre, titre = "s1.correlations", S, "La variable la plus liée"
    competences = ("eda.correlations",)

    def disponible(self, ctx):
        return None if len(liens(ctx)) else "aucune variable numérique exploitable"

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées"),
                "colonnes_num": (list(ctx.num), "les variables numériques")}

    def enonce(self, ctx):
        y = "la cible" if ctx.regression else f"l'indicatrice `{ctx.cible} == {classe_reference(ctx)!r}` (1 ou 0)"
        return (f"Calculez la corrélation (Pearson) entre chaque variable numérique et {y}.\n\n"
                "Quelle variable est **la plus corrélée, en valeur absolue** ? Donnez aussi sa corrélation, "
                "avec son signe.")

    def consigne(self, ctx):
        return "`reponse` : le nom de la variable ; `correlation` : sa corrélation signée."

    def indices(self, ctx):
        y = code_y_code(ctx, "df")
        return ["`df[colonnes].corrwith(serie)` corrèle chaque colonne avec une série. `.abs().idxmax()` donne la "
                "plus forte en valeur absolue.",
                f"`c = df[colonnes_num].corrwith({y})` ; `reponse = c.abs().idxmax()` ; `correlation = c[reponse]`"]

    def solution(self, ctx):
        y = code_y_code(ctx, "df")
        return code(f"c = df[colonnes_num].corrwith({y})", "reponse = c.abs().idxmax()", "correlation = c[reponse]")

    def fausse(self, ctx):
        y = code_y_code(ctx, "df")
        return code(f"c = df[colonnes_num].corrwith({y})", "reponse = c.abs().idxmin()", "correlation = c[reponse]")

    def verifier(self, ctx, noyau):
        rep, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        cor, err = lire_ou_echec(noyau, "correlation")
        if err:
            return err
        y = y_code(ctx, ctx.propre)
        c = ctx.propre[ctx.num].corrwith(y)
        best = c.abs().idxmax()
        r = comparer_texte(rep, best, "la variable")
        if not r.ok:
            return r
        r = comparer_nombre(cor, float(c[best]), "la corrélation", rel=1e-4)
        if r.ok:
            r.message = f"`{best}` : corrélation de {fmt(float(c[best]), 3)}."
            r.resultat = {"variable": best, "correlation": float(c[best])}
        return r

    def bilan(self, ctx):
        return ("La corrélation de Pearson ne mesure qu'un lien **linéaire**, et une seule variable à la fois. "
                "Un lien en U, ou un effet qui n'existe que dans un groupe (ex. l'IMC chez les fumeurs), lui "
                "échappe : d'où les graphiques et les analyses par groupe.")


# ---------------------------------------------------------------------------
class Pivot(Mission):
    id, chapitre, titre = "s1.pivot", S, "Le tableau croisé"
    competences = ("pd.pivot", "pd.selection")

    def axes(self, ctx):
        """Variable catégorielle des lignes (ou None) et variable découpée en trois tranches (R-MI-03)."""
        e = ecarts_groupes(ctx)
        lignes = e.index[0] if len(e) else None
        return lignes, variable_decoupable(ctx, 3)

    def disponible(self, ctx):
        _, v = self.axes(ctx)
        if v is not None:
            return None
        if variable_continue(ctx) is None:
            return "aucune variable numérique pour faire des tranches"
        return "aucune variable numérique ne se découpe en trois groupes de même effectif (trop de valeurs identiques)"

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def enonce(self, ctx):
        lignes, v = self.axes(ctx)
        ligne_txt = f"en lignes, les modalités de `{lignes}`" if lignes else "en lignes, `tranche`"
        colonne_txt = "en colonnes, `tranche`" if lignes else "une seule colonne"
        return (f"Un effet peut dépendre d'un autre. Croisez deux variables dans un tableau.\n\n"
                f"1. Créez une colonne `tranche` qui découpe `{v}` en trois groupes de même effectif, nommés "
                "`'basse'`, `'moyenne'`, `'haute'`.\n"
                f"2. Construisez avec `pivot_table` le tableau de {nom_statistique(ctx)} : {ligne_txt}, {colonne_txt}.")

    def consigne(self, ctx):
        return "`reponse` : le DataFrame du tableau croisé (valeurs moyennes)."

    def code_valeur(self, ctx):
        if ctx.regression:
            return ctx.cible, ""
        return "y_code", f"df['y_code'] = {code_y_code(ctx, 'df')}\n"

    def indices(self, ctx):
        lignes, v = self.axes(ctx)
        val, prep = self.code_valeur(ctx)
        index = f"index={lignes!r}, columns='tranche'" if lignes else "index='tranche'"
        return ["`pd.qcut(série, 3, labels=[...])` découpe en tranches de même effectif. `pivot_table` prend "
                "`values`, `index`, `columns` et `aggfunc`.",
                f"`df['tranche'] = pd.qcut(df[{v!r}], 3, labels=['basse', 'moyenne', 'haute'])` ; " +
                (f"`{prep.strip()}` ; " if prep else "") +
                f"`reponse = df.pivot_table(values={val!r}, {index}, aggfunc='mean', observed=True)`"]

    def solution(self, ctx):
        lignes, v = self.axes(ctx)
        val, prep = self.code_valeur(ctx)
        index = f"index={lignes!r}, columns='tranche'" if lignes else "index='tranche'"
        return (f"df['tranche'] = pd.qcut(df[{v!r}], 3, labels=['basse', 'moyenne', 'haute'])\n{prep}"
                f"reponse = df.pivot_table(values={val!r}, {index}, aggfunc='mean', observed=True)")

    def fausse(self, ctx):
        return self.solution(ctx).replace("aggfunc='mean'", "aggfunc='median'")

    def attendu(self, ctx) -> pd.DataFrame:
        lignes, v = self.axes(ctx)
        df = ctx.propre.copy()
        df["tranche"] = pd.qcut(df[v], 3, labels=["basse", "moyenne", "haute"])
        df["y_code"] = y_code(ctx, df)
        if lignes:
            return df.pivot_table(values="y_code", index=lignes, columns="tranche", aggfunc="mean", observed=True)
        return df.pivot_table(values="y_code", index="tranche", aggfunc="mean", observed=True)

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "reponse")
        if err:
            return err
        a = self.attendu(ctx)
        if isinstance(v, pd.Series):
            v = v.to_frame()
        if not isinstance(v, pd.DataFrame):
            return Verdict.echec(f"`reponse` doit être un DataFrame (le résultat de pivot_table) ; reçu : {type(v).__name__}.")

        def norm(d: pd.DataFrame) -> pd.DataFrame:
            d = d.copy()
            d.index = [normaliser_texte(i) for i in d.index]
            d.columns = [normaliser_texte(c[-1] if isinstance(c, tuple) else c) for c in d.columns]
            return d.sort_index().sort_index(axis=1)

        A = norm(a)
        for cand in (v, v.T):
            try:
                C = norm(cand)
            except Exception:
                continue
            if A.shape[1] == 1 and C.shape[1] == 1:
                C.columns = A.columns
            if list(C.index) == list(A.index) and list(C.columns) == list(A.columns):
                if np.allclose(C.to_numpy(float), A.to_numpy(float), rtol=1e-4, equal_nan=True):
                    return Verdict.reussite("Tableau croisé exact.",
                                            resultat={"tableau": a.round(4).astype(object).where(a.notna(), None).to_dict()})
                return Verdict.echec("Le tableau a les bonnes lignes et colonnes, mais pas les bonnes valeurs "
                                     "(agrégation ? valeurs ?).")
        return Verdict.echec(f"Le tableau doit avoir en lignes {list(a.index)[:6]} et en colonnes "
                             f"{list(a.columns)[:6]}.")

    def bilan(self, ctx):
        return ("Si l'effet d'une tranche change selon la ligne, les deux variables **interagissent**. Une "
                "régression linéaire ne le voit pas d'elle-même : il faudra lui donner une variable d'interaction "
                "(leur produit) en semaine 2.")


# ---------------------------------------------------------------------------
def _axes_utiles(figs: list[dict]) -> list[dict]:
    return [a for f in figs for a in f.get("axes", []) if not a.get("colorbar")]


def _etiquetes(ax: dict) -> bool:
    return bool(ax["titre"].strip() and ax["xlabel"].strip() and ax["ylabel"].strip())


class GraphDistribution(Mission):
    id, chapitre, titre = "s1.graph_distribution", S, "Deux graphiques pour la cible"
    competences = ("eda.graph_univarie", "eda.storytelling")

    def groupe(self, ctx):
        return meilleure_categorie(ctx)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées")}

    def enonce(self, ctx):
        g = self.groupe(ctx)
        if ctx.regression:
            a = f"un **histogramme** de `{ctx.cible}`"
            b = (f"un **boxplot** de `{ctx.cible}` par modalité de `{g}`" if g else
                 f"un **boxplot** de `{ctx.cible}`")
        else:
            v = ctx.colonne_la_plus_liee()
            a = f"un **diagramme en barres** des effectifs de chaque classe de `{ctx.cible}`"
            b = f"un **boxplot** de `{v}` par classe de `{ctx.cible}`"
        return ("Préparez les deux premiers graphiques de la présentation, côte à côte dans une même figure "
                f"(`plt.subplots(1, 2)`) :\n\n1. {a} ;\n2. {b}.\n\n"
                "Chaque graphique doit avoir **un titre qui dit ce qu'on voit** et des **axes nommés** : la "
                "présentation est pour un public métier.")

    def consigne(self, ctx):
        return "Exécutez la cellule qui dessine la figure, puis soumettez : le jeu inspecte la dernière figure produite."

    def cellule_initiale(self, ctx):
        return code("fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))", "", "plt.tight_layout()")

    def indices(self, ctx):
        g = self.groupe(ctx)
        if ctx.regression:
            b = (f"`df.boxplot(column={ctx.cible!r}, by={g!r}, ax=axes[1])`" if g
                 else f"`axes[1].boxplot(df[{ctx.cible!r}])`")
            return ["`axes[0].hist(...)`, puis `set_title`, `set_xlabel`, `set_ylabel` sur chaque axe.",
                    f"`axes[0].hist(df[{ctx.cible!r}], bins=40)` ; {b} ; puis titres et étiquettes. "
                    "(`df.boxplot(..., by=...)` ajoute un titre général : `fig.suptitle('')` l'efface.)"]
        v = ctx.colonne_la_plus_liee()
        return ["`value_counts().plot.bar(ax=axes[0])` pour les effectifs ; `df.boxplot(column=..., by=..., ax=...)`.",
                f"`df[{ctx.cible!r}].value_counts().plot.bar(ax=axes[0])` ; "
                f"`df.boxplot(column={v!r}, by={ctx.cible!r}, ax=axes[1])` ; puis titres et étiquettes."]

    def solution(self, ctx):
        g = self.groupe(ctx)
        c = ctx.cible
        # Le titre entier passe par repr(), pas seulement le nom : un nom du CSV peut contenir une apostrophe ou un
        # retour à la ligne, qui casserait la chaîne et laisserait son texte s'exécuter (R-SEC-08).
        if ctx.regression:
            titre1 = f"Distribution de {c}"
            l1 = f"axes[0].hist(df[{c!r}].dropna(), bins=40, color='#2a6f6f')"
            t1 = f"axes[0].set(title={titre1!r}, xlabel={c!r}, ylabel='Effectif')"
            if g:
                titre2 = f"{c} selon {g}"
                l2 = f"df.boxplot(column={c!r}, by={g!r}, ax=axes[1])"
                t2 = f"axes[1].set(title={titre2!r}, xlabel={g!r}, ylabel={c!r})"
            else:
                titre2 = f"Dispersion de {c}"
                l2 = f"axes[1].boxplot(df[{c!r}].dropna())"
                t2 = f"axes[1].set(title={titre2!r}, xlabel='Ensemble', ylabel={c!r})"
        else:
            v = ctx.colonne_la_plus_liee()
            titre2 = f"{v} selon la classe"
            l1 = f"df[{c!r}].value_counts().plot.bar(ax=axes[0], color='#2a6f6f')"
            t1 = f"axes[0].set(title='Effectif par classe', xlabel={c!r}, ylabel='Effectif')"
            l2 = f"df.boxplot(column={v!r}, by={c!r}, ax=axes[1])"
            t2 = f"axes[1].set(title={titre2!r}, xlabel={c!r}, ylabel={v!r})"
        return code("fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))", l1, t1, l2, t2, "fig.suptitle('')",
                    "plt.tight_layout()")

    def fausse(self, ctx):
        c = ctx.cible
        return code("fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))", f"df[{c!r}].hist(ax=axes[0])",
                    f"df[{c!r}].plot.box(ax=axes[1])")

    def verifier(self, ctx, noyau):
        axes = _axes_utiles(noyau.figures())
        if not axes:
            return Verdict.echec("Aucune figure trouvée : exécutez la cellule qui dessine les graphiques, puis soumettez.")
        if len(axes) < 2:
            return Verdict.echec("Il faut deux graphiques dans la figure.")
        details, ok = [], True
        barres = [a for a in axes if a["barres"] >= (5 if ctx.regression else len(ctx.tache.classes))]
        boites = [a for a in axes if a["lignes"] >= 5 or (a["patches"] > a["barres"])]
        details.append(("✓ " if barres else "✗ ") + ("histogramme ou barres présent" if barres else
                                                     "je ne trouve pas l'histogramme (ou les barres)"))
        details.append(("✓ " if boites else "✗ ") + ("boxplot présent" if boites else "je ne trouve pas le boxplot"))
        ok = bool(barres and boites)
        g = self.groupe(ctx) if ctx.regression else ctx.cible
        if g and boites:
            modalites = {normaliser_texte(m) for m in ctx.propre[g].dropna().unique()}
            etiq = {normaliser_texte(t) for a in boites for t in a["xticklabels"] + a["yticklabels"]}
            par_groupe = len(modalites & etiq) >= 2
            details.append(("✓ " if par_groupe else "✗ ") + (f"boxplot par {g}" if par_groupe else
                                                              f"le boxplot n'est pas découpé par `{g}`"))
            ok &= par_groupe
        sans = [i + 1 for i, a in enumerate(axes) if not _etiquetes(a)]
        details.append(("✓ " if not sans else "✗ ") + ("titres et axes nommés" if not sans else
                                                       f"graphique(s) {', '.join(map(str, sans))} sans titre ou sans nom d'axe"))
        ok &= not sans
        if ok:
            return Verdict.reussite("Deux graphiques lisibles, prêts pour la présentation.", details)
        return Verdict.echec("La figure ne répond pas encore à la demande.", details)

    def bilan(self, ctx):
        return ("Un titre qui énonce le constat (« les fumeurs coûtent 4 fois plus ») vaut mieux qu'un titre qui "
                "décrit le graphique (« boxplot des charges »). Le public métier lit le titre, rarement les axes.")


class GraphRelation(Mission):
    id, chapitre, titre = "s1.graph_relation", S, "Relations et corrélations"
    competences = ("eda.graph_bivarie", "eda.correlations", "eda.storytelling")

    def disponible(self, ctx):
        n = len(ctx.num) + (1 if ctx.regression else 0)
        return None if n >= 2 else "il faut au moins deux variables numériques"

    def fournies(self, ctx):
        cols = list(ctx.num) + ([ctx.cible] if ctx.regression else [])
        return {"df": (ctx.propre, "les données nettoyées"), "colonnes_num": (cols, "variables numériques (avec la cible si elle est numérique)")}

    def enonce(self, ctx):
        v = ctx.colonne_la_plus_liee()
        g = meilleure_categorie(ctx)
        couleur = f", **coloré par `{g}`** (avec une légende)" if g and ctx.regression else (
            f", **coloré par la classe** (avec une légende)" if not ctx.regression else "")
        y = ctx.cible if ctx.regression else (ctx.num[1] if ctx.num[0] == v else ctx.num[0])
        return ("Deux graphiques, dans une même figure :\n\n"
                f"1. un **nuage de points** de `{y}` en fonction de `{v}`{couleur} ;\n"
                "2. une **heatmap** de la matrice de corrélation de `colonnes_num`, annotée.\n\n"
                "Titres et axes nommés, comme toujours.")

    def consigne(self, ctx):
        return "Exécutez la cellule de la figure, puis soumettez."

    def cellule_initiale(self, ctx):
        return code("import seaborn as sns", "fig, axes = plt.subplots(1, 2, figsize=(13, 5))", "", "plt.tight_layout()")

    def indices(self, ctx):
        return ["`sns.scatterplot(data=df, x=..., y=..., hue=..., ax=axes[0])` ; "
                "`sns.heatmap(df[colonnes_num].corr(), annot=True, ax=axes[1])`.",
                "Pensez à `axes[i].set(title=..., xlabel=..., ylabel=...)` : la heatmap a besoin d'un titre, et "
                "ses axes peuvent s'appeler « Variable »."]

    def _xy_hue(self, ctx):
        v = ctx.colonne_la_plus_liee()
        g = meilleure_categorie(ctx)
        if ctx.regression:
            return v, ctx.cible, g
        y = ctx.num[1] if ctx.num[0] == v else ctx.num[0]
        return v, y, ctx.cible

    def solution(self, ctx):
        x, y, hue = self._xy_hue(ctx)
        h = f", hue={hue!r}" if hue else ""
        titre = f"{y} selon {x}"  # inséré par repr() : les noms viennent du CSV (R-SEC-08)
        return code("import seaborn as sns", "fig, axes = plt.subplots(1, 2, figsize=(13, 5))",
                    f"sns.scatterplot(data=df, x={x!r}, y={y!r}{h}, ax=axes[0], s=18)",
                    f"axes[0].set(title={titre!r}, xlabel={x!r}, ylabel={y!r})",
                    "sns.heatmap(df[colonnes_num].corr(), annot=True, fmt='.2f', cmap='vlag', center=0, ax=axes[1])",
                    "axes[1].set(title='Corrélations entre variables numériques', xlabel='Variable', ylabel='Variable')",
                    "plt.tight_layout()")

    def fausse(self, ctx):
        x, y, hue = self._xy_hue(ctx)
        return code("fig, ax = plt.subplots()", f"ax.scatter(df[{x!r}], df[{y!r}])")

    def verifier(self, ctx, noyau):
        axes = _axes_utiles(noyau.figures())
        if not axes:
            return Verdict.echec("Aucune figure trouvée : exécutez la cellule qui dessine, puis soumettez.")
        details, ok = [], True
        nuage = [a for a in axes if "PathCollection" in a["types_collections"]]
        carte = [a for a in axes if a["images"] or "QuadMesh" in a["types_collections"]]
        details.append(("✓ " if nuage else "✗ ") + ("nuage de points" if nuage else "pas de nuage de points"))
        details.append(("✓ " if carte else "✗ ") + ("heatmap" if carte else "pas de heatmap (sns.heatmap ou imshow)"))
        ok = bool(nuage and carte)
        x, y, hue = self._xy_hue(ctx)
        if hue and nuage:
            leg = any(a["legende"] for a in nuage)
            details.append(("✓ " if leg else "✗ ") + ("couleurs expliquées par une légende" if leg
                                                       else f"pas de légende : la couleur par `{hue}` est illisible"))
            ok &= leg
        sans = [a for a in nuage + carte if not _etiquetes(a)]
        details.append(("✓ " if not sans else "✗ ") + ("titres et axes nommés" if not sans else "un graphique n'a pas de titre ou de nom d'axe"))
        ok &= not sans
        if ok:
            return Verdict.reussite("Figure complète.", details)
        return Verdict.echec("La figure ne répond pas encore à la demande.", details)

    def bilan(self, ctx):
        return ("La heatmap repère vite deux dangers : des variables explicatives très corrélées entre elles "
                "(multicolinéarité, mission de semaine 2) et une variable presque identique à la cible (fuite).")


# ---------------------------------------------------------------------------
TYPES_CONSTATS = {
    "groupe": "Effet d'un groupe",
    "correlation": "Corrélation avec la cible",
    "asymetrie": "Asymétrie d'une variable",
    "aberrants": "Valeurs aberrantes (règle IQR)",
    "manquants": "Valeurs manquantes (export brut)",
}
CONSEQUENCES = [
    "Variable à garder en priorité dans le modèle",
    "Créer une interaction avec une autre variable",
    "Tester une transformation logarithmique",
    "Garder les valeurs extrêmes et surveiller l'erreur sur ces cas",
    "Prévoir une stratégie d'imputation (apprise sur le train)",
    "Effet faible : variable peu utile",
    "Encoder la variable en one-hot",
]


def valeur_constat(ctx, c: dict) -> float | None:
    """Valeur vraie d'un constat, ou None s'il est mal formé."""
    df = ctx.propre
    var = c.get("variable")
    typ = c.get("type")
    if typ == "manquants":
        if var not in ctx.brut.columns:
            return None
        return float(100 * ctx.brut[var].isna().mean())
    if var not in df.columns:
        return None
    y = y_code(ctx, df)
    if typ == "groupe":
        mod = c.get("modalite")
        if mod is None:
            return None
        masque = df[var].astype(str).str.strip().str.lower() == str(mod).strip().lower()
        if masque.sum() == 0 or (~masque).sum() == 0:
            return None
        if ctx.regression:
            autres = y[~masque].mean()
            return float(y[masque].mean() / autres) if autres else None
        return float(100 * y[masque].mean())
    if typ == "correlation":
        if not pd.api.types.is_numeric_dtype(df[var]) or var == ctx.cible:
            return None
        return float(df[var].corr(y))
    if typ == "asymetrie":
        if not pd.api.types.is_numeric_dtype(df[var]):
            return None
        return float(df[var].skew())
    if typ == "aberrants":
        if not pd.api.types.is_numeric_dtype(df[var]):
            return None
        s = df[var]
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        return float(((s < q1 - 1.5 * (q3 - q1)) | (s > q3 + 1.5 * (q3 - q1))).sum())
    return None


def tolerance_constat(typ: str, vraie: float) -> float:
    return {"groupe": 0.05 * abs(vraie) + 0.01, "correlation": 0.02, "asymetrie": 0.1,
            "aberrants": max(1.0, 0.05 * vraie), "manquants": 0.5}.get(typ, 0)


class Constats(Mission):
    id, chapitre, titre = "s1.constats", S, "Cinq constats pour le client"
    competences = ("eda.constats", "metier.vulgarisation")
    type = "constats"

    def enonce(self, ctx):
        return ("Le brief demande **5 à 10 constats métier argumentés**. Construisez-en au moins cinq, chacun "
                "chiffré : le jeu recalcule le chiffre sur les données.\n\n"
                "Exigences : au moins **cinq constats justes**, portant sur **au moins trois variables "
                "différentes**, dont **au moins un risque** (asymétrie, valeurs aberrantes ou manquantes). "
                "Pour chacun, choisissez la conséquence pour la modélisation.\n\n"
                "Utilisez la cellule de code pour calculer vos chiffres avant de les saisir.")

    def consigne(self, ctx):
        return "Chiffres attendus : rapport de moyennes (×), taux en %, corrélation, asymétrie, nombre, % de manquants."

    def formulaire(self, ctx, resultats=None):
        df = ctx.propre
        variables = [c for c in df.columns if c != ctx.cible] + [ctx.cible]
        modalites = {c: sorted(map(str, df[c].dropna().unique()))[:30] for c in ctx.cat}
        groupe = ("rapport entre la moyenne de la cible dans ce groupe et celle des autres lignes (ex. 3,8)"
                  if ctx.regression else f"taux de `{ctx.cible} = {classe_reference(ctx)}` dans ce groupe, en %")
        return [{
            "id": "constats", "type": "constats", "variables": variables, "modalites": modalites,
            "types": TYPES_CONSTATS, "consequences": CONSEQUENCES,
            "definitions": {
                "groupe": groupe,
                "correlation": "corrélation de Pearson avec la cible" + ("" if ctx.regression else " codée 1/0"),
                "asymetrie": "skew() de pandas",
                "aberrants": "nombre de valeurs hors [Q1 − 1,5 IQR ; Q3 + 1,5 IQR]",
                "manquants": "part de valeurs manquantes dans l'export brut, en %",
            },
        }]

    def solution(self, ctx):
        """Cinq constats justes, construits à partir des données (sert aussi au banc de test)."""
        res = []
        e = ecarts_groupes(ctx)
        for var in e.index[:2]:
            y = y_code(ctx, ctx.propre)
            mod = y.groupby(ctx.propre[var]).mean().idxmax()
            res.append({"type": "groupe", "variable": var, "modalite": str(mod)})
        for var in liens(ctx).index[:2]:
            res.append({"type": "correlation", "variable": var})
        res.append({"type": "aberrants", "variable": variable_asymetrique(ctx)})
        res.append({"type": "asymetrie", "variable": variable_asymetrique(ctx)})
        manq = ctx.brut.isna().mean()
        if (manq > 0).any():
            res.append({"type": "manquants", "variable": manq.idxmax()})
        for c in res:
            c["valeur"] = round(valeur_constat(ctx, c), 4)
            c["consequence"] = CONSEQUENCES[0]
        return {"constats": res}

    def fausse(self, ctx):
        sol = self.solution(ctx)
        for c in sol["constats"]:
            c["valeur"] = (c["valeur"] or 1) * 1.6 + 1
        return sol

    def verifier_decision(self, ctx, reponses, resultats=None):
        constats = reponses.get("constats") or []
        details, justes = [], []
        for i, c in enumerate(constats, 1):
            vraie = valeur_constat(ctx, c)
            saisie = nombre(c.get("valeur"))
            nom = f"Constat {i} ({TYPES_CONSTATS.get(c.get('type'), '?')}, {c.get('variable')})"
            if vraie is None:
                details.append(f"✗ {nom} : ce constat ne s'applique pas à cette variable")
            elif saisie is None:
                details.append(f"✗ {nom} : chiffre manquant")
            elif abs(saisie - vraie) > tolerance_constat(c.get("type"), vraie):
                details.append(f"✗ {nom} : le chiffre ne correspond pas aux données")
            elif not c.get("consequence"):
                details.append(f"✗ {nom} : choisissez une conséquence pour la modélisation")
            else:
                details.append(f"✓ {nom} : {fmt(vraie, 2)}")
                justes.append(c | {"valeur_vraie": vraie})
        variables = {c["variable"] for c in justes}
        risques = [c for c in justes if c["type"] in ("asymetrie", "aberrants", "manquants")]
        manque = []
        if len(justes) < 5:
            manque.append(f"{len(justes)} constat{'s' if len(justes) > 1 else ''} juste{'s' if len(justes) > 1 else ''} sur 5 minimum")
        if len(variables) < 3:
            manque.append(f"{len(variables)} variable{'s' if len(variables) > 1 else ''} différente{'s' if len(variables) > 1 else ''} sur 3 minimum")
        if not risques:
            manque.append("aucun risque identifié")
        if manque:
            return Verdict.echec("Pas encore : " + " ; ".join(manque) + ".", details)
        return Verdict.reussite(f"{len(justes)} constats vérifiés, prêts pour la soutenance.", details,
                                resultat={"constats": justes})

    def bilan(self, ctx):
        return ("Un constat utile a trois parties : un fait chiffré, sa preuve (un graphique), et ce qu'il change "
                "pour la suite. Les deux premières convainquent le client, la troisième guide la semaine 2.")


# ---------------------------------------------------------------------------
class Soutenance1(Mission):
    id, chapitre, titre = "s1.soutenance", S, "Soutenance n° 1 : l'exploration"
    competences = ("metier.vulgarisation", "eda.descriptif", "eda.constats")
    type = "decision"
    demandeur = "jury"

    def enonce(self, ctx):
        return ("Fin de la première semaine. Le jury (la cheffe de projet, une data scientist senior et le client) a lu vos "
                "slides et vous pose quelques questions. Répondez comme en réunion : juste, et utile au client.\n\n"
                "Il faut **au moins 4 bonnes réponses sur 5**.")

    def questions(self, ctx):
        qs = []
        l = liens(ctx)
        if len(l) >= 2:
            opts = list(l.index[:4])
            qs.append((q_choix("lien", "« Parmi ces variables numériques, laquelle est la plus liée à la cible ? »",
                               sorted(opts)), l.index[0]))
        s = ctx.propre[ctx.cible]
        if ctx.regression:
            sk = float(s.skew())
            bon = ("La médiane, à côté de la moyenne : quelques valeurs très élevées tirent la moyenne vers le haut"
                   if sk > 0.5 else "La moyenne : la distribution est assez symétrique")
            qs.append((q_choix("resume", f"« Quelle valeur typique de `{ctx.cible}` présentez-vous ? »",
                               ["La médiane, à côté de la moyenne : quelques valeurs très élevées tirent la moyenne vers le haut",
                                "La moyenne : la distribution est assez symétrique",
                                "Le maximum : c'est le cas qui coûte le plus"]), bon))
        else:
            p = float(s.value_counts(normalize=True).min())
            bon = ("L'exactitude ne suffit pas : je suivrai aussi le rappel et le F1 de la classe rare"
                   if p < 0.35 else "L'exactitude est lisible ici, complétée par le F1")
            qs.append((q_choix("resume", f"« La classe la plus rare représente {fmt(100 * p, 1)} % des lignes. "
                                         "Quelle mesure de réussite annoncerez-vous ? »",
                               ["L'exactitude ne suffit pas : je suivrai aussi le rappel et le F1 de la classe rare",
                                "L'exactitude est lisible ici, complétée par le F1",
                                "Le nombre de bonnes prédictions sur le train"]), bon))
        qs.append((q_nombre("lignes", "« Combien de lignes gardez-vous après nettoyage ? »", unite="lignes"),
                   float(len(ctx.propre))))
        if ctx.pieges:
            p = ctx.pieges[0]
            bon = {"identifiant": "C'est un numéro sans lien avec le phénomène : le modèle apprendrait du bruit",
                   "texte": "Texte presque unique par ligne : inexploitable tel quel par un modèle linéaire",
                   "constante": "Elle a la même valeur partout : elle n'apporte aucune information",
                   "date": "Une date brute n'est pas un nombre utile : il faudrait d'abord en extraire des éléments",
                   "fuite": "Elle contient déjà la réponse : le modèle tricherait et s'effondrerait en production"}[p["genre"]]
            opts = ["C'est un numéro sans lien avec le phénomène : le modèle apprendrait du bruit",
                    "Texte presque unique par ligne : inexploitable tel quel par un modèle linéaire",
                    "Elle a la même valeur partout : elle n'apporte aucune information",
                    "Une date brute n'est pas un nombre utile : il faudrait d'abord en extraire des éléments",
                    "Elle contient déjà la réponse : le modèle tricherait et s'effondrerait en production"]
            qs.append((q_choix("piege", f"« Pourquoi ne pas utiliser la colonne `{p['colonne']}` ? »", opts), bon))
        qs.append((q_choix("aberrants", "« Vous avez trouvé des valeurs extrêmes. Allez-vous les supprimer ? »",
                           ["Non : ce sont des cas réels, souvent les plus importants pour le client ; on mesurera "
                            "l'erreur du modèle sur ces cas",
                            "Oui : elles faussent la moyenne, donc le modèle",
                            "Oui, mais seulement dans le jeu de test"]),
                   "Non : ce sont des cas réels, souvent les plus importants pour le client ; on mesurera "
                   "l'erreur du modèle sur ces cas"))
        if len(qs) < 5:
            qs.append((q_choix("doublons", "« Pourquoi retirer les doublons avant de découper train et test ? »",
                               ["Une même ligne dans le train et le test rend l'évaluation trop optimiste",
                                "Pour accélérer l'entraînement",
                                "Parce que scikit-learn refuse les doublons"]),
                       "Une même ligne dans le train et le test rend l'évaluation trop optimiste"))
        return qs[:5]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: (q["options"][-1] if q["type"] == "choix" else -1) for q, _ in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=4)

    def bilan(self, ctx):
        return ("Le jury ne vérifie pas que vous savez coder : il vérifie que vos chiffres tiennent et que vous "
                "savez ce qu'ils impliquent pour le client.")


def noter_questions(questions: list, reponses: dict, seuil: int) -> Verdict:
    details, bonnes = [], 0
    for q, bon in questions:
        r = reponses.get(q["id"])
        if q["type"] == "nombre":
            n = nombre(r)
            juste = n is not None and proche(n, float(bon), rel=0.02, abs_=0.5)
        else:
            juste = r is not None and normaliser_texte(r) == normaliser_texte(bon)
        bonnes += juste
        details.append(("✓ " if juste else "✗ ") + q["question"])
    total = len(questions)
    seuil = min(seuil, total)
    if bonnes >= seuil:
        return Verdict.reussite(f"{bonnes} bonnes réponses sur {total} : le jury est convaincu.", details,
                                resultat={"bonnes": bonnes, "total": total})
    return Verdict.echec(f"{bonnes} bonnes réponses sur {total} : il en faut {seuil}. Le jury vous laisse "
                         "retravailler.", details)


MISSIONS = [Charger(), Types(), Manquants(), Doublons(), Nettoyer(), StatsCible(), NumpyZ(), NumpyMasque(), IQR(),
            Groupby(), Correlations(), Pivot(), GraphDistribution(), GraphRelation(), Constats(), Soutenance1()]
