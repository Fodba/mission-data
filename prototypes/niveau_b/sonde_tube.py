"""Sonde du prototype T13 : pourquoi un tube nommé créé par le noyau lui est-il refusé ?

`multiprocessing.pool.ThreadPool` (backend « threading » de joblib, forêts `n_jobs≠1`) crée
un tube nommé sans descripteur de sécurité puis l'ouvre en écriture : sous le jeton restreint,
l'ouverture échoue (WinError 5). La sonde lit la DACL réellement posée sur le tube, puis
essaie deux remèdes : un descripteur explicite à la création, et `ThreadPool` une fois
`multiprocessing.connection.Pipe` remplacé par une version qui passe ce descripteur.
Argument : SID à qui ouvrir le tube, séparés par des virgules. Sortie : une ligne JSON.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import sys

import _winapi

advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateNamedPipeW.restype = wt.HANDLE
kernel32.CreateNamedPipeW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD,
                                      ctypes.c_void_p]
kernel32.CreateFileW.restype = wt.HANDLE
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
advapi32.GetSecurityInfo.argtypes = [wt.HANDLE, ctypes.c_int, wt.DWORD] + [ctypes.POINTER(ctypes.c_void_p)] * 5
advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
    ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.POINTER(wt.LPWSTR), ctypes.c_void_p]
advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wt.LPCWSTR, wt.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
INVALIDE = wt.HANDLE(-1).value
TOUT = 0x1 | 0x4 | 0x10  # propriétaire, DACL, étiquette


class SA(ctypes.Structure):
    _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]


def sddl_de(handle) -> str:
    """Descripteur de sécurité d'un handle (SE_KERNEL_OBJECT) en SDDL."""
    sd = ctypes.c_void_p()
    nul = [ctypes.c_void_p() for _ in range(4)]
    code = advapi32.GetSecurityInfo(handle, 6, TOUT, *[ctypes.byref(n) for n in nul], ctypes.byref(sd))
    if code:
        return f"illisible (code {code})"
    texte = wt.LPWSTR()
    advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW(sd, 1, TOUT, ctypes.byref(texte), None)
    return texte.value


def essai_tube(nom: str, sddl: str | None) -> dict:
    """Crée un tube nommé (descripteur `sddl` ou celui par défaut) puis l'ouvre en écriture."""
    sa = None
    if sddl:
        sd = ctypes.c_void_p()
        if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(sd), None):
            return {"erreur": f"SDDL invalide (code {ctypes.get_last_error()})"}
        sa = SA(ctypes.sizeof(SA), sd, False)
    chemin = rf"\\.\pipe\essai-t13-{nom}"
    serveur = kernel32.CreateNamedPipeW(chemin, 0x1 | 0x40000000, 0, 1, 4096, 4096, 0,
                                        ctypes.byref(sa) if sa else None)  # entrée, FILE_FLAG_OVERLAPPED
    if serveur in (None, INVALIDE):
        return {"creation": f"refusée (code {ctypes.get_last_error()})"}
    res = {"creation": "ok", "descripteur": sddl_de(serveur)}
    client = kernel32.CreateFileW(chemin, 0x40000000, 0, None, 3, 0, None)  # GENERIC_WRITE, OPEN_EXISTING
    res["ouverture_ecriture"] = "refusée (code %d)" % ctypes.get_last_error() if client in (None, INVALIDE) else "ok"
    if client not in (None, INVALIDE):
        kernel32.CloseHandle(client)
    kernel32.CloseHandle(serveur)
    return res


def main() -> None:
    """Essaie le tube par défaut, le tube à descripteur explicite, puis `ThreadPool` sans et avec remède."""
    aces = "".join(f"(A;;GA;;;{s})" for s in sys.argv[1].split(","))
    res: dict = {}
    res["defaut"] = essai_tube("defaut", None)
    res["sa_explicite"] = essai_tube("explicite", f"D:(A;;GA;;;SY)(A;;GA;;;OW){aces}")

    # remède applicable au noyau : Pipe de multiprocessing avec ce descripteur
    from multiprocessing import connection
    from multiprocessing.pool import ThreadPool

    sddl = f"D:(A;;GA;;;SY)(A;;GA;;;OW){aces}"
    origine = _winapi.CreateNamedPipe

    def creer_tube(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, _sa):
        """Même appel, avec le descripteur explicite (le défaut n'ouvre l'écriture qu'au compte)."""
        sd = ctypes.c_void_p()
        advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(sd), None)
        sa = SA(ctypes.sizeof(SA), sd, False)
        h = kernel32.CreateNamedPipeW(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai,
                                      ctypes.byref(sa))
        if h in (None, INVALIDE):
            raise ctypes.WinError(ctypes.get_last_error())
        return h

    try:
        ThreadPool(2).close()
        res["threadpool_sans_remede"] = "ok"
    except OSError as exc:
        res["threadpool_sans_remede"] = f"{type(exc).__name__}: {exc}"
    _winapi.CreateNamedPipe = creer_tube
    try:
        with ThreadPool(2) as pool:
            res["threadpool_avec_remede"] = pool.map(abs, [-1, -2, -3])
        a, b = connection.Pipe(duplex=True)
        a.send("aller")
        res["pipe_duplex_avec_remede"] = b.recv()
    except OSError as exc:
        res["threadpool_avec_remede"] = f"{type(exc).__name__}: {exc}"
    finally:
        _winapi.CreateNamedPipe = origine
    sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
