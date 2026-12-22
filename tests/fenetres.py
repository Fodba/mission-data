"""Lectures Windows faites par les tests du bac à sable (T12), indépendamment du code testé.

Les tests ne croient pas ce que `mission_data.confinement` dit de lui-même : ils relisent sur le système les droits
des dossiers, le jeton et le job du processus réel, avec leurs propres appels (`ctypes` sur `advapi32`, `kernel32`).
Validé contre le prototype T13 (`prototypes/niveau_b/confinement.py`) avant d'écrire les tests.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys

if sys.platform != "win32":  # le module n'est importé que par des tests marqués « Windows seulement »
    raise ImportError("tests.fenetres : Windows seulement")

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
PV, PPV = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)


def _sig(dll, nom, res, *args):
    f = getattr(dll, nom)
    f.restype, f.argtypes = res, list(args)
    return f


_GetNamedSecurityInfoW = _sig(_advapi32, "GetNamedSecurityInfoW", wt.DWORD, wt.LPCWSTR, ctypes.c_int, wt.DWORD,
                              PPV, PPV, PPV, PPV, PPV)
_SetNamedSecurityInfoW = _sig(_advapi32, "SetNamedSecurityInfoW", wt.DWORD, wt.LPWSTR, ctypes.c_int, wt.DWORD,
                              PV, PV, PV, PV)
_GetAclInformation = _sig(_advapi32, "GetAclInformation", wt.BOOL, PV, PV, wt.DWORD, ctypes.c_int)
_GetAce = _sig(_advapi32, "GetAce", wt.BOOL, PV, wt.DWORD, PPV)
_ConvertSidToStringSidW = _sig(_advapi32, "ConvertSidToStringSidW", wt.BOOL, PV, ctypes.POINTER(wt.LPWSTR))
_ConvertSddl = _sig(_advapi32, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wt.BOOL, wt.LPCWSTR,
                    wt.DWORD, PPV, PV)
_GetSecurityDescriptorDacl = _sig(_advapi32, "GetSecurityDescriptorDacl", wt.BOOL, PV, ctypes.POINTER(wt.BOOL),
                                  PPV, ctypes.POINTER(wt.BOOL))
_OpenProcessToken = _sig(_advapi32, "OpenProcessToken", wt.BOOL, wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE))
_GetTokenInformation = _sig(_advapi32, "GetTokenInformation", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD,
                            ctypes.POINTER(wt.DWORD))
_GetSidSubAuthorityCount = _sig(_advapi32, "GetSidSubAuthorityCount", ctypes.POINTER(ctypes.c_ubyte), PV)
_GetSidSubAuthority = _sig(_advapi32, "GetSidSubAuthority", ctypes.POINTER(wt.DWORD), PV, wt.DWORD)
_LookupPrivilegeNameW = _sig(_advapi32, "LookupPrivilegeNameW", wt.BOOL, wt.LPCWSTR, PV, wt.LPWSTR,
                             ctypes.POINTER(wt.DWORD))
_LocalFree = _sig(_kernel32, "LocalFree", PV, PV)
_CloseHandle = _sig(_kernel32, "CloseHandle", wt.BOOL, wt.HANDLE)
_OpenProcess = _sig(_kernel32, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
_GetCurrentProcess = _sig(_kernel32, "GetCurrentProcess", wt.HANDLE)
_IsProcessInJob = _sig(_kernel32, "IsProcessInJob", wt.BOOL, wt.HANDLE, wt.HANDLE, ctypes.POINTER(wt.BOOL))
_GetProcessMitigationPolicy = _sig(_kernel32, "GetProcessMitigationPolicy", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                   ctypes.c_size_t)
_QueryFullProcessImageNameW = _sig(_kernel32, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR,
                                   ctypes.POINTER(wt.DWORD))
_WaitForSingleObject = _sig(_kernel32, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
_QueryInformationJobObject = _sig(_kernel32, "QueryInformationJobObject", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                  wt.DWORD, ctypes.POINTER(wt.DWORD))

SE_FILE_OBJECT = 1
DACL_SECURITY_INFORMATION, LABEL_SECURITY_INFORMATION = 0x4, 0x10
PROTECTED_DACL_SECURITY_INFORMATION = 0x80000000
ACL_SIZE_INFORMATION = 2
ACCES_PERMIS, ACCES_REFUSE, ETIQUETTE = 0x0, 0x1, 0x11
"""Types d'ACE lus (ACCESS_ALLOWED, ACCESS_DENIED, SYSTEM_MANDATORY_LABEL)."""
OI, CI, NP, IO, HERITEE = 0x1, 0x2, 0x4, 0x8, 0x10
"""Drapeaux d'ACE : héritée par les fichiers, par les dossiers, sans propagation, héritage seul, ACE héritée."""
LECTURE = 0x1200A9
MODIFICATION = 0x1301BF
LISTE = 0x1000A1
"""Masques attendus (menaces.md §9, prototype T13) : lecture et exécution, « Modifier », lister seulement."""
ECRITURES = 0x2 | 0x4 | 0x10 | 0x40 | 0x100 | 0x10000 | 0x40000 | 0x80000 | 0x10000000 | 0x40000000
"""Droits qui permettent d'écrire, de supprimer ou de changer les droits (fichier, dossier, génériques)."""

