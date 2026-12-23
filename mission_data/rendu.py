"""Rendu des sorties du joueur, décrit dans le noyau et achevé par le serveur (charte : graphisme/charte-sorties.md).

Au lieu d'un bloc de texte brut, chaque cellule renvoie une liste ordonnée de sorties typées :
- `texte`  : ce qui est écrit tel quel (print de textes, df.info(), journaux des bibliothèques) ;
- `ligne`  : un print qui mêle textes et nombres (les nombres sont mis en forme) ;
- `objet`  : un print d'objet riche (DataFrame, Series, tableau NumPy, dictionnaire, liste), avec sa légende ;
- `avertissement` : un avertissement, séparé du reste, avec la ligne de la cellule et un compteur de répétitions.

Les données s'affichent comme en Python (point décimal), avec une espace fine pour les milliers ; chaque
nombre garde sa valeur exacte (`exact`), montrée au survol et copiée.

Aucun HTML produit dans le noyau n'atteint la page (R-SEC-23) : le noyau décrit un tableau par sa grille (textes
déjà mis en forme), et le serveur en construit le HTML avec `completer`, qui vérifie la grille et échappe chaque
texte. Les autres descriptions ne contiennent que du texte, que la page échappe (`esc`).
"""
from __future__ import annotations

import builtins
import html
import io
import math
import os
import re
import sys
import traceback

import numpy as np

from . import erreurs

ESPACE_FIN = "\u202f"  # espace fine insécable : séparateur des milliers
MOINS = "\u2212"
MAX_TEXTE = 20_000
MAX_LIGNES_TABLE = 20  # au-delà : 5 premières et 5 dernières
LIGNES_BORD = 5
MAX_COLONNES_TABLE = 20
MAX_ELEMENTS = 60
MAX_CASES_ARRAY = 120
EXPOSANTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
MAX_AVERTISSEMENTS = 50  # avertissements différents gardés par cellule ; les identiques sont déjà regroupés (×n)
TECHNIQUES = ("FutureWarning", "DeprecationWarning", "PendingDeprecationWarning")


# ---------------------------------------------------------------------------
# Nombres
# ---------------------------------------------------------------------------
def est_nombre(v) -> bool:
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_))


def _grouper(entier: str) -> str:
    morceaux = []
    while len(entier) > 3:
        morceaux.insert(0, entier[-3:])
        entier = entier[:-3]
    morceaux.insert(0, entier)
    return ESPACE_FIN.join(morceaux)


def nombre_lisible(v) -> str:
    """1 364 ; 39.14 ; 0.0909 ; 1 297 (flottant entier) ; −2.50 ; 1.23 × 10⁻⁵."""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (int, np.integer)):
        n = int(v)
        return (MOINS if n < 0 else "") + _grouper(str(abs(n)))
    x = float(v)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return ("" if x > 0 else MOINS) + "∞"
    if x == 0:
        return "0"
    a = abs(x)
    signe = MOINS if x < 0 else ""
    if a < 1e-4 or a >= 1e12:
        mantisse, exposant = f"{a:.2e}".split("e")
        mantisse = mantisse.rstrip("0").rstrip(".")
        return f"{signe}{mantisse} × 10{str(int(exposant)).translate(EXPOSANTS)}"
    if a == int(a):
        return signe + _grouper(str(int(a)))
    if a >= 1:
        entier, _, frac = f"{a:.2f}".partition(".")
        if frac == "00":  # 2.999 arrondi à 3.00 : on garde les décimales, ce n'est pas un entier
            return signe + _grouper(entier) + ".00"
        return signe + _grouper(entier) + "." + frac
    return signe + f"{a:.3g}"


def exact(v) -> str:
    if isinstance(v, (np.integer, int)) and not isinstance(v, (bool, np.bool_)):
        return str(int(v))
    if isinstance(v, (np.floating, float)):
        return repr(float(v))
    return repr(v)


# ---------------------------------------------------------------------------
# Description des objets
# ---------------------------------------------------------------------------
def _tronquer(texte: str, limite: int = MAX_TEXTE) -> str:
    if len(texte) > limite:
        return texte[:limite] + f"\n… ({len(texte) - limite} caractères de plus, sortie tronquée)"
    return texte


def _repr(v, limite: int = 2000) -> str:
    try:
        return _tronquer(repr(v), limite)
    except Exception as exc:  # noqa: BLE001
        return f"<repr impossible : {exc}>"


def _simple(x) -> bool:
    return x is None or isinstance(x, (str, bool, np.bool_)) or est_nombre(x)


def _manquant(x) -> bool:
    if x is None:
        return True
    try:
        return not isinstance(x, str) and np.ndim(x) == 0 and bool(x != x)
    except (TypeError, ValueError):
        return False


def decrire(v, avec_html: bool = True) -> dict | None:
    """Description typée d'une valeur, pour l'interface.

    Un tableau est décrit par sa grille (textes et nombres déjà mis en forme). Le noyau passe `avec_html=False` :
    il n'envoie que la grille, et le serveur en construit le HTML (`completer`, R-SEC-23). Appelée hors du noyau,
    la fonction rend directement la description complète, HTML compris.
    """
    d = _decrire(v)
    return completer(d) if avec_html else d


