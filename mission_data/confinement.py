"""Primitives Windows du bac à sable du noyau (R-SEC-17 à R-SEC-25, `docs/securite/menaces.md` §9).

Reprises du prototype T13 (`prototypes/niveau_b/confinement.py`, mesures dans `docs/securite/prototype-niveau-b.md`),
mêmes noms et mêmes signatures, avec les écarts exigés par R-SEC-17 révisée (précision T12) :
- `jeton_restreint(..., privileges_gardes=...)` : le jeton ne garde que les privilèges nommés (par défaut
  `SeChangeNotifyPrivilege`, le seul que laissait `DISABLE_MAX_PRIVILEGE`) ;
- `preuve(...)["privileges"]` : la liste des **noms** des privilèges lus sur le processus, pas leur nombre (un jeton
  à un seul privilège, mais pas le bon, doit échouer au contrôle) ;
- `lancer` rend le processus rattaché au job et **encore suspendu** : le contrôle se fait avant qu'une seule
  instruction du noyau ait tourné ; c'est l'appelant qui le reprend (`ProcessusConfine.reprendre`) après une preuve
  conforme, ou qui l'arrête (`kill`, `fermer`) sans l'avoir repris.

Tout passe par `ctypes` sur `advapi32` et `kernel32` : ni administrateur, ni dépendance (ADR-0003 n° 1). Les erreurs
Windows remontent en `OSError` avec le nom de l'appel fautif ; `bac_a_sable` les range sous le nom de l'étape de
R-NO-02. Ce module ne s'importe que sous Windows (`bac_a_sable` refuse les autres systèmes avant de l'importer).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import msvcrt
import os
import secrets
import subprocess

advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# -- constantes Windows (winnt.h, accctrl.h, processthreadsapi.h, fileapi.h) ------------------------------------------
SE_FILE_OBJECT = 1
DACL_SECURITY_INFORMATION = 0x4
LABEL_SECURITY_INFORMATION = 0x10
UNPROTECTED_DACL_SECURITY_INFORMATION = 0x20000000
GRANT_ACCESS, REVOKE_ACCESS = 1, 4
NO_INHERITANCE, HERITAGE_COMPLET = 0, 3  # 3 = SUB_CONTAINERS_AND_OBJECTS_INHERIT
TRUSTEE_IS_SID, TRUSTEE_IS_UNKNOWN = 0, 0
ACCESS_ALLOWED_ACE_TYPE = 0
INHERITED_ACE = 0x10

#: lecture et exécution (FILE_GENERIC_READ | FILE_GENERIC_EXECUTE)
LECTURE = 0x1200A9
#: lecture, écriture, exécution, suppression (équivalent « Modifier » de l'Explorateur)
MODIFICATION = 0x1301BF
#: lister un dossier sans lire ses fichiers (FILE_LIST_DIRECTORY, TRAVERSE, attributs, SYNCHRONIZE)
LISTE = 0x1000A1

TOKEN_ASSIGN_PRIMARY, TOKEN_DUPLICATE, TOKEN_QUERY, TOKEN_ADJUST_DEFAULT = 0x1, 0x2, 0x8, 0x80
SE_GROUP_INTEGRITY = 0x20
TokenUser, TokenGroups, TokenPrivileges, TokenDefaultDacl = 1, 2, 3, 6
TokenRestrictedSids, TokenIntegrityLevel, TokenLogonSid = 11, 25, 28
SID_INTEGRITE_FAIBLE = "S-1-16-4096"
SID_USERS = "S-1-5-32-545"
PRIVILEGE_TRAVERSER = "SeChangeNotifyPrivilege"

CREATE_SUSPENDED = 0x4
CREATE_UNICODE_ENVIRONMENT = 0x400
EXTENDED_STARTUPINFO_PRESENT = 0x80000
#: aucune console : `CREATE_NO_WINDOW` en crée une cachée, donc un `conhost.exe` enfant, que le job à un processus et
#: la politique sans enfant refusent (le noyau meurt en 0xC0000142, mesuré au prototype)
DETACHED_PROCESS = 0x8
STARTF_USESTDHANDLES = 0x100
HANDLE_FLAG_INHERIT = 0x1
PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x20002
PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY = 0x2000E
PROCESS_CREATION_CHILD_PROCESS_RESTRICTED = 0x1
ProcessChildProcessPolicy = 13

JobObjectBasicUIRestrictions, JobObjectExtendedLimitInformation = 4, 9
JOB_LIMIT_ACTIVE_PROCESS = 0x8
JOB_LIMIT_PROCESS_MEMORY = 0x100
JOB_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x400
JOB_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
#: bureau, affichage, arrêt de Windows, atomes, handles d'interface, presse-papiers, paramètres
UI_TOUT_FERME = 0xFF

FILE_PERSISTENT_ACLS = 0x8
WAIT_OBJECT_0, WAIT_TIMEOUT, INFINITE = 0, 0x102, 0xFFFFFFFF
RESUME_ECHEC = 0xFFFFFFFF


# -- structures -------------------------------------------------------------------------------------------------------
class TRUSTEE_W(ctypes.Structure):
    """Bénéficiaire d'une ACE (ici toujours un SID), pour `SetEntriesInAclW`."""
    _fields_ = [("pMultipleTrustee", ctypes.c_void_p), ("MultipleTrusteeOperation", ctypes.c_int),
                ("TrusteeForm", ctypes.c_int), ("TrusteeType", ctypes.c_int), ("ptstrName", ctypes.c_void_p)]


class EXPLICIT_ACCESS_W(ctypes.Structure):
    """ACE à ajouter à une DACL : droits, mode (accorder), héritage et bénéficiaire."""
    _fields_ = [("grfAccessPermissions", wt.DWORD), ("grfAccessMode", ctypes.c_int),
                ("grfInheritance", wt.DWORD), ("Trustee", TRUSTEE_W)]


class SID_AND_ATTRIBUTES(ctypes.Structure):
    """Un SID et ses attributs : SID restreignants du jeton, étiquette d'intégrité."""
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wt.DWORD)]


class LUID(ctypes.Structure):
    """Identifiant local d'un privilège (`LookupPrivilegeNameW` le rend lisible)."""
    _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]


class LUID_AND_ATTRIBUTES(ctypes.Structure):
    """Un privilège du jeton et ses attributs, lu par `GetTokenInformation(TokenPrivileges)`."""
    _fields_ = [("Luid", LUID), ("Attributes", wt.DWORD)]


