"""Format d'échange noyau → serveur sans pickle (R-NO-10, R-SEC-12, ADR-0003 n° 6) et vérification des figures
(R-SEC-22).

Le noyau exécute le code du joueur : tout ce qu'il renvoie est une donnée non fiable. Le serveur ne la relit donc
jamais par un mécanisme qui exécute du code (pickle, joblib, `allow_pickle`). Les valeurs passent par une structure
JSON décrite ici, limitée à une liste fermée de types :

- `None`, `bool`, `int`, `float`, `str` : tels quels ;
- `list`, `tuple` : `{"t": "list" | "tuple", "v": [valeurs]}` ;
- `dict` à clés scalaires (`bool`, `int`, `float` hors NaN, `str`, NumPy compris, mélangées ou non) :
  `{"t": "dict", "v": [[clé, valeur], …]}`. Une liste de paires, et non un objet JSON, parce qu'un objet JSON
  n'a que des clés texte : elle garde le type de chaque clé (`1`, `1.0`, `True`, `"1"`) et l'ordre d'insertion
  (ns.coude, ns.silhouette, rc.factorisation rangent `d[k]` pour `k` entier). Les sous-classes, comme
  `defaultdict` ou un `namedtuple`, reviennent en `dict` ou `tuple` simples ;
- scalaire NumPy booléen, entier, flottant, date ou durée : `{"t": "np", "dtype": …, "v": …}` (un `np.str_` revient
  en `str`) ;
- tableau NumPy de ces types ou de textes : `{"t": "ndarray", "dtype": …, "forme": […], "v": [valeurs à plat]}` ;
- `pd.Index` (dont `RangeIndex`, `DatetimeIndex`, `CategoricalIndex`), `pd.Series`, `pd.DataFrame`, dont les
  colonnes sont de ces types NumPy, du texte (manquants compris) ou des catégories.

Tout autre objet (classe du joueur, estimateur, ensemble, octets…) est refusé par `encoder` avec `RefusEchange` :
il reste dans le noyau, où les vérifications l'interrogent (R-NO-11).

`encoder` tourne dans le noyau, `decoder` dans le serveur, sur la structure déjà lue par `json.loads`. Le décodeur
vérifie chaque nœud (type, dtype de la liste, forme cohérente avec le nombre de valeurs reçues) avant de construire
quoi que ce soit : une donnée forgée ou altérée donne `RefusEchange` ou une valeur de la liste, jamais une autre
exception, et aucune allocation ne dépend d'une taille déclarée sans les valeurs qui la justifient.

`figure_png` vérifie une figure envoyée par le noyau (base64 strict, PNG bien formé, poids, côtés et surface bornés)
avant qu'elle n'atteigne la page.
"""
from __future__ import annotations

import base64
import math
import re
import struct
import zlib

import numpy as np
import pandas as pd

TAILLE_MAX_FIGURE = 5 * 1024 * 1024
"""Taille maximale d'une figure PNG, en octets (valeur fixée par Piloto, ajustable par Securo). Lue à chaque appel."""

COTE_MAX_FIGURE = 8000
"""Largeur et hauteur maximales d'une figure, en pixels : au-delà, l'image ne sert à rien dans un carnet et coûterait
cher au navigateur à décompresser. Lue à chaque appel."""

SURFACE_MAX_FIGURE = 16_000_000
"""Surface maximale d'une figure, en pixels (R-NO-18) : un PNG uni de 8000 × 8000 pèse quelques dizaines de Ko mais
occupe 256 Mo une fois décompressé par le navigateur. Une figure de 10 × 6 pouces à 300 dpi en fait 5,4 millions.
Lue à chaque appel."""

LONGUEUR_MAX_RANGE_INDEX = 10_000_000
"""Longueur maximale d'une `RangeIndex` décodée : c'est la seule forme dont la taille est déclarée sans les valeurs
qui la justifient, et une vérification qui la convertit allouerait cette taille dans le serveur."""

