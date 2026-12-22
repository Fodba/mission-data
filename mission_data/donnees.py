"""Lecture d'un CSV quelconque, profil des colonnes, pièges, cadrage et version « sale ».

Tout ce que le jeu demande au joueur est calculé ici à partir du fichier réel,
pour que les missions fonctionnent quel que soit le sujet.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

GRAINE = 42
MAX_LIGNES = 20_000
SEPARATEURS = [",", ";", "\t", "|"]
NOMS_SEPARATEURS = {",": "virgule", ";": "point-virgule", "\t": "tabulation", "|": "barre verticale"}


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------
@dataclass
class FormatCSV:
    encodage: str
    separateur: str
    decimal: str

    def options_read_csv(self) -> str:
        """Arguments à passer à pd.read_csv, en code Python."""
        args = []
        if self.separateur != ",":
            args.append(f"sep={self.separateur!r}")
        if self.decimal != ".":
            args.append(f"decimal={self.decimal!r}")
        if self.encodage not in ("utf-8", "utf-8-sig"):
            args.append(f"encoding={self.encodage!r}")
        return ", ".join(args)


def detecter_format(chemin: Path) -> FormatCSV:
    brut = Path(chemin).read_bytes()[:200_000]
    encodage = "utf-8"
    if brut.startswith(b"\xef\xbb\xbf"):
        encodage = "utf-8-sig"
    else:
        try:
            brut.decode("utf-8")
        except UnicodeDecodeError:
            encodage = "cp1252"
    texte = brut.decode(encodage, errors="replace")
    lignes = [l for l in texte.splitlines()[:50] if l.strip()]
    echantillon = "\n".join(lignes)
    try:
        separateur = csv.Sniffer().sniff(echantillon, delimiters="".join(SEPARATEURS)).delimiter
    except csv.Error:
        # repli : le séparateur dont le nombre d'occurrences est le plus stable et le plus grand
        def score(sep: str) -> tuple:
            comptes = [l.count(sep) for l in lignes]
            return (min(comptes) > 0, min(comptes), -np.std(comptes))

        separateur = max(SEPARATEURS, key=score)
    decimal = "."
    if separateur != ",":
        lecteur = csv.reader(io.StringIO(echantillon), delimiter=separateur)
        cellules = [c.strip() for ligne in lecteur for c in ligne]
        if sum(bool(re.fullmatch(r"-?\d+,\d+", c)) for c in cellules) > sum(
            bool(re.fullmatch(r"-?\d+\.\d+", c)) for c in cellules
        ):
            decimal = ","
    return FormatCSV(encodage, separateur, decimal)


class ErreurLecture(ValueError):
    """Un fichier que le jeu ne sait pas lire comme un tableau, classé pour choisir le message (R-ER-21).

    `genre` : « encodage » (caractères illisibles, classeur ou autre binaire renommé `.csv`), « vide » (aucune ligne de
    données) ou « separateur » (lignes de longueurs différentes). Le texte de l'exception d'origine n'est pas gardé."""

    def __init__(self, genre: str):
        super().__init__(genre)
        self.genre = genre


def lire_csv(chemin: Path, fmt: FormatCSV | None = None) -> tuple[pd.DataFrame, FormatCSV]:
    """Lit un CSV en détectant son format ; lève `ErreurLecture` (classée) pour un fichier illisible.

    Un octet nul dans les premiers kilo-octets désigne un binaire (classeur Excel renommé) : aucun encodage de texte
    ne le lirait, et `cp1252` accepterait presque tout octet sans rien signifier."""
    if b"\x00" in Path(chemin).read_bytes()[:8192]:
        raise ErreurLecture("encodage")
    try:
        fmt = fmt or detecter_format(chemin)
        df = pd.read_csv(chemin, sep=fmt.separateur, decimal=fmt.decimal, encoding=fmt.encodage)
    except (UnicodeDecodeError, LookupError):
        raise ErreurLecture("encodage") from None
    except pd.errors.EmptyDataError:
        raise ErreurLecture("vide") from None
    except pd.errors.ParserError:
        raise ErreurLecture("separateur") from None
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if not c.startswith("Unnamed:") or df[c].notna().any()]]
    return df, fmt


# ---------------------------------------------------------------------------
# Profil
# ---------------------------------------------------------------------------
GENRES = ("numerique", "binaire", "categorielle", "date", "identifiant", "texte", "constante")


@dataclass
class Colonne:
    nom: str
    genre: str
    dtype: str
    manquants: int
    uniques: int
    exemples: list
    stats: dict = field(default_factory=dict)
    alerte: str = ""


