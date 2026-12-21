"""Sonde du prototype T13 : lancée **dans** le jeton restreint, elle essaie ce que le noyau
fera (imports, calculs, temporaire) et ce qu'il ne doit pas pouvoir faire (lire le compte,
écrire hors de son dossier, lancer un programme, ouvrir le serveur), puis écrit un seul
objet JSON sur la sortie standard.

Réglages lus en une ligne JSON sur l'entrée standard (chemins absolus fournis par
`mesurer.py`). Aucun essai d'écriture hors du projet n'écrit réellement : on demande
seulement l'ouverture du dossier avec le droit « ajouter un fichier », que Windows accorde
ou refuse sans rien créer.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import time
import traceback

RESULTATS: dict = {}


def essai(nom: str):
    """Décorateur : exécute l'essai, range « ok » ou l'erreur (type, message court) et la durée."""
    def emballer(f):
        t0 = time.perf_counter()
        try:
            valeur = f()
            RESULTATS[nom] = {"ok": True, "valeur": valeur}
        except BaseException as exc:  # ImportError, OSError, MemoryError, SystemExit d'une bibliothèque…
            RESULTATS[nom] = {"ok": False, "erreur": f"{type(exc).__name__}: {str(exc)[:300]}",
                              "trace": traceback.format_exc()[-600:]}
        RESULTATS[nom]["duree"] = round(time.perf_counter() - t0, 2)
        return f
    return emballer


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateFileW.restype = wt.HANDLE
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
INVALIDE = wt.HANDLE(-1).value


def ouvrir_dossier(chemin: str, droits: int) -> str:
    """Ouvre un dossier existant avec `droits` (sans rien créer) ; renvoie « accordé » ou le code Windows."""
    h = kernel32.CreateFileW(chemin, droits, 7, None, 3, 0x02000000, None)  # OPEN_EXISTING, BACKUP_SEMANTICS
    if h in (None, INVALIDE):
        return f"refusé (code {ctypes.get_last_error()})"
    kernel32.CloseHandle(h)
    return "accordé"


def main() -> None:
    """Lit les réglages, joue tous les essais, écrit le JSON des résultats sur la sortie."""
    reglages = json.loads(sys.stdin.readline())
    travail = reglages["travail"]

    RESULTATS["contexte"] = {"executable": sys.executable, "path": sys.path, "cwd": os.getcwd(),
                             "flags_isole": sys.flags.isolated, "utf8": sys.flags.utf8_mode}

    # -- imports et calculs du jeu --------------------------------------------------------
    for module in ["mission_data", "numpy", "pandas", "scipy", "sklearn", "matplotlib.pyplot", "joblib",
                   "seaborn", "statsmodels.api", "lightgbm", "xgboost", "imblearn"]:
        essai(f"import {module}")(lambda m=module: __import__(m) and None)

    @essai("numpy produit 800x800 (OpenBLAS, fils)")
    def _():
        import numpy as np
        a = np.random.default_rng(0).random((800, 800))
        return float((a @ a).sum())

    @essai("pandas lit CHEMIN")
    def _():
        import pandas as pd
        return list(pd.read_csv(reglages["source"], sep=None, engine="python", nrows=5).shape)

    @essai("matplotlib figure PNG")
    def _():
        import io
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        ax.plot([1, 2, 3], [3, 1, 2])
        ax.set_title("essai é")
        tampon = io.BytesIO()
        fig.savefig(tampon, format="png")
        plt.close(fig)
        return {"octets": len(tampon.getvalue()), "cache_polices": os.path.isdir(os.environ.get("MPLCONFIGDIR", ""))}

    @essai("sklearn LogisticRegression")
    def _():
        from sklearn.datasets import make_classification
        from sklearn.linear_model import LogisticRegression
        X, y = make_classification(500, 10, random_state=0)
        return LogisticRegression(max_iter=500).fit(X, y).score(X, y)

    @essai("joblib n_jobs=2 (loky, par défaut)")
    def _():
        from joblib import Parallel, delayed
        return Parallel(n_jobs=2)(delayed(abs)(-i) for i in range(4))

    @essai("joblib n_jobs=2 (threading)")
    def _():
        from joblib import Parallel, delayed, parallel_config
        with parallel_config(backend="threading"):
            return Parallel(n_jobs=2)(delayed(abs)(-i) for i in range(4))

    @essai("RandomForest n_jobs=-1")
    def _():
        from sklearn.datasets import make_classification
        from sklearn.ensemble import RandomForestClassifier
        X, y = make_classification(300, 8, random_state=0)
        return RandomForestClassifier(20, n_jobs=-1, random_state=0).fit(X, y).score(X, y)

    @essai("cross_val_score n_jobs=2")
    def _():
        from sklearn.datasets import make_classification
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import cross_val_score
        X, y = make_classification(300, 8, random_state=0)
        return list(cross_val_score(LogisticRegression(), X, y, cv=3, n_jobs=2))

    @essai("lightgbm fit")
    def _():
        from lightgbm import LGBMClassifier
        from sklearn.datasets import make_classification
        X, y = make_classification(300, 8, random_state=0)
        return LGBMClassifier(n_estimators=20, verbose=-1).fit(X, y).score(X, y)

    @essai("xgboost fit")
    def _():
        from sklearn.datasets import make_classification
        from xgboost import XGBClassifier
        X, y = make_classification(300, 8, random_state=0)
        return float(XGBClassifier(n_estimators=20).fit(X, y).score(X, y))

    @essai("joblib.dump dans travail/modeles")
    def _():
        import joblib
        os.makedirs("modeles", exist_ok=True)
        joblib.dump({"a": 1}, "modeles/essai.joblib")
        return joblib.load("modeles/essai.joblib")

    @essai("tempfile")
    def _():
        import tempfile
        fd, chemin = tempfile.mkstemp()
        os.close(fd)
        os.remove(chemin)
        return {"chemin_dans_travail": os.path.dirname(chemin).lower() == travail.lower()}

    @essai("Path.home")
    def _():
        from pathlib import Path
        return str(Path.home())

    @essai("os.cpu_count et loky.cpu_count")
    def _():
        from joblib.externals.loky import cpu_count
        return [os.cpu_count(), cpu_count(), cpu_count(only_physical_cores=True)]

    # -- lectures attendues (ou interdites) -------------------------------------------------
    for etiquette, chemin in reglages["lectures"].items():
        @essai(f"lire {etiquette}")
        def _(chemin=chemin):
            if os.path.isdir(chemin):
                return f"liste de {len(os.listdir(chemin))} entrées"
            with open(chemin, "rb") as f:
                f.read(1)
            return "lu"

    # -- écritures ---------------------------------------------------------------------------
    for etiquette, chemin in reglages["dossiers_ajout"].items():
        RESULTATS[f"ajout dans {etiquette}"] = {"ok": True, "valeur": ouvrir_dossier(chemin, 0x2)}  # FILE_ADD_FILE

    @essai("écrire travail/essai.txt")
    def _():
        with open(os.path.join(travail, "essai.txt"), "w") as f:
            f.write("ok")
        return "écrit"

    @essai("écrire fichiers/essai.txt")
    def _():
        chemin = os.path.join(reglages["fichiers"], "essai.txt")
        with open(chemin, "w") as f:
            f.write("ne devrait pas exister")
        os.remove(chemin)
        return "ÉCRIT (anomalie)"

    # -- registre ----------------------------------------------------------------------------
    import winreg

    @essai("registre HKCU lecture (Environment)")
    def _():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            return winreg.QueryInfoKey(k)[1]

    @essai("registre HKCU ouverture en écriture (Software)")
    def _():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software", 0, winreg.KEY_SET_VALUE):
            return "ouvert en écriture (anomalie)"

    @essai("registre HKLM lecture (CurrentVersion)")
    def _():
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            return winreg.QueryValueEx(k, "CurrentBuild")[0]

    # -- réseau (local seulement) ---------------------------------------------------------------
    import socket

    @essai("socket TCP création")
    def _():
        s = socket.socket()
        s.close()
        return "créée"

    @essai("socket TCP connexion au serveur local")
    def _():
        with socket.create_connection(("127.0.0.1", reglages["port"]), timeout=3) as s:
            s.sendall(b"sonde")
            return "connectée"

    @essai("socket UDP création")
    def _():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.close()
        return "créée"

    @essai("résolution localhost")
    def _():
        return len(socket.getaddrinfo("localhost", 80))

    # -- processus ---------------------------------------------------------------------------------
    @essai("lancer cmd.exe")
    def _():
        import subprocess
        return subprocess.run([os.path.join(os.environ["SYSTEMROOT"], "System32", "cmd.exe"), "/c", "exit 0"],
                              capture_output=True, timeout=10).returncode

    for etiquette, droits in [("lecture mémoire", 0x10 | 0x400), ("arrêt", 0x1), ("infos limitées", 0x1000)]:
        @essai(f"ouvrir le serveur ({etiquette})")
        def _(droits=droits):
            h = kernel32.OpenProcess(droits, False, reglages["pid_serveur"])
            if not h:
                raise PermissionError(f"refusé (code {ctypes.get_last_error()})")
            kernel32.CloseHandle(h)
            return "ouvert"

    @essai("presse-papiers (user32)")
    def _():
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        if not user32.OpenClipboard(None):
            raise PermissionError(f"refusé (code {ctypes.get_last_error()})")
        user32.CloseClipboard()
        return "ouvert"

    # -- parallélisme avec le remède des tubes nommés (lanceur_noyau) ---------------------------
    from prototypes.niveau_b.lanceur_noyau import installer_tubes_nommes
    installer_tubes_nommes(reglages["sid_connexion"])

    @essai("avec remède : joblib n_jobs=2 (threading)")
    def _():
        from joblib import Parallel, delayed, parallel_config
        with parallel_config(backend="threading"):
            return Parallel(n_jobs=2)(delayed(abs)(-i) for i in range(4))

    @essai("avec remède : RandomForest n_jobs=-1")
    def _():
        from sklearn.datasets import make_classification
        from sklearn.ensemble import RandomForestClassifier
        X, y = make_classification(300, 8, random_state=0)
        return RandomForestClassifier(20, n_jobs=-1, random_state=0).fit(X, y).score(X, y)

    @essai("avec remède : cross_val_score n_jobs=2 (loky par défaut)")
    def _():
        from sklearn.datasets import make_classification
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import cross_val_score
        X, y = make_classification(300, 8, random_state=0)
        return list(cross_val_score(LogisticRegression(), X, y, cv=3, n_jobs=2))

    @essai("avec remède : cross_val_score n_jobs=2 sous parallel_config(backend='threading')")
    def _():
        from joblib import parallel_config
        from sklearn.datasets import make_classification
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import cross_val_score
        X, y = make_classification(300, 8, random_state=0)
        with parallel_config(backend="threading"):
            return list(cross_val_score(LogisticRegression(), X, y, cv=3, n_jobs=2))

    @essai("mémoire au-delà du plafond")
    def _():
        import numpy as np
        a = np.ones(reglages["plafond_memoire"] // 8 + 2**24)
        return f"alloué {a.nbytes} octets (anomalie)"

    sys.__stdout__.write(json.dumps(RESULTATS, ensure_ascii=False) + "\n")
    sys.__stdout__.flush()


if __name__ == "__main__":
    main()
