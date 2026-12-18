"""Rendu des sorties du joueur, exécuté dans le noyau.

Au lieu d'un bloc de texte brut, chaque cellule renvoie une liste ordonnée de sorties typées :
- `texte`  : ce qui est écrit tel quel (print de textes, df.info(), journaux des bibliothèques) ;
- `ligne`  : un print qui mêle textes et nombres (les nombres sont mis en forme) ;
- `objet`  : un print d'objet riche (DataFrame, Series, tableau NumPy, dictionnaire, liste), avec sa légende ;
- `avertissement` : un avertissement de bibliothèque, séparé du reste.

Chaque nombre a un affichage lisible à la française (`texte`) et sa valeur exacte (`exact`), montrée au survol.
"""
from __future__ import annotations

import builtins
import difflib
import html
import io
import math
import os
import re
import sys
import traceback

import numpy as np

ESPACE_FIN = "\u202f"  # espace fine insécable : séparateur des milliers
MOINS = "\u2212"
MAX_TEXTE = 20_000
MAX_LIGNES_TABLE = 30
MAX_COLONNES_TABLE = 20
MAX_ELEMENTS = 60
EXPOSANTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


# ---------------------------------------------------------------------------
# Nombres
# ---------------------------------------------------------------------------
def est_nombre(v) -> bool:
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_))


def _grouper(entier: str) -> str:
    signe = ""
    if entier.startswith("-"):
        signe, entier = MOINS, entier[1:]
    morceaux = []
    while len(entier) > 3:
        morceaux.insert(0, entier[-3:])
        entier = entier[:-3]
    morceaux.insert(0, entier)
    return signe + ESPACE_FIN.join(morceaux)


def nombre_lisible(v) -> str:
    """Affichage d'un nombre pour un lecteur francophone : 1 364 ; 39,14 ; 0,5602 ; 1,235 × 10⁻⁴."""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (int, np.integer)):
        return _grouper(str(int(v)))
    x = float(v)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return ("" if x > 0 else MOINS) + "∞"
    if x == 0:
        return "0"
    a = abs(x)
    signe = MOINS if x < 0 else ""
    if a < 1e-3 or a >= 1e7:
        mantisse, exposant = f"{a:.3e}".split("e")
        return f"{signe}{mantisse.replace('.', ',')} × 10{str(int(exposant)).translate(EXPOSANTS)}"
    if x == int(x):
        return signe + _grouper(str(int(a))) + ",0"
    if a >= 1:
        decimales = 2
    else:
        decimales = 3 - math.floor(math.log10(a))
    texte = f"{a:.{decimales}f}"
    entier, _, frac = texte.partition(".")
    if a < 1:
        frac = frac.rstrip("0") or "0"
    return signe + _grouper(entier) + "," + frac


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


def decrire(v) -> dict | None:
    """Description typée d'une valeur, pour l'interface."""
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
            return _tableau(v, "DataFrame", [int(v.shape[0]), int(v.shape[1])])
        if isinstance(v, pd.Series):
            titre = f"Series « {v.name} »" if v.name is not None else "Series"
            nom = str(v.name) if v.name is not None else "valeur"
            return _tableau(v.to_frame(nom), titre, [len(v)], pied=f"dtype : {v.dtype}")
        if isinstance(v, pd.Index) and len(v) <= MAX_ELEMENTS:
            return {"genre": "liste", "ouvrant": f"{type(v).__name__}([", "fermant": "])",
                    "elements": [decrire_court(x) for x in v]}
    except ImportError:  # pragma: no cover
        pass
    if isinstance(v, np.ndarray) and v.ndim in (1, 2) and v.dtype.kind in "biufcUSOM":
        import pandas as pd

        forme = [int(n) for n in v.shape]
        df = pd.DataFrame(v) if v.ndim == 2 else pd.DataFrame({"valeur": v})
        return _tableau(df, f"ndarray {v.dtype}", forme)
    if isinstance(v, dict) and 0 < len(v) <= MAX_ELEMENTS:
        return {"genre": "dict", "lignes": [{"cle": _repr(k, 200), "valeur": decrire_court(x)} for k, x in v.items()]}
    if isinstance(v, (list, tuple, set)) and 0 < len(v) <= MAX_ELEMENTS and all(_simple(x) for x in v):
        ouvrant, fermant = {list: ("[", "]"), tuple: ("(", ")"), set: ("{", "}")}[type(v)] if type(v) in (list, tuple, set) else ("[", "]")
        elements = sorted(v, key=str) if isinstance(v, set) else list(v)
        return {"genre": "liste", "ouvrant": ouvrant, "fermant": fermant, "elements": [decrire_court(x) for x in elements]}
    return {"genre": "repr", "texte": _repr(v, MAX_TEXTE)}