def _decrire(v) -> dict | None:
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return {"genre": "litteral", "texte": str(bool(v))}
    if est_nombre(v):
        return {"genre": "nombre", "texte": nombre_lisible(v), "exact": exact(v), "type": type(v).__name__}
    if isinstance(v, str):
        return {"genre": "chaine", "texte": _tronquer(v)}
    try:
        import pandas as pd

        if isinstance(v, pd.DataFrame):
            return _tableau_df(v)
        if isinstance(v, pd.Series):
            return _tableau_series(v)
        if isinstance(v, pd.Index) and len(v) <= MAX_ELEMENTS:
            return {"genre": "liste", "type": type(v).__name__, "elements": [decrire_court(x) for x in v]}
    except ImportError:  # pragma: no cover
        pass
    if isinstance(v, np.ndarray):
        return _array(v)
    if isinstance(v, dict) and 0 < len(v) <= MAX_ELEMENTS:
        return {"genre": "dict", "lignes": [{"cle": str(k) if isinstance(k, str) else _repr(k, 200),
                                             "valeur": decrire_court(x)} for k, x in v.items()]}
    if isinstance(v, (list, tuple, set)) and 0 < len(v) <= MAX_ELEMENTS and all(_simple(x) for x in v):
        elements = sorted(v, key=str) if isinstance(v, set) else list(v)
        return {"genre": "liste", "type": type(v).__name__, "elements": [decrire_court(x) for x in elements]}
    return {"genre": "repr", "texte": _repr(v, MAX_TEXTE)}


def decrire_court(v) -> dict:
    """Élément de dictionnaire ou de liste : les objets riches restent en résumé court."""
    if v is None:
        return {"genre": "litteral", "texte": "None"}
    if _manquant(v):
        return {"genre": "nan", "texte": "NaN"}
    if _simple(v):
        return decrire(v)
    forme = getattr(v, "shape", None)
    if forme is not None:
        return {"genre": "repr", "texte": f"{type(v).__name__} {' × '.join(str(n) for n in forme)}"}
    return {"genre": "repr", "texte": _repr(v, 300)}


def _num_dtype(dtype) -> bool:
    """Vrai pour un type numérique : son nom s'affiche dans la couleur des nombres (charte des sorties)."""
    return getattr(dtype, "kind", "O") in "biufc"


def _cellule(x, zero_estompe: bool = False) -> dict:
    """Case d'un tableau, décrite sans HTML (le serveur la met en forme, R-SEC-23)."""
    if _manquant(x):
        return {"genre": "nan"}
    if isinstance(x, (bool, np.bool_)):
        return {"genre": "lit", "texte": str(bool(x))}
    if est_nombre(x):
        return {"genre": "num", "texte": nombre_lisible(x), "exact": exact(x), "zero": bool(zero_estompe and x == 0)}
    return {"genre": "txt", "texte": str(x)}


def _etiquette(x) -> str:
    return nombre_lisible(x) if est_nombre(x) else str(x)


def _lignes_visibles(n: int) -> tuple[list, int]:
    if n <= MAX_LIGNES_TABLE:
        return list(range(n)), 0
    return list(range(LIGNES_BORD)) + [None] + list(range(n - LIGNES_BORD, n)), n - 2 * LIGNES_BORD


def _tableau_df(df) -> dict:
    n, m = df.shape
    if m > MAX_COLONNES_TABLE:
        moitie = MAX_COLONNES_TABLE // 2
        colonnes = list(range(moitie)) + [None] + list(range(m - moitie, m))
    else:
        colonnes = list(range(m))
    lignes, coupe = _lignes_visibles(n)
    tete = [None if j is None else {"texte": _etiquette(df.columns[j]), "dtype": str(df.dtypes.iloc[j]),
                                    "num": _num_dtype(df.dtypes.iloc[j])} for j in colonnes]
    valeurs = df.to_numpy(dtype=object)
    corps = [{"coupe": coupe} if i is None else
             {"entete": _etiquette(df.index[i]),
              "cellules": [None if j is None else _cellule(valeurs[i, j]) for j in colonnes]}
             for i in lignes]
    grille = {"classe": "df", "index": "" if df.index.name is None else str(df.index.name), "colonnes": tete,
              "lignes": corps}
    return {"genre": "tableau", "sorte": "DataFrame", "forme": [int(n), int(m)], "grille": grille, "coupe": coupe,
            "colonnes_coupees": max(0, m - MAX_COLONNES_TABLE) if m > MAX_COLONNES_TABLE else 0}