TokenPrivileges, TokenRestrictedSids, TokenIntegrityLevel, TokenLogonSid, TokenUser = 3, 11, 25, 28, 1
PROCESS_QUERY_INFORMATION, PROCESS_QUERY_LIMITED_INFORMATION, SYNCHRONIZE = 0x400, 0x1000, 0x100000
ProcessChildProcessPolicy = 13
JobObjectBasicUIRestrictions, JobObjectExtendedLimitInformation = 4, 9
JOB_LIMIT_ACTIVE_PROCESS, JOB_LIMIT_PROCESS_MEMORY = 0x8, 0x100
JOB_LIMIT_BREAKAWAY_OK, JOB_LIMIT_SILENT_BREAKAWAY_OK, JOB_LIMIT_KILL_ON_JOB_CLOSE = 0x800, 0x1000, 0x2000


class _ACL_SIZE(ctypes.Structure):
    _fields_ = [("AceCount", wt.DWORD), ("AclBytesInUse", wt.DWORD), ("AclBytesFree", wt.DWORD)]


class _ACE(ctypes.Structure):
    _fields_ = [("AceType", ctypes.c_ubyte), ("AceFlags", ctypes.c_ubyte), ("AceSize", wt.WORD), ("Mask", wt.DWORD)]


class _SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", PV), ("Attributes", wt.DWORD)]


class _LUID(ctypes.Structure):
    _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]


class _LUID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Luid", _LUID), ("Attributes", wt.DWORD)]


class _BASIC(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]