def _ressemble_date(serie: pd.Series) -> bool:
    valeurs = serie.dropna().astype(str).head(200)
    if valeurs.empty:
        return False
    motif = r"\d{4}-\d{1,2}-\d{1,2}.*|\d{1,2}/\d{1,2}/\d{2,4}.*"
    return valeurs.str.fullmatch(motif).mean() > 0.9


def genre_colonne(df: pd.DataFrame, nom: str) -> tuple[str, str]:
    s = df[nom]
    n = len(s)
    non_nuls = s.dropna()
    uniques = non_nuls.nunique()
    nom_bas = nom.lower()
    if uniques <= 1:
        return "constante", "une seule valeur : n'apporte aucune information"
    if pd.api.types.is_bool_dtype(s) or uniques == 2:
        return "binaire", ""
    if pd.api.types.is_numeric_dtype(s):
        entier = pd.api.types.is_integer_dtype(s) or bool((non_nuls % 1 == 0).all())
        sequence = entier and uniques == len(non_nuls) and n > 20
        if sequence and (re.search(r"(^|_)(id|identifiant|index|num|numero)($|_)", nom_bas) or (
            non_nuls.is_monotonic_increasing and (non_nuls.diff().dropna() == 1).mean() > 0.95
        )):
            return "identifiant", "une valeur différente par ligne : un numéro, pas une information"
        return "numerique", ""
    if _ressemble_date(s):
        return "date", "date en texte : à convertir avant tout usage"
    longueur = non_nuls.astype(str).str.len().mean()
    if uniques == len(non_nuls) and n > 20:
        if longueur > 25:
            return "texte", "texte libre, différent sur chaque ligne"
        return "identifiant", "une valeur différente par ligne : un identifiant"
    if uniques > 50 and uniques > 0.5 * len(non_nuls):
        return "texte", f"{uniques} valeurs différentes : trop pour un encodage one-hot"
    return "categorielle", ""


def profiler(df: pd.DataFrame) -> list[Colonne]:
    colonnes = []
    for nom in df.columns:
        genre, alerte = genre_colonne(df, nom)
        s = df[nom]
        stats: dict = {}
        if genre in ("numerique", "binaire") and pd.api.types.is_numeric_dtype(s):
            d = s.describe()
            stats = {k: float(d[k]) for k in ("mean", "std", "min", "25%", "50%", "75%", "max") if k in d}
            if s.dropna().nunique() > 2:
                stats["skew"] = float(s.skew())
        else:
            stats = {"modalites": {str(k): int(v) for k, v in s.value_counts().head(12).items()}}
        exemples = [x if not isinstance(x, (np.generic,)) else x.item() for x in s.dropna().head(5).tolist()]
        colonnes.append(
            Colonne(
                nom=nom,
                genre=genre,
                dtype=str(s.dtype),
                manquants=int(s.isna().sum()),
                uniques=int(s.nunique()),
                exemples=exemples,
                stats=stats,
                alerte=alerte,
            )
        )
    return colonnes


# ---------------------------------------------------------------------------
# Cadrage : cible, type de tâche, tâche annexe
# ---------------------------------------------------------------------------
@dataclass
class Tache:
    cible: str
    type: str  # "regression" | "classification"
    classes: list = field(default_factory=list)  # pour la classification
    positive: object = None  # classe positive (classification binaire)
    derivee_de: str | None = None  # tâche annexe construite à partir d'une autre colonne
    seuil: float | None = None
    description: str = ""

    @property
    def binaire(self) -> bool:
        return self.type == "classification" and len(self.classes) == 2


def type_de_tache(df: pd.DataFrame, cible: str) -> str:
    s = df[cible].dropna()
    if pd.api.types.is_numeric_dtype(s) and s.nunique() > 15:
        return "regression"
    return "classification"


def cibles_possibles(df: pd.DataFrame, profil: list[Colonne]) -> list[dict]:
    """Colonnes qui peuvent servir de cible, la plus plausible en premier."""
    res = []
    for c in profil:
        if c.genre in ("identifiant", "texte", "constante", "date"):
            continue
        t = type_de_tache(df, c.nom)
        score = 0
        nom = c.nom.lower()
        if re.search(r"target|cible|label|charge|price|prix|survi|class|(^|_)y$|outcome|churn|default|cost|cout", nom):
            score += 3
        if c.nom == df.columns[-1]:
            score += 2
        if t == "regression":
            score += 1
        res.append({"nom": c.nom, "type": t, "score": score})
    return sorted(res, key=lambda r: -r["score"])