class ACL_ENTETE(ctypes.Structure):
    """En-tête d'une ACL : révision, taille et nombre d'ACE, pour parcourir les ACE une à une."""
    _fields_ = [("AclRevision", ctypes.c_ubyte), ("Sbz1", ctypes.c_ubyte), ("AclSize", wt.WORD),
                ("AceCount", wt.WORD), ("Sbz2", wt.WORD)]


class ACE_PERMISE(ctypes.Structure):
    """ACCESS_ALLOWED_ACE (et ACCESS_DENIED_ACE, même forme) : en-tête, masque, puis le SID."""
    _fields_ = [("AceType", ctypes.c_ubyte), ("AceFlags", ctypes.c_ubyte), ("AceSize", wt.WORD), ("Mask", wt.DWORD),
                ("SidStart", wt.DWORD)]


class SECURITY_ATTRIBUTES(ctypes.Structure):
    """Descripteur de sécurité et héritage d'un handle (tubes, bureau du noyau)."""
    _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]


class STARTUPINFOW(ctypes.Structure):
    """Paramètres de démarrage du noyau : bureau, handles standard."""
    _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD),
                ("lpReserved2", ctypes.c_void_p), ("hStdInput", wt.HANDLE), ("hStdOutput", wt.HANDLE),
                ("hStdError", wt.HANDLE)]


class STARTUPINFOEXW(ctypes.Structure):
    """`STARTUPINFOW` suivie de la liste d'attributs (politique sans processus enfant, handles hérités)."""
    _fields_ = [("StartupInfo", STARTUPINFOW), ("lpAttributeList", ctypes.c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    """Handles et identifiants du processus et du fil créés (le fil reste suspendu jusqu'au contrôle)."""
    _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE), ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]


class IO_COUNTERS(ctypes.Structure):
    """Compteurs d'entrées-sorties du job (lus avec ses limites, sans usage propre ici)."""
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("R", "W", "O", "RT", "WT", "OT")]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    """Limites de base du job : nombre de processus, arrêt à la fermeture du handle."""
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    """Limites étendues du job : limites de base et plafond de mémoire."""
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


# -- signatures (sans elles, ctypes tronque les pointeurs 64 bits) ----------------------------------------------------
def _sig(dll, nom, res, *args):
    f = getattr(dll, nom)
    f.restype, f.argtypes = res, list(args)
    return f


PV, PPV = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
_ConvertStringSidToSidW = _sig(advapi32, "ConvertStringSidToSidW", wt.BOOL, wt.LPCWSTR, PPV)
_ConvertSidToStringSidW = _sig(advapi32, "ConvertSidToStringSidW", wt.BOOL, PV, ctypes.POINTER(wt.LPWSTR))
_GetLengthSid = _sig(advapi32, "GetLengthSid", wt.DWORD, PV)
_GetNamedSecurityInfoW = _sig(advapi32, "GetNamedSecurityInfoW", wt.DWORD, wt.LPCWSTR, ctypes.c_int, wt.DWORD,
                              PPV, PPV, PPV, PPV, PPV)
_SetNamedSecurityInfoW = _sig(advapi32, "SetNamedSecurityInfoW", wt.DWORD, wt.LPWSTR, ctypes.c_int, wt.DWORD,
                              PV, PV, PV, PV)
_SetEntriesInAclW = _sig(advapi32, "SetEntriesInAclW", wt.DWORD, wt.ULONG, ctypes.POINTER(EXPLICIT_ACCESS_W),
                         PV, PPV)
_GetAce = _sig(advapi32, "GetAce", wt.BOOL, PV, wt.DWORD, PPV)
_ConvertSddl = _sig(advapi32, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wt.BOOL, wt.LPCWSTR,
                    wt.DWORD, PPV, ctypes.POINTER(wt.ULONG))
_GetSecurityDescriptorSacl = _sig(advapi32, "GetSecurityDescriptorSacl", wt.BOOL, PV, ctypes.POINTER(wt.BOOL),
                                  PPV, ctypes.POINTER(wt.BOOL))
_GetSecurityDescriptorDacl = _sig(advapi32, "GetSecurityDescriptorDacl", wt.BOOL, PV, ctypes.POINTER(wt.BOOL),
                                  PPV, ctypes.POINTER(wt.BOOL))
_OpenProcessToken = _sig(advapi32, "OpenProcessToken", wt.BOOL, wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE))
_CreateRestrictedToken = _sig(advapi32, "CreateRestrictedToken", wt.BOOL, wt.HANDLE, wt.DWORD, wt.DWORD, PV,
                              wt.DWORD, PV, wt.DWORD, PV, ctypes.POINTER(wt.HANDLE))
_SetTokenInformation = _sig(advapi32, "SetTokenInformation", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD)
_GetTokenInformation = _sig(advapi32, "GetTokenInformation", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD,
                            ctypes.POINTER(wt.DWORD))
_LookupPrivilegeNameW = _sig(advapi32, "LookupPrivilegeNameW", wt.BOOL, wt.LPCWSTR, ctypes.POINTER(LUID),
                             wt.LPWSTR, ctypes.POINTER(wt.DWORD))
_GetSidSubAuthorityCount = _sig(advapi32, "GetSidSubAuthorityCount", ctypes.POINTER(ctypes.c_ubyte), PV)
_GetSidSubAuthority = _sig(advapi32, "GetSidSubAuthority", ctypes.POINTER(wt.DWORD), PV, wt.DWORD)
_CreateProcessAsUserW = _sig(advapi32, "CreateProcessAsUserW", wt.BOOL, wt.HANDLE, wt.LPCWSTR, wt.LPWSTR, PV, PV,
                             wt.BOOL, wt.DWORD, PV, wt.LPCWSTR, PV, ctypes.POINTER(PROCESS_INFORMATION))

_LocalFree = _sig(kernel32, "LocalFree", PV, PV)
_CloseHandle = _sig(kernel32, "CloseHandle", wt.BOOL, wt.HANDLE)
_GetCurrentProcess = _sig(kernel32, "GetCurrentProcess", wt.HANDLE)
_CreatePipe = _sig(kernel32, "CreatePipe", wt.BOOL, ctypes.POINTER(wt.HANDLE), ctypes.POINTER(wt.HANDLE),
                   ctypes.POINTER(SECURITY_ATTRIBUTES), wt.DWORD)
_SetHandleInformation = _sig(kernel32, "SetHandleInformation", wt.BOOL, wt.HANDLE, wt.DWORD, wt.DWORD)
_InitializeProcThreadAttributeList = _sig(kernel32, "InitializeProcThreadAttributeList", wt.BOOL, PV, wt.DWORD,
                                          wt.DWORD, ctypes.POINTER(ctypes.c_size_t))
