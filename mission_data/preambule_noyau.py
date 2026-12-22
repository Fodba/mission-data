"""Préambule du noyau confiné, exécuté dans le noyau avant tout code du joueur (R-SEC-19, R-NO-09, R-NO-14).

`noyau_worker` appelle `installer()` en tête, avant d'importer matplotlib. Dans l'ordre :
1. dossiers du profil, du temporaire et des caches créés dans le dossier de travail (l'environnement les y pointe ;
   le serveur n'écrit rien dans `travail/`, R-SEC-24) ;
2. cache des polices de matplotlib copié depuis le dossier construit par le serveur (sinon ≈ 30 s au premier
   graphique de chaque partie) ;
3. remède des tubes nommés : sous le jeton restreint, un tube créé sans descripteur reçoit celui du système de
   fichiers des tubes (lecture à Tous et à l'anonyme), que le contrôle restreint refuse au noyau lui-même ;
   `multiprocessing.pool.ThreadPool` (backend « threading » de joblib, forêts `n_jobs≠1`) en crée un. Le descripteur
   posé (`MISSION_DATA_SDDL_TUBES`, fixé par le serveur) n'ouvre le tube qu'au système, au compte et au SID du noyau ;
4. `os.system` et `os.startfile` refusés par une `PermissionError` : la politique « aucun processus enfant » les
   fait échouer de toute façon, mais `os.system` ne lèverait rien (code d'échec seulement) ;
5. journal des opérations de fichier (crochet d'audit), pour dire au joueur si une `PermissionError` vient d'une
   lecture (M-NO-10) ou d'une écriture (M-NO-07) refusée par le bac à sable (`nature_refus`) ;
6. `joblib` réglé sur le backend « threading », hors de tout `with`, dans le fil qui exécutera les cellules (le
   réglage est propre à chaque fil, `menaces.md` §7 n° 14) : `n_jobs` calcule par fils.

Ce module est importé (jamais lancé) : `noyau_worker` et ce préambule partagent ainsi le même journal.
"""
from __future__ import annotations

import collections
import ctypes
import ctypes.wintypes as wt
import errno
import os
import shutil
import sys
from pathlib import Path

ERREUR_PROCESSUS_BLOQUE = 367
"""`ERROR_CHILD_PROCESS_BLOCKED` : création de processus refusée par la politique du noyau (R-SEC-19)."""
TEXTE_PROCESSUS = "le bac à sable refuse la création d'un processus"

_OPERATIONS: collections.deque = collections.deque(maxlen=16)
"""Dernières opérations de fichier du noyau : (chemin normalisé, « lecture » ou « ecriture »)."""
_EVENEMENTS_ECRITURE = {"os.remove", "os.rmdir", "os.mkdir", "os.rename", "os.chmod", "os.truncate", "os.link",
                        "os.symlink", "os.utime", "shutil.copyfile", "shutil.copymode", "shutil.copystat",
                        "shutil.move", "shutil.rmtree"}
_DRAPEAUX_ECRITURE = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


def _creer_dossiers() -> None:
    """Crée les dossiers que l'environnement du noyau désigne dans son dossier de travail."""
    for nom in ("TEMP", "APPDATA", "LOCALAPPDATA", "MPLCONFIGDIR"):
        if os.environ.get(nom):
            os.makedirs(os.environ[nom], exist_ok=True)


def _copier_polices() -> None:
    """Copie le cache des polices du serveur dans `MPLCONFIGDIR`, s'il diffère de celui du noyau (R-NO-14)."""
    source, cible = os.environ.get("MISSION_DATA_POLICES"), os.environ.get("MPLCONFIGDIR")
    if not source or not cible:
        return
    for cache in Path(source).glob("fontlist-v*.json"):
        copie = Path(cible) / cache.name
        if not copie.is_file() or copie.read_bytes() != cache.read_bytes():
            shutil.copyfile(cache, copie)