def _simple(x) -> bool:
    return x is None or isinstance(x, (str, bool, np.bool_)) or est_nombre(x)


def decrire_court(v) -> dict:
    """Description d'un élément de dictionnaire ou de liste : les objets riches restent en repr court."""
    if v is None:
        return {"genre": "litteral", "texte": "None"}
    if _simple(v):
        d = decrire(v)
        if d["genre"] == "chaine":
            d = {"genre": "chaine", "texte": _repr(v, 300)}
        return d
    forme = getattr(v, "shape", None)
    if forme is not None:
        return {"genre": "repr", "texte": f"{type(v).__name__} {' × '.join(str(n) for n in forme)}"}
    return {"genre": "repr", "texte": _repr(v, 300)}


def _cellule(x) -> str:
    try:
        manquant = x is None or (not isinstance(x, str) and bool(np.ndim(x) == 0 and x != x))
    except (TypeError, ValueError):
        manquant = False
    if manquant:
        return '<td class="manquant" title="valeur manquante">NaN</td>'
    if isinstance(x, (bool, np.bool_)):
        return f'<td class="lit">{x}</td>'
    if est_nombre(x):
        return f'<td class="num" title="{html.escape(exact(x))}">{nombre_lisible(x)}</td>'
    return f'<td class="txt">{html.escape(str(x))}</td>'


def _entete(x) -> str:
    return html.escape(str(x)) if not est_nombre(x) else nombre_lisible(x)


def _tableau(df, titre: str, forme: list[int], pied: str = "") -> dict:
    n, m = df.shape
    tronque_l = n > MAX_LIGNES_TABLE
    tronque_c = m > MAX_COLONNES_TABLE
    if tronque_c:
        moitie = MAX_COLONNES_TABLE // 2
        colonnes = list(range(moitie)) + [None] + list(range(m - moitie, m))
    else:
        colonnes = list(range(m))
    if tronque_l:
        moitie = MAX_LIGNES_TABLE // 2
        lignes = list(range(moitie)) + [None] + list(range(n - moitie, n))
    else:
        lignes = list(range(n))
    tete = "".join("<th class=\"ellipse\">…</th>" if j is None else f"<th>{_entete(df.columns[j])}</th>" for j in colonnes)
    corps = []
    valeurs = df.to_numpy(dtype=object)
    for i in lignes:
        if i is None:
            corps.append(f'<tr class="ellipse"><th>⋮</th><td colspan="{len(colonnes)}">{n - 2 * (MAX_LIGNES_TABLE // 2)} '
                         "lignes masquées</td></tr>")
            continue
        cellules = "".join('<td class="ellipse">…</td>' if j is None else _cellule(valeurs[i, j]) for j in colonnes)
        corps.append(f"<tr><th>{_entete(df.index[i])}</th>{cellules}</tr>")
    contenu = (f'<table class="tableau-df"><thead><tr><th></th>{tete}</tr></thead>'
               f"<tbody>{''.join(corps)}</tbody></table>")
    return {"genre": "tableau", "titre": titre, "forme": forme, "html": contenu, "tronque": tronque_l or tronque_c,
            "pied": pied}


# ---------------------------------------------------------------------------
# Capture des sorties d'une cellule
# ---------------------------------------------------------------------------
def _riche(v) -> bool:
    if isinstance(v, (dict, list, tuple, set, np.ndarray)):
        return True
    module = type(v).__module__ or ""
    return module.startswith("pandas") and type(v).__name__ in ("DataFrame", "Series", "Index", "RangeIndex")