_INT64_MIN, _INT64_MAX = -(2 ** 63), 2 ** 63 - 1

PROFONDEUR_MAX = 100
"""Imbrication maximale de listes, tuples et dictionnaires : protège la pile du serveur d'une structure forgée."""

BUDGET_TEXTE = 64 * 1024 * 1024
"""Octets que les tableaux de textes NumPy (`dtype <U…`) peuvent occuper au total dans une valeur décodée. Ces
tableaux réservent la longueur du plus long texte pour chaque case : sans plafond, un texte long mêlé à beaucoup de
textes vides ferait allouer au serveur bien plus que ce qu'il a reçu."""

_UNITES_TEMPS = ("Y", "M", "W", "D", "h", "m", "s", "ms", "us", "ns", "ps", "fs", "as")
DTYPES_PERMIS = frozenset(
    ["bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16", "float32", "float64"]
    + [f"datetime64[{u}]" for u in _UNITES_TEMPS] + [f"timedelta64[{u}]" for u in _UNITES_TEMPS]
)
"""Types NumPy transmis (noms canoniques, ordre des octets de la machine). Le texte (`<U…`) est traité à part."""

_SIGNATURE_PNG = b"\x89PNG\r\n\x1a\n"
_BASE64_STRICT = re.compile(r"(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?")


class RefusEchange(Exception):
    """Valeur hors de la liste fermée (à l'encodage), donnée malformée (au décodage) ou figure non conforme.

    Seule exception que lèvent `encoder`, `decoder` et `figure_png`. `type_objet` nomme la classe refusée (celle de
    l'élément fautif pour un contenu imbriqué), ou vaut `None` pour une donnée malformée.

    `variante` choisit le texte de M-NO-06 que verra le joueur (docs/specs/noyau.md) : `None` pour le cas général,
    `VARIANTE_TABLEAU_OBJET` quand la valeur elle-même est un tableau NumPy de type objet (`.unique()` d'une colonne
    de texte), `VARIANTE_CLE` quand la valeur elle-même est un dictionnaire dont une clé est refusée ; `cle` donne
    alors cette clé (`repr` court, sur une ligne). Un refus plus profond garde le cas général, qui nomme l'élément
    fautif : la phrase « « reponse » est un tableau… » serait fausse pour une liste qui en contient un.
    """

    def __init__(self, message: str, type_objet: str | None = None, cle: str | None = None):
        super().__init__(message)
        self.type_objet = type_objet
        self.cle = cle
        self.variante = None


class FigureTropGrande(RefusEchange):
    """Figure hors plafond (côté, surface ou poids, R-NO-18) : le joueur lit M-NO-18 « trop grande », pas M-NO-09.

    Jamais levée pour une figure invalide : côté et surface ne sont jugés qu'une fois tout le PNG vérifié. Le poids
    fait exception par nécessité : un texte trop long est refusé avant d'être décodé, sans savoir s'il est valide.
    """


VARIANTE_TABLEAU_OBJET = "tableau_objet"
VARIANTE_CLE = "cle"
VARIANTES = (VARIANTE_TABLEAU_OBJET, VARIANTE_CLE)
"""Variantes de M-NO-06 transmises par le noyau (voir `RefusEchange`)."""

LONGUEUR_MAX_CLE = 40
"""Longueur maximale du `repr` d'une clé refusée cité dans M-NO-06 (docs/specs/noyau.md)."""


def _refus_type(valeur, precision: str = "", cle: str | None = None) -> RefusEchange:
    """Refus d'un objet hors liste, nommé par sa classe (et son dtype quand c'est lui qui pose problème)."""
    nom = type(valeur).__name__ + (f" ({precision})" if precision else "")
    return RefusEchange(f"type hors de la liste d'échange : {nom}", nom, cle)


