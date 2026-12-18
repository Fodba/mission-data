"""Processus d'exécution du code du joueur (lancé par `noyau.Noyau`).

Protocole : une requête JSON par ligne sur l'entrée standard, une réponse JSON
par ligne sur un descripteur réservé (l'ancienne sortie standard). Tout ce que
le code du joueur ou une bibliothèque écrit sur la sortie standard est capturé
ou détourné vers la sortie d'erreur, pour ne jamais corrompre le protocole.

Opérations :
- exec    : exécute une cellule ; renvoie sortie, dernière valeur, figures, erreur.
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
import io
import json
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
    if valeur is None:
        return None
    try:
        import pandas as pd

        if isinstance(valeur, pd.DataFrame):
            html = valeur.to_html(max_rows=40, max_cols=30, border=0, classes="tableau-df")
            return {"type": "html", "contenu": html, "forme": list(valeur.shape)}
        if isinstance(valeur, pd.Series):
            html = valeur.to_frame().to_html(max_rows=40, border=0, classes="tableau-df")
            return {"type": "html", "contenu": html, "forme": [len(valeur)]}
    except Exception:  # pandas absent ou rendu impossible : repli sur repr
        pass
    from matplotlib.artist import Artist

    if isinstance(valeur, Artist) or (
        isinstance(valeur, (list, tuple)) and valeur and all(isinstance(v, Artist) for v in valeur)
    ):
        return None  # comme Jupyter avec `;` : la figure suffit
    try:
        texte = repr(valeur)
    except Exception as exc:
        texte = f"<repr impossible : {exc}>"
    return {"type": "texte", "contenu": _tronquer(texte)}


def _decrire_figure(fig) -> dict:
    """Résumé structurel d'une figure, utilisé pour vérifier les graphiques demandés."""
    axes = []
    for ax in fig.get_axes():
        if not ax.get_visible():
            continue
        legende = ax.get_legend()
        axes.append(
            {
                "titre": ax.get_title(),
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
            DERNIERES_FIGURES.append(_decrire_figure(fig))
            tampon = io.BytesIO()
            fig.savefig(tampon, format="png", dpi=110, bbox_inches="tight", facecolor="white")
            images.append(base64.b64encode(tampon.getvalue()).decode("ascii"))
        except Exception as exc:  # une figure mal construite ne doit pas tout bloquer
            DERNIERES_FIGURES.append({"titre": "", "axes": [], "erreur": str(exc)})
    plt.close("all")
    return images


def _trace_joueur(exc: BaseException, fichier: str) -> str:
    """Trace d'erreur limitée aux lignes du joueur, sans les frames du noyau."""
    pile = traceback.extract_tb(exc.__traceback__)
    pile = [f for f in pile if not f.filename.endswith("noyau_worker.py")]
    lignes = []
    for f in pile:
        if f.filename == fichier:
            lignes.append(f"  Cellule, ligne {f.lineno}\n    {f.line or ''}")
        else:
            lignes.append(f"  {os.path.basename(f.filename)}, ligne {f.lineno}, dans {f.name}")
    if len(lignes) > 6:
        lignes = lignes[:2] + ["  …"] + lignes[-3:]
    return "\n".join(lignes)


def executer(code: str) -> dict:
    global NUMERO
    NUMERO += 1
    fichier = f"<cellule-{NUMERO}>"
    sortie = io.StringIO()
    debut = time.perf_counter()
    reponse: dict = {"ok": True, "stdout": "", "resultat": None, "figures": [], "erreur": None}
    ancien_stdout, ancien_stderr = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = sortie
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("default")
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
        reponse["erreur"] = {
            "type": "SyntaxError",
            "message": exc.msg,
            "trace": f"  Cellule, ligne {exc.lineno}\n    {(exc.text or '').rstrip()}",
            "ligne": exc.lineno,
        }
    except BaseException as exc:  # KeyboardInterrupt et SystemExit compris : le noyau survit
        reponse["ok"] = False
        ligne = None
        for f in traceback.extract_tb(exc.__traceback__):
            if f.filename == fichier:
                ligne = f.lineno
        reponse["erreur"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "trace": _trace_joueur(exc, fichier),
            "ligne": ligne,
        }
    finally:
        sys.stdout, sys.stderr = ancien_stdout, ancien_stderr
    reponse["stdout"] = _tronquer(sortie.getvalue())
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
    if isinstance(valeur, (int, float, bool, str)) or type(valeur).__name__.startswith(("float", "int")):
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