def construire_tache(df: pd.DataFrame, cible: str) -> Tache:
    t = type_de_tache(df, cible)
    if t == "regression":
        return Tache(cible=cible, type=t, description=f"prédire `{cible}` (valeur numérique)")
    classes = sorted(df[cible].dropna().unique().tolist(), key=lambda v: str(v))
    positive = None
    if len(classes) == 2:
        comptes = df[cible].value_counts()
        positive = comptes.idxmin()  # la classe rare est celle qu'on cherche à repérer
        if set(map(str, classes)) <= {"0", "1"}:
            positive = classes[1]
        positive = positive.item() if isinstance(positive, np.generic) else positive
    classes = [c.item() if isinstance(c, np.generic) else c for c in classes]
    return Tache(cible=cible, type=t, classes=classes, positive=positive,
                 description=f"prédire `{cible}` ({len(classes)} classes)")


def format_fr(v: float) -> str:
    """Nombre à la française : espace des milliers, virgule décimale."""
    return f"{v:,.2f}".replace(",", "\u202f").replace(".", ",").replace(",00", "")


def tache_annexe(df: pd.DataFrame, profil: list[Colonne], principale: Tache) -> Tache | None:
    """Tâche de l'autre type, pour exercer régression et classification sur tout fichier."""
    if principale.type == "regression":
        seuil = float(df[principale.cible].quantile(0.8))
        nom = f"{principale.cible}_eleve"
        return Tache(
            cible=nom, type="classification", classes=[0, 1], positive=1, derivee_de=principale.cible, seuil=seuil,
            description=f"repérer les 20 % de lignes où `{principale.cible}` dépasse {format_fr(seuil)}",
        )
    candidates = [
        c for c in profil
        if c.genre == "numerique" and c.nom != principale.cible and c.uniques > 15 and c.manquants < 0.3 * len(df)
    ]
    if not candidates:
        return None
    choisie = max(candidates, key=lambda c: c.uniques)
    return Tache(cible=choisie.nom, type="regression", derivee_de=choisie.nom,
                 description=f"prédire `{choisie.nom}` (valeur numérique)")


def ajouter_cible_annexe(df: pd.DataFrame, annexe: Tache) -> pd.DataFrame:
    if annexe.seuil is None:
        return df
    out = df.copy()
    source = out[annexe.derivee_de]
    out[annexe.cible] = (source > annexe.seuil).astype("Int64").where(source.notna())
    return out


# ---------------------------------------------------------------------------
# Pièges
# ---------------------------------------------------------------------------
def pieges(df: pd.DataFrame, profil: list[Colonne], tache: Tache) -> list[dict]:
    res = []
    for c in profil:
        if c.nom == tache.cible:
            continue
        if c.genre in ("identifiant", "texte", "constante", "date"):
            res.append({"colonne": c.nom, "genre": c.genre, "raison": c.alerte})
    y = df[tache.cible]
    for c in profil:
        if c.nom == tache.cible or c.genre not in ("numerique", "binaire"):
            continue
        x = df[c.nom]
        if not pd.api.types.is_numeric_dtype(x):
            continue
        if tache.type == "regression":
            corr = x.corr(y)
            if pd.notna(corr) and abs(corr) > 0.98:
                res.append({"colonne": c.nom, "genre": "fuite",
                            "raison": f"corrélation de {corr:.3f} avec la cible : elle la contient presque"})
    return res


def colonnes_modele(profil: list[Colonne], tache: Tache, exclues: list[str]) -> tuple[list[str], list[str]]:
    """Colonnes numériques et catégorielles utilisables comme variables explicatives."""
    num, cat = [], []
    for c in profil:
        if c.nom == tache.cible or c.nom in exclues or c.nom == tache.derivee_de:
            continue
        if c.genre == "numerique":
            num.append(c.nom)
        elif c.genre in ("categorielle", "binaire"):
            (num if c.dtype.startswith(("int", "float")) and c.genre == "binaire" else cat).append(c.nom)
    return num, cat


# ---------------------------------------------------------------------------
# Version « sale » de l'export client
# ---------------------------------------------------------------------------
@dataclass
class Salissures:
    numerique_en_texte: str | None = None  # colonne numérique écrite avec une virgule décimale
    categorie_heterogene: str | None = None  # casse et espaces incohérents
    manquants: dict = field(default_factory=dict)  # colonne -> nombre de valeurs effacées
    cible_manquante: int = 0
    doublons_ajoutes: int = 0
    texte_dans_numerique: str | None = None  # marqueur texte (« n.c. ») au lieu d'une virgule décimale