def _tableau_series(s) -> dict:
    n = len(s)
    lignes, coupe = _lignes_visibles(n)
    nom = str(s.name) if s.name is not None else ""
    nom_index = str(s.index.name) if s.index.name is not None else ""
    valeurs = s.to_numpy(dtype=object)
    types_colonnes = n > 0 and all(isinstance(x, np.dtype) or type(x).__name__.endswith("Dtype") for x in valeurs)
    entiers = s.dtype.kind in "iu" and n > 0
    comptage = entiers and s.name in ("count", "proportion") and bool((s >= 0).all())
    maximum = float(s.max()) if comptage and n else 0.0
    corps = []
    for i in lignes:
        if i is None:
            corps.append({"coupe": coupe})
            continue
        x = valeurs[i]
        if comptage and not _manquant(x):
            cellule = {"genre": "proportion", "texte": nombre_lisible(x), "exact": exact(x),
                       "p": (float(x) / maximum) if maximum else 0.0, "zero": bool(x == 0)}
        elif types_colonnes:
            cellule = {"genre": "type", "texte": str(x), "num": _num_dtype(x)}
        else:
            cellule = _cellule(x, zero_estompe=entiers)
        corps.append({"entete": _etiquette(s.index[i]), "cellules": [cellule]})
    grille = {"classe": "serie", "index": nom_index,
              "colonnes": [{"texte": nom, "dtype": None, "num": False}] if (nom or nom_index) else None,
              "lignes": corps}
    return {"genre": "tableau", "sorte": "Series", "nom": None if s.name is None else str(s.name),
            "dtype": "types des colonnes" if types_colonnes else str(s.dtype), "forme": [n], "grille": grille,
            "coupe": coupe}


def _array(a: np.ndarray) -> dict:
    if a.ndim == 1 and a.size <= MAX_CASES_ARRAY and a.dtype.kind in "biuf":
        return {"genre": "array", "dtype": str(a.dtype), "forme": [int(a.size)],
                "elements": [decrire_court(x) for x in a.tolist()]}
    if a.ndim in (1, 2) and a.dtype.kind in "biufcUSOMb":
        import pandas as pd

        d = _tableau_df(pd.DataFrame(a if a.ndim == 2 else {"valeur": a}))
        d.update({"sorte": "array", "dtype": str(a.dtype), "forme": [int(x) for x in a.shape]})
        return d
    return {"genre": "repr", "texte": _repr(a, MAX_TEXTE)}


# ---------------------------------------------------------------------------
# HTML des tableaux, construit dans le serveur (R-SEC-23)
# ---------------------------------------------------------------------------
TABLEAU_ILLISIBLE = "Tableau illisible : il n'a pas été affiché."
"""M-NO-17 (docs/specs/noyau.md, A-NO-15). Remplace un tableau dont la description reçue du noyau est malformée
(noyau altéré par une cellule)."""

_CLASSES_TABLE = {"df": "so-df", "serie": "so-df so-serie"}


class GrilleInvalide(ValueError):
    """Description de tableau qui ne suit pas le format de `_tableau_df` / `_tableau_series`."""


def _txt(d: dict, cle: str) -> str:
    """Texte de la description, échappé pour le HTML ; tout autre type rend la grille invalide."""
    x = d.get(cle)
    if type(x) is not str:
        raise GrilleInvalide(cle)
    return html.escape(x)


def _oui(d: dict, cle: str) -> bool:
    """Booléen de la description (`zero`, `num`) ; tout autre type rend la grille invalide."""
    x = d.get(cle)
    if type(x) is not bool:
        raise GrilleInvalide(cle)
    return x


def _liste(x, maximum: int) -> list:
    """Liste de la grille (colonnes, lignes, cases) d'au plus `maximum` éléments, sinon la grille est invalide."""
    if type(x) is not list or len(x) > maximum:
        raise GrilleInvalide("liste")
    return x


def _td(c) -> str:
    """Case `<td>` d'un tableau, d'après sa description (`_cellule`) : genre connu, classes fixes, textes échappés.

    `None` est la colonne coupée (« … ») ; tout autre écart rend la grille invalide."""
    if c is None:
        return '<td class="ellipse">…</td>'
    if type(c) is not dict:
        raise GrilleInvalide("case")
    genre = c.get("genre")
    if genre == "nan":
        return '<td class="nan"><span class="so-nan" title="valeur manquante">NaN</span></td>'
    if genre == "lit":
        return f'<td class="lit">{_txt(c, "texte")}</td>'
    if genre == "num":
        return (f'<td class="num{" zero" if _oui(c, "zero") else ""}" title="{_txt(c, "exact")}">'
                f'{_txt(c, "texte")}</td>')
    if genre == "txt":
        return f'<td class="txt">{_txt(c, "texte")}</td>'
    if genre == "type":
        return f'<td class="txt type {"dt-num" if _oui(c, "num") else "dt-txt"}">{_txt(c, "texte")}</td>'
    if genre == "proportion":
        p = c.get("p")
        if type(p) not in (int, float) or not 0 <= p <= 1:
            raise GrilleInvalide("p")
        return (f'<td class="num proportion{" zero" if _oui(c, "zero") else ""}" style="--p:{p:.3f}" '
                f'title="{_txt(c, "exact")}"><span>{_txt(c, "texte")}</span></td>')
    raise GrilleInvalide("genre de case")


