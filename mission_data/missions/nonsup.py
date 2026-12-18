"""Non supervisé (notebook 010) : regrouper, réduire et repérer l'inhabituel, sans regarder la cible.

Toutes les missions travaillent sur les variables numériques du fichier (la cible est mise de côté),
sur un échantillon d'au plus 2 000 lignes : la silhouette et la CAH coûtent n² en mémoire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.manifold import TSNE, trustworthiness
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from ..verif import (Verdict, comparer_dict_nombres, comparer_ensemble, comparer_nombre, comparer_tableau, nombre,
                     proche)
from .base import Mission, code, lire_ou_echec, q_choix
from .outils import fmt, nom_statistique, y_code
from .semaine1 import noter_questions

S = "nonsup"
MAX_ECHANTILLON = 2000
KS = list(range(1, 9))
KS_SIL = list(range(2, 9))


# ---------------------------------------------------------------------------
# Références
# ---------------------------------------------------------------------------
def disponible_nonsup(ctx) -> str | None:
    if len(ctx.num) < 2:
        return "il faut au moins deux variables numériques (hors cible) pour regrouper des lignes"
    if len(ctx.propre) < 60:
        return "le fichier a trop peu de lignes pour former des groupes"
    return None


def donnees(ctx) -> pd.DataFrame:
    """Variables numériques, échantillon reproductible d'au plus 2 000 lignes (index d'origine conservé)."""
    if "ns_donnees" not in ctx.cache:
        df = ctx.propre[ctx.num]
        if len(df) > MAX_ECHANTILLON:
            df = df.sample(MAX_ECHANTILLON, random_state=42).sort_index()
        ctx.cache["ns_donnees"] = df
    return ctx.cache["ns_donnees"]


def matrice(ctx) -> pd.DataFrame:
    """Données imputées par la médiane puis standardisées."""
    if "ns_X" not in ctx.cache:
        d = donnees(ctx)
        X = StandardScaler().fit_transform(d.fillna(d.median()))
        ctx.cache["ns_X"] = pd.DataFrame(X, index=d.index, columns=d.columns)
    return ctx.cache["ns_X"]


def kmeans(ctx, k: int):
    cle = f"ns_km_{k}"
    if cle not in ctx.cache:
        with threadpool_limits(1):  # sur de petites données, OpenMP multi-fils est deux fois plus lent
            ctx.cache[cle] = KMeans(n_clusters=k, n_init=10, random_state=42).fit(matrice(ctx))
    return ctx.cache[cle]


def silhouettes(ctx) -> dict:
    if "ns_sil" not in ctx.cache:
        X = matrice(ctx)
        ctx.cache["ns_sil"] = {k: float(silhouette_score(X, kmeans(ctx, k).labels_)) for k in KS_SIL}
    return ctx.cache["ns_sil"]


def k_choisi(ctx) -> int:
    s = silhouettes(ctx)
    return max(s, key=s.get)


def phrase_echantillon(ctx) -> str:
    n = len(donnees(ctx))
    if len(ctx.propre) > n:
        return (f" Pour garder des calculs rapides, on travaille sur un **échantillon de {n} lignes** tiré au hasard "
                "(la silhouette et la CAH comparent chaque ligne à toutes les autres).")
    return ""


def fournir_X(ctx) -> dict:
    return {"X": (matrice(ctx), "variables numériques imputées et standardisées (sans la cible)")}


CODE_X = ("X = pd.DataFrame(StandardScaler().fit_transform(donnees.fillna(donnees.median())),\n"
          "                 index=donnees.index, columns=donnees.columns)")


# ---------------------------------------------------------------------------
class Coude(Mission):
    id, chapitre, titre = "ns.coude", S, "Former des groupes : K-Means et le coude"
    competences = ("ns.kmeans", "prep.echelle")
    lourde = True

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return {"donnees": (donnees(ctx), "variables numériques du fichier, sans la cible (avec leurs trous)")}

    def enonce(self, ctx):
        return ("Le client n'a pas d'étiquette à prédire cette fois : il veut savoir **quels profils** se cachent dans "
                "son fichier. K-Means regroupe les lignes proches ; encore faut-il que « proche » ait un sens.\n\n"
                "1. Construisez `X` : `donnees` dont les trous sont remplis par la **médiane** de chaque colonne, puis "
                "**standardisées** (`StandardScaler`). Gardez un DataFrame avec l'index et les colonnes de `donnees`.\n"
                "2. Pour k de 1 à 8, entraînez `KMeans(n_clusters=k, n_init=10, random_state=42)` sur `X` et notez son "
                "**inertie** (somme des distances au carré de chaque ligne à son centre) dans le dictionnaire "
                "`inerties` (k → inertie).\n3. Tracez la courbe : où se trouve le « coude » ?"
                + phrase_echantillon(ctx))

    def consigne(self, ctx):
        return "`X` : données standardisées ; `inerties` : dictionnaire {1: …, 2: …, …, 8: …}."

    def cellule_initiale(self, ctx):
        return code("from sklearn.preprocessing import StandardScaler", "from sklearn.cluster import KMeans", "",
                    "X = ...", "inerties = {}", "")

    def indices(self, ctx):
        return ["K-Means mesure des distances : une variable en milliers écraserait une variable en unités. "
                "D'où la standardisation (moyenne 0, écart-type 1) avant tout regroupement.",
                "`KMeans(...).fit(X).inertia_` donne l'inertie. L'inertie baisse toujours quand k augmente : "
                "on cherche le k après lequel elle baisse nettement moins vite.",
                f"`{CODE_X}`, puis une boucle `for k in range(1, 9): inerties[k] = KMeans(n_clusters=k, n_init=10, "
                "random_state=42).fit(X).inertia_`"]

    def solution(self, ctx):
        return code("from sklearn.preprocessing import StandardScaler", "from sklearn.cluster import KMeans",
                    CODE_X,
                    "inerties = {k: KMeans(n_clusters=k, n_init=10, random_state=42).fit(X).inertia_ for k in range(1, 9)}",
                    "plt.plot(list(inerties), list(inerties.values()), 'o-')",
                    "plt.xlabel('Nombre de groupes k'); plt.ylabel('Inertie'); plt.title('Méthode du coude')")

    def fausse(self, ctx):
        return code("from sklearn.cluster import KMeans", "X = donnees.fillna(donnees.median())",
                    "inerties = {k: KMeans(n_clusters=k, n_init=10, random_state=42).fit(X).inertia_ for k in range(1, 9)}")

    def verifier(self, ctx, noyau):
        X, err = lire_ou_echec(noyau, "X")
        if err:
            return err
        ref = matrice(ctx)
        if not isinstance(X, pd.DataFrame):
            return Verdict.echec("`X` doit rester un DataFrame (index et colonnes de `donnees`) : enveloppez le résultat "
                                 "de `fit_transform` dans `pd.DataFrame(..., index=donnees.index, columns=donnees.columns)`.")
        v = comparer_tableau(X.to_numpy(), ref.to_numpy(), "`X`")
        if not v.ok:
            moy = np.nanmean(np.abs(np.asarray(X, dtype=float).mean(axis=0)))
            conseil = (" Les moyennes des colonnes ne sont pas nulles : avez-vous standardisé ?" if moy > 0.01 else
                       " Avez-vous rempli les trous avec la médiane de chaque colonne ?")
            return Verdict.echec(v.message + conseil)
        i, err = lire_ou_echec(noyau, "inerties")
        if err:
            return err
        attendu = {k: float(kmeans(ctx, k).inertia_) for k in KS}
        r = comparer_dict_nombres(i, attendu, "inerties", rel=1e-3)
        if not r.ok:
            r.message += " Vérifiez n_init=10 et random_state=42, et que K-Means tourne bien sur `X`."
            return r
        return Verdict.reussite("Données mises à l'échelle et courbe du coude obtenue.", r.details,
                                resultat={"inerties": attendu})

    def bilan(self, ctx):
        i = {k: float(kmeans(ctx, k).inertia_) for k in KS}
        gains = [i[k] - i[k + 1] for k in range(1, 8)]
        return (f"L'inertie passe de {fmt(i[1])} (un seul groupe) à {fmt(i[8])} (8 groupes). Le coude est rarement net "
                f"sur des données réelles (ici, le premier gain vaut {fmt(gains[0])}, le dernier {fmt(gains[-1])}) : "
                "c'est pourquoi on le complète par la silhouette. Sans standardisation, la variable la plus étendue "
                "décide seule des groupes.")


# ---------------------------------------------------------------------------
class Silhouette(Mission):
    id, chapitre, titre = "ns.silhouette", S, "Combien de groupes ? La silhouette"
    competences = ("ns.silhouette", "ns.kmeans")
    lourde = True

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return fournir_X(ctx)

    def enonce(self, ctx):
        return ("Le coude laisse une marge d'interprétation. La **silhouette** mesure, pour chaque ligne, si elle est "
                "plus proche de son groupe que du groupe voisin (de −1 à 1 ; plus c'est haut, plus les groupes sont "
                "nets).\n\nPour k de 2 à 8, calculez `silhouette_score(X, etiquettes)` des étiquettes de "
                "`KMeans(n_clusters=k, n_init=10, random_state=42)`, rangez-les dans `silhouettes` (k → score), puis "
                "retenez dans `k_choisi` le k au meilleur score.")

    def consigne(self, ctx):
        return "`silhouettes` : dictionnaire {2: …, …, 8: …} ; `k_choisi` : un entier."

    def cellule_initiale(self, ctx):
        return code("from sklearn.cluster import KMeans", "from sklearn.metrics import silhouette_score", "",
                    "silhouettes = {}", "k_choisi = ...", "")

    def indices(self, ctx):
        return ["La silhouette n'existe pas pour k = 1 : il faut un groupe voisin pour comparer.",
                "`etiquettes = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X)` ; "
                "`silhouettes[k] = silhouette_score(X, etiquettes)` ; `k_choisi = max(silhouettes, key=silhouettes.get)`"]

    def solution(self, ctx):
        return code("from sklearn.cluster import KMeans", "from sklearn.metrics import silhouette_score",
                    "silhouettes = {}", "for k in range(2, 9):",
                    "    etiquettes = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X)",
                    "    silhouettes[k] = silhouette_score(X, etiquettes)",
                    "k_choisi = max(silhouettes, key=silhouettes.get)")

    def fausse(self, ctx):
        return code("from sklearn.cluster import KMeans", "from sklearn.metrics import silhouette_score",
                    "silhouettes = {}", "for k in range(2, 9):",
                    "    etiquettes = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X)",
                    "    silhouettes[k] = silhouette_score(X, etiquettes, metric='manhattan')",
                    "k_choisi = min(silhouettes, key=silhouettes.get)")

    def verifier(self, ctx, noyau):
        s, err = lire_ou_echec(noyau, "silhouettes")
        if err:
            return err
        r = comparer_dict_nombres(s, silhouettes(ctx), "silhouettes", rel=1e-3)
        if not r.ok:
            return r
        k, err = lire_ou_echec(noyau, "k_choisi")
        if err:
            return err
        v = comparer_nombre(k, k_choisi(ctx), "`k_choisi`", rel=0, abs_=0.1, indice_signe=False)
        if not v.ok:
            return Verdict.echec(v.message + " On garde le k dont la silhouette est la **plus haute**.", r.details)
        return Verdict.reussite(f"Meilleure silhouette pour k = {k_choisi(ctx)}.", r.details,
                                resultat={"k_choisi": k_choisi(ctx)})

    def bilan(self, ctx):
        s = silhouettes(ctx)
        k = k_choisi(ctx)
        net = "des groupes nets" if s[k] > 0.5 else ("une structure modeste" if s[k] > 0.25 else
                                                     "des groupes qui se chevauchent beaucoup")
        return (f"Silhouette maximale : {fmt(s[k], 3)} pour k = {k}, soit {net}. Au-dessus de 0,5, les groupes sont "
                "bien séparés ; sous 0,25, ils existent surtout parce qu'on les a demandés. Un k choisi doit aussi "
                "rester exploitable par le métier : 8 segments que personne ne sait nommer ne servent à rien.")


# ---------------------------------------------------------------------------
def cah(ctx, liaison: str = "ward") -> np.ndarray:
    cle = f"ns_cah_{liaison}"
    if cle not in ctx.cache:
        ctx.cache[cle] = AgglomerativeClustering(n_clusters=k_choisi(ctx), linkage=liaison).fit_predict(matrice(ctx))
    return ctx.cache[cle]


class CAH(Mission):
    id, chapitre, titre = "ns.cah", S, "Une deuxième méthode : la CAH"
    competences = ("ns.cah",)

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return fournir_X(ctx) | {
            "k": (k_choisi(ctx), "nombre de groupes retenu par la silhouette"),
            "etiquettes_kmeans": (kmeans(ctx, k_choisi(ctx)).labels_, "groupes trouvés par K-Means avec ce k")}

    def enonce(self, ctx):
        return ("Avant de présenter des segments au client, vérifiez qu'ils ne dépendent pas de la méthode. La "
                "**classification ascendante hiérarchique** (CAH) part d'un groupe par ligne et fusionne pas à pas les "
                "deux groupes les plus proches.\n\n"
                "1. Regroupez `X` en `k` groupes avec `AgglomerativeClustering(n_clusters=k, linkage='ward')` : "
                "étiquettes dans `etiquettes_cah`.\n"
                "2. Mesurez l'accord avec `etiquettes_kmeans` par l'**indice de Rand ajusté** (`adjusted_rand_score`) : "
                "valeur dans `accord`.\n3. Facultatif : tracez le dendrogramme (`scipy.cluster.hierarchy`).")

    def consigne(self, ctx):
        return "`etiquettes_cah` : une étiquette par ligne de `X` ; `accord` : un nombre entre −1 et 1."

    def cellule_initiale(self, ctx):
        return code("from sklearn.cluster import AgglomerativeClustering", "from sklearn.metrics import adjusted_rand_score",
                    "", "etiquettes_cah = ...", "accord = ...", "")

    def indices(self, ctx):
        return ["Les numéros de groupes sont arbitraires : le groupe 0 de K-Means peut s'appeler 2 dans la CAH. "
                "L'indice de Rand ajusté compare les **partitions**, pas les numéros (1 = identiques, 0 = hasard).",
                "Le lien de Ward fusionne les deux groupes dont la réunion augmente le moins l'inertie : c'est le plus "
                "proche de K-Means.",
                "`etiquettes_cah = AgglomerativeClustering(n_clusters=k, linkage='ward').fit_predict(X)` ; "
                "`accord = adjusted_rand_score(etiquettes_kmeans, etiquettes_cah)`"]

    def solution(self, ctx):
        return code("from sklearn.cluster import AgglomerativeClustering", "from sklearn.metrics import adjusted_rand_score",
                    "from scipy.cluster.hierarchy import dendrogram, linkage",
                    "etiquettes_cah = AgglomerativeClustering(n_clusters=k, linkage='ward').fit_predict(X)",
                    "accord = adjusted_rand_score(etiquettes_kmeans, etiquettes_cah)",
                    "dendrogram(linkage(X, method='ward'), truncate_mode='lastp', p=20)",
                    "plt.title('Dendrogramme (20 dernières fusions)')")

    def fausse(self, ctx):
        return code("from sklearn.cluster import AgglomerativeClustering",
                    "etiquettes_cah = AgglomerativeClustering(n_clusters=k, linkage='single').fit_predict(X)",
                    "accord = float((etiquettes_cah == etiquettes_kmeans).mean())")

    def verifier(self, ctx, noyau):
        e, err = lire_ou_echec(noyau, "etiquettes_cah")
        if err:
            return err
        e = np.asarray(e).reshape(-1)
        ref = cah(ctx)
        if len(e) != len(ref):
            return Verdict.echec(f"`etiquettes_cah` a {len(e)} valeurs ; il en faut une par ligne de `X` ({len(ref)}).")
        if adjusted_rand_score(ref, e) < 0.999:
            return Verdict.echec("Vos groupes ne sont pas ceux de la CAH demandée : vérifiez `n_clusters=k` et "
                                 "`linkage='ward'`.")
        a, err = lire_ou_echec(noyau, "accord")
        if err:
            return err
        attendu = float(adjusted_rand_score(kmeans(ctx, k_choisi(ctx)).labels_, ref))
        v = comparer_nombre(a, attendu, "`accord`", rel=1e-6)
        if not v.ok:
            return Verdict.echec(v.message + " Comparer les numéros un à un ne marche pas : ils sont arbitraires. "
                                 "Utilisez `adjusted_rand_score`.")
        return Verdict.reussite(f"Accord K-Means / CAH : {fmt(attendu, 3)}.", resultat={"accord": attendu})

    def bilan(self, ctx):
        a = float(adjusted_rand_score(kmeans(ctx, k_choisi(ctx)).labels_, cah(ctx)))
        lecture = ("les deux méthodes voient presque les mêmes groupes : la structure est solide" if a > 0.8 else
                   "les deux méthodes se rejoignent en partie" if a > 0.4 else
                   "les deux méthodes ne voient pas les mêmes groupes : la structure est fragile, à présenter avec prudence")
        return (f"Indice de Rand ajusté : {fmt(a, 3)} ; {lecture}. Le dendrogramme aide à choisir k : on coupe là où "
                "les fusions deviennent soudain très coûteuses (grands sauts verticaux).")


# ---------------------------------------------------------------------------
def dbscan_ref(ctx) -> dict:
    if "ns_dbscan" not in ctx.cache:
        X = matrice(ctx)
        m = min_samples(ctx)
        dist, _ = NearestNeighbors(n_neighbors=m).fit(X).kneighbors(X)
        kdist = np.sort(dist[:, -1])
        eps = float(np.quantile(kdist, 0.9))
        lab = DBSCAN(eps=eps, min_samples=m).fit_predict(X)
        ctx.cache["ns_dbscan"] = {"kdist": kdist, "eps": eps, "n_groupes": int(len(set(lab) - {-1})),
                                  "n_bruit": int((lab == -1).sum())}
    return ctx.cache["ns_dbscan"]


def min_samples(ctx) -> int:
    return max(5, 2 * len(ctx.num))


class Dbscan(Mission):
    id, chapitre, titre = "ns.dbscan", S, "Des groupes de toutes formes : DBSCAN"
    competences = ("ns.dbscan",)

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return fournir_X(ctx) | {"min_samples": (min_samples(ctx), "voisins minimum pour former un noyau dense")}

    def enonce(self, ctx):
        m = min_samples(ctx)
        return ("K-Means impose des groupes ronds et classe chaque ligne. **DBSCAN** suit les zones denses, quelle que "
                "soit leur forme, et laisse de côté les lignes isolées (le **bruit**, étiquette −1). Deux réglages : "
                f"`min_samples` (ici {m}, soit deux fois le nombre de variables) et le rayon `eps`.\n\n"
                f"1. **Courbe des k-distances** : pour chaque ligne de `X`, la distance à son {m}e plus proche voisin "
                f"(`NearestNeighbors(n_neighbors=min_samples)`, la ligne elle-même comptant comme premier voisin). "
                "Triez ces distances dans `kdist`.\n"
                "2. Le coude de cette courbe est difficile à lire automatiquement : prenez `eps` au **90e centile** de "
                "`kdist`.\n3. Lancez `DBSCAN(eps=eps, min_samples=min_samples)` ; comptez les groupes (sans le bruit) "
                "dans `n_groupes` et les lignes de bruit dans `n_bruit`.")

    def consigne(self, ctx):
        return "`kdist` (trié), `eps`, `n_groupes` et `n_bruit`."

    def cellule_initiale(self, ctx):
        return code("from sklearn.neighbors import NearestNeighbors", "from sklearn.cluster import DBSCAN", "",
                    "kdist = ...", "eps = ...", "n_groupes = ...", "n_bruit = ...", "")

    def indices(self, ctx):
        return ["`distances, _ = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)` : la dernière "
                "colonne `distances[:, -1]` est la k-distance.",
                "`eps = np.quantile(kdist, 0.9)` ; `etiquettes = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(X)` ; "
                "le bruit vaut −1 : `n_groupes = len(set(etiquettes) - {-1})`."]

    def solution(self, ctx):
        return code("from sklearn.neighbors import NearestNeighbors", "from sklearn.cluster import DBSCAN",
                    "distances, _ = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)",
                    "kdist = np.sort(distances[:, -1])",
                    "plt.plot(kdist); plt.ylabel(f'distance au {min_samples}e voisin'); plt.title('Courbe des k-distances')",
                    "eps = np.quantile(kdist, 0.9)",
                    "etiquettes = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(X)",
                    "n_groupes = len(set(etiquettes) - {-1})", "n_bruit = int((etiquettes == -1).sum())")

    def fausse(self, ctx):
        return code("from sklearn.neighbors import NearestNeighbors", "from sklearn.cluster import DBSCAN",
                    "distances, _ = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)",
                    "kdist = np.sort(distances[:, -1])", "eps = np.median(kdist)",
                    "etiquettes = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(X)",
                    "n_groupes = len(set(etiquettes))", "n_bruit = int((etiquettes == -1).sum())")

    def verifier(self, ctx, noyau):
        ref = dbscan_ref(ctx)
        k, err = lire_ou_echec(noyau, "kdist")
        if err:
            return err
        v = comparer_tableau(np.asarray(k, dtype=float).reshape(-1), ref["kdist"], "`kdist`")
        if not v.ok:
            return Verdict.echec(v.message + " Prenez la distance au `min_samples`-ième voisin (dernière colonne), "
                                 "triée par ordre croissant.")
        e, err = lire_ou_echec(noyau, "eps")
        if err:
            return err
        v = comparer_nombre(e, ref["eps"], "`eps`", rel=1e-6)
        if not v.ok:
            return Verdict.echec(v.message + " `eps` est le 90e centile de `kdist` : `np.quantile(kdist, 0.9)`.")
        g, err = lire_ou_echec(noyau, "n_groupes")
        if err:
            return err
        b, err = lire_ou_echec(noyau, "n_bruit")
        if err:
            return err
        vg = comparer_nombre(g, ref["n_groupes"], "`n_groupes`", rel=0, abs_=0.1, indice_signe=False)
        if not vg.ok:
            return Verdict.echec(vg.message + " Le bruit (−1) n'est pas un groupe.")
        vb = comparer_nombre(b, ref["n_bruit"], "`n_bruit`", rel=0, abs_=0.1, indice_signe=False)
        if not vb.ok:
            return vb
        return Verdict.reussite(f"DBSCAN : {ref['n_groupes']} groupe(s), {ref['n_bruit']} lignes de bruit.",
                                resultat={k_: ref[k_] for k_ in ("eps", "n_groupes", "n_bruit")})

    def bilan(self, ctx):
        r = dbscan_ref(ctx)
        part = r["n_bruit"] / len(matrice(ctx))
        lecture = ("Un seul groupe dense : les données forment un nuage continu, sans zones séparées. DBSCAN le dit "
                   "honnêtement là où K-Means aurait découpé quand même." if r["n_groupes"] <= 1 else
                   f"{r['n_groupes']} zones denses séparées.")
        return (f"{lecture} Bruit : {fmt(100 * part, 1)} % des lignes. Le choix d'eps pilote tout : trop petit, tout "
                "devient bruit ; trop grand, tout fusionne. DBSCAN souffre aussi quand les variables sont nombreuses : "
                "les distances se ressemblent toutes.")


# ---------------------------------------------------------------------------
def acp(ctx) -> PCA:
    if "ns_acp" not in ctx.cache:
        ctx.cache["ns_acp"] = PCA().fit(matrice(ctx))
    return ctx.cache["ns_acp"]


def n_90(ctx) -> int:
    cum = np.cumsum(acp(ctx).explained_variance_ratio_)
    return int(np.searchsorted(cum, 0.9 - 1e-12) + 1)


class ACP(Mission):
    id, chapitre, titre = "ns.acp", S, "Résumer les variables : l'ACP"
    competences = ("ns.acp",)

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return fournir_X(ctx)

    def enonce(self, ctx):
        return (f"Le fichier compte {len(ctx.num)} variables numériques. L'**analyse en composantes principales** "
                "(ACP) les remplace par des axes non corrélés, rangés du plus informatif au moins informatif.\n\n"
                "1. Ajustez `PCA()` (toutes les composantes) sur `X` ; rangez la **part de variance expliquée** de "
                "chaque composante dans `variance`.\n"
                "2. Combien de composantes faut-il pour garder **au moins 90 %** de l'information ? Réponse dans `n_90`.\n"
                "3. Facultatif : projetez sur les deux premiers axes et regardez le nuage.")

    def consigne(self, ctx):
        return "`variance` : tableau des parts de variance (une par composante) ; `n_90` : un entier."

    def cellule_initiale(self, ctx):
        return code("from sklearn.decomposition import PCA", "", "variance = ...", "n_90 = ...", "")

    def indices(self, ctx):
        return ["`PCA().fit(X).explained_variance_ratio_` ; `np.cumsum` donne la variance cumulée.",
                "`n_90 = int(np.argmax(np.cumsum(variance) >= 0.9) + 1)` : le +1 car les composantes se comptent à "
                "partir de 1."]

    def solution(self, ctx):
        return code("from sklearn.decomposition import PCA", "acp = PCA().fit(X)",
                    "variance = acp.explained_variance_ratio_",
                    "n_90 = int(np.argmax(np.cumsum(variance) >= 0.9) + 1)",
                    "plt.plot(range(1, len(variance) + 1), np.cumsum(variance), 'o-')",
                    "plt.axhline(0.9, color='red', ls='--'); plt.xlabel('Composantes'); plt.ylabel('Variance cumulée')")

    def fausse(self, ctx):
        return code("from sklearn.decomposition import PCA",
                    "variance = PCA().fit(X * np.arange(1, X.shape[1] + 1)).explained_variance_ratio_",
                    "n_90 = int(np.argmax(np.cumsum(variance) >= 0.9))")

    def verifier(self, ctx, noyau):
        v, err = lire_ou_echec(noyau, "variance")
        if err:
            return err
        r = comparer_tableau(np.asarray(v, dtype=float).reshape(-1), acp(ctx).explained_variance_ratio_, "`variance`")
        if not r.ok:
            return Verdict.echec(r.message + " L'ACP se fait sur `X`, déjà standardisé, avec toutes les composantes.")
        n, err = lire_ou_echec(noyau, "n_90")
        if err:
            return err
        rn = comparer_nombre(n, n_90(ctx), "`n_90`", rel=0, abs_=0.1, indice_signe=False)
        if not rn.ok:
            return Verdict.echec(rn.message + " Attention au +1 : la première composante est la n° 1, pas la n° 0.")
        return Verdict.reussite(f"{n_90(ctx)} composante(s) sur {len(ctx.num)} gardent 90 % de la variance.",
                                resultat={"n_90": n_90(ctx)})

    def bilan(self, ctx):
        v = acp(ctx).explained_variance_ratio_
        return (f"La première composante porte {fmt(100 * v[0], 1)} % de la variance, les deux premières "
                f"{fmt(100 * v[:2].sum(), 1)} %. Il faut {n_90(ctx)} composantes sur {len(v)} pour 90 % : "
                + ("les variables sont très redondantes, l'ACP compresse bien." if n_90(ctx) <= len(v) / 2 else
                   "les variables apportent chacune une information propre ; l'ACP compresse peu.")
                + " Sans standardisation, la variable la plus étendue accaparerait la première composante.")


# ---------------------------------------------------------------------------
N_TSNE = 500


def x_petit(ctx) -> pd.DataFrame:
    X = matrice(ctx)
    return X.sample(min(N_TSNE, len(X)), random_state=42) if len(X) > N_TSNE else X


class Tsne(Mission):
    id, chapitre, titre = "ns.tsne", S, "Voir les voisinages : t-SNE contre ACP"
    competences = ("ns.tsne", "ns.acp")
    lourde = True

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return {"X_petit": (x_petit(ctx), f"au plus {N_TSNE} lignes de X (t-SNE est lent)")}

    def enonce(self, ctx):
        return ("L'ACP projette en ligne droite ; **t-SNE** cherche une carte en 2D où les voisins restent voisins, "
                "quitte à déformer les distances lointaines. Comparez-les objectivement.\n\n"
                "1. `emb_pca` : projection de `X_petit` sur 2 composantes avec `PCA(n_components=2)`.\n"
                "2. `emb_tsne` : `TSNE(n_components=2, perplexity=30, random_state=42).fit_transform(X_petit)`.\n"
                "3. Mesurez la **fidélité des voisinages** avec `trustworthiness(X_petit, emb, n_neighbors=10)` "
                "(1 = les 10 voisins de chaque point sont conservés) et rangez-la dans `fidelite = {'acp': …, "
                "'tsne': …}`.")

    def consigne(self, ctx):
        return "`emb_pca`, `emb_tsne` (deux colonnes chacun) et le dictionnaire `fidelite`."

    def cellule_initiale(self, ctx):
        return code("from sklearn.decomposition import PCA", "from sklearn.manifold import TSNE, trustworthiness", "",
                    "emb_pca = ...", "emb_tsne = ...", "fidelite = {'acp': ..., 'tsne': ...}", "")

    def indices(self, ctx):
        return ["`trustworthiness` vient de `sklearn.manifold`, comme `TSNE`.",
                "`fidelite = {'acp': trustworthiness(X_petit, emb_pca, n_neighbors=10), "
                "'tsne': trustworthiness(X_petit, emb_tsne, n_neighbors=10)}`"]

    def solution(self, ctx):
        return code("from sklearn.decomposition import PCA", "from sklearn.manifold import TSNE, trustworthiness",
                    "emb_pca = PCA(n_components=2).fit_transform(X_petit)",
                    "emb_tsne = TSNE(n_components=2, perplexity=30, random_state=42).fit_transform(X_petit)",
                    "fidelite = {'acp': trustworthiness(X_petit, emb_pca, n_neighbors=10),",
                    "            'tsne': trustworthiness(X_petit, emb_tsne, n_neighbors=10)}",
                    "fig, axes = plt.subplots(1, 2, figsize=(10, 4))",
                    "axes[0].scatter(*emb_pca.T, s=6); axes[0].set_title('ACP')",
                    "axes[1].scatter(*emb_tsne.T, s=6); axes[1].set_title('t-SNE')")

    def fausse(self, ctx):
        return code("from sklearn.decomposition import PCA", "from sklearn.manifold import trustworthiness",
                    "emb_pca = PCA(n_components=2).fit_transform(X_petit)", "emb_tsne = emb_pca.copy()",
                    "fidelite = {'acp': trustworthiness(X_petit, emb_pca, n_neighbors=10),",
                    "            'tsne': trustworthiness(X_petit, emb_tsne, n_neighbors=10)}")

    def verifier(self, ctx, noyau):
        Xp = x_petit(ctx)
        embs = {}
        for nom in ("emb_pca", "emb_tsne"):
            e, err = lire_ou_echec(noyau, nom)
            if err:
                return err
            try:
                e = np.asarray(e, dtype=float)
            except (TypeError, ValueError):
                return Verdict.echec(f"`{nom}` doit être un tableau de nombres.")
            if e.shape != (len(Xp), 2):
                return Verdict.echec(f"`{nom}` a la forme {e.shape} ; il faut ({len(Xp)}, 2) : une ligne par ligne de "
                                     "`X_petit`, deux coordonnées.")
            embs[nom] = e
        t_pca = float(trustworthiness(Xp, embs["emb_pca"], n_neighbors=10))
        ref_pca = float(trustworthiness(Xp, PCA(n_components=2).fit_transform(Xp), n_neighbors=10))
        if not proche(t_pca, ref_pca, 1e-6):
            return Verdict.echec("`emb_pca` n'est pas la projection ACP à 2 composantes de `X_petit`.")
        t_tsne = float(trustworthiness(Xp, embs["emb_tsne"], n_neighbors=10))
        if np.allclose(np.abs(embs["emb_tsne"]), np.abs(embs["emb_pca"]), rtol=1e-4) or abs(t_tsne - t_pca) < 1e-9:
            return Verdict.echec("`emb_tsne` est identique à la projection ACP : calculez-le avec `TSNE`.")
        f, err = lire_ou_echec(noyau, "fidelite")
        if err:
            return err
        r = comparer_dict_nombres(f, {"acp": t_pca, "tsne": t_tsne}, "fidelite", rel=1e-6)
        if not r.ok:
            r.message += " Calculez chaque fidélité sur son propre plongement, avec `n_neighbors=10`."
            return r
        return Verdict.reussite(f"Fidélité des voisinages : ACP {fmt(t_pca, 3)}, t-SNE {fmt(t_tsne, 3)}.", r.details,
                                resultat={"acp": t_pca, "tsne": t_tsne})

    def bilan(self, ctx):
        return ("t-SNE conserve en général mieux les voisinages proches que l'ACP en 2D, d'où des « îlots » plus nets. "
                "Mais sur sa carte, ni la taille des îlots ni la distance entre eux ne veulent dire quoi que ce soit, et "
                "elle change avec la perplexité et la graine. Elle sert à **regarder**, pas à mesurer ni à entraîner un "
                "modèle : pour réduire des variables avant un modèle, on reste sur l'ACP.")


# ---------------------------------------------------------------------------
CONTAMINATION = 0.02


def anomalies_ref(ctx) -> dict:
    if "ns_anomalies" not in ctx.cache:
        X = matrice(ctx)
        a_if = X.index[IsolationForest(contamination=CONTAMINATION, random_state=42).fit_predict(X) == -1]
        a_lof = X.index[LocalOutlierFactor(n_neighbors=20, contamination=CONTAMINATION).fit_predict(X) == -1]
        ctx.cache["ns_anomalies"] = {"if": list(a_if), "lof": list(a_lof), "communes": len(set(a_if) & set(a_lof))}
    return ctx.cache["ns_anomalies"]


class Anomalies(Mission):
    id, chapitre, titre = "ns.anomalies", S, "Repérer les dossiers inhabituels"
    competences = ("ns.anomalies",)

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def fournies(self, ctx):
        return fournir_X(ctx) | {"donnees": (donnees(ctx), "les mêmes lignes, en unités d'origine")}

    def enonce(self, ctx):
        n = int(round(CONTAMINATION * len(matrice(ctx))))
        return ("Le service de contrôle veut une liste courte de dossiers **atypiques** à relire. Deux détecteurs, "
                f"réglés pour signaler {fmt(100 * CONTAMINATION, 0)} % des lignes (environ {n}) :\n\n"
                "- `IsolationForest(contamination=0.02, random_state=42)` : isole chaque ligne par des coupes au "
                "hasard ; une anomalie s'isole en peu de coupes ;\n"
                "- `LocalOutlierFactor(n_neighbors=20, contamination=0.02)` : compare la densité autour d'une ligne à "
                "celle de ses voisins.\n\n"
                "Gardez les **index** (ceux de `X`) des lignes signalées dans `anomalies_if` et `anomalies_lof`, et le "
                "nombre de lignes signalées par les deux dans `communes`.")

    def consigne(self, ctx):
        return "`anomalies_if`, `anomalies_lof` : listes d'index ; `communes` : un entier."

    def cellule_initiale(self, ctx):
        return code("from sklearn.ensemble import IsolationForest", "from sklearn.neighbors import LocalOutlierFactor", "",
                    "anomalies_if = ...", "anomalies_lof = ...", "communes = ...", "")

    def indices(self, ctx):
        return ["`fit_predict` renvoie −1 pour une anomalie et 1 sinon ; `X.index[predictions == -1]` donne les index.",
                "`communes = len(set(anomalies_if) & set(anomalies_lof))`"]

    def solution(self, ctx):
        return code("from sklearn.ensemble import IsolationForest", "from sklearn.neighbors import LocalOutlierFactor",
                    "p_if = IsolationForest(contamination=0.02, random_state=42).fit_predict(X)",
                    "p_lof = LocalOutlierFactor(n_neighbors=20, contamination=0.02).fit_predict(X)",
                    "anomalies_if = list(X.index[p_if == -1])", "anomalies_lof = list(X.index[p_lof == -1])",
                    "communes = len(set(anomalies_if) & set(anomalies_lof))",
                    "donnees.loc[anomalies_if].head()")

    def fausse(self, ctx):
        return code("from sklearn.ensemble import IsolationForest", "from sklearn.neighbors import LocalOutlierFactor",
                    "p_if = IsolationForest(contamination=0.02, random_state=42).fit_predict(X)",
                    "p_lof = LocalOutlierFactor(n_neighbors=20, contamination=0.02).fit_predict(X)",
                    "p_if = IsolationForest(contamination=0.05, random_state=42).fit_predict(X)",
                    "anomalies_if = list(X.index[p_if == -1])", "anomalies_lof = list(X.index[p_lof == -1])",
                    "communes = len(set(anomalies_if) & set(anomalies_lof))")

    def verifier(self, ctx, noyau):
        ref = anomalies_ref(ctx)
        for nom, cle, nom_algo in (("anomalies_if", "if", "IsolationForest"), ("anomalies_lof", "lof", "LOF")):
            a, err = lire_ou_echec(noyau, nom)
            if err:
                return err
            r = comparer_ensemble(a, ref[cle], f"`{nom}`")
            if not r.ok:
                return Verdict.echec(r.message + f" Gardez les **index** de `X` (pas les positions) des lignes que "
                                     f"{nom_algo} marque −1.")
        c, err = lire_ou_echec(noyau, "communes")
        if err:
            return err
        v = comparer_nombre(c, ref["communes"], "`communes`", rel=0, abs_=0.1, indice_signe=False)
        if not v.ok:
            return v
        return Verdict.reussite(f"{len(ref['if'])} lignes signalées par chaque détecteur, {ref['communes']} en commun.",
                                resultat={"communes": ref["communes"]})

    def bilan(self, ctx):
        r = anomalies_ref(ctx)
        return (f"Les deux détecteurs s'accordent sur {r['communes']} ligne(s) sur {len(r['if'])} : ce sont les "
                "meilleures candidates à relire. Isolation Forest repère les valeurs extrêmes globales, LOF les lignes "
                "isolées localement (normales ailleurs dans le fichier). Une anomalie n'est pas une erreur : c'est un "
                "dossier à regarder par un humain, pas à supprimer d'office.")


# ---------------------------------------------------------------------------
class Segmentation(Mission):
    id, chapitre, titre = "ns.segmentation", S, "Présenter les segments au client"
    competences = ("ns.segmentation", "metier.vulgarisation")
    type = "decision"
    demandeur = "client"

    def disponible(self, ctx):
        return disponible_nonsup(ctx)

    def profils(self, ctx) -> pd.DataFrame:
        d = donnees(ctx)
        lab = kmeans(ctx, k_choisi(ctx)).labels_
        t = d.fillna(d.median()).groupby(lab).mean()
        t.insert(0, "effectif", pd.Series(lab).value_counts().sort_index().to_numpy())
        t["__cible"] = y_code(ctx, ctx.propre.loc[d.index]).groupby(lab).mean().to_numpy()
        t.index = [f"Segment {i}" for i in t.index]
        return t

    def distinctive(self, ctx) -> str:
        """Variable dont les moyennes par segment s'écartent le plus (en écarts-types)."""
        X = matrice(ctx)
        lab = kmeans(ctx, k_choisi(ctx)).labels_
        m = X.groupby(lab).mean()
        return (m.max() - m.min()).idxmax()

    def enonce(self, ctx):
        p = self.profils(ctx)
        cols = [c for c in p.columns if c not in ("effectif", "__cible")]
        stat = "moyenne" if ctx.regression else "taux de la classe suivie"
        tete = "| Seg. | Effectif | " + " | ".join(f"`{c}`" for c in cols) + f" | `{ctx.cible}` |"
        sep = "|---|---:|" + "---:|" * len(cols) + "---:|"
        lignes = "\n".join(
            f"| {i.split()[-1]} | {int(r['effectif'])} | " + " | ".join(fmt(r[c]) for c in cols) + f" | {fmt(r['__cible'], 3)} |"
            for i, r in p.iterrows())
        return (f"Vous avez retenu {k_choisi(ctx)} segments avec K-Means (numérotés de 0 à {k_choisi(ctx) - 1}). Voici leur "
                "profil : moyennes en **unités d'origine** et, en dernière colonne, la cible "
                f"(`{ctx.cible}`, {stat}), qui **n'a pas servi** à former les segments.\n\n"
                f"{tete}\n{sep}\n{lignes}\n\nLe client pose ses questions.")

    def questions(self, ctx):
        p = self.profils(ctx)
        segs = list(p.index)
        v = self.distinctive(ctx)
        q1 = q_choix("taille", "« Quel est notre segment le plus nombreux ? »", segs)
        q2 = q_choix("distinctive", f"« Quel segment a la valeur moyenne de `{v}` la plus élevée ? »", segs)
        q3 = q_choix("cible", f"« Dans quel segment {nom_statistique(ctx)} est-elle la plus haute ? »", segs)
        bon4 = "Pour que chaque variable pèse autant dans les distances, quelle que soit son unité"
        q4 = q_choix("echelle", "« Pourquoi avoir standardisé les variables avant de former les segments ? »",
                     [bon4, "Pour que K-Means converge plus vite", "Parce que K-Means refuse les nombres négatifs"])
        bon5 = "Non : un segment décrit des profils ; il ne prouve pas que ces variables causent la cible"
        q5 = q_choix("cause", "« Donc si un client change de segment, sa cible changera ? »",
                     [bon5, "Oui : les segments ont été construits pour expliquer la cible",
                      "Oui, si la silhouette est supérieure à 0,5"])
        return [(q1, p["effectif"].idxmax()), (q2, p[v].idxmax()), (q3, p["__cible"].idxmax()), (q4, bon4),
                (q5, bon5)]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=5)

    def bilan(self, ctx):
        p = self.profils(ctx)
        ecart = p["__cible"].max() - p["__cible"].min()
        return (f"Variable la plus distinctive : `{self.distinctive(ctx)}`. Entre segments, la cible varie de "
                f"{fmt(ecart, 3)} alors qu'elle n'a pas servi à les former : les segments captent donc une partie de ce "
                "qui la fait varier. Pour le métier, on nomme chaque segment d'après ce qui le distingue (« jeunes "
                "célibataires », « gros consommateurs »…), jamais par son numéro.")


def prechauffer(ctx) -> None:
    if disponible_nonsup(ctx) is None:
        for k in KS:
            kmeans(ctx, k)
        for f in (silhouettes, cah, dbscan_ref, acp, anomalies_ref):
            f(ctx)


MISSIONS = [Coude(), Silhouette(), CAH(), Dbscan(), ACP(), Tsne(), Anomalies(), Segmentation()]
