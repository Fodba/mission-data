"""Processus d'exécution du code du joueur (lancé par `noyau.Noyau`).

Protocole : une requête JSON par ligne sur l'entrée standard, une réponse JSON
par ligne sur un descripteur réservé (l'ancienne sortie standard). Tout ce que
le code du joueur ou une bibliothèque écrit sur la sortie standard est capturé
ou détourné vers la sortie d'erreur, pour ne jamais corrompre le protocole.

Opérations :
- exec    : exécute une cellule ; renvoie les sorties typées (voir `rendu.py`), la dernière valeur,
            les figures et l'erreur expliquée.
- get     : renvoie une variable du joueur dans le format d'échange sans pickle (`echange.encoder`), ou son
            refus nommé par sa classe (`refus`) si elle sort de la liste fermée : elle reste ici (R-NO-10, R-NO-11).
- set     : place une variable dans l'espace du joueur (valeur du serveur, emballée par pickle : voir `noyau.py`).
- eval    : évalue une expression avec accès aux variables du joueur
            et à des valeurs injectées (sans les ajouter à son espace) ; résultat transmis comme pour `get`.
- vars    : résumé des variables du joueur (nom, type, forme).
- figures : description des figures de la dernière exécution (pour vérifier un graphique).

Rien de ce qui part d'ici n'est cru par le serveur : il borne chaque ligne, décode les valeurs sans pickle,
construit lui-même le HTML des tableaux (le noyau n'envoie que leur grille) et vérifie chaque figure.
`traiter` et `_PROTO` gardent leur nom : les tests s'en servent pour simuler un noyau hostile depuis une cellule.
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

# Préambule du bac à sable (tubes nommés, processus refusés, journal des fichiers, joblib par fils, cache des
# polices), avant matplotlib et avant tout code du joueur : voir `preambule_noyau`.
from mission_data import preambule_noyau  # noqa: E402

preambule_noyau.installer()

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from mission_data import echange, rendu  # noqa: E402

ERREUR_CONNEXION_BLOQUEE = 10013
"""`WinError 10013` : connexion refusée par une règle du pare-feu (M-NO-15)."""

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


def _deballer(texte: str):
    """Valeur envoyée par le serveur (`noyau._emballer`) : le noyau peut la relire par pickle, elle vient du jeu."""
    return pickle.loads(base64.b64decode(texte))


def _transmettre(valeur) -> dict:
    """Réponse qui transmet `valeur` au serveur, ou qui la refuse en nommant sa classe (R-NO-10).

    Un refus porte aussi la variante de M-NO-06 à afficher et, pour une clé de dictionnaire refusée, cette clé
    (`echange.RefusEchange`)."""
    try:
        return {"ok": True, "absent": False, "valeur": echange.encoder(valeur)}
    except echange.RefusEchange as refus:
        return {"ok": False, "refus": refus.type_objet or type(valeur).__name__, "variante": refus.variante,
                "cle": refus.cle, "erreur": str(refus)}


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
    return rendu.decrire(valeur, avec_html=False)  # le serveur construit le HTML (R-SEC-23)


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
            DERNIERES_FIGURES.append({"titre": "", "axes": [], "erreur": type(exc).__name__})
    plt.close("all")
    return images


def _nature(exc):
    """Ce que le bac à sable a refusé : « processus », « ecriture », « lecture » ou « connexion », sinon `None`."""
    nature = preambule_noyau.nature_refus(exc)
    if nature is not None:
        return nature
    courante = exc
    for _ in range(8):  # chaîne de causes : `URLError` enveloppe l'`OSError` de la connexion refusée
        if courante is None:
            return None
        if getattr(courante, "winerror", None) == ERREUR_CONNEXION_BLOQUEE:
            return "connexion"
        raison = getattr(courante, "reason", None)
        courante = raison if isinstance(raison, BaseException) else (courante.__cause__ or courante.__context__)
    return None


def executer(code: str) -> dict:
    global NUMERO
    NUMERO += 1
    fichier = f"<cellule-{NUMERO}>"
    # pour que les traces d'erreur montrent le code des lignes de la cellule
    linecache.cache[fichier] = (len(code), None, code.splitlines(True), fichier)
    sorties = rendu.Sorties(avec_html=False)
    debut = time.perf_counter()
    reponse: dict = {"ok": True, "stdout": "", "sorties": [], "resultat": None, "figures": [], "erreur": None}
    ancien_stdout, ancien_stderr, ancien_print = sys.stdout, sys.stderr, builtins.print
    sys.stdout = sys.stderr = sorties.flux
    builtins.print = sorties.print
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always")  # chaque occurrence passe : `Sorties.avertissement` les regroupe (×n)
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
        message = exc.msg
        reponse["erreur"] = {
            **rendu.erreurs.syntaxe(message, rendu.expliquer_syntaxe(message), exc.lineno),
            "type": type(exc).__name__,
            "message": message,
            "lignes": [{"ligne": exc.lineno, "code": code_ligne.rstrip(), "colonne": exc.offset}],
            "internes": 0,
            "bibliotheque": None,
            "trace": f"  Cellule, ligne {exc.lineno}\n    {code_ligne}",
            "ligne": exc.lineno,
        }
    except BaseException as exc:  # KeyboardInterrupt et SystemExit compris : le noyau survit
        reponse["ok"] = False
        # nature du refus du bac à sable (processus, écriture, lecture, connexion) : choisit l'explication (R-ER-08)
        reponse["erreur"] = rendu.erreur_complete(exc, ESPACE, fichier, _nature(exc))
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
        return _transmettre(ESPACE[nom])
    if op == "set":
        for nom, texte in requete["valeurs"].items():
            ESPACE[nom] = _deballer(texte)
        return {"ok": True}
    if op == "eval":
        local = dict(ESPACE)
        for nom, texte in requete.get("injecter", {}).items():
            local[nom] = _deballer(texte)
        sortie = io.StringIO()
        ancien = sys.stdout
        sys.stdout = sortie
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                valeur = eval(requete["expr"], local)
        except BaseException as exc:
            # Le joueur a défini la fonction évaluée dans une cellule : sa pile atteint `<cellule-N>` (R-ER-17).
            detail = rendu.erreur_complete(exc, local, lambda nom: nom.startswith("<cellule-"), _nature(exc))
            return {"ok": False, "erreur": type(exc).__name__, "detail": detail}
        finally:
            sys.stdout = ancien
        return _transmettre(valeur)
    if op == "vars":
        return {"ok": True, "variables": variables()}
    if op == "figures":
        return {"ok": True, "figures": list(DERNIERES_FIGURES)}
    return {"ok": False, "erreur": f"opération inconnue : {op}"}


def main() -> None:
    _PROTO.write(json.dumps({"pret": True, "bureau": preambule_noyau.BUREAU}) + "\n")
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
            reponse = {"ok": False, "erreur": f"erreur interne du noyau ({type(exc).__name__})"}
        reponse["id"] = requete.get("id") if isinstance(requete, dict) else None
        _PROTO.write(json.dumps(reponse, ensure_ascii=False) + "\n")
        _PROTO.flush()


if __name__ == "__main__":
    main()