def html_tableau(grille) -> str:
    """HTML d'un tableau à partir de sa grille, chaque texte échappé (`html.escape`).

    La grille vient du noyau, donc d'un processus qui exécute le code du joueur : chaque champ est vérifié (types,
    genres de case connus, tailles bornées) et seules des classes fixes sont écrites. `GrilleInvalide` sinon.
    """
    if type(grille) is not dict or grille.get("classe") not in _CLASSES_TABLE:
        raise GrilleInvalide("grille")
    serie = grille["classe"] == "serie"
    colonnes = grille.get("colonnes")
    tete = ""
    if colonnes is not None:
        ths = []
        for c in _liste(colonnes, MAX_COLONNES_TABLE + 1):
            if c is None:
                ths.append('<th class="ellipse">…</th>')
                continue
            if type(c) is not dict:
                raise GrilleInvalide("colonne")
            dtype = c.get("dtype")
            petit = "" if dtype is None else (f'<small class="{"dt-num" if _oui(c, "num") else "dt-txt"}">'
                                              f'{_txt(c, "dtype")}</small>')
            ths.append(f'<th>{_txt(c, "texte")}{petit}</th>')
        tete = f'<tr><th class="idx">{_txt(grille, "index")}</th>{"".join(ths)}</tr>'
    elif not serie:
        raise GrilleInvalide("colonnes")
    largeur = 1 + (1 if serie else len(colonnes))
    corps = []
    for ligne in _liste(grille.get("lignes"), MAX_LIGNES_TABLE + 1):
        if type(ligne) is not dict:
            raise GrilleInvalide("ligne")
        if "coupe" in ligne:
            coupe = ligne["coupe"]
            if type(coupe) is not int or coupe < 0:
                raise GrilleInvalide("coupe")
            corps.append(f'<tr class="coupe"><td colspan="{largeur}">⋯ {nombre_lisible(coupe)} lignes non '
                         "affichées ⋯</td></tr>")
            continue
        cellules = "".join(_td(c) for c in _liste(ligne.get("cellules"), MAX_COLONNES_TABLE + 1))
        corps.append(f'<tr><th>{_txt(ligne, "entete")}</th>{cellules}</tr>')
    return (f'<table class="{_CLASSES_TABLE[grille["classe"]]}"><thead>{tete}</thead>'
            f'<tbody>{"".join(corps)}</tbody></table>')


_GENRES_SCALAIRES = ("litteral", "nombre", "chaine", "nan", "repr")
_SORTES_TABLEAU = ("DataFrame", "Series", "array")


def _scalaire(d) -> dict | None:
    """Description d'un scalaire (`decrire_court`) reconstruite champ par champ ; `None` si elle est malformée."""
    if type(d) is not dict or d.get("genre") not in _GENRES_SCALAIRES:
        return None
    sure = {"genre": d["genre"], "texte": _texte(d.get("texte"))}
    if d["genre"] == "nombre":
        sure.update(exact=_texte(d.get("exact")), type=_texte(d.get("type")))
    return sure


def _scalaires(x, maximum: int) -> list[dict]:
    """Éléments d'une liste ou d'un tableau 1D : les descriptions malformées sont retirées, la liste est bornée."""
    if type(x) is not list:
        return []
    return [s for s in map(_scalaire, x[:maximum]) if s is not None]


def _forme(x) -> list[int] | None:
    """Forme d'un tableau : une ou deux dimensions entières positives, sinon `None`."""
    if type(x) is list and len(x) in (1, 2) and all(type(n) is int and n >= 0 for n in x):
        return list(x)
    return None


def _tableau(d: dict) -> dict:
    """Tableau (`_tableau_df`, `_tableau_series`, `_array` en 2D) : HTML construit depuis la grille, champs vérifiés.

    Une grille, une sorte ou une forme malformée → M-NO-17 en texte à la place du tableau."""
    illisible = {"genre": "repr", "texte": TABLEAU_ILLISIBLE}
    sorte, forme = d.get("sorte"), _forme(d.get("forme"))
    if sorte not in _SORTES_TABLEAU or forme is None:
        return illisible
    try:
        contenu = html_tableau(d.get("grille"))
    except GrilleInvalide:
        return illisible
    sur = {"genre": "tableau", "sorte": sorte, "forme": forme, "html": contenu,
           "coupe": max(0, _entier(d.get("coupe"), 0))}
    if "colonnes_coupees" in d:
        sur["colonnes_coupees"] = max(0, _entier(d.get("colonnes_coupees"), 0))
    for cle in ("nom", "dtype"):  # Series et tableau NumPy seulement ; texte ou absent (`None`)
        if cle in d:
            sur[cle] = _texte(d.get(cle), None)
    return sur


def completer(description):
    """Description d'une valeur prête pour la page, reconstruite selon un schéma fermé (R-SEC-23, R-NO-12).

    Appelé par le serveur sur ce que renvoie le noyau (`noyau.Noyau.executer` : résultat et sorties `objet`). Le
    noyau exécute le code du joueur et peut forger sa réponse : seuls les genres et les champs que produit `_decrire`
    sont gardés, avec leur type (textes, entiers, listes de descriptions de scalaires) ; tout le reste est retiré,
    flottants compris (aucune description honnête n'en porte, et un `NaN` forgé ferait échouer la réponse JSON de
    l'API). Un tableau reçoit le HTML construit ici depuis sa grille ; tableau malformé → M-NO-17 en texte. Une
    description d'un genre inconnu devient `None` (rien n'est affiché).
    """
    if type(description) is not dict:
        return None
    genre = description.get("genre")
    if genre in _GENRES_SCALAIRES:
        return _scalaire(description)
    if genre == "tableau":
        return _tableau(description)
    if genre == "liste":
        return {"genre": "liste", "type": _texte(description.get("type")),
                "elements": _scalaires(description.get("elements"), MAX_ELEMENTS)}
    if genre == "array":
        elements = _scalaires(description.get("elements"), MAX_CASES_ARRAY)
        forme = _forme(description.get("forme"))
        return {"genre": "array", "dtype": _texte(description.get("dtype")),
                "forme": forme if forme is not None and len(forme) == 1 else [len(elements)], "elements": elements}
    if genre == "dict":
        lignes = description.get("lignes")
        lignes = lignes[:MAX_ELEMENTS] if type(lignes) is list else []
        return {"genre": "dict", "lignes": [{"cle": _texte(l.get("cle")), "valeur": _scalaire(l.get("valeur"))}
                                            for l in lignes if type(l) is dict]}
    return None