_UpdateProcThreadAttribute = _sig(kernel32, "UpdateProcThreadAttribute", wt.BOOL, PV, wt.DWORD, ctypes.c_size_t,
                                  PV, ctypes.c_size_t, PV, PV)
_DeleteProcThreadAttributeList = _sig(kernel32, "DeleteProcThreadAttributeList", None, PV)
_CreateJobObjectW = _sig(kernel32, "CreateJobObjectW", wt.HANDLE, PV, wt.LPCWSTR)
_SetInformationJobObject = _sig(kernel32, "SetInformationJobObject", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD)
_QueryInformationJobObject = _sig(kernel32, "QueryInformationJobObject", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                  wt.DWORD, ctypes.POINTER(wt.DWORD))
_AssignProcessToJobObject = _sig(kernel32, "AssignProcessToJobObject", wt.BOOL, wt.HANDLE, wt.HANDLE)
_TerminateJobObject = _sig(kernel32, "TerminateJobObject", wt.BOOL, wt.HANDLE, wt.UINT)
_TerminateProcess = _sig(kernel32, "TerminateProcess", wt.BOOL, wt.HANDLE, wt.UINT)
_IsProcessInJob = _sig(kernel32, "IsProcessInJob", wt.BOOL, wt.HANDLE, wt.HANDLE, ctypes.POINTER(wt.BOOL))
_ResumeThread = _sig(kernel32, "ResumeThread", wt.DWORD, wt.HANDLE)
_WaitForSingleObject = _sig(kernel32, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
_GetExitCodeProcess = _sig(kernel32, "GetExitCodeProcess", wt.BOOL, wt.HANDLE, ctypes.POINTER(wt.DWORD))
_GetProcessMitigationPolicy = _sig(kernel32, "GetProcessMitigationPolicy", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                   ctypes.c_size_t)
_GetVolumePathNameW = _sig(kernel32, "GetVolumePathNameW", wt.BOOL, wt.LPCWSTR, wt.LPWSTR, wt.DWORD)
_GetVolumeInformationW = _sig(kernel32, "GetVolumeInformationW", wt.BOOL, wt.LPCWSTR, wt.LPWSTR, wt.DWORD,
                              ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD),
                              wt.LPWSTR, wt.DWORD)


def _verifier(ok, appel: str) -> None:
    """Lève OSError avec le nom de l'appel Windows si `ok` est faux (BOOL Win32)."""
    if not ok:
        err = ctypes.get_last_error()
        raise OSError(err, f"{appel} : {ctypes.FormatError(err).strip()} (code {err})")


def _verifier_code(code: int, appel: str) -> None:
    """Même chose pour les fonctions qui renvoient directement un code d'erreur (0 = succès)."""
    if code:
        raise OSError(code, f"{appel} : {ctypes.FormatError(code).strip()} (code {code})")


# -- SID --------------------------------------------------------------------------------------------------------------
class Sid:
    """SID binaire alloué par Windows, libéré à la destruction ; `texte` garde sa forme lisible."""

    def __init__(self, texte: str):
        self.texte = texte
        self.ptr = ctypes.c_void_p()
        _verifier(_ConvertStringSidToSidW(texte, ctypes.byref(self.ptr)), f"ConvertStringSidToSid({texte})")

    def __del__(self):
        if getattr(self, "ptr", None) and self.ptr.value:
            _LocalFree(self.ptr)


def sid_aleatoire() -> str:
    """SID propre au jeu (autorité 9, « gestionnaire de ressources »), tiré au hasard.

    Il n'appartient à aucun compte : seules les ACE que le jeu pose le citent, et seul un jeton qui le porte comme
    SID restreignant en profite. Quatre sous-autorités de 32 bits rendent une collision négligeable.
    """
    return "S-1-9-" + "-".join(str(secrets.randbits(32)) for _ in range(4))


def _sid_texte(ptr) -> str:
    texte = wt.LPWSTR()
    _verifier(_ConvertSidToStringSidW(ptr, ctypes.byref(texte)), "ConvertSidToStringSid")
    try:
        return texte.value
    finally:
        _LocalFree(texte)


def _info_jeton(jeton, classe: int) -> ctypes.Array:
    """Lit une information de jeton dans un tampon de la bonne taille."""
    taille = wt.DWORD()
    _GetTokenInformation(jeton, classe, None, 0, ctypes.byref(taille))
    tampon = ctypes.create_string_buffer(taille.value)
    _verifier(_GetTokenInformation(jeton, classe, tampon, taille, ctypes.byref(taille)),
              f"GetTokenInformation({classe})")
    return tampon


def _jeton_courant(droits: int) -> wt.HANDLE:
    jeton = wt.HANDLE()
    _verifier(_OpenProcessToken(_GetCurrentProcess(), droits, ctypes.byref(jeton)), "OpenProcessToken")
    return jeton


def _groupes(tampon) -> list[str]:
    """SID d'un TOKEN_GROUPS (DWORD GroupCount, puis tableau aligné de SID_AND_ATTRIBUTES)."""
    nombre = ctypes.cast(tampon, ctypes.POINTER(wt.DWORD))[0]
    decalage = ctypes.sizeof(ctypes.c_void_p)  # alignement du tableau après le compteur
    tableau = (SID_AND_ATTRIBUTES * nombre).from_buffer(tampon, decalage)
    return [_sid_texte(g.Sid) for g in tableau]


def _privileges(jeton) -> list[tuple[str, LUID_AND_ATTRIBUTES]]:
    """Privilèges d'un jeton (TOKEN_PRIVILEGES : DWORD PrivilegeCount, puis LUID_AND_ATTRIBUTES), avec leur nom."""
    tampon = _info_jeton(jeton, TokenPrivileges)
    nombre = ctypes.cast(tampon, ctypes.POINTER(wt.DWORD))[0]
    tableau = (LUID_AND_ATTRIBUTES * nombre).from_buffer(tampon, ctypes.sizeof(wt.DWORD))
    res = []
    for p in tableau:
        taille = wt.DWORD(64)
        nom = ctypes.create_unicode_buffer(taille.value)
        luid = LUID(p.Luid.LowPart, p.Luid.HighPart)
        _verifier(_LookupPrivilegeNameW(None, ctypes.byref(luid), nom, ctypes.byref(taille)), "LookupPrivilegeName")
        res.append((nom.value, LUID_AND_ATTRIBUTES(luid, p.Attributes)))
    return res


def sid_utilisateur() -> str:
    """SID du compte qui lance le serveur."""
    jeton = _jeton_courant(TOKEN_QUERY)
    try:
        tampon = _info_jeton(jeton, TokenUser)
        return _sid_texte(SID_AND_ATTRIBUTES.from_buffer(tampon).Sid)
    finally:
        _CloseHandle(jeton)


