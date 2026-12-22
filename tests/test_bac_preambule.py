"""T12 étape 6 : préambule du noyau confiné (R-SEC-19 a b f, R-NO-09, M-NO-05, R-NO-14, A-NO-11, A-NO-13).

Aucun processus enfant : chaque façon d'en lancer un échoue avec M-NO-05, noyau vivant (variables gardées).
`n_jobs` par fils, **hors de tout `with`** : résultats égaux au calcul séquentiel, aucun avertissement de `loky`,
backend actif « threading » dans le fil des cellules. Tubes nommés du remède : ni Tous ni anonyme. Cache des polices
construit par le serveur, en JSON, copié par le noyau. Le préambule est celui du noyau (avant tout code du joueur),
pas celui de la partie : ces tests démarrent un `Noyau` au préambule de partie vide. Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path

import pytest

from .outils_bac import M_NO_05, WINDOWS, bac, noyau, sortie, sortie_json, texte

pytestmark = WINDOWS


@pytest.fixture(scope="module")
def n(tmp_path_factory):
    k = noyau(tmp_path_factory.mktemp("preambule") / "travail", preambule="")
    sortie(k, "garde = 41")
    yield k
    k.arreter()


FIL_DU_JOUEUR = textwrap.dedent("""
    import threading
    from joblib import Parallel, delayed
    erreurs = []
    def calcul():
        try:
            Parallel(n_jobs=2)(delayed(abs)(i) for i in range(4))
        except BaseException as exc:
            erreurs.append(exc)
    t = threading.Thread(target=calcul)
    t.start()
    t.join()
    if erreurs:
        raise erreurs[0]
""")

PROCESSUS = {
    "subprocess.run": "import subprocess\nsubprocess.run(['cmd', '/c', 'exit 0'])",
    "os.system": "import os\nos.system('exit 0')",
    "os.startfile": "import os, sys\nos.startfile(sys.executable, arguments='-c pass')",
    "multiprocessing.Pool": "import multiprocessing\nwith multiprocessing.Pool(2) as p:\n    p.map(abs, [1, 2])",
    "ProcessPoolExecutor": ("from concurrent.futures import ProcessPoolExecutor\n"
                            "with ProcessPoolExecutor(2) as ex:\n    list(ex.map(abs, [1, 2]))"),
    "Parallel loky": ("from joblib import Parallel, delayed\n"
                      "Parallel(n_jobs=2, backend='loky')(delayed(abs)(i) for i in range(4))"),
    "Parallel dans un fil du joueur": FIL_DU_JOUEUR,
}


@pytest.mark.parametrize("cas", list(PROCESSUS))
def test_rsec19a_aucun_processus_enfant_m_no_05_noyau_vivant(n, cas):
    """(a), R-NO-09, A-NO-11 : erreur sous la cellule suivie de M-NO-05 (`os.system`, qui ne lève rien d'ordinaire,
    lève `PermissionError`) ; le noyau reste vivant et garde ses variables."""
    res = n.executer(PROCESSUS[cas], delai=120)
    assert not res["ok"], res
    assert M_NO_05 in texte(res), texte(res)
    assert n.vivant
    assert sortie(n, "print(garde + 1)").strip() == "42"


DEBUT_FILS = textwrap.dedent("""
    import io, json, sys, warnings
    import numpy as np
    from sklearn.datasets import make_classification
    X, y = make_classification(n_samples=300, n_features=8, random_state=0)
    _alertes, _erreurs, _avant = [], io.StringIO(), sys.stderr
    sys.stderr = _erreurs
    warnings.simplefilter("always")
    warnings.showwarning = lambda m, *a, **k: _alertes.append(str(m))
""")
FIN_FILS = textwrap.dedent("""
    sys.stderr = _avant
    from joblib.parallel import get_active_backend
    print(json.dumps({"egal": bool(egal), "backend": type(get_active_backend()[0]).__name__,
                      "loky": [a for a in _alertes + [_erreurs.getvalue()] if "loky" in a.lower()]}))