def reprendre_variables(variables) -> list[dict]:
    """Résumé des variables reçu du noyau (`noyau_worker._resume_variable`), reconstruit selon un schéma fermé.

    Même raison que `completer` : le panneau des variables ne reçoit que `nom`, `type`, `forme` (entiers positifs
    ou `None`) et `apercu`, en texte ; une entrée sans nom textuel est retirée.
    """
    if type(variables) is not list:
        return []
    repris = []
    for v in variables:
        if type(v) is not dict or type(v.get("nom")) is not str:
            continue
        forme = v.get("forme")
        if not (type(forme) is list and all(type(n) is int and n >= 0 for n in forme)):
            forme = None
        repris.append({"nom": v["nom"], "type": _texte(v.get("type")), "forme": forme,
                       "apercu": _texte(v.get("apercu"))})
    return repris


# ---------------------------------------------------------------------------
# Sorties et erreur reprises par le serveur, selon un schéma fermé (R-SEC-23)
# ---------------------------------------------------------------------------
# Le noyau peut être altéré par une cellule et forger sa réponse : la page ne reçoit que des dictionnaires
# reconstruits ici, champ par champ, d'après la forme que produisent `Sorties` et `pile_joueur`. Un champ d'un type
# inattendu est remplacé (par `None`, un texte vide ou un entier neutre), une sortie de genre inconnu ou malformée est
# retirée. On remplace plutôt que de redémarrer le noyau : la cellule reste lisible et le joueur garde ses variables,
# alors qu'aucun écart ne vient d'un noyau honnête.
_GENRES_SEGMENT = ("texte", "nombre", "litteral")


def _texte(x, defaut: str | None = "") -> str | None:
    """Texte reçu tel quel, sinon `defaut` (texte vide ou `None` selon le champ)."""
    return x if type(x) is str else defaut


def _entier(x, defaut: int | None = None) -> int | None:
    """Entier exact (un booléen n'en est pas un ici), sinon `defaut`."""
    return x if type(x) is int else defaut


def _textes(x) -> list[str]:
    """Liste de textes (suggestions, colonnes) : seuls les textes sont gardés ; autre chose qu'une liste → vide."""
    return [t for t in x if type(t) is str] if type(x) is list else []


def _segment(s) -> dict | None:
    """Segment d'une sortie `ligne` (texte ou nombre mis en forme), reconstruit ; `None` s'il n'est pas un dict."""
    if type(s) is not dict:
        return None
    genre = s.get("genre")
    return {"genre": genre if genre in _GENRES_SEGMENT else "texte", "texte": _texte(s.get("texte")),
            "exact": _texte(s.get("exact"), None), "type": _texte(s.get("type"), None)}


def _sortie(it) -> dict | None:
    """Une sortie reconstruite selon son genre, ou `None` si elle doit être retirée."""
    if type(it) is not dict:
        return None
    genre = it.get("type")
    if genre == "texte":
        contenu = it.get("contenu")
        return {"type": "texte", "contenu": contenu} if type(contenu) is str else None
    if genre == "ligne":
        segments = it.get("segments")
        if type(segments) is not list:
            return None
        return {"type": "ligne", "segments": [s for s in map(_segment, segments) if s is not None]}
    if genre == "avertissement":
        nombre = _entier(it.get("nombre"), 1)
        categorie = _texte(it.get("categorie"))
        generique = erreurs.expliquer_avertissement(categorie, "")
        return {"type": "avertissement", "categorie": categorie, "message": _texte(it.get("message")),
                "nombre": nombre if nombre >= 1 else 1, "ligne": _entier(it.get("ligne")),
                "technique": it.get("technique") is True,
                "titre": _texte_ou(it.get("titre"), generique["titre"]),
                "quoi": _texte_ou(it.get("quoi"), generique["quoi"]),
                "pourquoi": _texte_ou(it.get("pourquoi"), generique["pourquoi"]),
                "que_faire": _texte_ou(it.get("que_faire"), generique["que_faire"]),
                "cours": _lien(it.get("cours")), "guide": _lien(it.get("guide")) or "avertissement-inconnu"}
    if genre == "objet":
        return {"type": "objet", "legende": _texte(it.get("legende")), "valeur": completer(it.get("valeur"))}
    return None