class _EXTENDED(ctypes.Structure):
    _fields_ = [("Basic", _BASIC), ("Io", ctypes.c_ulonglong * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


def _erreur(appel: str, code: int | None = None) -> OSError:
    code = ctypes.get_last_error() if code is None else code
    return OSError(code, f"{appel} : code {code}")


def _sid_texte(ptr) -> str:
    texte = wt.LPWSTR()
    if not _ConvertSidToStringSidW(ptr, ctypes.byref(texte)):
        raise _erreur("ConvertSidToStringSid")
    try:
        return texte.value
    finally:
        _LocalFree(texte)


# -- droits des fichiers ---------------------------------------------------------------------------
def aces(chemin, etiquette: bool = False) -> list[dict]:
    """ACE de la DACL de `chemin` (ou de son étiquette d'intégrité si `etiquette`), dans l'ordre.

    Chaque ACE : `type` (0 permise, 1 refusée, 0x11 étiquette), `drapeaux` (OI, CI, NP, IO, HERITEE), `masque`,
    `sid` (texte). DACL nulle : liste vide (le cas ne se présente pas sur NTFS).
    """
    info = LABEL_SECURITY_INFORMATION if etiquette else DACL_SECURITY_INFORMATION
    acl, sd = ctypes.c_void_p(), ctypes.c_void_p()
    dacl_p, sacl_p = (None, ctypes.byref(acl)) if etiquette else (ctypes.byref(acl), None)
    code = _GetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT, info, None, None, dacl_p, sacl_p, ctypes.byref(sd))
    if code:
        raise _erreur(f"GetNamedSecurityInfo({chemin})", code)
    try:
        if not acl.value:
            return []
        taille = _ACL_SIZE()
        if not _GetAclInformation(acl, ctypes.byref(taille), ctypes.sizeof(taille), ACL_SIZE_INFORMATION):
            raise _erreur("GetAclInformation")
        res = []
        for i in range(taille.AceCount):
            p = ctypes.c_void_p()
            if not _GetAce(acl, i, ctypes.byref(p)):
                raise _erreur("GetAce")
            ace = _ACE.from_address(p.value)
            sid = _sid_texte(p.value + 8) if ace.AceType in (ACCES_PERMIS, ACCES_REFUSE, ETIQUETTE) else None
            res.append({"type": ace.AceType, "drapeaux": ace.AceFlags, "masque": ace.Mask, "sid": sid})
        return res
    finally:
        _LocalFree(sd)


def aces_de(chemin, sid: str) -> list[dict]:
    """ACE de la DACL de `chemin` qui citent `sid`."""
    return [a for a in aces(chemin) if a["sid"] == sid]


def sids_jeu(chemin) -> set[str]:
    """SID du jeu (`S-1-9-…`, SID commun et SID de noyau) cités par la DACL de `chemin`."""
    return {a["sid"] for a in aces(chemin) if a["sid"] and a["sid"].startswith("S-1-9-")}


def poser_dacl(chemin, sddl: str) -> None:
    """Remplace la DACL de `chemin` par celle de `sddl` (« D:P(…) »), protégée : sans héritage du parent."""
    sd, dacl = ctypes.c_void_p(), ctypes.c_void_p()
    present, defaut = wt.BOOL(), wt.BOOL()
    if not _ConvertSddl(sddl, 1, ctypes.byref(sd), None):
        raise _erreur("ConvertStringSecurityDescriptor")
    try:
        if not _GetSecurityDescriptorDacl(sd, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaut)):
            raise _erreur("GetSecurityDescriptorDacl")
        code = _SetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT,
                                      DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION,
                                      None, None, dacl, None)
        if code:
            raise _erreur(f"SetNamedSecurityInfo({chemin})", code)
    finally:
        _LocalFree(sd)


# -- jeton et processus ------------------------------------------------------------------------------
def _info_jeton(jeton, classe: int):
    taille = wt.DWORD()
    _GetTokenInformation(jeton, classe, None, 0, ctypes.byref(taille))
    tampon = ctypes.create_string_buffer(taille.value)
    if not _GetTokenInformation(jeton, classe, tampon, taille, ctypes.byref(taille)):
        raise _erreur(f"GetTokenInformation({classe})")
    return tampon


def _groupes(tampon) -> list[str]:
    nombre = ctypes.cast(tampon, ctypes.POINTER(wt.DWORD))[0]
    tableau = (_SID_AND_ATTRIBUTES * nombre).from_buffer(tampon, ctypes.sizeof(ctypes.c_void_p))
    return [_sid_texte(g.Sid) for g in tableau]


def _ouvrir(pid: int, droits: int):
    h = _OpenProcess(droits, False, pid)
    if not h:
        raise _erreur(f"OpenProcess({pid})")
    return h