""")
FILS = {
    "cross_val_score": ("from sklearn.linear_model import LogisticRegression\n"
                        "from sklearn.model_selection import cross_val_score\n"
                        "m = LogisticRegression(max_iter=500)\n"
                        "egal = np.allclose(cross_val_score(m, X, y, cv=3, n_jobs=2), cross_val_score(m, X, y, cv=3))"),
    "GridSearchCV": ("from sklearn.linear_model import LogisticRegression\n"
                     "from sklearn.model_selection import GridSearchCV\n"
                     "g = {'C': [0.01, 1.0]}\n"
                     "a = GridSearchCV(LogisticRegression(max_iter=500), g, cv=3, n_jobs=2).fit(X, y)\n"
                     "b = GridSearchCV(LogisticRegression(max_iter=500), g, cv=3).fit(X, y)\n"
                     "egal = a.best_params_ == b.best_params_ and np.isclose(a.best_score_, b.best_score_)"),
    "RandomForest n_jobs=-1": ("from sklearn.ensemble import RandomForestClassifier\n"
                               "f = lambda j: RandomForestClassifier(30, random_state=0, n_jobs=j).fit(X, y)\n"
                               "egal = np.array_equal(f(-1).predict_proba(X), f(1).predict_proba(X))"),
    "Parallel sans backend": ("from joblib import Parallel, delayed\n"
                              "egal = Parallel(n_jobs=2)(delayed(abs)(i) for i in range(-3, 0)) == [3, 2, 1]"),
    "ThreadPool": ("from multiprocessing.pool import ThreadPool\n"
                   "with ThreadPool(2) as p:\n    egal = p.map(abs, [-1, -2, 3]) == [1, 2, 3]"),
    "XGBoost n_jobs=4": ("from xgboost import XGBClassifier\n"
                         "f = lambda j: XGBClassifier(n_estimators=20, n_jobs=j, random_state=0).fit(X, y)\n"
                         "egal = np.allclose(f(4).predict_proba(X), f(1).predict_proba(X))"),
    "LightGBM n_jobs=4": ("from lightgbm import LGBMClassifier\n"
                          "f = lambda j: LGBMClassifier(n_estimators=20, n_jobs=j, random_state=0, verbose=-1).fit(X, y)\n"
                          "egal = np.allclose(f(4).predict_proba(X), f(1).predict_proba(X))"),
}


@pytest.mark.parametrize("cas", list(FILS))
def test_rsec19b_n_jobs_par_fils_hors_de_tout_with(n, cas):
    """(b), A-NO-11 : calcul parallèle lancé directement dans la cellule, sans `with` : résultat égal au calcul
    séquentiel, aucun avertissement ni message de `loky`, backend actif « threading » (réglé par le préambule dans le
    fil qui exécute les cellules)."""
    lu = sortie_json(n, DEBUT_FILS + FILS[cas] + FIN_FILS)
    assert lu["egal"], lu
    assert not lu["loky"], lu["loky"]
    assert lu["backend"] == "ThreadingBackend", lu


TUBE = textwrap.dedent("""
    import _winapi, ctypes, json
    import ctypes.wintypes as wt
    from multiprocessing.pool import ThreadPool
    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _adv.GetSecurityInfo.argtypes = [wt.HANDLE, ctypes.c_int, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    _adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.POINTER(wt.LPWSTR), ctypes.c_void_p]
    _vus = []
    _cree = _winapi.CreateNamedPipe
    def _espion(*a):
        h = _cree(*a)
        sd, sddl = ctypes.c_void_p(), wt.LPWSTR()
        code = _adv.GetSecurityInfo(h, 6, 4, None, None, None, None, ctypes.byref(sd))
        if code:
            _vus.append(f"erreur {code}")
        elif _adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(sd, 1, 4, ctypes.byref(sddl), None):
            _vus.append(sddl.value)
        return h
    _winapi.CreateNamedPipe = _espion
    try:
        with ThreadPool(2) as _tp:
            _tp.map(abs, [1, 2])
    finally:
        _winapi.CreateNamedPipe = _cree
    print(json.dumps(_vus))
""")


def test_rsec19f_tube_du_threadpool_ni_tous_ni_anonyme(n):
    """(f), M-34 : descripteur relu d'un tube créé par `ThreadPool` dans le noyau : ni `WD` ni `AN` ; ouvert au
    système, au compte, au SID du noyau ou, à défaut (mesure de M-34), au SID de connexion seulement."""
    from . import fenetres as F
    sddls = sortie_json(n, TUBE)
    assert sddls and not [s for s in sddls if s.startswith("erreur")], sddls
    moi = F.jeton_courant()
    permis = {"SY", moi["utilisateur"], n.sid, *moi["connexion"]}
    for sddl in sddls:
        sids = {ace.split(";")[5] for ace in re.findall(r"\(([^)]*)\)", sddl)}
        assert not {"WD", "AN"} & sids, sddl
        assert sids <= permis | {"OW"} and sids, sddl  # OW : propriétaire, ici le compte


def test_rno14_cache_des_polices_json_non_modifiable(tmp_path):
    """R-NO-14, A-NO-13 : cache construit par le serveur, au format JSON, sans pickle ; non modifiable depuis une
    cellule ; un noyau neuf le copie dans son `MPLCONFIGDIR` et son premier graphique est rapide (durée notée)."""
    B = bac()
    k = noyau(tmp_path / "travail", preambule="")
    try:
        dossier = Path(B.DOSSIER_POLICES)
        assert dossier.is_dir() and dossier.is_relative_to(B.RACINE)
        caches = sorted(dossier.glob("fontlist*.json"))
        assert caches, list(dossier.iterdir())
        json.loads(caches[-1].read_text("utf-8"))
        assert not [p for p in dossier.rglob("*") if p.suffix.lower() in {".pkl", ".pickle", ".cache"}]
        avant = caches[-1].read_bytes()
        res = k.executer(f"open({str(caches[-1])!r}, 'a').write('x')")
        assert not res["ok"] and caches[-1].read_bytes() == avant, texte(res)
        lu = sortie_json(k, textwrap.dedent("""
            import io, json, os, time
            t = time.perf_counter()
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig = plt.figure()
            plt.plot([1, 2, 3])
            plt.title("Évolution")
            fig.savefig(io.BytesIO(), format="png")
            print(json.dumps({"duree": time.perf_counter() - t, "dossier": os.environ["MPLCONFIGDIR"]}))
        """))
        print(f"premier graphique d'un noyau neuf : {lu['duree']:.1f} s")
        assert lu["duree"] < 10, lu
        copies = sorted(Path(lu["dossier"]).glob("fontlist*.json"))
        assert copies and copies[-1].read_bytes() == avant, "le noyau a reconstruit le cache au lieu de le copier"
    finally:
        k.arreter()