def reprendre_sorties(items) -> list[dict]:
    """Sorties d'une cellule reçues du noyau, reconstruites selon le schéma fermé (voir le commentaire de section).

    `objet` : la valeur passe par `completer` (HTML des tableaux construit ici, tout HTML reçu étant déjà retiré).
    """
    if type(items) is not list:
        return []
    return [s for s in map(_sortie, items) if s is not None]


def _ligne_de_pile(l: dict) -> dict:
    """Ligne de la cellule citée par une erreur ; la colonne n'existe que pour une erreur de syntaxe."""
    ligne = {"ligne": _entier(l.get("ligne")), "code": _texte(l.get("code"))}
    if "colonne" in l:
        ligne["colonne"] = _entier(l["colonne"])
    return ligne


def _texte_ou(x, defaut: str) -> str:
    """Texte non vide reçu tel quel, sinon `defaut` : les trois textes d'une explication ne sont jamais vides."""
    return x if type(x) is str and x.strip() else defaut


def _lien(x) -> str | None:
    """Identifiant de section de cours ou de thème (`pd.selection`, `T03`), sinon `None`."""
    return x if type(x) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,40}", x) else None


AIDES_BAC = {"processus": erreurs.M_NO_05, "ecriture": erreurs.M_NO_07, "lecture": erreurs.M_NO_10,
             "reseau": erreurs.M_NO_15}
"""Aide d'une erreur que le bac à sable a provoquée (R-NO-06, R-NO-09, R-NO-15, R-NO-17), par nature de refus. Le noyau
ne dit que la nature (`preambule_noyau.nature_refus`), une valeur de cette liste fermée ; le texte vient du serveur.
Les textes sont ceux du catalogue (`erreurs.M_NO_*`), qui les place aussi dans le « Que faire » de l'explication : la
page ne les répète pas, elle tire de `bac` le lien vers l'aide du bac à sable (R-NO-13)."""


def reprendre_erreur(erreur) -> dict | None:
    """Erreur d'une cellule reçue du noyau, reconstruite selon le contrat de R-ER-11, champ par champ (R-ER-09, R-SEC-23).

    Le noyau calcule l'explication (`erreurs.expliquer`) mais peut être altéré : les textes sont repris tels quels
    comme texte, jamais comme HTML (le client échappe) ; `quoi`, `pourquoi` et `que_faire` ne sont jamais vides (le
    bloc générique de R-ER-07 les remplace) ; `guide` est un identifiant ou `inconnue`, jamais `None` ; `bac` est le
    texte de `AIDES_BAC` pour la nature de refus reçue, sinon `None`.
    """
    if type(erreur) is not dict:
        return None
    lignes = erreur.get("lignes")
    colonnes = erreur.get("colonnes")
    internes = _entier(erreur.get("internes"), 0)
    nom_type = _texte(erreur.get("type"))
    generique = erreurs.inconnue(nom_type or "Erreur")
    return {
        "type": nom_type,
        "titre": _texte_ou(erreur.get("titre"), generique["titre"]),
        "quoi": _texte_ou(erreur.get("quoi"), generique["quoi"]),
        "pourquoi": _texte_ou(erreur.get("pourquoi"), generique["pourquoi"]),
        "que_faire": _texte_ou(erreur.get("que_faire"), generique["que_faire"]),
        "cours": _lien(erreur.get("cours")),
        "guide": _lien(erreur.get("guide")) or "inconnue",
        "message": _texte(erreur.get("message")),
        "lignes": [_ligne_de_pile(l) for l in (lignes if type(lignes) is list else []) if type(l) is dict],
        "objet": _texte(erreur.get("objet"), None),
        "suggestions": _textes(erreur.get("suggestions"))[:3],
        "colonnes": _textes(colonnes) if type(colonnes) is list else None,
        "df": _texte(erreur.get("df"), None),
        "internes": internes if internes >= 0 else 0,
        "bibliotheque": _texte(erreur.get("bibliotheque"), None),
        "trace": _texte(erreur.get("trace")),
        "ligne": _entier(erreur.get("ligne")),
        "bac": AIDES_BAC.get(erreur.get("bac")) if type(erreur.get("bac")) is str else None,
    }


# ---------------------------------------------------------------------------
# Capture des sorties d'une cellule
# ---------------------------------------------------------------------------
def _riche(v) -> bool:
    if isinstance(v, (dict, list, tuple, set, np.ndarray)):
        return True
    module = type(v).__module__ or ""
    return module.startswith("pandas") and type(v).__name__ in ("DataFrame", "Series", "Index", "RangeIndex")