def repr_court(cle) -> str:
    """`repr` d'une clé refusée, sur une ligne et tronqué à `LONGUEUR_MAX_CLE` caractères (points de suspension).

    La clé peut être un objet du joueur : son `repr` peut lever, ou contenir des sauts de ligne qui casseraient la
    mise en forme du message ; le texte est échappé par la page à l'affichage.
    """
    try:
        texte = repr(cle)
    except Exception:  # __repr__ du joueur qui lève : on se rabat sur la classe
        texte = f"<{type(cle).__name__}>"
    texte = " ".join("".join(c if c.isprintable() else " " for c in str(texte)).split())  # le serveur l'exige
    if len(texte) > LONGUEUR_MAX_CLE:
        texte = texte[:LONGUEUR_MAX_CLE - 1] + "…"
    return texte


# ---------------------------------------------------------------------------
# Encodage (dans le noyau)
# ---------------------------------------------------------------------------
def encoder(valeur):
    """Structure JSON qui représente `valeur`, ou `RefusEchange` si elle sort de la liste fermée (R-NO-10)."""
    try:
        return _encoder(valeur, 0)
    except RefusEchange as refus:
        if type(valeur) is np.ndarray and valeur.dtype.kind == "O":
            refus.variante = VARIANTE_TABLEAU_OBJET
        elif refus.cle is not None:  # posée seulement pour une clé du dictionnaire de premier niveau
            refus.variante = VARIANTE_CLE
        raise
    except Exception as exc:  # objet du joueur dont la lecture échoue (propriété qui lève…) : refusé comme hors liste
        raise RefusEchange(f"valeur illisible : {type(exc).__name__}", type(valeur).__name__) from None


def _encoder(v, profondeur: int):
    """Valeur `v` codée en types JSON, récursivement ; `RefusEchange` hors de la liste fermée ou trop imbriquée."""
    if profondeur > PROFONDEUR_MAX:
        raise RefusEchange("structure trop imbriquée", type(v).__name__)
    if v is None:
        return None
    if isinstance(v, np.generic):  # avant les types Python : np.float64 hérite de float
        return _encoder_scalaire_np(v)
    if isinstance(v, bool):  # avant int, dont bool hérite
        return bool(v)
    if isinstance(v, int):
        return int(v)
    if isinstance(v, float):
        return float(v)
    if isinstance(v, str):
        return str(v)
    if isinstance(v, dict):
        paires = []
        vues = {}  # clés déjà converties : deux clés distinctes chez le joueur ne doivent pas se confondre ici
        for cle, x in v.items():
            scalaire = _encoder_cle(v, cle, profondeur)
            if scalaire in vues:  # sous-classe du joueur dont l'égalité diffère de la nôtre
                raise _refus_type(v, "clés confondues", repr_court(cle) if profondeur == 0 else None)
            vues[scalaire] = None
            paires.append([scalaire, _encoder(x, profondeur + 1)])
        return {"t": "dict", "v": paires}
    if isinstance(v, (list, tuple)):
        return {"t": "tuple" if isinstance(v, tuple) else "list", "v": [_encoder(x, profondeur + 1) for x in v]}
    if type(v) is np.ndarray:
        return _encoder_tableau(v)
    if isinstance(v, pd.Index):
        return _encoder_index(v)
    if type(v) is pd.Series:
        return {"t": "Series", "nom": _encoder_nom(v.name), "index": _encoder_index(v.index),
                "v": _encoder_colonne(v)}
    if type(v) is pd.DataFrame:
        return {"t": "DataFrame", "index": _encoder_index(v.index), "colonnes": _encoder_index(v.columns),
                "v": [_encoder_colonne(v.iloc[:, j]) for j in range(v.shape[1])]}
    raise _refus_type(v)