def sid_connexion() -> str:
    """SID de la session de connexion (S-1-5-5-…), auquel `WinSta0` et son bureau `Default` sont ouverts : le jeton du
    noyau ne le porte pas (`bac_a_sable.AVEC_SID_CONNEXION`)."""
    jeton = _jeton_courant(TOKEN_QUERY)
    try:
        return _groupes(_info_jeton(jeton, TokenLogonSid))[0]
    finally:
        _CloseHandle(jeton)


# -- droits sur les fichiers ------------------------------------------------------------------------------------------
def _modifier_dacl(chemin: str, sid: str, droits: int, mode: int, heritage: int) -> None:
    """Ajoute (GRANT) ou retire (REVOKE) les ACE d'un SID dans la DACL d'un fichier ou dossier.

    `SetNamedSecurityInfoW` propage elle-même une ACE héritable à toute l'arborescence : c'est l'étape longue sur
    `site-packages`. Les ACE héritées existantes sont conservées.
    """
    ancienne, sd = ctypes.c_void_p(), ctypes.c_void_p()
    _verifier_code(_GetNamedSecurityInfoW(chemin, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                          ctypes.byref(ancienne), None, ctypes.byref(sd)),
                   f"GetNamedSecurityInfo({chemin})")
    s = Sid(sid)
    acces = EXPLICIT_ACCESS_W(droits, mode, heritage, TRUSTEE_W(None, 0, TRUSTEE_IS_SID, TRUSTEE_IS_UNKNOWN, s.ptr))
    nouvelle = ctypes.c_void_p()
    try:
        _verifier_code(_SetEntriesInAclW(1, ctypes.byref(acces), ancienne, ctypes.byref(nouvelle)),
                       "SetEntriesInAcl")
        _verifier_code(_SetNamedSecurityInfoW(chemin, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                              nouvelle, None), f"SetNamedSecurityInfo({chemin})")
    finally:
        if nouvelle.value:
            _LocalFree(nouvelle)
        _LocalFree(sd)


def accorder(chemin, sid: str, droits: int = LECTURE, heritable: bool = True) -> None:
    """Donne `droits` à `sid` sur `chemin` ; héritable : tout ce qui est dessous (et sera créé) aussi."""
    _modifier_dacl(str(chemin), sid, droits, GRANT_ACCESS, HERITAGE_COMPLET if heritable else NO_INHERITANCE)


def retirer(chemin, sid: str) -> None:
    """Retire toutes les ACE explicites de `sid` sur `chemin` (et leurs copies héritées dessous)."""
    _modifier_dacl(str(chemin), sid, 0, REVOKE_ACCESS, NO_INHERITANCE)


def aces(chemin) -> list[dict]:
    """ACE de la DACL de `chemin`, dans l'ordre : `type`, `drapeaux`, `masque`, `sid` (None pour un type d'ACE qui
    n'a pas la forme simple « en-tête, masque, SID »). Sert à ne poser un droit que s'il manque, et à retirer les SID
    du jeu laissés par un noyau précédent."""
    dacl, sd = ctypes.c_void_p(), ctypes.c_void_p()
    _verifier_code(_GetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                          ctypes.byref(dacl), None, ctypes.byref(sd)),
                   f"GetNamedSecurityInfo({chemin})")
    try:
        if not dacl.value:
            return []
        res = []
        for i in range(ACL_ENTETE.from_address(dacl.value).AceCount):
            ace = ctypes.c_void_p()
            _verifier(_GetAce(dacl, i, ctypes.byref(ace)), "GetAce")
            a = ACE_PERMISE.from_address(ace.value)
            simple = a.AceType in (0, 1)  # ACCESS_ALLOWED_ACE_TYPE, ACCESS_DENIED_ACE_TYPE
            sid = _sid_texte(ace.value + ACE_PERMISE.SidStart.offset) if simple else None
            res.append({"type": a.AceType, "drapeaux": a.AceFlags, "masque": a.Mask, "sid": sid})
        return res
    finally:
        _LocalFree(sd)


def a_le_droit(chemin, sid: str, droits: int, heritable: bool) -> bool:
    """Vrai si `chemin` porte déjà, pour `sid`, une ACE explicite permise de ces droits et de cet héritage."""
    voulu = HERITAGE_COMPLET if heritable else 0
    return any(a["sid"] == sid and a["type"] == ACCESS_ALLOWED_ACE_TYPE and not a["drapeaux"] & INHERITED_ACE
               and a["masque"] == droits and a["drapeaux"] & HERITAGE_COMPLET == voulu for a in aces(chemin))


def retablir_heritage(chemin) -> None:
    """Rend à `chemin` les droits hérités de son dossier, ACE explicites gardées (R-SEC-28).

    Un fichier **déplacé** dans un dossier garde la DACL de son ancien emplacement, éventuellement protégée contre
    l'héritage : le noyau ne pourrait pas le lire. Réécrire la DACL en la déclarant non protégée fait recalculer par
    Windows les ACE héritées du dossier."""
    dacl, sd = ctypes.c_void_p(), ctypes.c_void_p()
    _verifier_code(_GetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                          ctypes.byref(dacl), None, ctypes.byref(sd)),
                   f"GetNamedSecurityInfo({chemin})")
    try:
        _verifier_code(_SetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT,
                                              DACL_SECURITY_INFORMATION | UNPROTECTED_DACL_SECURITY_INFORMATION,
                                              None, None, dacl, None), f"SetNamedSecurityInfo({chemin})")
    finally:
        _LocalFree(sd)


def etiqueter_faible(chemin) -> None:
    """Pose l'étiquette d'intégrité faible héritable `S:(ML;OICI;NW;;;LW)` : un noyau à faible intégrité peut écrire
    dans ce dossier et ce qu'il contient, nulle part ailleurs (niveau A)."""
    sd, sacl = ctypes.c_void_p(), ctypes.c_void_p()
    present, defaut = wt.BOOL(), wt.BOOL()
    _verifier(_ConvertSddl("S:(ML;OICI;NW;;;LW)", 1, ctypes.byref(sd), None), "ConvertStringSecurityDescriptor")
    try:
        _verifier(_GetSecurityDescriptorSacl(sd, ctypes.byref(present), ctypes.byref(sacl), ctypes.byref(defaut)),
                  "GetSecurityDescriptorSacl")
        _verifier_code(_SetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT, LABEL_SECURITY_INFORMATION, None, None,
                                              None, sacl), f"SetNamedSecurityInfo(étiquette, {chemin})")
    finally:
        _LocalFree(sd)