class Sorties:
    """Collecte ordonnée des sorties d'une cellule.

    `avec_html` est transmis à `decrire` pour les objets affichés : le noyau le met à `False` (R-SEC-23).
    """

    def __init__(self, avec_html: bool = True):
        self.avec_html = avec_html
        self.items: list[dict] = []
        self.tampon = io.StringIO()
        self.flux = FluxCapture(self)

    def _vider(self) -> None:
        texte = self.tampon.getvalue()
        if texte:
            self.items.append({"type": "texte", "contenu": _tronquer(texte)})
        self.tampon = io.StringIO()

    def ecrire_texte(self, texte: str) -> None:
        self.tampon.write(texte)

    def print(self, *args, sep=" ", end="\n", file=None, flush=False):
        if file is not None and file not in (sys.stdout, sys.stderr, self.flux):
            return builtins.__dict__["_print_origine"](*args, sep=sep, end=end, file=file, flush=flush)
        sep = " " if sep is None else sep
        end = "\n" if end is None else end
        if any(_riche(a) for a in args) and end == "\n":
            legende = []
            for a in args:
                if _riche(a):
                    self._vider()
                    self.items.append({"type": "objet", "legende": sep.join(legende).strip(),
                                       "valeur": decrire(a, self.avec_html)})
                    legende = []
                else:
                    legende.append(str(a))
            if legende:
                self.ecrire_texte(sep.join(legende) + end)
            return None
        if any(est_nombre(a) for a in args) and sep == " " and end == "\n":
            self._vider()
            self.items.append({"type": "ligne", "segments": [
                decrire(a) if est_nombre(a) else {"genre": "texte", "texte": str(a)} for a in args]})
            return None
        self.ecrire_texte(sep.join(str(a) for a in args) + end)
        return None

    def avertissement(self, message, categorie, fichier="", ligne=None, *_args, **_kw) -> None:
        nom = getattr(categorie, "__name__", str(categorie))
        texte = _tronquer(str(message), 2000)
        de_la_cellule = str(fichier).startswith("<cellule")
        for item in self.items:
            if item["type"] == "avertissement" and item["categorie"] == nom and item["message"] == texte:
                item["nombre"] += 1
                return
        if sum(1 for item in self.items if item["type"] == "avertissement") >= MAX_AVERTISSEMENTS:
            return
        self._vider()
        self.items.append({"type": "avertissement", "categorie": nom, "message": texte, "nombre": 1,
                           "ligne": ligne if de_la_cellule else None,
                           "technique": nom in TECHNIQUES and not de_la_cellule,
                           **erreurs.expliquer_avertissement(nom, texte)})

    def texte_brut(self) -> str:
        """Tout ce qui a été écrit, en texte (compatibilité)."""
        morceaux = []
        for i in self.items:
            if i["type"] == "texte":
                morceaux.append(i["contenu"])
            elif i["type"] == "ligne":
                morceaux.append(" ".join(s.get("exact", s["texte"]) for s in i["segments"]) + "\n")
            elif i["type"] == "avertissement":
                morceaux.append(f"{i['categorie']} : {i['message']}\n")
        return "".join(morceaux)

    def terminer(self) -> list[dict]:
        self._vider()
        return self.items


class FluxCapture(io.TextIOBase):
    """Remplace sys.stdout et sys.stderr pendant une cellule : ce qui y est écrit devient du texte."""

    def __init__(self, sorties: Sorties):
        self.sorties = sorties

    def writable(self) -> bool:
        return True

    def write(self, texte: str) -> int:
        self.sorties.ecrire_texte(texte)
        return len(texte)

    @property
    def encoding(self):
        return "utf-8"


if "_print_origine" not in builtins.__dict__:
    builtins.__dict__["_print_origine"] = builtins.print


# ---------------------------------------------------------------------------
# Erreurs expliquées
# ---------------------------------------------------------------------------
# Le catalogue lui-même (titres, textes, choix de l'entrée) est dans `erreurs.py` ; ce module fournit la pile du joueur
# et l'explication de syntaxe.
def _appelee(pile: list, est_cellule) -> str | None:
    """Bibliothèque que le joueur a appelée : la première étape hors cellule qui suit sa dernière ligne (`df.fit(...)`
    appelle scikit-learn même si l'erreur naît dans pandas, deux étapes plus bas). `None` si l'erreur est levée par la
    cellule elle-même (R-ER-03)."""
    if not pile or est_cellule(pile[-1].filename) or pile[-1].filename.startswith("<"):
        return None
    dernier = max((i for i, f in enumerate(pile) if est_cellule(f.filename)), default=-1)
    for f in pile[dernier + 1:]:
        morceaux = re.split(r"[\\/]", f.filename)
        if "site-packages" in morceaux or "dist-packages" in morceaux:
            return _bibliotheque(f.filename)
    return None


def _bibliotheque_levee(exc: BaseException, ignorer: str = "noyau_worker.py") -> tuple[str | None, bool]:
    """Bibliothèque appelée par la cellule (`_appelee`) et présence de scikit-learn dans la pile ; `(None, False)`
    quand l'erreur est levée dans une cellule."""
    pile = [f for f in traceback.extract_tb(exc.__traceback__) if not f.filename.endswith(ignorer)]
    biblio = _appelee(pile, lambda nom: nom.startswith("<cellule-"))
    return biblio, biblio is not None and any("sklearn" in re.split(r"[\\/]", f.filename) for f in pile)