def _jeton_de(h) -> dict:
    jeton = wt.HANDLE()
    if not _OpenProcessToken(h, 0x8, ctypes.byref(jeton)):  # TOKEN_QUERY
        raise _erreur("OpenProcessToken")
    try:
        etiquette = _SID_AND_ATTRIBUTES.from_buffer(_info_jeton(jeton, TokenIntegrityLevel))
        n = _GetSidSubAuthorityCount(etiquette.Sid)[0]
        integrite = _GetSidSubAuthority(etiquette.Sid, n - 1)[0]
        restreignants = _groupes(_info_jeton(jeton, TokenRestrictedSids))
        tampon = _info_jeton(jeton, TokenPrivileges)
        nombre = ctypes.cast(tampon, ctypes.POINTER(wt.DWORD))[0]
        privileges = []
        for p in (_LUID_AND_ATTRIBUTES * nombre).from_buffer(tampon, 4):
            luid = _LUID(p.Luid.LowPart, p.Luid.HighPart)
            taille = wt.DWORD(64)
            nom = ctypes.create_unicode_buffer(64)
            if not _LookupPrivilegeNameW(None, ctypes.byref(luid), nom, ctypes.byref(taille)):
                raise _erreur("LookupPrivilegeName")
            privileges.append(nom.value)
        utilisateur = _sid_texte(_SID_AND_ATTRIBUTES.from_buffer(_info_jeton(jeton, TokenUser)).Sid)
        try:
            connexion = _groupes(_info_jeton(jeton, TokenLogonSid))
        except OSError:
            connexion = []
    finally:
        _CloseHandle(jeton)
    return {"integrite": integrite, "restreignants": restreignants, "privileges": privileges,
            "utilisateur": utilisateur, "connexion": connexion}


def jeton(pid: int) -> dict:
    """Jeton du processus `pid` : `integrite` (RID, 0x1000 = faible), `restreignants` (liste des SID restreignants,
    vide pour un jeton ordinaire), `privileges` (noms), `utilisateur`, `connexion` (SID de connexion du jeton)."""
    h = _ouvrir(pid, PROCESS_QUERY_LIMITED_INFORMATION)
    try:
        return _jeton_de(h)
    finally:
        _CloseHandle(h)


def jeton_courant() -> dict:
    """Jeton du processus des tests (le « serveur ») : compte et SID de connexion attendus dans le noyau."""
    return _jeton_de(_GetCurrentProcess())


def dans_job(pid: int, job) -> bool:
    """Vrai si le processus `pid` appartient au job dont `job` est un handle."""
    h = _ouvrir(pid, PROCESS_QUERY_LIMITED_INFORMATION)
    try:
        res = wt.BOOL()
        if not _IsProcessInJob(h, job, ctypes.byref(res)):
            raise _erreur("IsProcessInJob")
        return bool(res.value)
    finally:
        _CloseHandle(h)


def sans_enfant(pid: int) -> bool:
    """Vrai si la politique « aucun processus enfant » est fixée sur le processus `pid`."""
    h = _ouvrir(pid, PROCESS_QUERY_INFORMATION)
    try:
        politique = wt.DWORD()
        if not _GetProcessMitigationPolicy(h, ProcessChildProcessPolicy, ctypes.byref(politique), 4):
            raise _erreur("GetProcessMitigationPolicy")
        return bool(politique.value & 1)
    finally:
        _CloseHandle(h)


def image(pid: int) -> str:
    """Chemin complet de l'exécutable du processus `pid`."""
    h = _ouvrir(pid, PROCESS_QUERY_LIMITED_INFORMATION)
    try:
        taille = wt.DWORD(1024)
        tampon = ctypes.create_unicode_buffer(1024)
        if not _QueryFullProcessImageNameW(h, 0, tampon, ctypes.byref(taille)):
            raise _erreur("QueryFullProcessImageName")
        return tampon.value
    finally:
        _CloseHandle(h)


def attendre_fin(pid: int, delai: float) -> bool:
    """Vrai si le processus `pid` n'existe pas ou se termine dans les `delai` secondes."""
    h = _OpenProcess(SYNCHRONIZE, False, pid)
    if not h:
        return True  # plus de processus de ce numéro
    try:
        return _WaitForSingleObject(h, int(delai * 1000)) == 0
    finally:
        _CloseHandle(h)


