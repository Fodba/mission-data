"""Processus d'exécution du code du joueur (lancé par `noyau.Noyau`).

Protocole : une requête JSON par ligne sur l'entrée standard, une réponse JSON
par ligne sur un descripteur réservé (l'ancienne sortie standard). Tout ce que
le code du joueur ou une bibliothèque écrit sur la sortie standard est capturé
ou détourné vers la sortie d'erreur, pour ne jamais corrompre le protocole.

Opérations :
- exec    : exécute une cellule ; renvoie les sorties typées (voir `rendu.py`), la dernière valeur,
            les figures et l'erreur expliquée.
- get     : renvoie une variable du joueur, sérialisée (pickle + base64).
- set     : place une variable dans l'espace du joueur.
- eval    : évalue une expression avec accès aux variables du joueur
            et à des valeurs injectées (sans les ajouter à son espace).
- vars    : résumé des variables du joueur (nom, type, forme).
- figures : description des figures de la dernière exécution (pour vérifier un graphique).
"""
from __future__ import annotations

import ast
import base64
import builtins
import io
import json
import linecache
import os
import pickle
import sys
import time
import traceback
import warnings

# Le protocole garde l'ancienne sortie standard ; le descripteur 1 pointe ensuite
# sur la sortie d'erreur (messages écrits en C par lightgbm, xgboost…).
_PROTO = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
os.dup2(2, 1)
sys.stdout = io.TextIOWrapper(os.fdopen(1, "wb", closefd=False), encoding="utf-8")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from mission_data import rendu  # noqa: E402

# Style des figures, accordé à la charte du jeu (graphisme/charte-sorties.md, § Figures)
from cycler import cycler  # noqa: E402

matplotlib.rcParams.update({
    "axes.prop_cycle": cycler(color=["#1d6b66", "#a8681a", "#2f5f9e", "#ad3b2b", "#2b7a4b", "#48515d"]),
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#cfcabe",
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#ebe8e0", "axes.axisbelow": True,
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": 600,
    "axes.labelsize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10,
    "boxplot.flierprops.markeredgecolor": "#1d6b66", "boxplot.flierprops.markersize": 4,
    "boxplot.boxprops.color": "#1d6b66", "boxplot.whiskerprops.color": "#1d6b66", "boxplot.capprops.color": "#1d6b66",
    "boxplot.medianprops.color": "#a8681a",
    "axes.titlelocation": "left", "xtick.color": "#48515d", "ytick.color": "#48515d", "axes.labelcolor": "#48515d",
    "text.color": "#1a1f26", "figure.facecolor": "white", "figure.dpi": 100,
})
TRADUCTIONS_AXES = {"Frequency": "Effectif", "Density": "Densité", "count": "Effectif"}
LARGEUR_MAX_POUCES = 9  # à 144 dpi affichés à moitié : 648 px, la largeur d'un carnet avec le panneau Variables


def _milliers(valeur, _pos=None) -> str:
    """Graduation lisible : espace fine pour les milliers, comme dans les sorties."""
    if abs(valeur) >= 1000 and float(valeur).is_integer():
        return rendu.nombre_lisible(int(valeur))
    return f"{valeur:g}".replace("-", rendu.MOINS)


def _mettre_au_style(fig) -> None:
    """Retouches d'affichage, faites après la description de la figure (qui sert à la vérifier)."""
    from matplotlib.ticker import FuncFormatter, ScalarFormatter

    largeur, hauteur = fig.get_size_inches()
    if largeur > LARGEUR_MAX_POUCES:  # une figure très large serait réduite à l'écran jusqu'à rendre le texte illisible
        fig.set_size_inches(LARGEUR_MAX_POUCES, hauteur * LARGEUR_MAX_POUCES / largeur)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if fig.get_layout_engine() is None:
                    fig.tight_layout()
        except Exception:  # mise en page impossible : la figure reste lisible, simplement plus serrée
            pass
    for ax in fig.get_axes():
        if ax.get_ylabel() in TRADUCTIONS_AXES:  # libellés automatiques des bibliothèques, en français
            ax.set_ylabel(TRADUCTIONS_AXES[ax.get_ylabel()])
        for axe in (ax.xaxis, ax.yaxis):
            if type(axe.get_major_formatter()) is ScalarFormatter and axe.get_scale() == "linear":
                axe.set_major_formatter(FuncFormatter(_milliers))
        # pandas active la grille dans les deux sens : on ne garde que l'horizontale de la charte
        if any(l.get_visible() for l in ax.yaxis.get_gridlines()):
            ax.xaxis.grid(False)

ESPACE: dict = {"__name__": "__main__", "__builtins__": __builtins__}
DERNIERES_FIGURES: list[dict] = []
NUMERO = 0
MAX_TEXTE = 20_000