def _encoder_cle(dico: dict, cle, profondeur: int):
    """Clé de dictionnaire en scalaire JSON : `bool`, `int`, `float` (non NaN) ou `str`, NumPy compris.

    Les clés NumPy (`np.int64` rangé par une boucle sur un tableau…) reviennent en types Python. NaN est refusé :
    jamais égal à lui-même, il ne se relit pas comme clé. Un refus est nommé par le dictionnaire (« dict (clé
    tuple) ») : « objet tuple » seul égarerait le joueur, qui a rangé un dictionnaire. Au premier niveau, le refus
    porte aussi la clé, que cite la variante de M-NO-06.
    """
    cite = repr_court(cle) if profondeur == 0 else None
    if isinstance(cle, np.generic):
        genre = cle.dtype.kind
        if genre == "b":
            cle = bool(cle)
        elif genre in "iu":
            cle = int(cle)
        elif genre == "f":
            cle = float(cle)
        elif genre == "U":
            cle = str(cle)
    if isinstance(cle, bool):  # avant int, dont bool hérite
        return bool(cle)
    if isinstance(cle, int):
        return int(cle)
    if isinstance(cle, float):
        if math.isnan(cle):
            raise _refus_type(dico, "clé NaN", cite)
        return float(cle)
    if isinstance(cle, str):
        return str(cle)
    raise _refus_type(dico, f"clé {type(cle).__name__}", cite)


def _dtype_natif(dtype: np.dtype) -> np.dtype:
    """Le même type dans l'ordre des octets de la machine (les noms de DTYPES_PERMIS sont donnés dans cet ordre)."""
    return dtype if dtype.isnative else dtype.newbyteorder("=")


def _valeurs_plates(a: np.ndarray) -> list:
    """Valeurs d'un tableau de type permis, à plat dans l'ordre C, en types JSON (dates et durées en entiers)."""
    a = np.ascontiguousarray(a, dtype=_dtype_natif(a.dtype)).reshape(-1)
    if a.dtype.kind in "Mm":
        return a.view(np.int64).tolist()
    return a.tolist()


def _encoder_scalaire_np(x: np.generic):
    """Scalaire NumPy : texte rendu en `str` ; autre dtype permis gardé avec son nom, pour être relu tel quel."""
    if x.dtype.kind == "U":
        return str(x)
    nom = str(_dtype_natif(x.dtype))
    if nom not in DTYPES_PERMIS:
        raise _refus_type(x)
    return {"t": "np", "dtype": nom, "v": _valeurs_plates(np.asarray(x))[0]}


def _encoder_tableau(a: np.ndarray) -> dict:
    """Tableau NumPy de type non objet : dtype, forme et valeurs à plat ; un autre type (objet…) est refusé."""
    forme = [int(n) for n in a.shape]
    if a.dtype.kind == "U":
        return {"t": "ndarray", "dtype": "str", "largeur": a.dtype.itemsize // 4, "forme": forme,
                "v": a.reshape(-1).tolist()}
    nom = str(_dtype_natif(a.dtype))
    if nom not in DTYPES_PERMIS:
        raise _refus_type(a, f"dtype {a.dtype}")
    return {"t": "ndarray", "dtype": nom, "forme": forme, "v": _valeurs_plates(a)}


def _encoder_element(x):
    """Case d'une colonne de type objet (texte, manquants) : scalaire de la liste, sinon refus nommé par sa classe."""
    if x is None or type(x) in (bool, int, float, str):
        return x
    if isinstance(x, np.generic) and x.dtype.kind in "biufMm":
        return _encoder_scalaire_np(x)
    raise _refus_type(x)


def _encoder_colonne(obj) -> dict:
    """Valeurs d'une Series, d'une colonne ou d'un Index : tableau NumPy, liste d'objets simples ou catégories."""
    dtype = obj.dtype
    if isinstance(dtype, pd.CategoricalDtype):
        cat = obj.array
        return {"t": "categorie", "categories": _encoder_colonne(cat.categories), "codes": cat.codes.tolist(),
                "ordonnee": bool(cat.ordered)}
    if isinstance(dtype, np.dtype) and dtype.kind == "O":
        return {"t": "objets", "v": [_encoder_element(x) for x in obj.to_numpy()]}
    if isinstance(dtype, np.dtype) and dtype.kind in "biufMm":
        return _encoder_tableau(obj.to_numpy())
    raise _refus_type(obj, f"dtype {dtype}")