def droits_persistants(chemin) -> bool:
    """Vrai si le volume de `chemin` garde les droits d'accès (`FILE_PERSISTENT_ACLS` : NTFS, ReFS) ; faux pour FAT
    et exFAT (clé USB, carte mémoire), où aucune ACE ne tiendrait. Le chemin peut ne pas exister encore : on remonte
    jusqu'au premier dossier existant pour trouver son volume."""
    existant = os.path.abspath(str(chemin))
    while not os.path.exists(existant) and os.path.dirname(existant) != existant:
        existant = os.path.dirname(existant)
    volume = ctypes.create_unicode_buffer(300)
    _verifier(_GetVolumePathNameW(existant, volume, 300), "GetVolumePathName")
    drapeaux = wt.DWORD()
    _verifier(_GetVolumeInformationW(volume.value, None, 0, None, None, ctypes.byref(drapeaux), None, 0),
              "GetVolumeInformation")
    return bool(drapeaux.value & FILE_PERSISTENT_ACLS)


# -- jeton ------------------------------------------------------------------------------------------------------------
def jeton_restreint(sids_restreignants: list[str], integrite_faible: bool = True, dacl_par_defaut: str | None = None,
                    privileges_gardes: tuple[str, ...] = (PRIVILEGE_TRAVERSER,)) -> wt.HANDLE:
    """Jeton primaire dérivé de celui du serveur, à passer à `lancer`.

    - privilèges : tous ceux du jeton du serveur sont supprimés, sauf `privileges_gardes` (par défaut
      `SeChangeNotifyPrivilege`, « traverser les dossiers », sans lequel le noyau n'atteindrait pas son dossier de
      travail). Un réglage de test garde un autre privilège pour prouver que le contrôle les identifie ;
    - SID restreignants : chaque accès doit être permis au compte **et** à l'un de ces SID ;
    - intégrité faible : aucune écriture sur un objet d'intégrité moyenne (défaut) ;
    - `dacl_par_defaut` (SDDL « D:… ») : DACL des objets que le processus crée sans en hériter une.
    Un jeton restreint dérivé du sien se passe à `CreateProcessAsUserW` sans privilège.
    """
    base = _jeton_courant(TOKEN_DUPLICATE | TOKEN_QUERY | TOKEN_ASSIGN_PRIMARY | TOKEN_ADJUST_DEFAULT)
    try:
        supprimes = [p for nom, p in _privileges(base) if nom not in privileges_gardes]
        a_supprimer = (LUID_AND_ATTRIBUTES * max(1, len(supprimes)))(*supprimes)
        sids = [Sid(t) for t in sids_restreignants]
        tableau = (SID_AND_ATTRIBUTES * max(1, len(sids)))(*[SID_AND_ATTRIBUTES(s.ptr, 0) for s in sids])
        jeton = wt.HANDLE()
        _verifier(_CreateRestrictedToken(base, 0, 0, None, len(supprimes), a_supprimer, len(sids), tableau,
                                         ctypes.byref(jeton)), "CreateRestrictedToken")
    finally:
        _CloseHandle(base)
    try:
        if integrite_faible:
            faible = Sid(SID_INTEGRITE_FAIBLE)
            etiquette = SID_AND_ATTRIBUTES(faible.ptr, SE_GROUP_INTEGRITY)
            _verifier(_SetTokenInformation(jeton, TokenIntegrityLevel, ctypes.byref(etiquette),
                                           ctypes.sizeof(etiquette) + _GetLengthSid(faible.ptr)),
                      "SetTokenInformation(intégrité)")
        if dacl_par_defaut:
            sd, dacl = ctypes.c_void_p(), ctypes.c_void_p()
            present, defaut = wt.BOOL(), wt.BOOL()
            _verifier(_ConvertSddl(dacl_par_defaut, 1, ctypes.byref(sd), None), "ConvertStringSecurityDescriptor")
            try:
                _verifier(_GetSecurityDescriptorDacl(sd, ctypes.byref(present), ctypes.byref(dacl),
                                                     ctypes.byref(defaut)), "GetSecurityDescriptorDacl")
                _verifier(_SetTokenInformation(jeton, TokenDefaultDacl, ctypes.byref(dacl), ctypes.sizeof(dacl)),
                          "SetTokenInformation(DACL par défaut)")
            finally:
                _LocalFree(sd)
    except OSError:
        _CloseHandle(jeton)
        raise
    return jeton


def fermer_handle(handle) -> None:
    """Ferme un handle rendu par ce module (jeton, job)."""
    _CloseHandle(handle)


# -- station de fenêtres et bureau (R-SEC-20 c) -----------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
SE_WINDOW_OBJECT = 7
WINSTA_READATTRIBUTES, WINSTA_CREATEDESKTOP = 0x2, 0x8
READ_CONTROL, WRITE_DAC = 0x20000, 0x40000
#: droits du serveur sur la station de service (mesurés, T12) : lire son nom (`GetUserObjectInformationW` exige
#: `WINSTA_READATTRIBUTES`), y créer le bureau du noyau, lire sa DACL et y ajouter une ACE. Jamais `WRITE_OWNER` : le
#: serveur ne change ni le propriétaire ni l'étiquette d'intégrité de cette station partagée.
WINSTA_SERVEUR = WINSTA_READATTRIBUTES | WINSTA_CREATEDESKTOP | READ_CONTROL | WRITE_DAC
BUREAU_TOUS_DROITS = 0xF01FF  # droits propres au bureau (0x1FF) et droits standard (lire, changer la DACL, supprimer)
_CreateWindowStationW = _sig(user32, "CreateWindowStationW", wt.HANDLE, wt.LPCWSTR, wt.DWORD, wt.DWORD, PV)
_GetSecurityInfo = _sig(advapi32, "GetSecurityInfo", wt.DWORD, wt.HANDLE, ctypes.c_int, wt.DWORD, PPV, PPV, PPV,
                        PPV, PPV)
_SetSecurityInfo = _sig(advapi32, "SetSecurityInfo", wt.DWORD, wt.HANDLE, ctypes.c_int, wt.DWORD, PV, PV, PV, PV)
_AddAccessAllowedAce = _sig(advapi32, "AddAccessAllowedAce", wt.BOOL, PV, wt.DWORD, wt.DWORD, PV)
_CreateDesktopW = _sig(user32, "CreateDesktopW", wt.HANDLE, wt.LPCWSTR, wt.LPCWSTR, PV, wt.DWORD, wt.DWORD, PV)
_GetProcessWindowStation = _sig(user32, "GetProcessWindowStation", wt.HANDLE)
_SetProcessWindowStation = _sig(user32, "SetProcessWindowStation", wt.BOOL, wt.HANDLE)
_CloseWindowStation = _sig(user32, "CloseWindowStation", wt.BOOL, wt.HANDLE)
_CloseDesktop = _sig(user32, "CloseDesktop", wt.BOOL, wt.HANDLE)
_GetUserObjectInformationW = _sig(user32, "GetUserObjectInformationW", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                  wt.DWORD, ctypes.POINTER(wt.DWORD))
_verrou_station = __import__("threading").Lock()