def _encoder(obj) -> str:
    return base64.b64encode(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)).decode("ascii")


def _decoder(texte: str):
    return pickle.loads(base64.b64decode(texte))


def _tronquer(texte: str) -> str:
    if len(texte) > MAX_TEXTE:
        return texte[:MAX_TEXTE] + f"\n… ({len(texte) - MAX_TEXTE} caractères de plus, sortie tronquée)"
    return texte


def _rendu(valeur) -> dict | None:
    """Représentation de la dernière expression d'une cellule, comme dans Jupyter."""
    from matplotlib.artist import Artist

    if isinstance(valeur, Artist) or (
        isinstance(valeur, (list, tuple)) and valeur and all(isinstance(v, Artist) for v in valeur)
    ):
        return None  # comme Jupyter avec `;` : la figure suffit
    return rendu.decrire(valeur)


def _decrire_figure(fig) -> dict:
    """Résumé structurel d'une figure, utilisé pour vérifier les graphiques demandés."""
    axes = []
    for ax in fig.get_axes():
        if not ax.get_visible():
            continue
        legende = ax.get_legend()
        axes.append(
            {
                # le titre peut être centré, à gauche (style du jeu) ou à droite
                "titre": ax.get_title() or ax.get_title("left") or ax.get_title("right"),
                "xlabel": ax.get_xlabel(),
                "ylabel": ax.get_ylabel(),
                "barres": sum(1 for p in ax.patches if p.__class__.__name__ == "Rectangle"),
                "patches": len(ax.patches),
                "lignes": len(ax.lines),
                "collections": len(ax.collections),
                "images": len(ax.images),
                "textes": len(ax.texts),
                "legende": legende is not None,
                "xticklabels": [t.get_text() for t in ax.get_xticklabels()][:50],
                "yticklabels": [t.get_text() for t in ax.get_yticklabels()][:50],
                "types_collections": [c.__class__.__name__ for c in ax.collections],
                "colorbar": hasattr(ax, "_colorbar") or ax.get_label() == "<colorbar>",
            }
        )
    titre = fig._suptitle.get_text() if getattr(fig, "_suptitle", None) else ""
    return {"titre": titre, "axes": axes}


def _collecter_figures() -> list[str]:
    images = []
    if plt.get_fignums():
        DERNIERES_FIGURES.clear()  # on garde les figures précédentes si la cellule n'en produit pas
    for num in plt.get_fignums():
        fig = plt.figure(num)
        try:
            DERNIERES_FIGURES.append(_decrire_figure(fig))  # décrite telle que le joueur l'a faite
            _mettre_au_style(fig)
            tampon = io.BytesIO()
            fig.savefig(tampon, format="png", dpi=144, bbox_inches="tight", pad_inches=0.15, facecolor="white")
            images.append(base64.b64encode(tampon.getvalue()).decode("ascii"))
        except Exception as exc:  # une figure mal construite ne doit pas tout bloquer
            DERNIERES_FIGURES.append({"titre": "", "axes": [], "erreur": str(exc)})
    plt.close("all")
    return images


def executer(code: str) -> dict:
    global NUMERO
    NUMERO += 1
    fichier = f"<cellule-{NUMERO}>"
    # pour que les traces d'erreur montrent le code des lignes de la cellule
    linecache.cache[fichier] = (len(code), None, code.splitlines(True), fichier)
    sorties = rendu.Sorties()
    debut = time.perf_counter()
    reponse: dict = {"ok": True, "stdout": "", "sorties": [], "resultat": None, "figures": [], "erreur": None}
    ancien_stdout, ancien_stderr, ancien_print = sys.stdout, sys.stderr, builtins.print
    sys.stdout = sys.stderr = sorties.flux
    builtins.print = sorties.print
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("default")
            warnings.showwarning = sorties.avertissement
            arbre = ast.parse(code, filename=fichier, mode="exec")
            derniere = None
            if arbre.body and isinstance(arbre.body[-1], ast.Expr):
                derniere = ast.Expression(arbre.body.pop().value)
            exec(compile(arbre, fichier, "exec"), ESPACE)
            if derniere is not None:
                valeur = eval(compile(derniere, fichier, "eval"), ESPACE)
                reponse["resultat"] = _rendu(valeur)
    except SyntaxError as exc:
        reponse["ok"] = False
        code_ligne = (exc.text or "").rstrip()
        reponse["erreur"] = {
            "type": type(exc).__name__,
            "titre": rendu.TITRES.get(type(exc).__name__, "Code mal écrit"),
            "message": exc.msg,
            "explication": rendu.expliquer_syntaxe(exc.msg),
            "lignes": [{"ligne": exc.lineno, "code": code_ligne.rstrip(), "colonne": exc.offset}],
            "objet": None, "suggestions": [], "colonnes": None, "df": None, "internes": 0,
            "bibliotheque": None,
            "trace": f"  Cellule, ligne {exc.lineno}\n    {code_ligne}",
            "ligne": exc.lineno,
        }
    except BaseException as exc:  # KeyboardInterrupt et SystemExit compris : le noyau survit
        reponse["ok"] = False
        pile = rendu.pile_joueur(exc, fichier)
        try:
            code_fautif = pile["lignes"][-1]["code"] if pile["lignes"] else ""
            explique = rendu.expliquer_erreur(exc, ESPACE, code_fautif)
        except Exception:  # une explication ratée ne doit pas masquer l'erreur
            explique = {"titre": type(exc).__name__, "explication": None}
        reponse["erreur"] = {
            **explique,
            "type": type(exc).__name__,
            "message": str(exc),
            "internes": pile["internes"],
            "lignes": pile["lignes"],
            "bibliotheque": pile["bibliotheque"],
            "trace": pile["trace"],
            "ligne": pile["lignes"][-1]["ligne"] if pile["lignes"] else None,
        }
    finally:
        sys.stdout, sys.stderr, builtins.print = ancien_stdout, ancien_stderr, ancien_print
    reponse["sorties"] = sorties.terminer()
    reponse["stdout"] = _tronquer(sorties.texte_brut())
    reponse["figures"] = _collecter_figures()
    reponse["duree"] = round(time.perf_counter() - debut, 3)
    return reponse