def salir(base: pd.DataFrame, profil: list[Colonne], tache: Tache, graine: int = GRAINE,
          decimal_fichier: str = ".") -> tuple[pd.DataFrame, Salissures]:
    rng = np.random.default_rng(graine)
    df = base.copy()
    sal = Salissures()
    n = len(df)
    genres = {c.nom: c for c in profil}
    candidates_num = [c.nom for c in profil if c.genre == "numerique" and c.nom != tache.cible
                      and c.nom != tache.derivee_de and genres[c.nom].stats.get("std", 0) > 0]
    candidates_cat = [c.nom for c in profil if c.genre in ("categorielle", "binaire") and c.nom != tache.cible
                      and not pd.api.types.is_numeric_dtype(df[c.nom])]

    # 1. valeurs manquantes dans une colonne numérique et une catégorielle (sans manquants au départ)
    for liste in (candidates_num, candidates_cat):
        propres = [c for c in liste if df[c].notna().all()]
        if propres:
            col = propres[int(rng.integers(len(propres)))]
            k = max(3, int(0.05 * n))
            idx = rng.choice(n, size=k, replace=False)
            df.loc[df.index[idx], col] = np.nan
            sal.manquants[col] = k
    # 2. quelques cibles manquantes : ces lignes ne servent à rien pour apprendre
    if tache.derivee_de is None:
        k = max(2, int(0.01 * n))
        idx = rng.choice(n, size=k, replace=False)
        df[tache.cible] = df[tache.cible].astype("object") if not pd.api.types.is_numeric_dtype(df[tache.cible]) else df[tache.cible].astype(float)
        df.loc[df.index[idx], tache.cible] = np.nan
        sal.cible_manquante = k
    # 3. une colonne numérique écrite « à la française » (virgule décimale, donc lue comme texte)
    flottantes = [c for c in candidates_num if not pd.api.types.is_integer_dtype(base[c]) and (base[c].dropna() % 1 != 0).any()]
    choix_num = flottantes or candidates_num
    if choix_num:
        col = choix_num[int(rng.integers(len(choix_num)))]
        if decimal_fichier == ",":
            # le fichier lit déjà la virgule décimale : on y glisse des « n.c. » (non communiqué)
            k = max(2, int(0.01 * n))
            idx = rng.choice(np.flatnonzero(df[col].notna().to_numpy()), size=k, replace=False)
            df[col] = df[col].astype(object)
            df.loc[df.index[idx], col] = "n.c."
            sal.texte_dans_numerique = "n.c."
        else:
            df[col] = df[col].map(lambda v: np.nan if pd.isna(v) else str(v).replace(".", ","))
        sal.numerique_en_texte = col
    # 4. une catégorie à la casse et aux espaces incohérents
    if candidates_cat:
        col = candidates_cat[int(rng.integers(len(candidates_cat)))]
        variantes = [str.lower, str.upper, str.capitalize, lambda s: " " + s, lambda s: s + " "]

        def abimer(v):
            if pd.isna(v):
                return v
            if rng.random() < 0.35:
                return variantes[int(rng.integers(len(variantes)))](str(v))
            return v

        df[col] = df[col].map(abimer)
        sal.categorie_heterogene = col
    # 5. des doublons exacts, mélangés au reste
    k = max(2, int(0.02 * n))
    copies = df.iloc[rng.choice(n, size=k, replace=False)]
    df = pd.concat([df, copies])
    df = df.iloc[rng.permutation(len(df))].reset_index(drop=True)
    sal.doublons_ajoutes = k
    return df, sal


def code_nettoyage_reference(sal: Salissures, tache: Tache, nom_entree: str = "df_brut") -> str:
    """Code de nettoyage officiel : il sert de solution et de référence pour la suite."""
    lignes = [f"df = {nom_entree}.copy()"]
    if sal.numerique_en_texte:
        c = sal.numerique_en_texte
        if sal.texte_dans_numerique:
            lignes.append(f"df[{c!r}] = pd.to_numeric(df[{c!r}], errors='coerce')  # {sal.texte_dans_numerique!r} devient NaN")
        else:
            lignes.append(f"df[{c!r}] = pd.to_numeric(df[{c!r}].str.replace(',', '.'))")
    if sal.categorie_heterogene:
        c = sal.categorie_heterogene
        lignes.append(f"df[{c!r}] = df[{c!r}].str.strip().str.lower()")
    if sal.cible_manquante:
        lignes.append(f"df = df.dropna(subset=[{tache.cible!r}])")
    lignes.append("df = df.drop_duplicates().reset_index(drop=True)")
    return "\n".join(lignes)


def nettoyer_reference(sale: pd.DataFrame, sal: Salissures, tache: Tache) -> pd.DataFrame:
    espace = {"pd": pd, "np": np, "df_brut": sale}
    exec(code_nettoyage_reference(sal, tache), espace)
    return espace["df"]


def profil_dict(profil: list[Colonne]) -> list[dict]:
    return [asdict(c) for c in profil]
