"""Point d'entrée du noyau confiné (prototype T13) : installe le remède des tubes nommés, puis
lance `mission_data.noyau_worker` comme programme principal.

Pourquoi : sous le jeton restreint, un tube nommé créé sans descripteur reçoit la DACL par
défaut du système de fichiers des tubes (écriture au seul compte, lecture à Tous), que le
contrôle des SID restreignants refuse au noyau lui-même. `multiprocessing.pool.ThreadPool`
(backend « threading » de joblib, forêts de scikit-learn avec `n_jobs≠1`) en crée un et
l'ouvre en écriture : sans remède, il lève `PermissionError`. Un descripteur ouvert aux SID
S-1-9 du jeu ne suffit pas (mesuré, voir le rapport) ; ouvert au SID de la session de
connexion, il suffit, et ce SID n'appartient qu'aux processus de cette session.
Le SID arrive par la variable `MISSION_DATA_SID_CONNEXION`, posée par le serveur.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import runpy

import _winapi

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateNamedPipeW.restype = wt.HANDLE
_kernel32.CreateNamedPipeW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD,
                                       ctypes.c_void_p]
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wt.LPCWSTR, wt.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
_INVALIDE = wt.HANDLE(-1).value


class _SA(ctypes.Structure):
    _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]


def installer_tubes_nommes(sid_connexion: str) -> None:
    """Remplace `_winapi.CreateNamedPipe` (seul créateur de tubes de `multiprocessing`) par le
    même appel muni du descripteur `D:(SY)(propriétaire)(SID de connexion)`."""
    sddl = f"D:(A;;GA;;;SY)(A;;GA;;;OW)(A;;GA;;;{sid_connexion})"

    def creer_tube(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, _sa_ignore):
        sd = ctypes.c_void_p()
        if not _advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(sd), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            sa = _SA(ctypes.sizeof(_SA), sd, False)
            h = _kernel32.CreateNamedPipeW(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai,
                                           ctypes.byref(sa))
            if h in (None, _INVALIDE):
                raise ctypes.WinError(ctypes.get_last_error())
            return h
        finally:
            _kernel32.LocalFree(sd)

    _winapi.CreateNamedPipe = creer_tube


if __name__ == "__main__":
    installer_tubes_nommes(os.environ["MISSION_DATA_SID_CONNEXION"])
    runpy.run_module("mission_data.noyau_worker", run_name="__main__", alter_sys=True)