def _resume_variable(nom: str, valeur) -> dict:
    forme = getattr(valeur, "shape", None)
    try:
        forme = list(forme) if forme is not None else None
    except TypeError:
        forme = None
    if forme is None and isinstance(valeur, (list, tuple, dict, set)):
        forme = [len(valeur)]
    apercu = ""
    if isinstance(valeur, str):
        apercu = valeur[:300]
    elif isinstance(valeur, (int, float, bool)) or type(valeur).__name__.startswith(("float", "int")):
        apercu = repr(valeur)[:80]
    return {"nom": nom, "type": type(valeur).__name__, "forme": forme, "apercu": apercu}


def variables() -> list[dict]:
    import types

    res = []
    for nom, valeur in ESPACE.items():
        if nom.startswith("_") or isinstance(valeur, types.ModuleType):
            continue
        if callable(valeur) and getattr(valeur, "__module__", "__main__") != "__main__" and isinstance(
            valeur, (types.FunctionType, type, types.BuiltinFunctionType)
        ):
            continue  # fonctions et classes importées (train_test_split, Pipeline…)
        res.append(_resume_variable(nom, valeur))
    return res


def traiter(requete: dict) -> dict:
    op = requete.get("op")
    if op == "exec":
        return executer(requete["code"])
    if op == "get":
        nom = requete["nom"]
        if nom not in ESPACE:
            return {"ok": True, "absent": True}
        try:
            return {"ok": True, "absent": False, "valeur": _encoder(ESPACE[nom])}
        except Exception as exc:
            return {"ok": False, "erreur": f"la variable `{nom}` ne peut pas être transmise : {exc}"}
    if op == "set":
        for nom, texte in requete["valeurs"].items():
            ESPACE[nom] = _decoder(texte)
        return {"ok": True}
    if op == "eval":
        local = dict(ESPACE)
        for nom, texte in requete.get("injecter", {}).items():
            local[nom] = _decoder(texte)
        sortie = io.StringIO()
        ancien = sys.stdout
        sys.stdout = sortie
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                valeur = eval(requete["expr"], local)
            return {"ok": True, "valeur": _encoder(valeur)}
        except BaseException as exc:
            return {"ok": False, "erreur": f"{type(exc).__name__} : {exc}"}
        finally:
            sys.stdout = ancien
    if op == "vars":
        return {"ok": True, "variables": variables()}
    if op == "figures":
        return {"ok": True, "figures": list(DERNIERES_FIGURES)}
    return {"ok": False, "erreur": f"opération inconnue : {op}"}


def main() -> None:
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    _PROTO.write(json.dumps({"pret": True}) + "\n")
    _PROTO.flush()
    sys.stdin.reconfigure(encoding="utf-8")
    for ligne in sys.stdin:
        if not ligne.strip():
            continue
        requete = None
        try:
            requete = json.loads(ligne)
            reponse = traiter(requete)
        except Exception as exc:
            reponse = {"ok": False, "erreur": f"erreur interne du noyau : {exc}"}
        reponse["id"] = requete.get("id") if isinstance(requete, dict) else None
        _PROTO.write(json.dumps(reponse, ensure_ascii=False) + "\n")
        _PROTO.flush()


if __name__ == "__main__":
    main()