def expliquer_erreur(exc: BaseException, espace: dict, code: str = "", nature: str | None = None) -> dict:
    """Explication catalogue d'une exception du joueur (`erreurs.expliquer`) : titre, textes, objet, suggestions…

    `espace` : variables du joueur (noms proches, tableaux) ; `code` : la ligne fautive ; `nature` : ce que le bac à
    sable a refusé. Le texte de l'exception est lu ici pour classer l'erreur (A-ER-05) : il n'est pas renvoyé tel quel
    par cette fonction (le champ `message` est le « Message de Python » replié, R-ER-02)."""
    message = str(exc)
    bibliotheque, via_sklearn = _bibliotheque_levee(exc)
    return erreurs.expliquer(exc, message, espace, code, bibliotheque, via_sklearn, nature)


SYNTAXE = [
    (r"was never closed", "Une parenthèse, un crochet ou une accolade ouverte n'est jamais fermée."),
    (r"unmatched '(.)'", "Le caractère « {0} » ferme quelque chose qui n'a jamais été ouvert."),
    (r"unterminated string literal", "Un texte entre guillemets n'est pas refermé."),
    (r"expected ':'", "Il manque les deux-points `:` en fin de ligne (après if, for, def…)."),
    (r"unexpected indent", "Cette ligne est décalée sans raison : retirez les espaces en début de ligne."),
    (r"expected an indented block", "Après une ligne terminée par `:`, le bloc suivant doit être décalé de 4 espaces."),
    (r"unindent does not match", "Le décalage de cette ligne ne correspond à aucun bloc au-dessus."),
    (r"Perhaps you forgot a comma", "Il manque probablement une virgule entre deux éléments."),
    (r"cannot assign to", "On ne peut pas affecter une valeur à cette expression (`=` au lieu de `==` ?)."),
    (r"invalid syntax", "Python ne comprend pas cette ligne : vérifiez parenthèses, virgules et guillemets."),
]


def expliquer_syntaxe(message: str) -> str | None:
    """Phrase en français pour un message de `SyntaxError` ou `IndentationError`, `None` s'il n'est pas connu."""
    for motif, texte in SYNTAXE:
        m = re.search(motif, message or "")
        if m:
            return texte.format(*m.groups())
    return None


def _bibliotheque(chemin: str) -> str:
    """Nom de la bibliothèque d'un fichier de `site-packages` (sans chemin), sinon le nom du fichier."""
    morceaux = re.split(r"[\\/]", chemin)
    for repere in ("site-packages", "dist-packages"):
        if repere in morceaux:
            i = morceaux.index(repere)
            if i + 1 < len(morceaux):
                return morceaux[i + 1].split(".")[0]
    return os.path.basename(chemin)


def pile_joueur(exc: BaseException, fichier, ignorer: str = "noyau_worker.py") -> dict:
    """Lignes de la cellule impliquées, et la bibliothèque où l'erreur a été levée (sans ses détails).

    `fichier` : le nom de la cellule (`<cellule-3>`), ou une fonction qui dit si un fichier de la pile est une cellule
    du joueur (vérification d'une mission : la fonction du joueur a pu être définie dans une cellule précédente)."""
    est_cellule = fichier if callable(fichier) else (lambda nom: nom == fichier)
    pile = [f for f in traceback.extract_tb(exc.__traceback__) if not f.filename.endswith(ignorer)]
    lignes = [{"ligne": f.lineno, "code": (f.line or "").strip()} for f in pile if est_cellule(f.filename)]
    internes = [f for f in pile if not est_cellule(f.filename) and not f.filename.startswith("<")]
    biblio = _appelee(pile, est_cellule) if internes else None
    texte = "\n".join(f"  Cellule, ligne {l['ligne']}\n    {l['code']}" for l in lignes)
    if biblio:
        texte += f"\n  ({len(internes)} étape{'s' if len(internes) > 1 else ''} interne{'s' if len(internes) > 1 else ''} de {biblio} masquée{'s' if len(internes) > 1 else ''})"
    return {"lignes": lignes, "bibliotheque": biblio, "internes": len(internes), "trace": texte}


def erreur_complete(exc: BaseException, espace: dict, fichier, nature: str | None = None) -> dict:
    """Erreur d'une exception du joueur au contrat de R-ER-11, avant `reprendre_erreur` : explication du catalogue, pile
    de la cellule, message d'origine et bibliothèque. Sert aux cellules et aux vérifications de mission (R-ER-17).

    `nature` : ce que le bac à sable a refusé, tel que le dit `preambule_noyau.nature_refus` (« processus »,
    « ecriture », « lecture », « reseau ») ; elle choisit l'explication et passe dans `bac`, que le serveur traduit
    (`reprendre_erreur`). Une explication ratée ne masque jamais l'erreur : le bloc générique de R-ER-07 la remplace."""
    pile = pile_joueur(exc, fichier)
    message = str(exc)
    try:
        code_fautif = pile["lignes"][-1]["code"] if pile["lignes"] else ""
        explique = expliquer_erreur(exc, espace, code_fautif, nature)
    except Exception:
        explique = {**erreurs.inconnue(type(exc).__name__), "objet": None, "suggestions": [], "colonnes": None,
                    "df": None}
    return {
        **explique,
        "type": type(exc).__name__,
        "message": message,
        "internes": pile["internes"],
        "lignes": pile["lignes"],
        "bibliotheque": pile["bibliotheque"],
        "trace": pile["trace"],
        "ligne": pile["lignes"][-1]["ligne"] if pile["lignes"] else None,
        "bac": nature,
    }