def _encoder_nom(nom):
    """Nom d'un Index ou d'une Series : un scalaire de la liste."""
    if nom is None or isinstance(nom, (bool, int, float, str, np.generic)):
        return _encoder(nom, 0)
    raise _refus_type(nom)


def _encoder_index(idx: pd.Index) -> dict:
    """Index pandas : `RangeIndex` sous sa forme compacte, Index simples par leur nom et leurs valeurs ; MultiIndex
    et autres refusés."""
    if type(idx) is pd.RangeIndex:  # gardé sous sa forme compacte : début, fin, pas
        return {"t": "RangeIndex", "nom": _encoder_nom(idx.name), "debut": int(idx.start), "fin": int(idx.stop),
                "pas": int(idx.step)}
    if type(idx) not in (pd.Index, pd.DatetimeIndex, pd.TimedeltaIndex, pd.CategoricalIndex):
        raise _refus_type(idx)  # MultiIndex, PeriodIndex, IntervalIndex…
    return {"t": "Index", "nom": _encoder_nom(idx.name), "v": _encoder_colonne(idx)}


# ---------------------------------------------------------------------------
# Décodage (dans le serveur)
# ---------------------------------------------------------------------------
def decoder(donnee):
    """Valeur représentée par `donnee` (structure lue par `json.loads`), ou `RefusEchange` si elle est malformée.

    Aucun mécanisme qui exécute du code n'est employé : seulement des constructeurs NumPy et pandas appelés sur des
    valeurs déjà vérifiées.
    """
    try:
        return _Decodeur().valeur(donnee, 0)
    except RefusEchange:
        raise
    except Exception as exc:  # NumPy ou pandas refusent une combinaison forgée : c'est un refus, rien d'autre ne sort
        raise RefusEchange(f"donnée d'échange invalide : {type(exc).__name__}") from None


def _malforme(quoi: str) -> RefusEchange:
    """Refus du décodeur pour une donnée qui ne suit pas le format (message forgé par un noyau altéré)."""
    return RefusEchange(f"donnée d'échange invalide : {quoi}")


def _champ(d: dict, cle: str, types):
    """Champ `cle` de `d`, du type exact attendu (un booléen ne passe pas pour un entier)."""
    if cle not in d:
        raise _malforme(f"champ « {cle} » absent")
    x = d[cle]
    if type(x) not in (types if isinstance(types, tuple) else (types,)):
        raise _malforme(f"champ « {cle} » de type {type(x).__name__}")
    return x