class Sorties:
    """Collecte ordonnée des sorties d'une cellule."""

    def __init__(self):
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
                    self.items.append({"type": "objet", "legende": sep.join(legende).strip(), "valeur": decrire(a)})
                    legende = []
                else:
                    legende.append(str(a))
            if legende:
                self.ecrire_texte(sep.join(legende) + end)
            return None
        if any(est_nombre(a) for a in args) and sep == " " and end == "\n":
            self._vider()
            self.items.append({"type": "ligne", "segments": [decrire(a) if est_nombre(a) else {"genre": "texte", "texte": str(a)}
                                                             for a in args]})
            return None
        self.ecrire_texte(sep.join(str(a) for a in args) + end)
        return None

    def avertissement(self, message, categorie, *_args, **_kw) -> None:
        self._vider()
        self.items.append({"type": "avertissement", "categorie": getattr(categorie, "__name__", str(categorie)),
                           "message": _tronquer(str(message), 2000)})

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
TITRES = {
    "KeyError": "Clé ou colonne introuvable", "NameError": "Nom inconnu", "AttributeError": "Attribut inconnu",
    "TypeError": "Types incompatibles", "ValueError": "Valeur inattendue", "IndexError": "Position hors limites",
    "ZeroDivisionError": "Division par zéro", "ModuleNotFoundError": "Module absent", "ImportError": "Import impossible",
    "SyntaxError": "Code mal écrit", "IndentationError": "Indentation incorrecte", "FileNotFoundError": "Fichier introuvable",
    "NotFittedError": "Modèle pas encore entraîné", "MemoryError": "Mémoire insuffisante",
    "KeyboardInterrupt": "Exécution interrompue",
}


def _noms_utilisateur(espace: dict) -> list[str]:
    import types

    return [n for n, v in espace.items() if not n.startswith("_") and not isinstance(v, types.ModuleType)]


def _colonnes(espace: dict) -> dict[str, list]:
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover
        return {}
    return {n: list(v.columns) for n, v in espace.items() if not n.startswith("_") and isinstance(v, pd.DataFrame)}


def _guillemets(x) -> str:
    return f"« {x} »"