class Bureau:
    """Station de fenêtres et bureau propres à un noyau : il n'y voit ni l'écran, ni les fenêtres, ni le
    presse-papiers du joueur (le presse-papiers et l'écran appartiennent à la station `WinSta0`, que son jeton sans
    SID de connexion ne peut pas rouvrir). `nom` : « station\\bureau », à donner à `lancer`. Les handles restent
    ouverts tant que le noyau vit ; `fermer` les libère."""

    def __init__(self, station, bureau, nom: str):
        self._station, self._bureau, self.nom = station, bureau, nom
        self._ferme = False

    def fermer(self) -> None:
        """Libère le bureau puis la station (idempotent)."""
        if not self._ferme:
            self._ferme = True
            _CloseDesktop(self._bureau)
            _CloseWindowStation(self._station)


def _nom_objet(h) -> str:
    """Nom d'une station de fenêtres ou d'un bureau (`UOI_NAME`)."""
    tampon = ctypes.create_unicode_buffer(256)
    _verifier(_GetUserObjectInformationW(h, 2, tampon, ctypes.sizeof(tampon), None), "GetUserObjectInformation")
    return tampon.value


def _ajouter_ace_station(station, sid: str, droits: int) -> None:
    """Ajoute à la DACL de la station `station` une ACE permise de `droits` pour `sid`, à la fin, sans rien retirer,
    remplacer ni réordonner (R-SEC-20 d) ; l'étiquette d'intégrité n'est pas touchée (`DACL_SECURITY_INFORMATION`
    seul).

    La station de service est partagée avec d'autres programmes du joueur (bacs à sable de navigateurs, WebView2) :
    remplacer sa DACL leur retirait l'accès jusqu'à la fin de la session (contre-vérification de Securo, T12). Rien
    n'est écrit si l'ACE permise de `sid` donne déjà exactement ces droits, sans héritage ; si elle en donne d'autres,
    plus ou moins (droits d'une version antérieure du jeu, lecture de l'écran comprise), son masque est ramené
    **exactement** à `droits` et ses drapeaux à zéro, **en place** (revue de Securo) : une seule ACE par SID, d'un
    démarrage à l'autre, jamais plus que le minimum. Le SID commun est propre à l'installation (tiré au hasard) : ses
    ACE n'appartiennent qu'au jeu, les réécrire ne retire rien à un autre programme. Une DACL nulle (tout est permis à
    tous) est laissée telle quelle : y ajouter une ACE restreindrait les autres programmes.

    L'ACE est ajoutée dans une copie de l'ACL, agrandie de sa taille (`AddAccessAllowedAce` l'écrit après la
    dernière) : les ACE d'avant sont recopiées octet pour octet, dans leur ordre."""
    dacl, sd = ctypes.c_void_p(), ctypes.c_void_p()
    _verifier_code(_GetSecurityInfo(station, SE_WINDOW_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                    ctypes.byref(dacl), None, ctypes.byref(sd)), "GetSecurityInfo(station)")
    try:
        if not dacl.value:
            return
        entete = ACL_ENTETE.from_address(dacl.value)
        trouvee, changee = False, False
        for i in range(entete.AceCount):
            ace = ctypes.c_void_p()
            _verifier(_GetAce(dacl, i, ctypes.byref(ace)), "GetAce")
            a = ACE_PERMISE.from_address(ace.value)
            if a.AceType == ACCESS_ALLOWED_ACE_TYPE and _sid_texte(ace.value + ACE_PERMISE.SidStart.offset) == sid:
                trouvee = True
                if (a.Mask, a.AceFlags) != (droits, 0):
                    a.Mask, a.AceFlags, changee = droits, 0, True
        if trouvee:
            if not changee:
                return
            nouvelle = dacl.value
        else:
            s = Sid(sid)
            copie = ctypes.create_string_buffer(entete.AclSize + ACE_PERMISE.SidStart.offset + _GetLengthSid(s.ptr))
            ctypes.memmove(copie, dacl.value, entete.AclSize)
            ACL_ENTETE.from_buffer(copie).AclSize = ctypes.sizeof(copie)
            _verifier(_AddAccessAllowedAce(copie, entete.AclRevision, droits, s.ptr), "AddAccessAllowedAce")
            nouvelle = copie
        _verifier_code(_SetSecurityInfo(station, SE_WINDOW_OBJECT, DACL_SECURITY_INFORMATION, None, None, nouvelle,
                                        None), "SetSecurityInfo(station)")
    finally:
        _LocalFree(sd)


def creer_bureau(sddl_bureau: str, sid_station: str, droits_station: int) -> Bureau:
    """Crée pour un noyau un bureau protégé par `sddl_bureau`, hors de la station du joueur (`WinSta0`), sans
    administrateur ; la station reçoit au besoin une ACE de `droits_station` pour `sid_station`.

    Mesuré (T12) : sans administrateur, une station **nommée** est refusée (accès refusé) ; `CreateWindowStationW(NULL,
    …)` ouvre la station de service de la session de connexion (`Service-0x0-<LUID>$`), **partagée** avec d'autres
    programmes du joueur et déjà créée : le descripteur passé à la création y est ignoré (revue de Securo), elle garde
    celui de Windows, qui ouvre au SID de connexion. Un noyau qui ne porte pas ce SID ne pourrait pas s'y initialiser :
    le serveur y **ajoute** une ACE pour `sid_station` (`_ajouter_ace_station`), sans rien retirer ni changer
    d'autre ; deux serveurs du jeu qui l'ajouteraient au même instant pourraient la doubler (sans droit de plus).

    Le presse-papiers et l'écran du joueur appartiennent à `WinSta0\\Default`. Chaque noyau reçoit son propre bureau,
    nommé au hasard, que seul son SID (avec le compte et le système) peut ouvrir. `CreateDesktopW` crée le bureau dans
    la station **du processus appelant** : le serveur se rattache le temps de l'appel à cette station, puis revient à
    la sienne (sous verrou : aucun autre fil du jeu ne change de station ni n'écrit sa DACL)."""
    sd = ctypes.c_void_p()
    _verifier(_ConvertSddl(sddl_bureau, 1, ctypes.byref(sd), None), "ConvertStringSecurityDescriptor")
    try:
        sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), sd, False)
        station = _CreateWindowStationW(None, 0, WINSTA_SERVEUR, None)
        _verifier(station, "CreateWindowStation")
        nom_bureau = f"MissionData-{secrets.token_hex(8)}"
        try:
            nom_station = _nom_objet(station)
            with _verrou_station:
                _ajouter_ace_station(station, sid_station, droits_station)
                ancienne = _GetProcessWindowStation()
                try:
                    _verifier(_SetProcessWindowStation(station), "SetProcessWindowStation")
                    bureau = _CreateDesktopW(nom_bureau, None, None, 0, BUREAU_TOUS_DROITS, ctypes.byref(sa))
                    erreur = ctypes.get_last_error()
                finally:
                    _SetProcessWindowStation(ancienne)
            if not bureau:
                raise OSError(erreur, f"CreateDesktop : {ctypes.FormatError(erreur).strip()} (code {erreur})")
        except OSError:
            _CloseWindowStation(station)
            raise
    finally:
        _LocalFree(sd)
    return Bureau(station, bureau, f"{nom_station}\\{nom_bureau}")