class _Decodeur:
    """Un décodage : garde le budget des tableaux de textes, partagé par toute la valeur."""

    def __init__(self):
        self.budget_texte = BUDGET_TEXTE

    def valeur(self, d, profondeur: int):
        """Valeur d'un nœud quelconque : scalaire JSON, ou dictionnaire `{"t": genre, …}` aiguillé selon son genre."""
        if profondeur > PROFONDEUR_MAX:
            raise _malforme("structure trop imbriquée")
        if d is None or type(d) in (bool, int, float, str):
            return d
        if type(d) is not dict:
            raise _malforme(f"nœud de type {type(d).__name__}")
        genre = d.get("t")
        if genre in ("list", "tuple"):
            contenu = [self.valeur(x, profondeur + 1) for x in _champ(d, "v", list)]
            return tuple(contenu) if genre == "tuple" else contenu
        if genre == "dict":
            return self.dictionnaire(d, profondeur)
        if genre == "np":
            return self.scalaire_np(d)
        if genre == "ndarray":
            return self.tableau(d)
        if genre in ("Index", "RangeIndex"):
            return self.index(d)
        if genre == "Series":
            index = self.index(_champ(d, "index", dict))
            valeurs = self.colonne(_champ(d, "v", dict))
            if len(valeurs) != len(index):
                raise _malforme("Series : index et valeurs de longueurs différentes")
            return pd.Series(valeurs, index=index, name=self.nom(d), dtype=valeurs.dtype, copy=False)
        if genre == "DataFrame":
            return self.dataframe(d)
        raise _malforme("genre inconnu")

    def dictionnaire(self, d: dict, profondeur: int) -> dict:
        """Dictionnaire relu de sa liste de paires `[clé, valeur]`, dans l'ordre reçu.

        Deux clés qui se confondent en Python (`1`, `True`, `1.0`, ou la même deux fois) sont refusées : une fusion
        silencieuse ferait relire au serveur une autre valeur que celle que montre le noyau.
        """
        resultat = {}
        for paire in _champ(d, "v", list):
            if type(paire) is not list or len(paire) != 2:
                raise _malforme("paire de dictionnaire")
            cle = paire[0]
            if type(cle) not in (bool, int, float, str) or (type(cle) is float and math.isnan(cle)):
                raise _malforme("clé de dictionnaire")
            if cle in resultat:
                raise _malforme("clés de dictionnaire confondues")
            resultat[cle] = self.valeur(paire[1], profondeur + 1)
        return resultat

    # -- NumPy --------------------------------------------------------------
    @staticmethod
    def dtype(d: dict) -> np.dtype:
        """Type NumPy du nœud, pris dans `DTYPES_PERMIS` (jamais `object`)."""
        nom = _champ(d, "dtype", str)
        if nom not in DTYPES_PERMIS:
            raise _malforme("dtype hors liste")
        return np.dtype(nom)

    @staticmethod
    def plat(valeurs: list, dtype: np.dtype) -> np.ndarray:
        """Tableau à une dimension, après vérification du type JSON de chaque valeur selon le dtype."""
        genre = dtype.kind
        if genre == "b":
            permis = (bool,)
        elif genre == "f":
            permis = (float, int)
        else:  # entiers, dates et durées (transmises en entiers)
            permis = (int,)
        if not all(type(x) in permis for x in valeurs):
            raise _malforme(f"valeur inattendue pour un tableau {dtype}")
        if genre in "Mm":
            return np.array(valeurs, dtype=np.int64).view(dtype)
        return np.array(valeurs, dtype=dtype)

    def scalaire_np(self, d: dict):
        """Scalaire NumPy `{"t": "np", "dtype", "v"}`."""
        return self.plat([_champ(d, "v", (bool, int, float))], self.dtype(d))[0]

    def tableau(self, d: dict) -> np.ndarray:
        """Tableau NumPy ; la forme doit être justifiée par les valeurs reçues, les textes restent dans le budget."""
        forme = _champ(d, "forme", list)
        if len(forme) > 32 or not all(type(n) is int and n >= 0 for n in forme):
            raise _malforme("forme de tableau")
        valeurs = _champ(d, "v", list)
        if math.prod(forme) != len(valeurs):  # la forme doit être justifiée par les valeurs reçues
            raise _malforme("forme et nombre de valeurs incohérents")
        if d.get("dtype") == "str":
            largeur = _champ(d, "largeur", int)
            if not all(type(x) is str for x in valeurs) or not 1 <= largeur <= 1 << 24:
                raise _malforme("tableau de textes")
            if any(len(x) > largeur for x in valeurs):
                raise _malforme("texte plus long que la largeur du tableau")
            cout = len(valeurs) * largeur * 4
            if cout > self.budget_texte:
                raise _malforme("tableaux de textes trop volumineux")
            self.budget_texte -= cout
            a = np.array(valeurs, dtype=f"<U{largeur}")
        else:
            a = self.plat(valeurs, self.dtype(d))
        return a.reshape(forme)

    # -- pandas -------------------------------------------------------------
    def nom(self, d: dict):
        """Nom d'Index ou de Series : un scalaire de la liste (texte, nombre, booléen, scalaire NumPy, None)."""
        nom = _champ(d, "nom", (type(None), bool, int, float, str, dict))
        if type(nom) is dict and nom.get("t") != "np":
            raise _malforme("nom d'index")
        return self.valeur(nom, 0)

    def colonne(self, d: dict):
        """Valeurs à une dimension d'une Series, d'une colonne ou d'un Index : ndarray ou Categorical."""
        genre = d.get("t")
        if genre == "ndarray":
            a = self.tableau(d)
            if a.ndim != 1 or a.dtype.kind == "U":
                raise _malforme("colonne")
            return a
        if genre == "objets":
            valeurs = _champ(d, "v", list)
            a = np.empty(len(valeurs), dtype=object)
            for i, x in enumerate(valeurs):
                if type(x) is dict and x.get("t") == "np":
                    a[i] = self.scalaire_np(x)
                elif x is None or type(x) in (bool, int, float, str):
                    a[i] = x
                else:
                    raise _malforme("case d'une colonne d'objets")
            return a
        if genre == "categorie":
            categories = self.colonne(_champ(d, "categories", dict))
            if not isinstance(categories, np.ndarray):
                raise _malforme("catégories")
            codes = _champ(d, "codes", list)
            if not all(type(c) is int for c in codes):
                raise _malforme("codes de catégories")
            return pd.Categorical.from_codes(codes, categories=pd.Index(categories, dtype=categories.dtype),
                                             ordered=_champ(d, "ordonnee", bool))
        raise _malforme("colonne de genre inconnu")

    def index(self, d: dict) -> pd.Index:
        """`RangeIndex` (début, fin, pas non nul) ou `Index` construit sur une colonne vérifiée."""
        genre = d.get("t")
        if genre == "RangeIndex":
            # Seule forme dont la taille est déclarée sans les valeurs qui la justifient : sa longueur est bornée,
            # et ses bornes tiennent dans un int64, sans quoi pandas lèverait autre chose que RefusEchange.
            debut, fin, pas = _champ(d, "debut", int), _champ(d, "fin", int), _champ(d, "pas", int)
            if pas == 0:
                raise _malforme("pas nul")
            if not all(_INT64_MIN <= x <= _INT64_MAX for x in (debut, fin, pas)):
                raise _malforme("RangeIndex hors des entiers 64 bits")
            longueur = max(0, (fin - debut + pas - (1 if pas > 0 else -1)) // pas)
            if longueur > LONGUEUR_MAX_RANGE_INDEX:
                raise _malforme("RangeIndex trop long")
            return pd.RangeIndex(debut, fin, pas, name=self.nom(d))
        if genre != "Index":
            raise _malforme("index")
        valeurs = self.colonne(_champ(d, "v", dict))
        if isinstance(valeurs, pd.Categorical):
            return pd.CategoricalIndex(valeurs, name=self.nom(d))
        return pd.Index(valeurs, dtype=valeurs.dtype, name=self.nom(d))

    def dataframe(self, d: dict) -> pd.DataFrame:
        """DataFrame dont chaque colonne a la longueur de l'index et dont les noms sont en même nombre."""
        index = self.index(_champ(d, "index", dict))
        colonnes = self.index(_champ(d, "colonnes", dict))
        brutes = _champ(d, "v", list)
        if len(brutes) != len(colonnes):
            raise _malforme("DataFrame : noms et colonnes en nombre différent")
        valeurs = []
        for brute in brutes:
            if type(brute) is not dict:
                raise _malforme("colonne de DataFrame")
            v = self.colonne(brute)
            if len(v) != len(index):
                raise _malforme("DataFrame : colonne et index de longueurs différentes")
            valeurs.append(v)
        # Colonnes numérotées puis renommées : les noms peuvent se répéter ou ne pas être des textes.
        df = pd.DataFrame({j: v for j, v in enumerate(valeurs)}, index=index, copy=False)
        df.columns = colonnes
        return df


# ---------------------------------------------------------------------------
# Figures (R-SEC-22)
# ---------------------------------------------------------------------------
def figure_png(texte) -> bytes:
    """Octets du PNG que représente `texte`, après vérification ; sinon `RefusEchange` (`FigureTropGrande` si la
    figure est valide mais hors plafond).

    Exigé : un `str` en base64 strict (alphabet standard, remplissage exact, ni espace, ni saut de ligne, ni préfixe),
    au plus `TAILLE_MAX_FIGURE` octets une fois décodé (un texte trop long est refusé avant d'être décodé), et un PNG
    bien formé : signature, `IHDR` en tête (côtés non nuls), au moins un `IDAT`, `IEND` en dernier et rien après,
    chaque bloc complet et de CRC exact ; puis des côtés d'au plus `COTE_MAX_FIGURE` et une surface d'au plus
    `SURFACE_MAX_FIGURE`. Ainsi, ce que la page place dans `src="data:image/png;base64,…"` ne peut ni sortir de
    l'attribut ni être autre chose qu'une image, ni coûter au navigateur plus que la surface permise.
    """
    if type(texte) is not str or not texte:
        raise RefusEchange("figure : un texte base64 non vide est attendu")
    plafond = TAILLE_MAX_FIGURE
    if len(texte) > 4 * ((plafond + 2) // 3):
        raise FigureTropGrande("figure : texte au-delà du plafond de poids")
    if len(texte) % 4 or not _BASE64_STRICT.fullmatch(texte):
        raise RefusEchange("figure : base64 non strict")
    octets = base64.b64decode(texte, validate=True)
    if len(octets) > plafond:
        raise FigureTropGrande("figure : au-delà du plafond de poids")
    largeur, hauteur = _verifier_png(octets)
    if largeur > COTE_MAX_FIGURE or hauteur > COTE_MAX_FIGURE:
        raise FigureTropGrande("figure : côté au-delà du plafond")
    if largeur * hauteur > SURFACE_MAX_FIGURE:
        raise FigureTropGrande("figure : surface au-delà du plafond")
    return octets


def _verifier_png(octets: bytes) -> tuple[int, int]:
    """Parcourt les blocs du PNG, lève `RefusEchange` au premier écart (voir `figure_png`) ; rend largeur et
    hauteur, que `figure_png` compare aux plafonds une fois la validité établie."""
    if not octets.startswith(_SIGNATURE_PNG):
        raise RefusEchange("figure : signature PNG absente")
    vue = memoryview(octets)
    total = len(octets)
    pos = len(_SIGNATURE_PNG)
    premier = True
    idat = False
    while True:
        if pos + 12 > total:
            raise RefusEchange("figure : PNG tronqué")
        longueur, genre = struct.unpack(">I4s", vue[pos:pos + 8])
        fin = pos + 12 + longueur
        if longueur > 0x7FFFFFFF or fin > total or not genre.isalpha():
            raise RefusEchange("figure : bloc PNG invalide")
        crc, = struct.unpack(">I", vue[fin - 4:fin])
        if zlib.crc32(vue[pos + 4:fin - 4]) & 0xFFFFFFFF != crc:
            raise RefusEchange("figure : CRC faux")
        if premier:
            if genre != b"IHDR" or longueur != 13:
                raise RefusEchange("figure : IHDR attendu en tête")
            largeur, hauteur = struct.unpack(">II", vue[pos + 8:pos + 16])
            if largeur == 0 or hauteur == 0:
                raise RefusEchange("figure : dimension nulle")
            premier = False
        elif genre == b"IHDR":
            raise RefusEchange("figure : IHDR répété")
        idat = idat or genre == b"IDAT"
        pos = fin
        if genre == b"IEND":
            if longueur != 0 or pos != total or not idat:
                raise RefusEchange("figure : fin de PNG invalide")
            return largeur, hauteur