def expliquer_erreur(exc: BaseException, espace: dict) -> dict:
    """Titre et explication en français des erreurs les plus fréquentes."""
    nom = type(exc).__name__
    expl = None
    if isinstance(exc, KeyError) and exc.args:
        cle = exc.args[0]
        cols = _colonnes(espace)
        if isinstance(cle, str):
            toutes = sorted({str(c) for cs in cols.values() for c in cs})
            proches = difflib.get_close_matches(cle, toutes, n=3, cutoff=0.6)
            expl = f"La colonne ou la clé {_guillemets(cle)} n'existe pas."
            if proches:
                expl += " Vouliez-vous dire " + " ou ".join(_guillemets(p) for p in proches) + " ? (majuscules, accents et espaces comptent)"
            elif cols:
                df, cs = next(iter(cols.items()))
                expl += f" Colonnes de `{df}` : " + ", ".join(f"`{c}`" for c in cs[:15]) + ("…" if len(cs) > 15 else "") + "."
        elif isinstance(cle, (list, tuple)):
            expl = "Certaines des colonnes demandées n'existent pas."
        else:
            expl = f"La clé {_guillemets(cle)} n'existe pas dans ce dictionnaire ou cet index."
    elif isinstance(exc, NameError):
        n = getattr(exc, "name", None) or (re.findall(r"'([^']+)'", str(exc)) or [None])[0]
        if n:
            proches = difflib.get_close_matches(n, _noms_utilisateur(espace), n=2, cutoff=0.7)
            expl = f"La variable {_guillemets(n)} n'existe pas (encore)."
            expl += (" Vouliez-vous dire " + " ou ".join(f"`{p}`" for p in proches) + " ?" if proches else
                     " Exécutez d'abord la cellule qui la crée, ou vérifiez l'orthographe.")
            if n in ("pd", "np", "plt"):
                expl = f"`{n}` n'est plus défini : le noyau a peut-être redémarré. Réimportez-le (`import …`)."
    elif isinstance(exc, ModuleNotFoundError):
        expl = f"Le module {_guillemets(getattr(exc, 'name', ''))} n'est pas installé dans ce jeu."
    elif isinstance(exc, AttributeError):
        attr = getattr(exc, "name", None)
        obj = getattr(exc, "obj", None)
        cols = list(getattr(obj, "columns", [])) if obj is not None else []
        if attr and attr in [str(c) for c in cols]:
            expl = f"Pour lire la colonne {_guillemets(attr)}, écrivez `df[{attr!r}]`."
        elif attr and obj is not None:
            proches = difflib.get_close_matches(attr, [a for a in dir(obj) if not a.startswith("_")], n=2, cutoff=0.7)
            expl = f"Un objet `{type(obj).__name__}` n'a pas d'attribut {_guillemets(attr)}."
            if proches:
                expl += " Vouliez-vous dire " + " ou ".join(f"`{p}`" for p in proches) + " ?"
    elif isinstance(exc, ValueError):
        m = re.search(r"could not convert string to float: '([^']*)'", str(exc))
        if m:
            expl = (f"Le texte {_guillemets(m.group(1))} ne peut pas devenir un nombre : la colonne contient du texte "
                    "à nettoyer d'abord.")
        elif "Input X contains NaN" in str(exc) or "Input contains NaN" in str(exc):
            expl = "Le modèle refuse les valeurs manquantes : imputez-les (SimpleImputer) ou retirez-les avant."
        elif "could not convert" in str(exc) or "convert" in str(exc) and "str" in str(exc):
            expl = "Une colonne de texte est arrivée dans un calcul numérique : encodez-la ou retirez-la."
    elif isinstance(exc, TypeError):
        m = re.search(r"unsupported operand type\(s\) for (.+?): '(\w+)' and '(\w+)'", str(exc))
        if m:
            expl = f"Opération {_guillemets(m.group(1))} impossible entre un `{m.group(2)}` et un `{m.group(3)}`."
    elif isinstance(exc, ZeroDivisionError):
        expl = "Un dénominateur vaut zéro."
    elif nom == "NotFittedError":
        expl = "Appelez `fit` sur le modèle (ou le pipeline) avant `predict` ou `transform`."
    elif isinstance(exc, IndexError):
        expl = "Vous demandez une position qui n'existe pas (les positions commencent à 0)."
    return {"titre": TITRES.get(nom, nom), "explication": expl}


SYNTAXE = [
    (r"was never closed", "Une parenthèse, un crochet ou une accolade ouverte n'est jamais fermée."),
    (r"unmatched '(.)'", "Un {0} fermant n'a pas d'ouvrant correspondant."),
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
    for motif, texte in SYNTAXE:
        m = re.search(motif, message or "")
        if m:
            return texte.format(*m.groups())
    return None


def _bibliotheque(chemin: str) -> str:
    morceaux = re.split(r"[\\/]", chemin)
    for repere in ("site-packages", "dist-packages", "lib"):
        if repere in morceaux:
            i = morceaux.index(repere)
            if i + 1 < len(morceaux):
                return morceaux[i + 1].split(".")[0]
    return os.path.basename(chemin)


def pile_joueur(exc: BaseException, fichier: str, ignorer: str = "noyau_worker.py") -> dict:
    """Lignes de la cellule impliquées, et la bibliothèque où l'erreur a été levée (sans ses détails)."""
    pile = [f for f in traceback.extract_tb(exc.__traceback__) if not f.filename.endswith(ignorer)]
    lignes = [{"ligne": f.lineno, "code": (f.line or "").strip()} for f in pile if f.filename == fichier]
    biblio = None
    if pile and pile[-1].filename != fichier and not pile[-1].filename.startswith("<"):
        biblio = _bibliotheque(pile[-1].filename)
    texte = "\n".join(f"  Cellule, ligne {l['ligne']}\n    {l['code']}" for l in lignes)
    if biblio:
        texte += f"\n  (levée à l'intérieur de {biblio})"
    return {"lignes": lignes, "bibliotheque": biblio, "trace": texte}