# -- job --------------------------------------------------------------------------------------------------------------
def creer_job(memoire_octets: int, processus: int = 1) -> wt.HANDLE:
    """Job Object du noyau : arrêt à la fermeture du handle (le serveur seul le garde), nombre de processus actifs
    borné, mémoire par processus bornée, interface fermée, aucune sortie du job permise (R-SEC-19)."""
    job = _CreateJobObjectW(None, None)
    _verifier(job, "CreateJobObject")
    try:
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = (JOB_LIMIT_KILL_ON_JOB_CLOSE | JOB_LIMIT_ACTIVE_PROCESS
                                                 | JOB_LIMIT_PROCESS_MEMORY | JOB_LIMIT_DIE_ON_UNHANDLED_EXCEPTION)
        info.BasicLimitInformation.ActiveProcessLimit = processus
        info.ProcessMemoryLimit = memoire_octets
        _verifier(_SetInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info),
                                           ctypes.sizeof(info)), "SetInformationJobObject(limites)")
        ui = wt.DWORD(UI_TOUT_FERME)
        _verifier(_SetInformationJobObject(job, JobObjectBasicUIRestrictions, ctypes.byref(ui), 4),
                  "SetInformationJobObject(interface)")
    except OSError:
        _CloseHandle(job)
        raise
    return job


def pic_memoire(job) -> int:
    """Pic de mémoire engagée d'un processus du job, en octets (pour régler le plafond sur le banc)."""
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    _verifier(_QueryInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info),
                                         ctypes.sizeof(info), None), "QueryInformationJobObject")
    return info.PeakProcessMemoryUsed


# -- lancement --------------------------------------------------------------------------------------------------------
class ProcessusConfine:
    """Équivalent minimal de `subprocess.Popen` pour un processus lancé par `lancer`, créé suspendu.

    `stdin`, `stdout`, `stderr` sont des fichiers binaires sur les tubes ; `reprendre` lance son fil principal (après
    le contrôle) ; `kill` arrête tout le job ; `fermer` libère tubes et handles (fermer le job arrête le processus
    s'il vit encore). `fermer` est idempotent : un handle fermé deux fois pourrait viser un objet rouvert entre-temps.
    """

    def __init__(self, info: PROCESS_INFORMATION, job, stdin, stdout, stderr):
        self._processus, self._fil, self.pid, self.job = info.hProcess, info.hThread, info.dwProcessId, job
        self.stdin, self.stdout, self.stderr = stdin, stdout, stderr
        self.returncode: int | None = None
        self.bureau: Bureau | None = None  # posé par l'appelant quand le noyau a son bureau propre
        self._ferme = False

    @property
    def handle(self):
        """Handle Windows du processus (pour `preuve`)."""
        return self._processus

    @property
    def en_service(self) -> bool:
        """Vrai tant que le processus tourne et que ses handles ne sont pas fermés."""
        return not self._ferme and self.poll() is None

    def reprendre(self) -> None:
        """Lance le fil principal, suspendu depuis la création : à n'appeler qu'après une preuve conforme."""
        _verifier(_ResumeThread(self._fil) != RESUME_ECHEC, "ResumeThread")

    def poll(self) -> int | None:
        """Code de sortie si le processus est fini, sinon None (comme `Popen.poll`)."""
        if self.returncode is None and not self._ferme \
                and _WaitForSingleObject(self._processus, 0) == WAIT_OBJECT_0:
            code = wt.DWORD()
            _verifier(_GetExitCodeProcess(self._processus, ctypes.byref(code)), "GetExitCodeProcess")
            self.returncode = code.value
        return self.returncode

    def wait(self, timeout: float | None = None) -> int | None:
        """Attend la fin ; lève `subprocess.TimeoutExpired` au-delà de `timeout` secondes."""
        if self._ferme:
            return self.returncode
        delai = INFINITE if timeout is None else int(timeout * 1000)
        if _WaitForSingleObject(self._processus, delai) == WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired("noyau confiné", timeout)
        return self.poll()

    def kill(self) -> None:
        """Arrête tout le job, donc le noyau (suspendu ou non) et tout ce qu'il aurait lancé."""
        if not self._ferme:
            _TerminateJobObject(self.job, 1)

    def fermer(self) -> None:
        """Ferme tubes et handles ; fermer le job arrête le processus s'il vit encore (`KILL_ON_JOB_CLOSE`)."""
        if self._ferme:
            return
        self.poll()
        self._ferme = True
        for f in (self.stdin, self.stdout, self.stderr):
            try:
                f.close()
            except OSError:
                pass
        for h in (self._fil, self._processus, self.job):
            _CloseHandle(h)
        if self.bureau is not None:
            self.bureau.fermer()


def _tube(lecture_heritee: bool):
    """Tube anonyme dont seule l'extrémité destinée au noyau est héritable."""
    sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), None, True)
    lecture, ecriture = wt.HANDLE(), wt.HANDLE()
    _verifier(_CreatePipe(ctypes.byref(lecture), ctypes.byref(ecriture), ctypes.byref(sa), 0), "CreatePipe")
    garde = ecriture if lecture_heritee else lecture
    _verifier(_SetHandleInformation(garde, HANDLE_FLAG_INHERIT, 0), "SetHandleInformation")
    return lecture, ecriture