def _installer_tubes_nommes(sddl: str) -> None:
    """Remplace `_winapi.CreateNamedPipe` (seul créateur de tubes de `multiprocessing`) par le même appel muni du
    descripteur `sddl`."""
    import _winapi

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    creer = kernel32.CreateNamedPipeW
    creer.restype = wt.HANDLE
    creer.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_void_p]
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    convertir = advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convertir.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    invalide = wt.HANDLE(-1).value

    class _SA(ctypes.Structure):
        _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]

    def creer_tube(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, _sa_ignore):
        sd = ctypes.c_void_p()
        if not convertir(sddl, 1, ctypes.byref(sd), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            sa = _SA(ctypes.sizeof(_SA), sd, False)
            h = creer(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, ctypes.byref(sa))
            if h in (None, invalide):
                raise ctypes.WinError(ctypes.get_last_error())
            return h
        finally:
            kernel32.LocalFree(sd)

    _winapi.CreateNamedPipe = creer_tube


def refus_processus(*_args, **_kwargs):
    """Remplaçant de `os.system` et `os.startfile` : aucun programme ne se lance depuis le noyau (R-NO-09)."""
    raise PermissionError(errno.EACCES, TEXTE_PROCESSUS, None, ERREUR_PROCESSUS_BLOQUE)


def _chemin(valeur) -> str | None:
    """Chemin normalisé d'un argument d'audit (texte, octets ou objet chemin), None pour un descripteur."""
    try:
        if isinstance(valeur, int):
            return None
        texte = os.fsdecode(os.fspath(valeur))
        return os.path.normcase(os.path.abspath(texte))
    except (TypeError, ValueError):
        return None


def _journal(evenement: str, args: tuple) -> None:
    """Crochet d'audit : retient les dernières ouvertures et modifications de fichiers. Ne lève jamais."""
    try:
        if evenement == "open":
            chemin, mode, drapeaux = (tuple(args) + (None, None, 0))[:3]
            ecriture = any(c in mode for c in "wax+") if isinstance(mode, str) \
                else bool((drapeaux or 0) & _DRAPEAUX_ECRITURE)
            nature = "ecriture" if ecriture else "lecture"
        elif evenement in _EVENEMENTS_ECRITURE:
            nature = "ecriture"
        elif evenement in ("os.listdir", "os.scandir"):
            nature = "lecture"
        else:
            return
        for valeur in args[:2] if evenement in ("os.rename", "os.link", "os.symlink", "shutil.copyfile",
                                                 "shutil.move") else args[:1]:
            chemin = _chemin(valeur)
            if chemin:
                _OPERATIONS.append((chemin, nature))
    except Exception:  # un crochet d'audit qui lève casserait l'opération du joueur
        pass


def _chaine(exc: BaseException):
    """L'exception et ses causes (`__cause__`, `__context__`), sans boucle."""
    vues = set()
    while exc is not None and id(exc) not in vues and len(vues) < 20:
        vues.add(id(exc))
        yield exc
        exc = exc.__cause__ or exc.__context__


def nature_refus(exc: BaseException) -> str | None:
    """Ce que le bac à sable a refusé, d'après une erreur de cellule : « processus » (M-NO-05), « ecriture » (M-NO-07),
    « lecture » (M-NO-10), ou None si l'erreur ne vient pas du bac à sable.

    Une création de processus refusée porte `WinError 367`, éventuellement en cause d'une autre erreur (`loky`,
    `multiprocessing`). Une `PermissionError` sur un fichier prend la nature de la dernière opération du noyau sur ce
    chemin. Une `FileNotFoundError` sur un chemin absolu hors de la partie est une lecture hors des fichiers permis
    (R-NO-17) ; dans la partie, c'est une simple faute de nom."""
    for e in _chaine(exc):
        if getattr(e, "winerror", None) == ERREUR_PROCESSUS_BLOQUE or "WinError 367" in str(e):
            return "processus"
    for e in _chaine(exc):
        if not isinstance(e, OSError) or e.filename is None:
            continue
        chemin = _chemin(e.filename)
        nature = next((n for vu, n in reversed(_OPERATIONS) if vu == chemin), "lecture")
        if isinstance(e, PermissionError) or e.errno in (errno.EACCES, errno.EPERM):
            return nature
        if isinstance(e, FileNotFoundError) and chemin and os.path.isabs(os.fsdecode(os.fspath(e.filename))):
            partie = os.path.normcase(os.path.dirname(os.getcwd()))
            if not (chemin == partie or chemin.startswith(partie.rstrip("\\/") + os.sep)):
                return nature
    return None


def _regler_joblib() -> None:
    """`n_jobs` par fils dans le fil des cellules : `parallel_config` hors `with` règle le fil courant seulement.

    `import joblib` pose `KMP_INIT_AT_FORK` dans `os.environ` (joblib/__init__.py, réglage d'OpenMP pour `fork`, sans
    objet sous Windows) : retirée aussitôt, pour que l'environnement du noyau reste la liste fermée de R-SEC-21."""
    avant = "KMP_INIT_AT_FORK" in os.environ
    import joblib
    if not avant:
        os.environ.pop("KMP_INIT_AT_FORK", None)
    joblib.parallel_config(backend="threading")


BUREAU: str | None = None
"""« station\\bureau » du fil principal, lu par `installer` avant tout le reste ; annoncé au serveur dans le message
« prêt », qui le compare à celui qu'il a créé pour ce noyau (R-SEC-17, R-SEC-20 c)."""


def bureau_courant() -> str | None:
    """Station de fenêtres et bureau du fil courant (`GetUserObjectInformationW`, nom de l'objet), ou None."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetProcessWindowStation.restype = ctypes.c_void_p
    user32.GetThreadDesktop.restype = ctypes.c_void_p
    user32.GetThreadDesktop.argtypes = [wt.DWORD]
    user32.GetUserObjectInformationW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wt.DWORD,
                                                 ctypes.c_void_p]

    def nom(h) -> str | None:
        tampon = ctypes.create_unicode_buffer(256)
        if not h or not user32.GetUserObjectInformationW(h, 2, tampon, ctypes.sizeof(tampon), None):  # UOI_NAME
            return None
        return tampon.value

    station = nom(user32.GetProcessWindowStation())
    bureau = nom(user32.GetThreadDesktop(ctypes.windll.kernel32.GetCurrentThreadId()))
    return f"{station}\\{bureau}" if station and bureau else None


def installer() -> None:
    """Met en place le préambule du noyau confiné (voir la docstring du module), dans le fil principal."""
    global BUREAU
    BUREAU = bureau_courant()
    _creer_dossiers()
    _copier_polices()
    _installer_tubes_nommes(os.environ["MISSION_DATA_SDDL_TUBES"])
    os.system = refus_processus
    os.startfile = refus_processus
    sys.addaudithook(_journal)
    _regler_joblib()