def limites_job(job) -> dict:
    """Limites relues sur le job : `drapeaux`, `processus_actifs`, `memoire_processus` (octets), `interface`."""
    info = _EXTENDED()
    if not _QueryInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info),
                                      ctypes.sizeof(info), None):
        raise _erreur("QueryInformationJobObject(limites)")
    ui = wt.DWORD()
    if not _QueryInformationJobObject(job, JobObjectBasicUIRestrictions, ctypes.byref(ui), 4, None):
        raise _erreur("QueryInformationJobObject(interface)")
    return {"drapeaux": info.Basic.LimitFlags, "processus_actifs": info.Basic.ActiveProcessLimit,
            "memoire_processus": info.ProcessMemoryLimit, "interface": ui.value}


def creer_jonction(lien, cible) -> None:
    """Crée la jonction `lien` → `cible` (dossier), comme pourrait le faire un noyau dans son dossier de travail."""
    import _winapi
    _winapi.CreateJunction(str(cible), str(lien))


# -- fils d'un processus (R-SEC-17 c : contrôle sur le processus encore suspendu) ------------------------------------
class _THREADENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ThreadID", wt.DWORD),
                ("th32OwnerProcessID", wt.DWORD), ("tpBasePri", wt.LONG), ("tpDeltaPri", wt.LONG), ("dwFlags", wt.DWORD)]


_CreateToolhelp32Snapshot = _sig(_kernel32, "CreateToolhelp32Snapshot", wt.HANDLE, wt.DWORD, wt.DWORD)
_Thread32First = _sig(_kernel32, "Thread32First", wt.BOOL, wt.HANDLE, ctypes.POINTER(_THREADENTRY32))
_Thread32Next = _sig(_kernel32, "Thread32Next", wt.BOOL, wt.HANDLE, ctypes.POINTER(_THREADENTRY32))
_OpenThread = _sig(_kernel32, "OpenThread", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
_SuspendThread = _sig(_kernel32, "SuspendThread", wt.DWORD, wt.HANDLE)
_ResumeThread = _sig(_kernel32, "ResumeThread", wt.DWORD, wt.HANDLE)
TH32CS_SNAPTHREAD, THREAD_SUSPEND_RESUME = 0x4, 0x2


def fils(pid: int) -> list[int]:
    """Identifiants des fils du processus `pid`, dans l'ordre de l'instantané (le premier : le fil principal)."""
    instantane = _CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
    if instantane in (None, ctypes.c_void_p(-1).value):
        raise _erreur("CreateToolhelp32Snapshot")
    try:
        entree = _THREADENTRY32(ctypes.sizeof(_THREADENTRY32))
        trouves, encore = [], _Thread32First(instantane, ctypes.byref(entree))
        while encore:
            if entree.th32OwnerProcessID == pid:
                trouves.append(entree.th32ThreadID)
            encore = _Thread32Next(instantane, ctypes.byref(entree))
        return trouves
    finally:
        _CloseHandle(instantane)


def ouvrir_fil_principal(pid: int):
    """Handle (suspension, reprise, attente) sur le fil principal du processus `pid` ; à fermer par `fermer`."""
    tids = fils(pid)
    if not tids:
        raise _erreur(f"aucun fil pour le processus {pid}", 0)
    h = _OpenThread(THREAD_SUSPEND_RESUME | SYNCHRONIZE, False, tids[0])
    if not h:
        raise _erreur(f"OpenThread({tids[0]})")
    return h


def compte_suspension(fil) -> int | None:
    """Compte de suspension du fil (0 : il tourne), ou None s'il est déjà fini. Lu par une suspension aussitôt
    annulée (`SuspendThread` rend le compte d'avant) : sans effet sur le fil."""
    if _WaitForSingleObject(fil, 0) == 0:
        return None
    avant = _SuspendThread(fil)
    if avant == 0xFFFFFFFF:
        raise _erreur("SuspendThread")
    if _ResumeThread(fil) == 0xFFFFFFFF:
        raise _erreur("ResumeThread")
    return avant


def fermer(handle) -> None:
    """Ferme un handle ouvert par ce module."""
    _CloseHandle(handle)