def _bloc_environnement(env: dict[str, str]) -> ctypes.Array:
    """Bloc d'environnement Unicode trié (ordre attendu par Windows), terminé par deux zéros."""
    texte = "".join(f"{k}={v}\0" for k, v in sorted(env.items(), key=lambda kv: kv[0].upper())) + "\0"
    return ctypes.create_unicode_buffer(texte, len(texte))


def _ouvrir(h, mode: str):
    """Fichier Python binaire sur un handle de tube (le fichier prend possession du handle)."""
    return os.fdopen(msvcrt.open_osfhandle(h.value, os.O_WRONLY if "w" in mode else os.O_RDONLY), mode)


def lancer(executable: str, arguments: list[str], jeton, job, cwd: str, env: dict[str, str],
           sans_enfant: bool = True, bureau: str | None = None) -> ProcessusConfine:
    """Lance `executable` sous `jeton`, suspendu, et le rattache à `job` ; le rend **encore suspendu**.

    Rien ne s'exécute avant le rattachement, ni avant `ProcessusConfine.reprendre` : le contrôle de R-SEC-17 se fait
    sur le processus réel avant qu'il ait tourné. Seuls les trois tubes sont hérités
    (`PROC_THREAD_ATTRIBUTE_HANDLE_LIST`) ; avec `sans_enfant`, Windows refuse toute création de processus par le
    noyau (politique fixée à la création). `bureau` : « station\\bureau » où lancer le processus (R-SEC-20 c).
    Un rattachement impossible termine le processus, jamais repris, avant de lever l'erreur.
    """
    e_lecture, e_ecriture = _tube(lecture_heritee=True)   # entrée du noyau
    s_lecture, s_ecriture = _tube(lecture_heritee=False)  # sortie du noyau (protocole)
    r_lecture, r_ecriture = _tube(lecture_heritee=False)  # erreurs du noyau
    herites = (wt.HANDLE * 3)(e_lecture, s_ecriture, r_ecriture)
    gardes = (e_ecriture, s_lecture, r_lecture)

    nb_attributs = 2 if sans_enfant else 1
    taille = ctypes.c_size_t()
    _InitializeProcThreadAttributeList(None, nb_attributs, 0, ctypes.byref(taille))
    attributs = ctypes.create_string_buffer(taille.value)
    politique = wt.DWORD(PROCESS_CREATION_CHILD_PROCESS_RESTRICTED)
    info = PROCESS_INFORMATION()
    try:
        _verifier(_InitializeProcThreadAttributeList(attributs, nb_attributs, 0, ctypes.byref(taille)),
                  "InitializeProcThreadAttributeList")
        try:
            _verifier(_UpdateProcThreadAttribute(attributs, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, herites,
                                                 ctypes.sizeof(herites), None, None),
                      "UpdateProcThreadAttribute(handles)")
            if sans_enfant:
                _verifier(_UpdateProcThreadAttribute(attributs, 0, PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY,
                                                     ctypes.byref(politique), ctypes.sizeof(politique), None, None),
                          "UpdateProcThreadAttribute(sans processus enfant)")
            si = STARTUPINFOEXW()
            si.StartupInfo.cb = ctypes.sizeof(STARTUPINFOEXW)
            si.StartupInfo.dwFlags = STARTF_USESTDHANDLES
            si.StartupInfo.lpDesktop = bureau
            si.StartupInfo.hStdInput, si.StartupInfo.hStdOutput, si.StartupInfo.hStdError = herites
            si.lpAttributeList = ctypes.cast(attributs, ctypes.c_void_p)
            ligne = ctypes.create_unicode_buffer(subprocess.list2cmdline([executable, *arguments]))
            drapeaux = (CREATE_SUSPENDED | DETACHED_PROCESS | EXTENDED_STARTUPINFO_PRESENT
                        | CREATE_UNICODE_ENVIRONMENT)
            _verifier(_CreateProcessAsUserW(jeton, executable, ligne, None, None, True, drapeaux,
                                            _bloc_environnement(env), cwd, ctypes.byref(si), ctypes.byref(info)),
                      "CreateProcessAsUser")
        finally:
            _DeleteProcThreadAttributeList(attributs)
    except OSError:
        for h in gardes:
            _CloseHandle(h)
        raise
    finally:
        for h in herites:
            _CloseHandle(h)
    try:
        _verifier(_AssignProcessToJobObject(job, info.hProcess), "AssignProcessToJobObject")
    except OSError:
        _TerminateProcess(info.hProcess, 1)
        for h in (*gardes, info.hThread, info.hProcess):
            _CloseHandle(h)
        raise
    return ProcessusConfine(info, job, _ouvrir(e_ecriture, "wb"), _ouvrir(s_lecture, "rb"), _ouvrir(r_lecture, "rb"))


# -- preuve -----------------------------------------------------------------------------------------------------------
def preuve(processus: ProcessusConfine) -> dict:
    """Lit sur le processus réel ce qui fait le confinement (R-SEC-17) : intégrité, SID restreignants, noms des
    privilèges restants, appartenance au job **du serveur** (jamais `NULL` : le serveur peut tourner lui-même dans un
    job hérité), politique sans processus enfant.

    Le jeton est relu par `OpenProcessToken` sur le handle du processus, jamais sur le jeton fourni à la création.
    Toutes ces lectures marchent sur un processus encore suspendu : le contrôle se fait avant toute instruction."""
    jeton = wt.HANDLE()
    _verifier(_OpenProcessToken(processus.handle, TOKEN_QUERY, ctypes.byref(jeton)), "OpenProcessToken(noyau)")
    try:
        etiquette = SID_AND_ATTRIBUTES.from_buffer(_info_jeton(jeton, TokenIntegrityLevel))
        n = _GetSidSubAuthorityCount(etiquette.Sid)[0]
        integrite = _GetSidSubAuthority(etiquette.Sid, n - 1)[0]
        restreignants = _groupes(_info_jeton(jeton, TokenRestrictedSids))
        privileges = [nom for nom, _ in _privileges(jeton)]
    finally:
        _CloseHandle(jeton)
    dans_job = wt.BOOL()
    _verifier(_IsProcessInJob(processus.handle, processus.job, ctypes.byref(dans_job)), "IsProcessInJob")
    politique = wt.DWORD()
    _verifier(_GetProcessMitigationPolicy(processus.handle, ProcessChildProcessPolicy, ctypes.byref(politique), 4),
              "GetProcessMitigationPolicy")
    return {
        "integrite": integrite,  # 0x1000 = faible
        "sids_restreignants": restreignants,
        "privileges": privileges,  # ["SeChangeNotifyPrivilege"] attendu
        "dans_job": bool(dans_job.value),
        "sans_enfant": bool(politique.value & PROCESS_CREATION_CHILD_PROCESS_RESTRICTED),
    }
